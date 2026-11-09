"""As ideias de rotina que o painel mostra (tela Rotinas vazia) precisam virar proposta também no modo demonstração.

O painel promete "eu monto a rotina no chat e só guardo depois do seu ok". Se uma ideia caísse na apresentação
genérica da Mira, a promessa quebraria justo para quem testa sem a IA. A lista vem do próprio front
(web/src/lib/suggestions.ts), para os dois lados não se desencontrarem.
"""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.services.business.demo_agent import demo_turn
from app.tests.business_support import signup

SUGGESTIONS_TS = Path(__file__).resolve().parents[2] / "web" / "src" / "lib" / "suggestions.ts"


def routine_ideas() -> list[str]:
    source = SUGGESTIONS_TS.read_text(encoding="utf-8")
    return [match.group(2) for match in re.finditer(r"prompt:\s*(['\"])(.+?)\1", source)]


def test_the_app_still_offers_the_routine_ideas() -> None:
    assert len(routine_ideas()) >= 3


def test_every_routine_idea_in_the_app_becomes_a_demo_routine_proposal(client: TestClient) -> None:
    signup(client)
    client.post("/api/account/plan", json={"plan": "pro"})
    for connector in ("whatsapp", "google_maps"):
        client.put(f"/api/connections/{connector}", json={"connected": True, "permission": "approve"})

    for idea in routine_ideas():
        proposal = client.post("/api/threads", json={"text": idea}).json()["messages"][-1]["proposal"]
        assert proposal is not None and proposal["kind"] == "automation", idea


def test_follow_up_idea_asks_for_whatsapp_first_then_proposes_an_honest_routine(client: TestClient) -> None:
    idea = "Toda segunda, mande um oi para os clientes que não aparecem há 2 meses"
    signup(client)
    first = client.post("/api/threads", json={"text": idea}).json()["messages"][-1]["proposal"]
    assert (first["kind"], first["connectorId"]) == ("connect", "whatsapp")

    client.post("/api/account/plan", json={"plan": "pro"})
    client.put("/api/connections/whatsapp", json={"connected": True, "permission": "approve"})
    reply = client.post("/api/threads", json={"text": idea}).json()["messages"][-1]
    # Como na cobrança: a rotina fica montada e guardada, sem dizer que já roda.
    assert reply["text"] == (
        "Montei a rotina para chamar quem sumiu. Ela começa a rodar quando o WhatsApp estiver conectado de verdade."
    )
    proposal = reply["proposal"]
    assert (proposal["title"], proposal["schedule"], proposal["channel"]) == (
        "Chamar quem sumiu",
        "Toda segunda, às 10h",
        "WhatsApp",
    )
    assert proposal["steps"][0] == "Toda segunda às 10h vejo quem não aparece há 2 meses"


@pytest.mark.parametrize(
    ("text", "period"),
    [
        ("Chame quem sumiu", "2 meses"),
        ("Quero reativar clientes que não aparecem há 3 meses", "3 meses"),
        ("Fale com os inativos há 1 mês", "1 mês"),
    ],
)
def test_follow_up_rule_reads_the_period_in_words(text: str, period: str) -> None:
    proposal = demo_turn(text, "Clínica Sorriso", {"whatsapp"}).proposal
    assert proposal is not None and proposal.title == "Chamar quem sumiu"
    assert proposal.description == f"Manda um oi para quem não aparece há {period} e te avisa quando alguém responder."


@pytest.mark.parametrize("text", ["Quantos consumidores eu atendi?", "Me ajuda com os consumíveis da clínica"])
def test_follow_up_rule_does_not_catch_unrelated_words(text: str) -> None:
    assert demo_turn(text, "Clínica Sorriso", {"whatsapp"}).proposal is None
