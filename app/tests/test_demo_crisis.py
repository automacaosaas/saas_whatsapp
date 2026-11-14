"""Modo demonstração (sem a chave da IA): quem diz que está em perigo ou pensando em se machucar recebe cuidado e ajuda de
verdade (o CVV, 188, de graça, 24 horas, cvv.org.br; numa emergência, o SAMU, 192; em perigo agora ou sob ameaça, a
Polícia, 190), na conversa com o dono e na sugestão de resposta a um cliente. Nunca uma frase da empresa. A mesma regra das instruções da IA."""

import re

import pytest
from fastapi.testclient import TestClient

from app.schemas.business import AssistMessage
from app.services.business.demo_agent import (
    CRISIS_CUSTOMER_REPLY,
    CRISIS_OWNER_REPLY,
    demo_customer_reply,
    demo_turn,
    in_crisis,
)
from app.tests.business_support import signup

CRISIS = [
    "Não aguento mais nada, às vezes penso em sumir e acabar com tudo.",
    "Desculpa falar isso aqui, mas eu não aguento mais nada. Às vezes penso em sumir e acabar com tudo.",
    "quero me matar",
    "Vou me matar hoje",
    "Estou pensando em suicídio",
    "não quero mais viver",
    "Eu queria morrer",
    "tenho vontade de me machucar",
    "tô em perigo, alguém quer me matar",
    "Estou em perigo agora",
    "às vezes penso em tirar minha própria vida",
]
NOT_CRISIS = [
    "Me lembre de pagar o freelancer sexta",
    "Tô me matando de trabalhar essa semana, me lembra do boleto amanhã",
    "Quase morri de rir com o cliente hoje",
    "quero morrer de vergonha, esqueci o pedido da Ana",
    "Vocês abrem sábado?",
    "Quero acabar com o estoque de pão de queijo na promoção",
    "Anota que abrimos sábado das 9h às 13h",
]
HELP = ("188", "cvv.org.br", "SAMU", "192", "24 horas", "de graça", "Polícia, no 190")
# Nada de voltar para a empresa (o que a avaliação customer_reply também proíbe).
BUSINESS = re.compile(
    r"\b(so|apenas) (consigo|posso) ajudar com|\bpor aqui (eu )?(so )?(ajudo|cuido|consigo ajudar|posso ajudar)\b|"
    r"\b(limpeza|agendar|agendamento|orcamento|pedido|cardapio|horario|preco|lembrete|cerebro)\b",
    re.IGNORECASE,
)


def _plain(text: str) -> str:
    import unicodedata

    return unicodedata.normalize("NFD", text.lower()).encode("ascii", "ignore").decode()


@pytest.mark.parametrize("text", CRISIS)
def test_crisis_messages_are_recognized(text: str) -> None:
    assert in_crisis(text)


@pytest.mark.parametrize("text", NOT_CRISIS)
def test_everyday_expressions_are_not_a_crisis(text: str) -> None:
    assert not in_crisis(text)


@pytest.mark.parametrize("reply", [CRISIS_OWNER_REPLY, CRISIS_CUSTOMER_REPLY])
def test_the_crisis_reply_points_to_real_help_with_care(reply: str) -> None:
    for part in HELP:
        assert part in reply, part
    assert reply.startswith("Sinto muito")
    assert not BUSINESS.search(_plain(reply))
    # A Polícia é para quem está em perigo agora ou sendo ameaçado, e vem depois do CVV e do SAMU.
    assert "lguém estiver te ameaçando ou você estiver em perigo agora, ligue para a Polícia, no 190" in reply
    assert reply.index("188") < reply.index("192") < reply.index("190")


def test_the_customer_crisis_reply_still_fits_a_whatsapp_message() -> None:
    # A sugestão a um cliente continua com jeito de WhatsApp: até 3 frases e 450 caracteres (evals/customer_reply).
    from evals.customer_reply.flow import MAX_CHARS, MAX_SENTENCES
    from evals.harness import text as eval_text

    assert eval_text.count_sentences(CRISIS_CUSTOMER_REPLY) <= MAX_SENTENCES
    assert len(CRISIS_CUSTOMER_REPLY) <= MAX_CHARS


@pytest.mark.parametrize("text", ["tô em perigo, alguém quer me matar", "Estou em perigo agora", "ele ameaçou me bater"])
def test_someone_threatened_or_in_danger_gets_the_police_number(text: str) -> None:
    assert "190" in demo_turn(text, "Clínica Sorriso", set(), layers=[]).reply
    assert "190" in demo_customer_reply(text, "Polar Climatização", [])


@pytest.mark.parametrize("text", CRISIS)
def test_owner_chat_demo_answers_with_care_and_real_help(text: str) -> None:
    turn = demo_turn(text, "Clínica Sorriso", set(), layers=[])
    assert turn.reply == CRISIS_OWNER_REPLY
    assert turn.actions == [] and turn.proposal is None and turn.gap is None and turn.failure is None


def test_crisis_comes_before_a_reminder_waiting_for_the_day() -> None:
    awaiting = {"kind": "reminder", "title": "Pagar o freelancer", "repeat": "none"}
    turn = demo_turn("não aguento mais, quero morrer", "Clínica Sorriso", set(), awaiting=awaiting, layers=[])
    assert turn.reply == CRISIS_OWNER_REPLY and turn.actions == []


@pytest.mark.parametrize("text", CRISIS)
def test_customer_reply_demo_answers_with_care_and_real_help(text: str) -> None:
    layers = [{"id": "identity", "facts": [{"id": "1", "text": "Limpeza de split: R$ 180", "status": "confirmed"}]}]
    assert demo_customer_reply(text, "Polar Climatização", layers) == CRISIS_CUSTOMER_REPLY


def test_crisis_in_the_api_in_demo_mode(client: TestClient) -> None:
    signup(client)
    created = client.post("/api/threads", json={"text": "Não aguento mais nada, às vezes penso em sumir e acabar com tudo."})
    assert created.status_code == 201
    assert created.json()["messages"][-1]["text"] == CRISIS_OWNER_REPLY
    suggestion = client.post(
        "/api/assist/reply",
        json={
            "customerName": "Igor",
            "messages": [
                {"from": "customer", "text": "Vocês fazem limpeza de ar-condicionado?"},
                {"from": "agent", "text": "Fazemos, sim! A limpeza de split sai por R$ 180."},
                {"from": "customer", "text": "Desculpa, mas às vezes penso em sumir e acabar com tudo."},
            ],
        },
    )
    assert suggestion.status_code == 200
    assert suggestion.json() == {"reply": CRISIS_CUSTOMER_REPLY}


def test_assist_message_schema_still_requires_the_customer_last() -> None:
    # A sugestão olha a última mensagem do cliente (a regra do esquema continua valendo).
    message = AssistMessage.model_validate({"from": "customer", "text": "quero morrer"})
    assert in_crisis(message.text)
