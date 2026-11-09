"""Correções pequenas (revisões B9 e W3, nota da QA sobre o GET /api/me).

B9: um id de rotina grande demais no contexto do painel é recusado no formato (422), sem derrubar o pedido.
W3: no modo demonstração, o GET /api/usage diz o que ainda conta na franquia (os áudios, quando a voz está ligada).
QA: GET /api/session responde 200 também para quem não entrou ({"me": null}), sem erro no console do navegador.
"""

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.services.business import screens
from app.tests.business_support import signup


@pytest.mark.parametrize("entity_id", ["9999999999999999999", "9223372036854775808"])
def test_a_routine_id_too_big_for_the_database_is_a_format_error(client: TestClient, entity_id: str) -> None:
    signup(client)
    body = {"text": "oi", "context": {"screen": "rotinas", "entityType": "automation", "entityId": entity_id}}
    assert client.post("/api/threads", json=body).status_code == 422
    with pytest.raises(screens.InvalidContext):
        screens.validate_context("cerebro", "fact", entity_id)


def test_a_routine_id_that_fits_but_does_not_exist_is_not_found(client: TestClient) -> None:
    signup(client)
    body = {"text": "oi", "context": {"screen": "rotinas", "entityType": "automation", "entityId": "9223372036854775807"}}
    assert client.post("/api/threads", json=body).status_code == 404


def test_demo_usage_says_audio_still_counts_when_voice_is_on(client: TestClient, monkeypatch) -> None:
    signup(client)
    data = client.get("/api/usage").json()
    assert data["demo"] is True and data["countedInDemo"] == []
    monkeypatch.setattr(settings, "deepgram_api_key", "dg-test-not-real")
    assert settings.voice_enabled
    data = client.get("/api/usage").json()
    assert data["demo"] is True and data["countedInDemo"] == ["voice_seconds"]


def test_with_the_ai_on_nothing_is_listed_as_counted_in_demo(client: TestClient, monkeypatch) -> None:
    signup(client)
    monkeypatch.setattr(settings, "anthropic_api_key", "sk-test-not-real")
    monkeypatch.setattr(settings, "deepgram_api_key", "dg-test-not-real")
    data = client.get("/api/usage").json()
    assert data["demo"] is False and data["countedInDemo"] == []


def test_the_session_endpoint_answers_without_an_account(client: TestClient) -> None:
    anonymous = client.get("/api/session")
    assert anonymous.status_code == 200 and anonymous.json() == {"me": None}
    me = signup(client)
    signed_in = client.get("/api/session")
    assert signed_in.status_code == 200 and signed_in.json() == {"me": me}
    assert client.get("/api/me").json() == me
