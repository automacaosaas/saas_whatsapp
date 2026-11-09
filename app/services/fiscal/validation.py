"""Conferências por código dos números de uma nota: chave de acesso, CNPJ (também o alfanumérico), CPF, valores e
datas. Nada aqui chama a IA: é o que confere o que a IA (ou o XML) trouxe.

CNPJ alfanumérico (Receita Federal, a partir de julho de 2026): 12 posições com letras maiúsculas ou números e 2
dígitos verificadores numéricos. Cada caractere vale o código ASCII menos 48 ("0"-"9" valem 0-9, "A" vale 17); o
cálculo do módulo 11 é o mesmo do CNPJ numérico, então um CNPJ só com números continua igual.

Chave de acesso da NF-e e da NFC-e: 44 posições, dígito verificador por módulo 11 com pesos 2 a 9 da direita para a
esquerda (resto 0 ou 1 dá 0). As posições 7 a 20 trazem o CNPJ do emitente e podem ter letras quando ele é
alfanumérico; o mesmo valor ASCII menos 48 entra no cálculo [a confirmar no manual da NF-e para o CNPJ novo].
Chave da NFS-e nacional: 50 posições; aqui só a forma é conferida (o dígito dela ainda não foi confirmado).
"""

import re
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

NFE_KEY_LENGTH = 44
NFSE_KEY_LENGTH = 50
MAX_CENTS = 10**13  # R$ 100 bilhões: acima disso é leitura errada
_ALNUM = re.compile(r"[^0-9A-Z]")
_CNPJ = re.compile(r"^[0-9A-Z]{12}[0-9]{2}$")
_CPF = re.compile(r"^[0-9]{11}$")
_NFE_KEY = re.compile(r"^[0-9]{6}[0-9A-Z]{14}[0-9]{24}$")
_NFSE_KEY = re.compile(r"^[0-9]{9}[0-9A-Z]{14}[0-9]{27}$")
_PLAIN_DECIMAL = re.compile(r"^[0-9]{1,15}(\.[0-9]{1,10})?$")
_CNPJ_FIRST = (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
_CNPJ_SECOND = (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)


def only_alnum(raw: object) -> str:
    """Só letras maiúsculas e números ("12.ABC.345/01DE-35" vira "12ABC34501DE35")."""
    return _ALNUM.sub("", str(raw or "").upper())


def _value(char: str) -> int:
    return ord(char) - 48


def _mod11(values: list[int], weights: tuple[int, ...]) -> int:
    rest = sum(v * w for v, w in zip(values, weights)) % 11
    return 0 if rest < 2 else 11 - rest


def is_valid_cnpj(raw: object) -> bool:
    """CNPJ com os dois dígitos certos, numérico ou alfanumérico. Repetições ("00000000000000") não valem."""
    cnpj = only_alnum(raw)
    if not _CNPJ.match(cnpj) or len(set(cnpj)) == 1:
        return False
    values = [_value(c) for c in cnpj]
    first = _mod11(values[:12], _CNPJ_FIRST)
    second = _mod11(values[:12] + [first], _CNPJ_SECOND)
    return values[12] == first and values[13] == second


def is_valid_cpf(raw: object) -> bool:
    cpf = only_alnum(raw)
    if not _CPF.match(cpf) or len(set(cpf)) == 1:
        return False
    digits = [int(c) for c in cpf]
    first = _mod11(digits[:9], tuple(range(10, 1, -1)))
    second = _mod11(digits[:10], tuple(range(11, 1, -1)))
    return digits[9] == first and digits[10] == second


def tax_id_kind(raw: object) -> str | None:
    """"cnpj" ou "cpf" quando o número confere; None quando não confere ou não tem o tamanho de nenhum dos dois."""
    value = only_alnum(raw)
    if len(value) == 14 and is_valid_cnpj(value):
        return "cnpj"
    if len(value) == 11 and is_valid_cpf(value):
        return "cpf"
    return None


def access_key_check_digit(body: str) -> int:
    """Dígito verificador da chave da NF-e (as 43 primeiras posições): módulo 11, pesos 2 a 9 da direita."""
    total, weight = 0, 2
    for char in reversed(body):
        total += _value(char) * weight
        weight = 2 if weight == 9 else weight + 1
    rest = total % 11
    return 0 if rest < 2 else 11 - rest


def is_valid_nfe_key(raw: object) -> bool:
    key = only_alnum(raw)
    return bool(_NFE_KEY.match(key)) and access_key_check_digit(key[:43]) == int(key[43])


def is_nfse_key_shape(raw: object) -> bool:
    return bool(_NFSE_KEY.match(only_alnum(raw)))


def nfe_key_parts(key: str) -> dict[str, str]:
    """O que a chave de 44 posições guarda: UF, ano e mês, CNPJ (ou CPF com zeros), modelo, série e número."""
    return {
        "uf": key[0:2],
        "yymm": key[2:6],
        "tax_id": key[6:20],
        "model": key[20:22],
        "series": key[22:25],
        "number": key[25:34],
        "emission": key[34],
        "code": key[35:43],
    }


def parse_xml_decimal_cents(raw: str | None) -> int | None:
    """Valor do XML da nota ("1250.00", ponto decimal, sem milhar) em centavos. Fora do formato: None."""
    text = (raw or "").strip()
    if not _PLAIN_DECIMAL.match(text):
        return None
    cents = int((Decimal(text) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    return cents if cents <= MAX_CENTS else None


def parse_money_cents(raw: object) -> int | None:
    """Valor em reais escrito como texto ("1250.00", "1.250,00", "R$ 1.250,00") em centavos. Sem jeito de ler,
    negativo ou grande demais: None."""
    if not isinstance(raw, str):
        return None
    text = re.sub(r"\s", "", raw.replace("R$", "").replace(" ", ""))
    if not text or text.startswith("-"):
        return None
    comma, dot = text.rfind(","), text.rfind(".")
    if comma >= 0 and dot >= 0:
        decimal_sep = "," if comma > dot else "."
    elif comma >= 0:
        decimal_sep = ","
    elif dot >= 0:
        # "1.250" (3 casas depois do ponto) é milhar; "1250.5" ou "1250.00", decimal.
        decimal_sep = "." if text.count(".") == 1 and len(text) - dot - 1 != 3 else ""
    else:
        decimal_sep = ""
    thousands = {",", "."} - {decimal_sep}
    for sep in thousands:
        text = text.replace(sep, "")
    if decimal_sep:
        text = text.replace(decimal_sep, ".")
    if not re.match(r"^[0-9]{1,15}(\.[0-9]+)?$", text):
        return None
    try:
        cents = int((Decimal(text) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    except InvalidOperation:
        return None
    return cents if cents <= MAX_CENTS else None


def parse_date(raw: object) -> date | None:
    """"2026-11-05", "2026-11-05T10:00:00-03:00" ou "05/11/2026". Fora do intervalo de 2000 a 2100: None."""
    if isinstance(raw, datetime):
        found = raw.date()
    elif isinstance(raw, date):
        found = raw
    else:
        text = str(raw or "").strip()
        iso = re.match(r"^([0-9]{4})-([0-9]{2})-([0-9]{2})", text)
        local = re.match(r"^([0-9]{2})/([0-9]{2})/([0-9]{4})$", text)
        try:
            if iso:
                found = date(int(iso[1]), int(iso[2]), int(iso[3]))
            elif local:
                found = date(int(local[3]), int(local[2]), int(local[1]))
            else:
                return None
        except ValueError:
            return None
    return found if 2000 <= found.year <= 2100 else None


def clean_number(raw: object, limit: int = 20) -> str | None:
    """Número ou série da nota sem os zeros da esquerda ("000123" vira "123"; "0" continua "0"); com letras, só letras
    e números. Vazio: None."""
    value = only_alnum(raw)[:limit]
    if not value:
        return None
    return (value.lstrip("0") or "0") if value.isdigit() else value


def clean_text(raw: object, limit: int) -> str | None:
    """Uma linha só, sem espaços sobrando, no tamanho da coluna. Vazio: None."""
    text = " ".join(str(raw or "").split())[:limit].strip()
    return text or None


def format_tax_id(raw: object) -> str:
    """CNPJ como "12.345.678/0001-95" (também o alfanumérico) e CPF como "123.456.789-09"; outro valor fica como veio."""
    value = only_alnum(raw)
    if len(value) == 14:
        return f"{value[:2]}.{value[2:5]}.{value[5:8]}/{value[8:12]}-{value[12:]}"
    if len(value) == 11 and value.isdigit():
        return f"{value[:3]}.{value[3:6]}.{value[6:9]}-{value[9:]}"
    return str(raw or "")
