"""Conferência por código do que foi lido (pelo XML ou pela IA). Cada campo que não confere ganha um motivo curto em
pt-BR, que a tela mostra junto do "Confira". Nada aqui decide sozinho: o dono confirma ou corrige."""

from datetime import date, timedelta

from app.services.fiscal.reading import FISCAL_KINDS, Reading
from app.services.fiscal.validation import (
    NFE_KEY_LENGTH,
    is_nfse_key_shape,
    is_valid_nfe_key,
    nfe_key_parts,
    only_alnum,
    tax_id_kind,
)

NO_KEY = "Não achei a chave de acesso."
BAD_KEY = "A chave de acesso não confere."
KEY_MODEL_MISMATCH = "A chave de acesso é de outro tipo de nota."
KEY_TAX_ID_MISMATCH = "O CNPJ não bate com o da chave de acesso."
KEY_NUMBER_MISMATCH = "O número não bate com o da chave de acesso."
KEY_DATE_MISMATCH = "A data não bate com a da chave de acesso."
NO_TAX_ID = "Não achei o CNPJ de quem emitiu."
BAD_CNPJ = "O CNPJ não confere."
BAD_CPF = "O CPF não confere."
BAD_TAX_ID = "Esse número não é um CNPJ nem um CPF."
NO_ISSUER = "Não achei quem emitiu a nota."
NO_NUMBER = "Não achei o número da nota."
NO_DATE = "Não achei a data da nota."
FUTURE_DATE = "A data está no futuro."
NO_TOTAL = "Não achei o valor total."
ITEMS_MISMATCH = "O total dos produtos não bate com a soma dos itens."
TOTAL_MISMATCH = "O total não bate com a soma dos valores da nota."
BAD_INSTALLMENTS = "Uma parcela está sem vencimento ou sem valor."
INSTALLMENTS_MISMATCH = "As parcelas não somam o valor da nota."
INSTALLMENT_BEFORE_ISSUE = "Uma parcela vence antes da data da nota."

TOLERANCE_CENTS = 1  # arredondamento de centavo entre os valores da nota
_MODEL_KIND = {"55": "nfe", "65": "nfce"}
# Falhas que a releitura com o modelo mais forte pode resolver (as conferências por código e o que faltou ler).
HARD_REASONS = frozenset(
    {
        NO_KEY,
        BAD_KEY,
        KEY_MODEL_MISMATCH,
        KEY_TAX_ID_MISMATCH,
        KEY_NUMBER_MISMATCH,
        KEY_DATE_MISMATCH,
        BAD_CNPJ,
        BAD_CPF,
        BAD_TAX_ID,
        NO_DATE,
        NO_TOTAL,
        ITEMS_MISMATCH,
        TOTAL_MISMATCH,
        BAD_INSTALLMENTS,
        INSTALLMENTS_MISMATCH,
    }
)


def expected_totals(totals: dict[str, int]) -> set[int]:
    """O valor da nota pela soma dos valores dela (regra do total da NF-e): produtos − desconto + ST + FCP-ST + frete
    + seguro + outras despesas + II + IPI + IPI devolvido + serviços, com e sem o ICMS desonerado (que só abate
    quando a nota manda abater). Sem o total dos produtos, nada a conferir."""
    if "products" not in totals:
        return set()
    base = (
        totals["products"]
        - totals.get("discount", 0)
        + sum(totals.get(name, 0) for name in ("st", "fcp_st", "freight", "insurance", "other", "ii", "ipi"))
        + totals.get("ipi_returned", 0)
        + totals.get("services", 0)
    )
    candidates = {base}
    if totals.get("icms_relief"):
        candidates.add(base - totals["icms_relief"])
    return candidates


def _check_nfe_key(reading: Reading, found: dict[str, str]) -> None:
    key = only_alnum(reading.access_key)
    if not key:
        found["accessKey"] = NO_KEY
        return
    if len(key) != NFE_KEY_LENGTH or not is_valid_nfe_key(key):
        found["accessKey"] = BAD_KEY
        return
    parts = nfe_key_parts(key)
    if reading.model and parts["model"] != reading.model:
        found["accessKey"] = KEY_MODEL_MISMATCH
    tax_id = only_alnum(reading.issuer_tax_id)
    if tax_id and parts["tax_id"] != tax_id.rjust(14, "0"):
        found.setdefault("issuerTaxId", KEY_TAX_ID_MISMATCH)  # um CNPJ que nem confere já diz mais
    for value, position in ((reading.number, "number"), (reading.series, "series")):
        if value and value.isdigit() and int(value) != int(parts[position]):
            found["number"] = KEY_NUMBER_MISMATCH
    if reading.issued_on and reading.issued_on.strftime("%y%m") != parts["yymm"]:
        found["issuedOn"] = KEY_DATE_MISMATCH


def _check_tax_id(reading: Reading, found: dict[str, str]) -> None:
    value = only_alnum(reading.issuer_tax_id)
    if not value:
        if reading.kind in FISCAL_KINDS:
            found["issuerTaxId"] = NO_TAX_ID
        return
    if tax_id_kind(value) is None:
        found["issuerTaxId"] = BAD_CNPJ if len(value) == 14 else BAD_CPF if len(value) == 11 else BAD_TAX_ID


def _check_total(reading: Reading, found: dict[str, str]) -> None:
    total = reading.total_cents
    if total is None:
        found["totalCents"] = NO_TOTAL
        return
    products = reading.totals.get("products")
    if reading.items_cents is not None and products is not None and abs(reading.items_cents - products) > TOLERANCE_CENTS:
        found["totalCents"] = ITEMS_MISMATCH
        return
    expected = expected_totals(reading.totals)
    if expected and all(abs(total - value) > TOLERANCE_CENTS for value in expected):
        found["totalCents"] = TOTAL_MISMATCH


def _check_installments(reading: Reading, found: dict[str, str]) -> None:
    if not reading.installments:
        return
    if any(i.due_on is None or i.amount_cents is None for i in reading.installments):
        found["installments"] = BAD_INSTALLMENTS
        return
    paid = sum(i.amount_cents or 0 for i in reading.installments)
    if reading.invoice_net_cents is not None:
        if abs(paid - reading.invoice_net_cents) > TOLERANCE_CENTS:
            found["installments"] = INSTALLMENTS_MISMATCH
            return
    elif reading.total_cents is not None and paid > reading.total_cents + TOLERANCE_CENTS:
        # Sem a fatura, as parcelas podem somar menos que a nota (uma entrada paga na hora), nunca mais.
        found["installments"] = INSTALLMENTS_MISMATCH
        return
    if reading.issued_on and any(i.due_on and i.due_on < reading.issued_on for i in reading.installments):
        found["installments"] = INSTALLMENT_BEFORE_ISSUE


def kind_from_key(raw_key: str | None) -> str | None:
    """O tipo da nota pelo modelo gravado numa chave de 44 posições que confere ("55" NF-e, "65" NFC-e)."""
    key = only_alnum(raw_key)
    if len(key) != NFE_KEY_LENGTH or not is_valid_nfe_key(key):
        return None
    return _MODEL_KIND.get(nfe_key_parts(key)["model"])


def validate(reading: Reading, *, today: date) -> dict[str, str]:
    """Os campos que não conferem, com o motivo (vazio quando tudo confere)."""
    found: dict[str, str] = {}
    _check_tax_id(reading, found)
    key = only_alnum(reading.access_key)
    if reading.kind in ("nfe", "nfce") or (reading.kind in ("receipt", "other") and len(key) == NFE_KEY_LENGTH):
        _check_nfe_key(reading, found)
    elif reading.kind == "nfse" and key:
        if not is_nfse_key_shape(key):
            found["accessKey"] = BAD_KEY
        elif reading.issuer_tax_id and only_alnum(reading.issuer_tax_id).rjust(14, "0") not in key:
            found.setdefault("issuerTaxId", KEY_TAX_ID_MISMATCH)
    if not (reading.issuer_name or "").strip():
        found["issuerName"] = NO_ISSUER
    if reading.kind in FISCAL_KINDS and not reading.number and "number" not in found:
        found["number"] = NO_NUMBER
    if reading.issued_on is None:
        found.setdefault("issuedOn", NO_DATE)
    elif reading.issued_on > today + timedelta(days=1):
        found["issuedOn"] = FUTURE_DATE
    _check_total(reading, found)
    _check_installments(reading, found)
    return found


def hard_failures(found: dict[str, str]) -> int:
    """Quantas falhas a releitura com o modelo mais forte pode resolver."""
    return sum(1 for reason in found.values() if reason in HARD_REASONS)
