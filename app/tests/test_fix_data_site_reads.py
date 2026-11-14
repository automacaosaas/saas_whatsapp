"""Leitura do site (revisões B3, B5 e B8).

B3: aprovar uma proposta de leitura com um link que não dá para ler não gasta a leitura do mês.
B5: a leitura do site respeita o teto de 50 informações por camada e diz o que não coube.
B8: quando a IA já cobrou uma rodada (pause_turn) e a seguinte falha, a releitura fica gasta (nada é devolvido).
     Na primeira leitura da conta (a grátis), a leitura do mês volta, mas a tentativa conta como falha do dia.
"""

from types import SimpleNamespace

import pytest
from sqlalchemy import func, select

from app.core.config import settings
from app.models.account import Account
from app.models.ai_usage import UsageCounter
from app.models.business_brain import BrainFact
from app.services.business import agent_service as agent
from app.services.business import ai_router, brain
from app.services.business.claude_agent import SiteFacts
from app.tests.business_support import ai_response, connection_error, fake_ai, signup

EMAIL = "luiz@example.com"


@pytest.fixture()
def ai_on(monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "sk-test-not-real")


def _workspace(session_factory) -> int:
    with session_factory() as db:
        return db.scalar(select(Account.workspace_id).where(Account.email == EMAIL))


def _used(session_factory, metric: str) -> int:
    wid = _workspace(session_factory)
    with session_factory() as db:
        return db.scalar(
            select(func.coalesce(func.sum(UsageCounter.used), 0)).where(
                UsageCounter.workspace_id == wid, UsageCounter.metric == metric
            )
        )


def _brain_proposal(url):
    return {
        "reply": "Quer que eu leia o seu site?",
        "proposal": {
            "kind": "brain", "title": "Ler o seu site", "steps": ["Abrir o site", "Guardar no Cérebro"],
            "description": None, "schedule": None, "channel": None, "connector_id": "site", "url": url,
        },
        "actions": [],
        "suggestions": [],
        "gap": None,
    }


def _site_facts(**layers) -> SiteFacts:
    return SiteFacts(
        readable=True, summary="ok", identity=layers.get("identity", []), channels=layers.get("channels", []),
        finance=layers.get("finance", []), segment=None,
    )


def _proposal_thread(client, monkeypatch, url):
    fake_ai(monkeypatch, ai_response(_brain_proposal(url)))
    # O dono manda o link (achado A7: o modelo não completa nem escolhe o link que vira proposta de leitura).
    thread = client.post("/api/threads", json={"text": "meu site é barbeariadoze.com.br, lê ele"}).json()
    message = next(m for m in thread["messages"] if m["role"] == "assistant")
    assert message["proposal"]["status"] == "pending"
    return thread, message


@pytest.mark.parametrize(("url", "status"), [("barbeariadoze", 422), ("http://localhost/site", 422), (None, 409)])
def test_a_site_proposal_with_a_link_that_cannot_be_read_does_not_spend_the_read(
    client, session_factory, monkeypatch, ai_on, url, status
) -> None:
    signup(client)  # Grátis: 1 leitura do site por mês
    thread, message = _proposal_thread(client, monkeypatch, url)
    decided = client.post(f"/api/threads/{thread['id']}/messages/{message['id']}/decision", json={"decision": "accept"})
    assert decided.status_code == status, decided.text
    assert _used(session_factory, "site_reads") == 0

    monkeypatch.setattr(agent, "read_site", lambda *args, **kwargs: _site_facts(identity=["Barbearia no Centro"]))
    retry = client.post("/api/brain/site", json={"url": "https://barbeariadoze.com.br"})
    assert retry.status_code == 200, retry.text  # a leitura do mês continua lá
    assert _used(session_factory, "site_reads") == 1


def test_a_decision_that_fails_after_the_charge_gives_the_read_back(client, session_factory, monkeypatch, ai_on) -> None:
    signup(client)
    thread, message = _proposal_thread(client, monkeypatch, "https://barbeariadoze.com.br")

    def lost_the_race(*args, **kwargs):  # o outro toque decidiu antes (dois toques ao mesmo tempo)
        raise agent.InvalidDecision(agent.ALREADY_DECIDED)

    monkeypatch.setattr(agent, "decide", lost_the_race)
    decided = client.post(f"/api/threads/{thread['id']}/messages/{message['id']}/decision", json={"decision": "accept"})
    assert decided.status_code == 409
    assert _used(session_factory, "site_reads") == 0


def test_site_reads_stop_at_the_layer_cap_and_say_what_did_not_fit(client, session_factory, monkeypatch, ai_on) -> None:
    signup(client)
    client.post("/api/account/plan", json={"plan": "pro"})  # reler o site é do Pro (no Grátis, só a do cadastro)
    reads = iter(range(10))

    def reworded(url, host, company, *, plan=None):  # cada leitura é de um site diferente
        n = next(reads)
        return _site_facts(identity=[f"Fato {i} (leitura {n})" for i in range(12)])

    monkeypatch.setattr(agent, "read_site", reworded)
    monkeypatch.setattr("app.api.usage.quota.limit_for", lambda plan, metric: None)  # só o teto por camada importa aqui
    notes = []
    # Sites diferentes: ler o mesmo site de novo troca o que a leitura anterior dele guardou (decisão D2) e não soma.
    for n in range(5):
        response = client.post("/api/brain/site", json={"url": f"https://exemplo{n}.com.br"})
        assert response.status_code == 200, response.text
        notes.append(response.json()["note"])
    wid = _workspace(session_factory)
    with session_factory() as db:
        count = db.scalar(
            select(func.count()).select_from(BrainFact).where(
                BrainFact.workspace_id == wid, BrainFact.layer == "identity", BrainFact.status == "confirmed"
            )
        )
        sources = set(db.scalars(select(BrainFact.source_ref).where(BrainFact.source == "site", BrainFact.text.like("Fato%"))))
    assert count == brain.MAX_FACTS_PER_LAYER
    assert sources <= {f"https://exemplo{n}.com.br/" for n in range(5)} and "https://exemplo0.com.br/" in sources
    assert notes[0] == "Li o site e guardei 12 informações novas no Cérebro."
    assert "não couberam" in notes[-1] and "Identidade" in notes[-1]


def test_a_site_read_billed_before_a_connection_error_stays_spent(client, session_factory, monkeypatch, ai_on) -> None:
    from app.services.business import quota

    signup(client)
    assert client.post("/api/account/plan", json={"plan": "pro"}).status_code == 200
    with session_factory() as db:  # a leitura do cadastro já aconteceu: esta é uma releitura
        quota.consume(db, _workspace(session_factory), "site_reads", plan="pro")
        db.commit()
    paused = ai_response("", stop_reason="pause_turn", content=[SimpleNamespace(type="server_tool_use", id="x")])
    fake_ai(monkeypatch, paused, connection_error())
    response = client.post("/api/brain/site", json={"url": "https://barbeariadoze.com.br"})
    assert response.status_code == 502
    assert _used(session_factory, "site_reads") == 2  # a primeira rodada foi cobrada: a releitura fica gasta


def test_a_first_site_read_billed_before_a_connection_error_is_a_failed_try_not_the_free_read(
    client, session_factory, monkeypatch, ai_on
) -> None:
    """Na primeira leitura da conta, a rodada cobrada antes da falha não gasta a leitura grátis (ela só é gasta por
    uma leitura que dá certo), mas a tentativa custou: conta no teto de falhas do dia."""
    from app.api import limits
    from app.api.business import SITE_READ_FAILURES_PER_DAY
    from app.core import rate_limit

    signup(client)
    account_id = 1
    paused = ai_response("", stop_reason="pause_turn", content=[SimpleNamespace(type="server_tool_use", id="x")])
    fake_ai(monkeypatch, paused, connection_error())
    response = client.post("/api/brain/site", json={"url": "https://barbeariadoze.com.br"})
    assert response.status_code == 502
    assert _used(session_factory, "site_reads") == 0
    key = limits.account_key(limits.SITE_READ_FAILED, account_id)
    assert len(rate_limit._buckets[key][1]) == 1 and not rate_limit.full(key, SITE_READ_FAILURES_PER_DAY, 86400)
    # A falha em que a IA nem chegou a ler (sem conexão desde o começo) não conta como tentativa.
    fake_ai(monkeypatch, connection_error())
    assert client.post("/api/brain/site", json={"url": "https://barbeariadoze.com.br"}).status_code == 502
    assert len(rate_limit._buckets[key][1]) == 1


def test_an_error_after_a_billed_round_is_marked_as_charged(monkeypatch) -> None:
    paused = ai_response("", stop_reason="pause_turn", content=[SimpleNamespace(type="server_tool_use", id="x")])
    fake_ai(monkeypatch, paused, connection_error())
    with pytest.raises(ai_router.AIUnavailable) as caught:
        ai_router.run_structured(
            "site_read", system_fixed="x", context=None, messages=[{"role": "user", "content": "oi"}],
            schema={"type": "object"}, model_cls=SiteFacts,
        )
    assert caught.value.charged is True
    fake_ai(monkeypatch, connection_error())
    with pytest.raises(ai_router.AIUnavailable) as nothing_ran:
        ai_router.run_structured(
            "site_read", system_fixed="x", context=None, messages=[{"role": "user", "content": "oi"}],
            schema={"type": "object"}, model_cls=SiteFacts,
        )
    assert nothing_ran.value.charged is False


def test_an_owner_chat_billed_before_a_connection_error_keeps_the_request_spent(
    client, session_factory, monkeypatch, ai_on
) -> None:
    signup(client)
    paused = ai_response("", stop_reason="pause_turn", content=[SimpleNamespace(type="server_tool_use", id="x")])
    fake_ai(monkeypatch, paused, connection_error())
    response = client.post("/api/threads", json={"text": "Oi, Mira"})
    assert response.status_code == 201
    assert _used(session_factory, "owner_requests") == 1  # a primeira rodada foi cobrada: nada volta

    fake_ai(monkeypatch, connection_error())  # a IA nem respondeu: o pedido volta para a franquia
    thread_id = response.json()["id"]
    assert client.post(f"/api/threads/{thread_id}/messages", json={"text": "Oi de novo"}).status_code == 200
    assert _used(session_factory, "owner_requests") == 1
