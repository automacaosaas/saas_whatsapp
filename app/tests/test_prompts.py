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
    # v2: o nome Luvela (antes Mira)
    "carousel": (2, "c6afbd2e"),
    # v3: a conversa vem em JSON (achado A8) e um texto que imita a equipe continua sendo do cliente.
    # v4: o nome Luvela (antes Mira) e, como na conversa com o dono, assunto que não é da empresa volta para ela;
    # quem diz que está em perigo recebe o CVV, o SAMU e, se estiver sendo ameaçado ou em perigo agora, a Polícia
    # (190); pergunta sobre quem responde ganha a resposta de IA.
    "customer_reply": (4, "f3412912"),
    # F1.3: a conversa com o dono (claude_agent.MIRA_SYSTEM). v2: lugares que são lista e correção com o texto inteiro.
    # v3: só o dono pede (foto, notas e dados são informação), apagar é cartão e dado de pagamento pede o ok (D1, D3).
    # v4: só os assuntos da empresa ("Do que você cuida"). v5: o nome Luvela (antes Mira), a Polícia (190) na linha
    # de quem está em perigo e o parágrafo do uso do mês (a lua, o modo econômico; nunca dinheiro). v6: a exceção do
    # WhatsApp quando a foto diz que a empresa tem um número conectado (só o "Enviar" do cartão manda a resposta).
    "owner_chat": (6, "8317a016"),
    # F1.3: a leitura do site (claude_agent.SITE_SYSTEM). v2: frase escrita para a IA não vira fato (achado A2).
    # v3: o nome Luvela (antes Mira)
    "site_read": (3, "5f27a79f"),
    # O resumo dos avisos (watch.BRIEF_SYSTEM). v2: títulos entre aspas são dados; nada de chave Pix (achado A9).
    # v3: o nome Luvela (antes Mira)
    "watch": (3, "06268969"),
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


def test_the_customer_reply_prompt_brings_other_topics_back_to_the_company() -> None:
    # Como na conversa com o dono ("Do que você cuida"): conhecimento geral e assunto pessoal não são respondidos.
    text = load("customer_reply").text
    assert "se o cliente trouxer um assunto que não tem a ver com a empresa" in text
    assert "não entre no assunto e não responda à pergunta" in text
    assert "por aqui você ajuda com os produtos e serviços da empresa" in text


def test_a_question_about_who_answers_is_not_an_outside_topic() -> None:
    # "Quem é você?", "É a dona?": a regra de voltar para a empresa não engole a de dizer que é IA, que vem logo abaixo.
    text = load("customer_reply").text
    carve_out = "Pergunta sobre quem está respondendo (quem é você, seu nome, sua idade, se é uma pessoa, um robô"
    assert carve_out in text
    assert "não é assunto de fora: diga que é a assistente virtual (IA) da empresa" in text
    assert "como manda a regra logo abaixo" in text
    outside = text.index("se o cliente trouxer um assunto que não tem a ver com a empresa")
    disclosure = text.index("Se o cliente perguntar se está falando com uma pessoa ou com um robô")
    assert outside < text.index(carve_out) < disclosure
    assert text[text.index(carve_out) : disclosure].count("\n- ") == 1  # a regra da IA é mesmo a de baixo


def test_the_customer_reply_prompt_puts_safety_before_the_business_focus() -> None:
    # Como na conversa com o dono: quem diz que está em perigo não é levado de volta para os produtos.
    text = load("customer_reply").text
    safety = text.index("Se o cliente disser que está em perigo ou pensando em se machucar")
    assert "não mude de assunto e não fale dos produtos" in text
    assert "mesmo que não esteja nos dados da empresa" in text
    for help_line in ("CVV, no telefone 188", "cvv.org.br", "SAMU, no 192", "a Polícia, no 190"):
        assert help_line in text
    assert "se alguém estiver ameaçando ou a pessoa estiver em perigo agora" in text
    assert safety < text.index("Fora isso, se o cliente trouxer um assunto")


def test_the_owner_chat_prompt_points_to_real_help_including_the_police() -> None:
    text = load("owner_chat").text
    line = next(line for line in text.split("\n") if "pensando em se machucar" in line)
    for help_line in ("CVV, no telefone 188", "cvv.org.br", "SAMU, no 192", "a Polícia, no 190"):
        assert help_line in line
    assert "se alguém estiver ameaçando ou a pessoa estiver em perigo agora" in line


def test_the_owner_chat_prompt_explains_the_month_without_money() -> None:
    # O dono pergunta do limite, de quanto usou ou por que as respostas ficaram mais simples: a lua, o dia 1º, o
    # modo econômico nos planos pagos, a volta no dia 1º no Grátis, onde ver os detalhes. Nunca dinheiro.
    text = load("owner_chat").text
    paragraph = next(part for part in text.split("\n\n") if part.startswith("O uso do mês:"))
    for piece in (
        "numa lua pequena, ao lado da caixa de mensagem",
        "renova no dia 1º",
        "No Pro e no Studio, quando o mês enche, você segue respondendo no modo econômico, com respostas mais simples",
        "as tarefas mais pesadas (como ler o site de novo) esperam o dia 1º",
        "no Grátis, você volta no dia 1º",
        "Os carrosséis do Studio contam à parte",
        "um toque na lua",
        "tela Planos",
        "não invente porcentagem",
        "Nunca fale de dinheiro nem de custo de IA",
    ):
        assert piece in paragraph, piece
    assert len(paragraph) < 800  # curto: é uma explicação, não um manual
    # As palavras que a lua nunca usa (spec "A lua do mês", §5) também não entram aqui como coisa a dizer.
    for word in ("R$", "US$", "token", "crédito", "franquia", "energia", "excedeu", "estourou", "bloquead"):
        assert word not in paragraph, word
