"""Notas sintéticas para os testes das notas fiscais (F1.7): XML de NF-e 4.00 e de NFS-e nacional, PDFs mínimos,
"fotos" com os bytes certos no começo e a resposta da IA. Nada aqui é nota de verdade; os CNPJs e as chaves têm os
dígitos calculados aqui mesmo, com uma conta escrita à parte da que o app usa.

As datas andam com o relógio: a nota é de 3 dias atrás e as parcelas vencem daqui a 30 e 60 dias, para os testes
continuarem valendo em qualquer mês.
"""

import zlib
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient

from app.tests.business_support import signup

SAO_PAULO = ZoneInfo("America/Sao_Paulo")
NFE_NS = "http://www.portalfiscal.inf.br/nfe"
NFSE_NS = "http://www.sped.fazenda.gov.br/nfse"
SUPPLIER_CNPJ = "11222333000181"  # exemplo clássico com os dígitos certos
SUPPLIER_NAME = "Distribuidora Boa Ltda"
SERVICE_CNPJ = "12ABC34501DE35"  # CNPJ alfanumérico de exemplo da Receita (dígitos certos)


def today() -> date:
    return datetime.now(SAO_PAULO).date()


def issued() -> date:
    return today() - timedelta(days=3)


def due(days: int) -> date:
    return today() + timedelta(days=days)


def _mod11(values: list[int], weights: list[int]) -> int:
    rest = sum(v * w for v, w in zip(values, weights)) % 11
    return 0 if rest < 2 else 11 - rest


def cnpj_with_digits(root12: str) -> str:
    """Completa 12 posições (números ou letras) com os dois dígitos do CNPJ."""
    values = [ord(c) - 48 for c in root12]
    first = _mod11(values, [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    second = _mod11(values + [first], [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    return f"{root12}{first}{second}"


def key_digit(body43: str) -> str:
    weights = [2, 3, 4, 5, 6, 7, 8, 9] * 6
    values = [ord(c) - 48 for c in reversed(body43)]
    rest = sum(v * w for v, w in zip(values, weights)) % 11
    return str(0 if rest < 2 else 11 - rest)


def nfe_key(*, cnpj: str = SUPPLIER_CNPJ, when: date | None = None, model: str = "55", series: int = 1,
            number: int = 123, code: str = "12345678", uf: str = "35") -> str:
    when = when or issued()
    body = f"{uf}{when:%y%m}{cnpj.rjust(14, '0')}{model}{series:03d}{number:09d}1{code}"
    return body + key_digit(body)


def broken_key(key: str) -> str:
    """A mesma chave com o último dígito trocado (o verificador deixa de conferir)."""
    return key[:-1] + str((int(key[-1]) + 1) % 10)


def _money(cents: int) -> str:
    return f"{cents // 100}.{cents % 100:02d}"


def nfe_xml(
    *,
    key: str | None = None,
    cnpj: str = SUPPLIER_CNPJ,
    name: str = SUPPLIER_NAME,
    number: int = 123,
    model: str = "55",
    when: date | None = None,
    items: tuple[tuple[str, int], ...] = (("Farinha de trigo 5 kg", 100_000), ("Açúcar cristal 5 kg", 25_000)),
    products_cents: int | None = None,
    total_cents: int | None = None,
    freight_cents: int = 0,
    installments: tuple[tuple[str, date, int], ...] | None = None,
    invoice_net_cents: int | None = None,
    tp_amb: str = "1",
    with_protocol: bool = True,
    status: str = "100",
    namespace: str = NFE_NS,
    root_extra: str = "",
) -> bytes:
    """Uma NF-e 4.00 autorizada (nfeProc) que confere, com 2 itens e 2 parcelas; cada parâmetro estraga uma parte."""
    when = when or issued()
    key = key or nfe_key(cnpj=cnpj, when=when, model=model, number=number)
    products = sum(value for _, value in items) if products_cents is None else products_cents
    total = products + freight_cents if total_cents is None else total_cents
    if installments is None:
        half = total // 2
        installments = (("001", due(30), half), ("002", due(60), total - half))
    net = total if invoice_net_cents is None else invoice_net_cents
    det = "".join(
        f'<det nItem="{i}"><prod><cProd>{i}</cProd><xProd>{text}</xProd><NCM>11010010</NCM><CFOP>5102</CFOP>'
        f"<uCom>UN</uCom><qCom>1.0000</qCom><vUnCom>{_money(value)}</vUnCom><vProd>{_money(value)}</vProd>"
        f"<indTot>1</indTot></prod><imposto><vTotTrib>0.00</vTotTrib></imposto></det>"
        for i, (text, value) in enumerate(items, start=1)
    )
    dups = "".join(
        f"<dup><nDup>{n}</nDup><dVenc>{d.isoformat()}</dVenc><vDup>{_money(v)}</vDup></dup>" for n, d, v in installments
    )
    cobr = (
        f"<cobr><fat><nFat>{number}</nFat><vOrig>{_money(net)}</vOrig><vDesc>0.00</vDesc><vLiq>{_money(net)}</vLiq></fat>"
        f"{dups}</cobr>"
        if installments
        else ""
    )
    nfe = (
        f'<NFe xmlns="{namespace}"><infNFe Id="NFe{key}" versao="4.00">'
        f"<ide><cUF>35</cUF><cNF>12345678</cNF><natOp>VENDA</natOp><mod>{model}</mod><serie>1</serie>"
        f"<nNF>{number}</nNF><dhEmi>{when.isoformat()}T10:00:00-03:00</dhEmi><tpNF>1</tpNF><tpAmb>{tp_amb}</tpAmb></ide>"
        f"<emit><CNPJ>{cnpj}</CNPJ><xNome>{name}</xNome><xFant>Boa</xFant><IE>123456789</IE><CRT>1</CRT></emit>"
        f"<dest><CNPJ>{cnpj_with_digits('987654320001')}</CNPJ><xNome>Clínica Sorriso</xNome></dest>"
        f"{det}"
        f"<total><ICMSTot><vBC>0.00</vBC><vICMS>0.00</vICMS><vICMSDeson>0.00</vICMSDeson><vST>0.00</vST>"
        f"<vProd>{_money(products)}</vProd><vFrete>{_money(freight_cents)}</vFrete><vSeg>0.00</vSeg>"
        f"<vDesc>0.00</vDesc><vII>0.00</vII><vIPI>0.00</vIPI><vIPIDevol>0.00</vIPIDevol><vPIS>0.00</vPIS>"
        f"<vCOFINS>0.00</vCOFINS><vOutro>0.00</vOutro><vNF>{_money(total)}</vNF></ICMSTot></total>"
        f"{cobr}<pag><detPag><tPag>15</tPag><vPag>{_money(total)}</vPag></detPag></pag>"
        f"</infNFe></NFe>"
    )
    if not with_protocol:
        return f'<?xml version="1.0" encoding="UTF-8"?>{root_extra}{nfe}'.encode()
    protocol = (
        f'<protNFe versao="4.00"><infProt><tpAmb>{tp_amb}</tpAmb><chNFe>{key}</chNFe>'
        f"<dhRecbto>{when.isoformat()}T10:01:00-03:00</dhRecbto><nProt>135260000000001</nProt>"
        f"<cStat>{status}</cStat><xMotivo>Autorizado o uso da NF-e</xMotivo></infProt></protNFe>"
    )
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>{root_extra}<nfeProc versao="4.00" xmlns="{namespace}">'
        f"{nfe}{protocol}</nfeProc>"
    ).encode()


def nfse_key(*, cnpj: str = SERVICE_CNPJ, number: int = 42, when: date | None = None) -> str:
    when = when or issued()
    body = f"3550308" f"2" f"2" f"{cnpj.rjust(14, '0')}" f"{number:013d}" f"{when:%y%m}" f"123456789"
    return body + "7"  # o dígito da NFS-e não é conferido (ainda sem o cálculo confirmado)


def nfse_xml(*, cnpj: str = SERVICE_CNPJ, number: int = 42, value_cents: int = 80_000, tp_amb: str = "1",
             key: str | None = None) -> bytes:
    when = issued()
    key = key or nfse_key(cnpj=cnpj, number=number, when=when)
    return (
        f'<?xml version="1.0" encoding="UTF-8"?><NFSe versao="1.00" xmlns="{NFSE_NS}"><infNFSe Id="NFS{key}">'
        f"<xLocEmi>São Paulo</xLocEmi><nNFSe>{number}</nNFSe><ambGer>2</ambGer><cStat>100</cStat>"
        f"<dhProc>{when.isoformat()}T15:00:00-03:00</dhProc>"
        f"<emit><CNPJ>{cnpj}</CNPJ><xNome>Contabilidade Exata</xNome></emit>"
        f"<valores><vBC>{_money(value_cents)}</vBC><vISSQN>16.00</vISSQN><vLiq>{_money(value_cents)}</vLiq></valores>"
        f'<DPS versao="1.00"><infDPS Id="DPS355030822345678000195000010000000000000042"><tpAmb>{tp_amb}</tpAmb>'
        f"<dhEmi>{when.isoformat()}T14:58:00-03:00</dhEmi><serie>1</serie><nDPS>42</nDPS>"
        f"<dCompet>{when.isoformat()}</dCompet><prest><CNPJ>{cnpj}</CNPJ></prest>"
        f"<toma><CNPJ>{cnpj_with_digits('987654320001')}</CNPJ><xNome>Clínica Sorriso</xNome></toma>"
        f"<serv><cServ><cTribNac>171901</cTribNac><xDescServ>Serviços de contabilidade de outubro</xDescServ></cServ></serv>"
        f"<valores><vServPrest><vServ>{_money(value_cents)}</vServ></vServPrest></valores></infDPS></DPS>"
        f"</infNFSe></NFSe>"
    ).encode()


# ---------- arquivos que não são XML ----------

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64  # o servidor confere o começo; quem "lê" nos testes é a IA falsa
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
HEIC = b"\x00\x00\x00\x18ftypheic" + b"\x00" * 32


def pdf_bytes(pages: int = 1, *, encrypted: bool = False) -> bytes:
    """Um PDF mínimo com a árvore de páginas à vista (`/Type /Pages /Count N`)."""
    kids = " ".join(f"{3 + i} 0 R" for i in range(pages))
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {pages} >>",
        *["<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] >>" for _ in range(pages)],
    ]
    body = "".join(f"{i} 0 obj\n{obj}\nendobj\n" for i, obj in enumerate(objects, start=1))
    trailer = "trailer\n<< /Root 1 0 R /Encrypt 99 0 R >>\n" if encrypted else "trailer\n<< /Root 1 0 R >>\n"
    return f"%PDF-1.7\n{body}{trailer}%%EOF\n".encode()


def pdf_with_object_stream(pages: int) -> bytes:
    """Um PDF 1.5 com a árvore de páginas dentro de um fluxo de objetos comprimido (sem nada à vista)."""
    kids = " ".join(f"{10 + i} 0 R" for i in range(pages))
    inner = (
        b"2 0 3 40 "
        + f"<< /Type /Pages /Kids [{kids}] /Count {pages} >> ".encode()
        + b" ".join(b"<< /Type /Page /Parent 2 0 R >>" for _ in range(pages))
    )
    packed = zlib.compress(inner)
    stream = (
        f"5 0 obj\n<< /Type /ObjStm /N {pages + 1} /First 8 /Filter /FlateDecode /Length {len(packed)} >>\nstream\n".encode()
        + packed
        + b"\nendstream\nendobj\n"
    )
    return b"%PDF-1.5\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n" + stream + b"%%EOF\n"


# ---------- a IA falsa ----------


def ai_document(**overrides: Any) -> dict[str, Any]:
    """A resposta da IA para a foto de uma DANFE que confere (a mesma nota do nfe_xml padrão)."""
    key = nfe_key()
    payload: dict[str, Any] = {
        "is_fiscal_document": True,
        "kind": "nfe",
        "access_key": " ".join(key[i : i + 4] for i in range(0, 44, 4)),
        "number": "000.000.123",
        "series": "001",
        "issued_on": issued().isoformat(),
        "issuer_name": SUPPLIER_NAME,
        "issuer_tax_id": "11.222.333/0001-81",
        "total": "1250.00",
        "products_total": "1250.00",
        "discount": "0.00",
        "freight": None,
        "insurance": None,
        "other_costs": None,
        "ipi": None,
        "icms_st": None,
        "installments": [
            {"number": "001", "due_on": due(30).isoformat(), "amount": "625.00"},
            {"number": "002", "due_on": due(60).isoformat(), "amount": "625.00"},
        ],
        "description": "Farinha e açúcar",
        "category": "compras",
        "unsure": [],
    }
    payload.update(overrides)
    return payload


# ---------- conta ----------


def signup_with_plan(client: TestClient, plan: str = "pro", email: str = "luiz@example.com", company: str = "Clínica Sorriso") -> dict:
    me = signup(client, email=email, company=company)
    if plan != "free":
        response = client.post("/api/account/plan", json={"plan": plan})
        assert response.status_code == 200, response.text
    return me


def upload(client: TestClient, data: bytes, *, name: str | None = None, content_type: str = "application/octet-stream"):
    headers = {"Content-Type": content_type}
    if name:
        from urllib.parse import quote

        headers["X-File-Name"] = quote(name)
    return client.post("/api/documents", content=data, headers=headers)
