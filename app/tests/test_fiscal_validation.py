"""Conferências por código das notas (F1.7): chave de acesso, CNPJ (também o alfanumérico), CPF, valores e datas.
Os exemplos com dígitos certos vêm de fontes públicas (o exemplo da chave é o do manual da NF-e; o CNPJ alfanumérico,
o da Receita), não da conta do próprio app."""

from datetime import date

import pytest

from app.services.fiscal import categories, reading, schemas
from app.services.fiscal.validation import (
    access_key_check_digit,
    clean_number,
    clean_text,
    format_tax_id,
    is_nfse_key_shape,
    is_valid_cnpj,
    is_valid_cpf,
    is_valid_nfe_key,
    nfe_key_parts,
    only_alnum,
    parse_date,
    parse_money_cents,
    parse_xml_decimal_cents,
    tax_id_kind,
)
from app.tests.fiscal_support import cnpj_with_digits, key_digit, nfe_key

MANUAL_KEY = "52060433009911002506550120000007800267301615"  # exemplo do manual de orientação da NF-e (dígito 5)


def test_access_key_check_digit_matches_the_manual_example() -> None:
    assert access_key_check_digit(MANUAL_KEY[:43]) == 5
    assert is_valid_nfe_key(MANUAL_KEY)
    assert is_valid_nfe_key("5206 0433 0099 1100 2506 5501 2000 0007 8002 6730 1615")  # como vem na DANFE


@pytest.mark.parametrize(
    "key",
    [
        MANUAL_KEY[:-1] + "4",  # dígito errado
        MANUAL_KEY[:-1],  # 43 posições
        MANUAL_KEY + "1",  # 45 posições
        "A" + MANUAL_KEY[1:],  # letra fora da posição do CNPJ
        "",
    ],
)
def test_invalid_access_keys(key: str) -> None:
    assert not is_valid_nfe_key(key)


def test_check_digit_rest_zero_or_one_gives_zero() -> None:
    # Procura um corpo com resto 0 e outro com resto 1: os dois dão dígito 0.
    found = set()
    for code in range(10_000_000, 10_000_400):
        body = f"3526111122233300018155001000000123{1}{code}"[:43]
        total, weight = 0, 2
        for char in reversed(body):
            total += int(char) * weight
            weight = 2 if weight == 9 else weight + 1
        if total % 11 in (0, 1):
            assert access_key_check_digit(body) == 0
            found.add(total % 11)
        if found == {0, 1}:
            break
    assert found == {0, 1}


def test_key_with_alphanumeric_cnpj_uses_ascii_minus_48() -> None:
    key = nfe_key(cnpj="12ABC34501DE35")
    assert key[6:20] == "12ABC34501DE35"
    assert is_valid_nfe_key(key)
    assert not is_valid_nfe_key(key[:6] + "12ABC34501DE36" + key[20:])
    assert key[-1] == key_digit(key[:43])


def test_key_parts() -> None:
    key = nfe_key(cnpj="11222333000181", when=date(2026, 11, 6), number=123)
    parts = nfe_key_parts(key)
    assert parts == {
        "uf": "35",
        "yymm": "2611",
        "tax_id": "11222333000181",
        "model": "55",
        "series": "001",
        "number": "000000123",
        "emission": "1",
        "code": "12345678",
    }


@pytest.mark.parametrize("cnpj", ["11.222.333/0001-81", "11222333000181", "12.ABC.345/01DE-35", "12abc34501de35"])
def test_valid_cnpjs_numeric_and_alphanumeric(cnpj: str) -> None:
    assert is_valid_cnpj(cnpj)
    assert tax_id_kind(cnpj) == "cnpj"


@pytest.mark.parametrize("cnpj", ["11222333000182", "12ABC34501DE34", "00000000000000", "11111111111111", "1122233300018", "12ABC34501DEAB"])
def test_invalid_cnpjs(cnpj: str) -> None:
    assert not is_valid_cnpj(cnpj)


def test_generated_alphanumeric_cnpjs_validate() -> None:
    for root in ("A1B2C3D4E5F6", "ZZZZZZZZ0001", "00000000000A"):
        assert is_valid_cnpj(cnpj_with_digits(root))


def test_cpf() -> None:
    assert is_valid_cpf("529.982.247-25")
    assert tax_id_kind("52998224725") == "cpf"
    assert not is_valid_cpf("529.982.247-24")
    assert not is_valid_cpf("111.111.111-11")
    assert tax_id_kind("123") is None


def test_nfse_key_shape() -> None:
    assert is_nfse_key_shape("3550308" "2" "2" "12ABC34501DE35" + "0" * 13 + "2611" + "123456789" + "7")
    assert not is_nfse_key_shape("1" * 49)
    assert not is_nfse_key_shape("A" * 50)


@pytest.mark.parametrize(
    ("raw", "cents"),
    [
        ("1250.00", 125000),
        ("1250", 125000),
        ("1250.5", 125050),
        ("1.250,00", 125000),
        ("1,250.00", 125000),
        ("R$ 1.250,00", 125000),
        ("R$ 1.250,00", 125000),
        ("0,99", 99),
        ("1.250", 125000),  # três casas depois do ponto: é milhar
        ("12.345.678,90", 1234567890),
    ],
)
def test_money_from_text(raw: str, cents: int) -> None:
    assert parse_money_cents(raw) == cents


@pytest.mark.parametrize("raw", [None, "", "-10.00", "abc", "1.2.3,4,5", 1250, "9" * 20])
def test_money_that_cannot_be_read(raw) -> None:
    assert parse_money_cents(raw) is None


def test_xml_decimal_is_strict() -> None:
    assert parse_xml_decimal_cents("1250.00") == 125000
    assert parse_xml_decimal_cents("0.005") == 1  # arredonda meio centavo para cima
    assert parse_xml_decimal_cents("1.250,00") is None
    assert parse_xml_decimal_cents("-1.00") is None
    assert parse_xml_decimal_cents(None) is None


def test_dates() -> None:
    assert parse_date("2026-11-05") == date(2026, 11, 5)
    assert parse_date("2026-11-05T10:00:00-03:00") == date(2026, 11, 5)
    assert parse_date("05/11/2026") == date(2026, 11, 5)
    assert parse_date("2026-02-30") is None
    assert parse_date("1999-12-31") is None
    assert parse_date("ontem") is None


def test_cleaners_and_format() -> None:
    assert only_alnum("12.abc.345/01de-35") == "12ABC34501DE35"
    assert clean_number("000.000.123") == "123"
    assert clean_number("0") == "0"
    assert clean_number("A-12") == "A12"
    assert clean_number("") is None
    assert clean_text("  Distribuidora \n Boa  ", 200) == "Distribuidora Boa"
    assert clean_text("   ", 10) is None
    assert format_tax_id("11222333000181") == "11.222.333/0001-81"
    assert format_tax_id("12ABC34501DE35") == "12.ABC.345/01DE-35"
    assert format_tax_id("52998224725") == "529.982.247-25"


def test_lists_shared_by_schemas_and_screen_stay_in_step() -> None:
    assert set(schemas.CategoryId.__args__) == set(categories.CATEGORIES)
    assert list(schemas.UncertainField.__args__) == list(reading.UNCERTAIN_FIELDS)


def test_category_suggestions() -> None:
    assert categories.suggest("nfse", issuer_name="Qualquer", description=None) == "servicos"
    assert categories.suggest("nfe", issuer_name="Auto Posto Avenida", description=None) == "transporte"
    assert categories.suggest("nfe", issuer_name="X", description=None, ncm=["27101259", "27101921"]) == "transporte"
    assert categories.suggest("nfe", issuer_name="Companhia de Energia Elétrica", description=None) == "contas"
    assert categories.suggest("nfe", issuer_name="Distribuidora Boa", description="Farinha") == "compras"
    assert categories.suggest("receipt", issuer_name="João", description="Aluguel de outubro") == "aluguel"
    assert categories.suggest("receipt", issuer_name="João", description="Pintura") == "outros"
    # Palavra inteira: "postagem" não é posto de gasolina.
    assert categories.suggest("nfe", issuer_name="Postagem Rápida", description=None) == "compras"
