"""XML da nota (rodada de segurança): a leitura é em partes, recusa no primeiro elemento o que não começa como documento
fiscal e tem teto de elementos e de níveis. Antes, 5 MB de elementos vazios levavam 5 s de CPU num pedido só (com o
servidor parado esperando); as notas de verdade continuam sendo lidas igual."""

import time

import pytest

from app.services.fiscal import xml_reader
from app.tests.fiscal_support import NFE_NS, nfe_xml, nfse_xml


def rejected(data: bytes) -> str:
    with pytest.raises(xml_reader.XmlRejected) as caught:
        xml_reader.read_xml(data)
    return str(caught.value)


def test_junk_under_an_unknown_root_is_refused_at_the_first_element() -> None:
    junk = b"<planilha>" + b"<a/>" * 1_240_000 + b"</planilha>"  # 5 MB, o teto do XML
    started = time.perf_counter()
    assert rejected(junk) == xml_reader.UNKNOWN
    assert time.perf_counter() - started < 0.5  # antes: ~5 s lendo a árvore inteira


def test_too_many_elements_inside_a_real_root_are_refused(monkeypatch) -> None:
    monkeypatch.setattr(xml_reader, "XML_MAX_ELEMENTS", 1_000)
    junk = f'<nfeProc xmlns="{NFE_NS}"><NFe>'.encode() + b"<a/>" * 2_000 + b"</NFe></nfeProc>"
    assert rejected(junk) == xml_reader.UNKNOWN


def test_too_deep_a_tree_is_refused() -> None:
    levels = xml_reader.XML_MAX_DEPTH + 1
    deep = f'<nfeProc xmlns="{NFE_NS}">'.encode() + b"<a>" * levels + b"</a>" * levels + b"</nfeProc>"
    assert rejected(deep) == xml_reader.UNKNOWN


def test_the_caps_leave_room_for_a_real_note_with_many_items() -> None:
    assert xml_reader.read_xml(nfe_xml()).total_cents == 125_000
    assert xml_reader.read_xml(nfse_xml()).kind == "nfse"
    assert xml_reader.XML_MAX_ELEMENTS >= 100_000 and xml_reader.XML_MAX_DEPTH >= 32  # 990 itens: ~55 mil, < 10 níveis


@pytest.mark.parametrize(
    ("data", "message"),
    [
        (b"", xml_reader.BROKEN),
        (b"   ", xml_reader.BROKEN),
        (b'<?xml version="1.0"?><!DOCTYPE n [<!ENTITY a "x">]><planilha>&a;</planilha>', xml_reader.UNSAFE),
        (b"<nfeProc><NFe>", xml_reader.BROKEN),
    ],
)
def test_broken_and_unsafe_xml_keep_their_messages(data: bytes, message: str) -> None:
    assert rejected(data) == message
