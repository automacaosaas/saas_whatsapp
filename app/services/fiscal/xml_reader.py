"""Leitura do XML da nota, por código e sem IA: NF-e 4.00 (e NFC-e, o mesmo leiaute, modelo 65) e NFS-e do padrão
nacional. O XML é o documento fiscal, então o que vem dele é exato; a conferência (`checks`) ainda olha chave, CNPJ e
somas, e a situação da nota (de teste, sem autorização da SEFAZ) vira aviso.

Segurança: `defusedxml` com DTD, entidades e referências externas proibidas (XXE, "billion laughs"). Uma nota de
verdade nunca traz nada disso; o XML que traz é recusado inteiro, sem ler nada dele. A leitura é em partes (iterparse):
um XML que não começa como um documento fiscal conhecido é recusado no primeiro elemento, e nenhum passa de
XML_MAX_ELEMENTS elementos nem de XML_MAX_DEPTH níveis. Antes, 5 MB de elementos vazios levavam 5 s de CPU num
pedido só, com o servidor inteiro parado esperando (a leitura de uma vez segurava o GIL).
"""

from io import BytesIO
from xml.etree.ElementTree import Element, ParseError

import defusedxml
from defusedxml.ElementTree import iterparse

from app.services.fiscal import categories
from app.services.fiscal.reading import Installment, Reading
from app.services.fiscal.validation import clean_number, clean_text, only_alnum, parse_date, parse_xml_decimal_cents

XML_MAX_BYTES = 5_000_000  # uma NF-e com centenas de itens fica bem abaixo disso
# Uma NF-e com o máximo de 990 itens tem uns 55 mil elementos e menos de 10 níveis: os tetos dão folga de sobra.
XML_MAX_ELEMENTS = 150_000
XML_MAX_DEPTH = 64

UNSAFE = "Esse XML tem partes que eu não leio por segurança. Mande o XML original da nota, do jeito que ele veio."
BROKEN = "Não consegui ler esse XML: ele parece incompleto. Baixe de novo e me mande?"
UNKNOWN = "Esse XML não é de uma nota que eu leio. Por enquanto eu leio NF-e, NFC-e e NFS-e do padrão nacional."
EVENT = "Esse XML é de um evento da nota (como cancelamento ou carta de correção), não da nota em si."
SUMMARY = "Esse XML é só o resumo da nota. Peça ao fornecedor o XML completo e me mande?"
DPS_ONLY = "Esse XML é a declaração do serviço (DPS), ainda sem a NFS-e. Baixe a NFS-e e me mande?"
OTHER_DOCUMENT = "Esse XML é de um conhecimento de transporte (CT-e). Por enquanto eu leio NF-e, NFC-e e NFS-e."

TEST_NOTE = "Essa nota é de teste (homologação): não vale como documento fiscal."
NO_PROTOCOL = "Esse XML não tem a autorização da SEFAZ."
OLD_LAYOUT = "Esse XML é de um leiaute antigo da NF-e. Li o que deu; confira os valores."
KEY_PROTOCOL_MISMATCH = "A chave da autorização não bate com a da nota."
AUTHORIZED = ("100", "150")  # autorizado o uso (no prazo e fora do prazo)

_EVENT_ROOTS = {"procEventoNFe", "evento", "envEvento", "retEnvEvento", "retEvento", "procEventoNFSe", "pedRegEvento"}
_CTE_ROOTS = {"cteProc", "CTe", "cteOSProc", "CTeOS"}
# As raízes que read_xml sabe responder (as notas que lê e as que recusa com uma frase própria).
_KNOWN_ROOTS = {"nfeProc", "NFe", "NFSe", "resNFe", "DPS"} | _EVENT_ROOTS | _CTE_ROOTS
_DESCRIPTION_MAX = 120


class XmlRejected(ValueError):
    """O XML não dá para ler como nota. A mensagem já vem em pt-BR, para o dono."""


def _local(tag: object) -> str:
    return str(tag).rsplit("}", 1)[-1]


def _child(node: Element | None, name: str) -> Element | None:
    if node is None:
        return None
    for child in node:
        if _local(child.tag) == name:
            return child
    return None


def _children(node: Element | None, name: str) -> list[Element]:
    return [child for child in node if _local(child.tag) == name] if node is not None else []


def _path(node: Element | None, *names: str) -> Element | None:
    for name in names:
        node = _child(node, name)
    return node


def _text(node: Element | None, *names: str) -> str | None:
    found = _path(node, *names)
    if found is None or found.text is None:
        return None
    return " ".join(found.text.split()) or None


def _cents(node: Element | None, *names: str) -> int | None:
    return parse_xml_decimal_cents(_text(node, *names))


def _tax_id(node: Element | None) -> str | None:
    value = only_alnum(_text(node, "CNPJ") or _text(node, "CPF"))
    return value or None


def _describe(names: list[str]) -> str | None:
    if not names:
        return None
    first = names[0][:80]
    rest = len(names) - 1
    text = first if rest == 0 else f"{first} e mais {rest} {'item' if rest == 1 else 'itens'}"
    return text[:_DESCRIPTION_MAX]


def _parse(data: bytes) -> Element:
    """A árvore do XML, lida em partes: recusa (UNKNOWN) no primeiro elemento quando a raiz não é de um documento
    fiscal que conhecemos, e no meio da leitura quando passa dos tetos de elementos ou de níveis."""
    root: Element | None = None
    depth = count = 0
    events = iterparse(
        BytesIO(data), events=("start", "end"), forbid_dtd=True, forbid_entities=True, forbid_external=True
    )
    for event, element in events:
        if event == "end":
            depth -= 1
            continue
        if root is None:
            root = element
            if _local(element.tag) not in _KNOWN_ROOTS:
                raise XmlRejected(UNKNOWN)
        depth += 1
        count += 1
        if depth > XML_MAX_DEPTH or count > XML_MAX_ELEMENTS:
            raise XmlRejected(UNKNOWN)
    if root is None:
        raise XmlRejected(BROKEN)
    return root


def read_xml(data: bytes) -> Reading:
    """Lê o XML de uma NF-e, NFC-e ou NFS-e nacional. Levanta XmlRejected com a mensagem para o dono."""
    try:
        root = _parse(data)
    except defusedxml.DefusedXmlException as exc:
        raise XmlRejected(UNSAFE) from exc
    except (ParseError, ValueError, UnicodeError) as exc:
        if isinstance(exc, XmlRejected):
            raise
        raise XmlRejected(BROKEN) from exc
    name = _local(root.tag)
    if name in ("nfeProc", "NFe"):
        return _read_nfe(root)
    if name == "NFSe":
        return _read_nfse(root)
    if name in _EVENT_ROOTS:
        raise XmlRejected(EVENT)
    if name == "resNFe":
        raise XmlRejected(SUMMARY)
    if name == "DPS":
        raise XmlRejected(DPS_ONLY)
    if name in _CTE_ROOTS:
        raise XmlRejected(OTHER_DOCUMENT)
    raise XmlRejected(UNKNOWN)


_ICMS_TOTALS = {
    "products": "vProd",
    "discount": "vDesc",
    "icms_relief": "vICMSDeson",
    "st": "vST",
    "fcp_st": "vFCPST",
    "freight": "vFrete",
    "insurance": "vSeg",
    "other": "vOutro",
    "ii": "vII",
    "ipi": "vIPI",
    "ipi_returned": "vIPIDevol",
}


def _read_nfe(root: Element) -> Reading:
    nfe = root if _local(root.tag) == "NFe" else _child(root, "NFe")
    inf = _child(nfe, "infNFe")
    ide = _child(inf, "ide")
    if inf is None or ide is None:
        raise XmlRejected(UNKNOWN)
    model = _text(ide, "mod")
    reading = Reading(kind="nfce" if model == "65" else "nfe", reader="xml", model=model)
    raw_id = inf.get("Id") or ""
    reading.access_key = only_alnum(raw_id[3:] if raw_id.startswith("NFe") else raw_id) or None
    reading.number = clean_number(_text(ide, "nNF"))
    reading.series = clean_number(_text(ide, "serie"))
    reading.issued_on = parse_date(_text(ide, "dhEmi") or _text(ide, "dEmi"))

    emit = _child(inf, "emit")
    reading.issuer_name = clean_text(_text(emit, "xNome") or _text(emit, "xFant"), 200)
    reading.issuer_tax_id = _tax_id(emit)
    dest = _child(inf, "dest")
    reading.recipient_name = clean_text(_text(dest, "xNome"), 200)
    reading.recipient_tax_id = _tax_id(dest)

    names: list[str] = []
    ncm: list[str] = []
    items_cents = 0
    items_ok = True
    for det in _children(inf, "det"):
        prod = _child(det, "prod")
        if (name := _text(prod, "xProd")) is not None:
            names.append(name)
        ncm.append(_text(prod, "NCM") or "")
        value = _cents(prod, "vProd")
        if value is None:
            items_ok = False
        elif _text(prod, "indTot") in (None, "1"):  # indTot=0: o item não compõe o total da nota
            items_cents += value
    reading.items_cents = items_cents if items_ok and names else None

    icms = _path(inf, "total", "ICMSTot")
    for name, tag in _ICMS_TOTALS.items():
        value = _cents(icms, tag)
        if value is not None:
            reading.totals[name] = value
    services = _cents(_path(inf, "total", "ISSQNtot"), "vServ")
    if services is not None:
        reading.totals["services"] = services
    reading.total_cents = _cents(icms, "vNF")

    cobr = _child(inf, "cobr")
    reading.invoice_net_cents = _cents(_child(cobr, "fat"), "vLiq")
    reading.installments = [
        Installment(
            number=_text(dup, "nDup"),
            due_on=parse_date(_text(dup, "dVenc")),
            amount_cents=_cents(dup, "vDup"),
        )
        for dup in _children(cobr, "dup")
    ]

    reading.description = _describe(names)
    reading.category = categories.suggest(
        reading.kind, issuer_name=reading.issuer_name, description=reading.description, ncm=ncm
    )
    if (inf.get("versao") or "4.00").split(".")[0] not in ("4",):
        reading.notes.append(OLD_LAYOUT)
    _nfe_situation(root, ide, reading)
    return reading


def _nfe_situation(root: Element, ide: Element, reading: Reading) -> None:
    """Nota de teste, sem autorização ou não autorizada: o dono fica sabendo antes de guardar."""
    if _text(ide, "tpAmb") == "2":
        reading.problems["status"] = TEST_NOTE
        return
    protocol = _path(root, "protNFe", "infProt") if _local(root.tag) == "nfeProc" else None
    if protocol is None:
        reading.problems["status"] = NO_PROTOCOL
        return
    status = _text(protocol, "cStat")
    if status not in AUTHORIZED:
        reading.problems["status"] = f"A SEFAZ não autorizou essa nota (situação {status or 'desconhecida'})."
    key = only_alnum(_text(protocol, "chNFe"))
    if key and reading.access_key and key != reading.access_key:
        reading.problems["accessKey"] = KEY_PROTOCOL_MISMATCH


def _read_nfse(root: Element) -> Reading:
    inf = _child(root, "infNFSe")
    if inf is None:
        raise XmlRejected(UNKNOWN)
    dps = _path(inf, "DPS", "infDPS")
    reading = Reading(kind="nfse", reader="xml")
    raw_id = inf.get("Id") or ""
    reading.access_key = only_alnum(raw_id[3:] if raw_id.startswith("NFS") else raw_id) or None
    reading.number = clean_number(_text(inf, "nNFSe"))
    reading.issued_on = parse_date(_text(dps, "dhEmi") or _text(inf, "dhProc"))
    # Quem emitiu é o prestador; o grupo `emit` da NFS-e repete o `prest` da declaração.
    emit = _child(inf, "emit")
    provider = _child(dps, "prest")
    reading.issuer_name = clean_text(_text(emit, "xNome") or _text(provider, "xNome"), 200)
    reading.issuer_tax_id = _tax_id(emit) or _tax_id(provider)
    taker = _child(dps, "toma")
    reading.recipient_name = clean_text(_text(taker, "xNome"), 200)
    reading.recipient_tax_id = _tax_id(taker)
    service = _cents(dps, "valores", "vServPrest", "vServ")
    reading.total_cents = service if service is not None else _cents(inf, "valores", "vLiq")
    description = _text(dps, "serv", "cServ", "xDescServ")
    reading.description = description[:_DESCRIPTION_MAX] if description else None
    reading.category = categories.suggest("nfse", issuer_name=reading.issuer_name, description=reading.description)
    if _text(dps, "tpAmb") == "2":
        reading.problems["status"] = TEST_NOTE
    return reading
