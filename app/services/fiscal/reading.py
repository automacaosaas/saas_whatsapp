"""O que se leu de uma nota, pelo XML ou pela IA, antes de virar um `Document`. Os dois caminhos devolvem o mesmo
formato, e a conferência por código (`checks.validate`) vale igual para os dois."""

from dataclasses import dataclass, field
from datetime import date

KINDS = ("nfe", "nfce", "nfse", "receipt", "other")
FISCAL_KINDS = ("nfe", "nfce", "nfse")
KIND_LABELS = {"nfe": "NF-e", "nfce": "NFC-e", "nfse": "NFS-e", "receipt": "Recibo", "other": "Documento"}
READERS = ("xml", "ai_fast", "ai_reply")

# Campos que podem levar "Confira" na tela, com os nomes do PATCH. "status" é a situação da nota (de teste, sem a
# autorização da SEFAZ): não se corrige, só se confirma que está ciente.
UNCERTAIN_FIELDS = ("accessKey", "number", "issuedOn", "issuerName", "issuerTaxId", "totalCents", "installments", "status")


@dataclass
class Installment:
    """Uma parcela da fatura (no XML da NF-e, `cobr/dup`): número, vencimento e valor."""

    number: str | None
    due_on: date | None
    amount_cents: int | None


@dataclass
class Reading:
    kind: str  # um de KINDS
    reader: str  # um de READERS
    access_key: str | None = None
    number: str | None = None
    series: str | None = None
    model: str | None = None  # "55" (NF-e) ou "65" (NFC-e)
    issued_on: date | None = None
    issuer_name: str | None = None
    issuer_tax_id: str | None = None
    recipient_name: str | None = None
    recipient_tax_id: str | None = None
    total_cents: int | None = None
    # Composição do total, em centavos, quando a nota traz: products, discount, freight, insurance, other, ipi, st,
    # fcp_st, ii, ipi_returned, icms_relief e services.
    totals: dict[str, int] = field(default_factory=dict)
    items_cents: int | None = None  # soma dos itens que compõem o total (só no XML)
    invoice_net_cents: int | None = None  # valor líquido da fatura (cobr/fat/vLiq), o que as parcelas somam
    installments: list[Installment] = field(default_factory=list)
    description: str | None = None
    category: str | None = None
    notes: list[str] = field(default_factory=list)  # avisos em pt-BR para o dono
    # Campo -> motivo em pt-BR, apontado por quem leu (o XML de teste, a IA sem certeza). A conferência soma os dela.
    problems: dict[str, str] = field(default_factory=dict)
