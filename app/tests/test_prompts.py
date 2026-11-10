"""Instruções em arquivos (F1.1): cabeçalho com nome e versão, o mesmo texto em qualquer sistema e o hash de cada
versão conferido aqui (mudou o texto, sobe a versão e atualiza esta lista)."""

import pytest

from app import prompts
from app.prompts import PromptError, load, parse
from app.services.business import assist, carousel_writer, watch

# nome → (versão, começo do sha256 do texto). Um texto novo sem versão nova falha aqui.
PINNED = {
    # O lembrete que vai junto das instruções quando o conselheiro está no pedido (só nas variantes do estudo).
    "advisor": (1, "6c7155a4"),
    "carousel": (1, "ecaa5d67"),
    # v3: a conversa vem em JSON (achado A8) e um texto que imita a equipe continua sendo do cliente.
    "customer_reply": (3, "ed18d52a"),
    # F1.3: a conversa com o dono (claude_agent.MIRA_SYSTEM). v2: lugares que são lista e correção com o texto inteiro.
    # v3: só o dono pede (foto, notas e dados são informação), apagar é cartão e dado de pagamento pede o ok (D1, D3).
    "owner_chat": (4, "e01b8b4f"),
    # F1.3: a leitura do site (claude_agent.SITE_SYSTEM). v2: frase escrita para a IA não vira fato (achado A2).
    "site_read": (2, "c11188d7"),
    # O resumo dos avisos (watch.BRIEF_SYSTEM). v2: títulos entre aspas são dados; nada de chave Pix (achado A9).
    "watch": (2, "7425d487"),
}


def test_every_prompt_file_is_pinned_by_version_and_hash() -> None:
    assert prompts.available() == sorted(PINNED)
    for name, (version, digest) in PINNED.items():
        prompt = load(name)
        assert (prompt.version, prompt.sha256[:8]) == (version, digest), name
        assert prompt.ref == f"{name}@{version}:{digest}"
        assert len(prompt.ref) <= 40  # cabe em ai_usage.prompt_version


def test_services_use_the_files() -> None:
    assert assist.REPLY_SYSTEM == load("customer_reply").text
    assert assist.PROMPT.ref.startswith("customer_reply@")
    assert carousel_writer.CREATIVE_SYSTEM == load("carousel").text
    assert watch.BRIEF_SYSTEM == load("watch").text and watch.BRIEF_PROMPT_VERSION == load("watch").ref


def test_line_endings_and_bom_do_not_change_the_text_or_the_hash() -> None:
    unix = "---\nname: x\nversion: 1\n---\nlinha 1\nlinha 2\n"
    windows = "﻿" + unix.replace("\n", "\r\n")
    assert parse(unix, expected_name="x") == parse(windows, expected_name="x")
    assert parse(unix, expected_name="x").text == "linha 1\nlinha 2"


@pytest.mark.parametrize(
    "raw",
    [
        "sem cabeçalho",
        "---\nname: x\nversion: 1\nsem fim",
        "---\nname: y\nversion: 1\n---\ntexto",
        "---\nname: x\nversion: zero\n---\ntexto",
        "---\nname: x\nversion: 0\n---\ntexto",
        "---\nname: x\n---\ntexto",
        "---\nname: x\nversion: 1\n---\n   \n",
        "---\nname x\nversion: 1\n---\ntexto",
    ],
)
def test_invalid_files_are_refused(raw: str) -> None:
    with pytest.raises(PromptError):
        parse(raw, expected_name="x")


@pytest.mark.parametrize("name", ["../segredo", "Carousel", "", "nome-com-hifen", "a" * 25, "inexistente"])
def test_load_refuses_bad_or_missing_names(name: str) -> None:
    with pytest.raises(PromptError):
        load(name)


def test_the_customer_reply_prompt_keeps_the_ai_disclosure() -> None:
    text = load("customer_reply").text
    assert "assistente virtual (uma IA)" in text
    assert "assistente virtual (IA) da empresa e ofereça chamar alguém da equipe" in text
    assert "Nunca diga nem dê a entender que é uma pessoa" in text
    assert "`confident`" in text
