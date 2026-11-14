"""O webhook multiempresa (/webhooks/whatsapp) de ponta a ponta no app, com a caixa de entrada e o envio trocados por
espiões: a verificação da Meta, a assinatura sobre o corpo cru, o limite de tamanho, a empresa certa para cada número,
um evento por id da Meta, o processamento depois do 200, a checagem de origem e os logs sem conteúdo."""

import json
import logging

import pytest
from sqlalchemy import select

from app.api import whatsapp_webhook
from app.core.config import settings
from app.models.whatsapp_account import WhatsAppEvent
from app.services.whatsapp import gate
from app.tests.whatsapp_support import (
    DispatchSpy,
    bind_number,
    make_company,
    no_network,  # noqa: F401
    sign,
    status_payload,
    text_payload,
)

pytestmark = pytest.mark.usefixtures("no_network")


@pytest.fixture(autouse=True)
def no_pause(monkeypatch) -> None:
    """As novas tentativas do gate não esperam de verdade nos testes."""
    monkeypatch.setattr(gate, "_sleep", lambda _seconds: None)


URL ="/webhooks/whatsapp"
NUMBER_A = "1000000000000001"
NUMBER_B = "2000000000000002"
CUSTOMER = "5511987654321"
SECRET = "segredo-do-app-de-teste-0123456789"
VERIFY = "verificacao-longa-de-teste-abcdef"
JSON_HEADERS = {"Content-Type": "application/json"}


@pytest.fixture()
def configured(monkeypatch):
    monkeypatch.setattr(settings, "whatsapp_verify_token", VERIFY)
    monkeypatch.setattr(settings, "whatsapp_app_secret", "")
    monkeypatch.setattr(settings, "whatsapp_require_signature", False)


@pytest.fixture()
def companies(session_factory):
    with session_factory() as db:
        a = make_company(db, name="Pizzaria Aurora")
        b = make_company(db, name="Salão Bela")
        bind_number(db, a.workspace_id, NUMBER_A)
        bind_number(db, b.workspace_id, NUMBER_B)
        return {"a": a.workspace_id, "b": b.workspace_id}


@pytest.fixture()
def spy(monkeypatch) -> DispatchSpy:
    return DispatchSpy(monkeypatch)


def _post(client, payload, *, secret: str | None = None, headers: dict | None = None):
    body = json.dumps(payload).encode("utf-8")
    extra = {"X-Hub-Signature-256": sign(body, secret)} if secret else {}
    return client.post(URL, content=body, headers={**JSON_HEADERS, **extra, **(headers or {})})


def _events(session_factory) -> list[WhatsAppEvent]:
    with session_factory() as db:
        rows = list(db.scalars(select(WhatsAppEvent).order_by(WhatsAppEvent.id)))
        db.expunge_all()
        return rows


# ---------- verificação ----------

def _verify(client, token, mode="subscribe", challenge="4242"):
    params = {"hub.mode": mode, "hub.verify_token": token, "hub.challenge": challenge}
    return client.get(URL, params={k: v for k, v in params.items() if v is not None})


def test_verification_with_the_right_token_returns_the_challenge(client, configured) -> None:
    response = _verify(client, VERIFY, challenge="1158201444")
    assert response.status_code == 200
    assert response.text == "1158201444"
    assert response.headers["content-type"].startswith("text/plain")


def test_verification_refuses_a_wrong_token_or_mode(client, configured) -> None:
    assert _verify(client, "outro-token").status_code == 403
    assert _verify(client, VERIFY, mode="unsubscribe").status_code == 403


@pytest.mark.parametrize("configured_token", ["change-me", "", "  CHANGE-ME "])
def test_verification_refuses_the_default_or_empty_token_even_when_it_matches(client, monkeypatch, configured_token) -> None:
    monkeypatch.setattr(settings, "whatsapp_verify_token", configured_token)
    assert _verify(client, configured_token).status_code == 403


@pytest.mark.parametrize("missing", ["hub.mode", "hub.verify_token", "hub.challenge"])
def test_verification_without_parameters_is_400(client, configured, missing) -> None:
    params = {"hub.mode": "subscribe", "hub.verify_token": VERIFY, "hub.challenge": "1"}
    params.pop(missing)
    assert client.get(URL, params=params).status_code == 400


# ---------- assinatura e tamanho ----------

def test_development_without_a_secret_accepts_unsigned_requests(client, configured, companies, spy) -> None:
    response = _post(client, text_payload(NUMBER_A, wamid="wamid.1", wa_id=CUSTOMER, text="oi"))
    assert response.status_code == 200
    assert response.json() == {"status": "received", "stored": 1, "duplicates": 0, "ignored": 0}


def test_with_a_secret_the_signature_is_required(client, configured, companies, spy, monkeypatch) -> None:
    monkeypatch.setattr(settings, "whatsapp_app_secret", SECRET)
    payload = text_payload(NUMBER_A, wamid="wamid.sig", wa_id=CUSTOMER, text="oi")
    assert _post(client, payload).status_code == 403  # sem assinatura
    assert _post(client, payload, secret="outro-segredo").status_code == 403  # assinatura errada
    assert _post(client, payload, headers={"X-Hub-Signature-256": "sha256=zz"}).status_code == 403
    response = _post(client, payload, secret=SECRET)
    assert response.status_code == 200 and response.json()["stored"] == 1


def test_the_signature_covers_the_raw_bytes(client, configured, companies, spy, monkeypatch, session_factory) -> None:
    monkeypatch.setattr(settings, "whatsapp_app_secret", SECRET)
    payload = text_payload(NUMBER_A, wamid="wamid.raw", wa_id=CUSTOMER, text="Olá, tudo bem?")
    signed_body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    reserialized = json.dumps(payload).encode("utf-8")  # mesmo JSON, outros bytes (á)
    assert signed_body != reserialized
    response = client.post(
        URL, content=reserialized, headers={**JSON_HEADERS, "X-Hub-Signature-256": sign(signed_body, SECRET)}
    )
    assert response.status_code == 403
    assert _events(session_factory) == []
    ok = client.post(URL, content=signed_body, headers={**JSON_HEADERS, "X-Hub-Signature-256": sign(signed_body, SECRET)})
    assert ok.status_code == 200


def test_production_without_a_secret_refuses_and_stores_nothing(
    client, configured, companies, spy, monkeypatch, session_factory
) -> None:
    monkeypatch.setattr(settings, "app_env", "production")
    response = _post(client, text_payload(NUMBER_A, wamid="wamid.prod", wa_id=CUSTOMER, text="oi"))
    assert response.status_code == 503
    assert _events(session_factory) == [] and spy.messages == []


def test_require_signature_without_a_secret_is_503(client, configured, companies, monkeypatch) -> None:
    monkeypatch.setattr(settings, "whatsapp_require_signature", True)
    assert _post(client, text_payload(NUMBER_A, wamid="wamid.req", wa_id=CUSTOMER, text="oi")).status_code == 503


def test_signature_enforced_property(monkeypatch) -> None:
    monkeypatch.setattr(settings, "app_env", "development")
    monkeypatch.setattr(settings, "whatsapp_require_signature", False)
    monkeypatch.setattr(settings, "whatsapp_app_secret", "")
    assert settings.whatsapp_signature_enforced is False
    monkeypatch.setattr(settings, "whatsapp_app_secret", "x")
    assert settings.whatsapp_signature_enforced is True
    monkeypatch.setattr(settings, "whatsapp_app_secret", "")
    monkeypatch.setattr(settings, "app_env", "production")
    assert settings.whatsapp_signature_enforced is True


def test_an_oversized_body_is_413(client, configured, companies, spy, session_factory) -> None:
    payload = text_payload(NUMBER_A, wamid="wamid.big", wa_id=CUSTOMER, text="a" * 3_000_001)
    assert _post(client, payload).status_code == 413
    assert _events(session_factory) == []


def test_deeply_nested_json_is_400_not_a_crash(client, configured, companies, spy, session_factory) -> None:
    body = b"[" * 200_000 + b"]" * 200_000  # passa do limite de recursão do json, dentro dos 3 MB
    response = client.post(URL, content=body, headers=JSON_HEADERS)
    assert response.status_code == 400
    assert _events(session_factory) == [] and spy.messages == []


def test_a_huge_text_is_clipped_before_it_is_stored(client, configured, companies, monkeypatch, session_factory) -> None:
    DispatchSpy(monkeypatch, raise_on=RuntimeError("guarda o conteúdo"))  # 'failed' mantém o payload para conferir
    _post(client, text_payload(NUMBER_A, wamid="wamid.long", wa_id=CUSTOMER, text="a" * 100_000))
    [event] = _events(session_factory)
    assert len(event.payload["message"]["text"]["body"]) == gate.MAX_TEXT


def test_unsigned_requests_in_development_leave_a_warning(client, configured, companies, spy, caplog) -> None:
    caplog.set_level(logging.WARNING)
    _post(client, text_payload(NUMBER_A, wamid="wamid.warn", wa_id=CUSTOMER, text="oi"))
    assert any("without signature check" in record.getMessage() for record in caplog.records)


# ---------- limites por IP ----------

def test_too_many_posts_from_one_ip_get_429(client, configured, companies, spy, monkeypatch, session_factory) -> None:
    monkeypatch.setattr(whatsapp_webhook, "POSTS_PER_MINUTE", 3)
    codes = [
        _post(client, text_payload(NUMBER_A, wamid=f"wamid.rate.{n}", wa_id=CUSTOMER, text="oi")).status_code
        for n in range(5)
    ]
    assert codes == [200, 200, 200, 429, 429]
    assert len(_events(session_factory)) == 3


def test_bad_signatures_never_lock_out_the_real_meta(client, configured, companies, spy, monkeypatch) -> None:
    """Atrás de um túnel todo pedido vem do mesmo IP: o lixo de alguém não pode trancar os avisos assinados da Meta."""
    monkeypatch.setattr(settings, "whatsapp_app_secret", SECRET)
    monkeypatch.setattr(whatsapp_webhook, "FAILURES_PER_WINDOW", 3)
    payload = text_payload(NUMBER_A, wamid="wamid.lock", wa_id=CUSTOMER, text="oi")
    assert [_post(client, payload, secret="errado").status_code for _ in range(5)] == [403] * 5
    assert _post(client, payload, secret=SECRET).status_code == 200
    assert len(spy.messages) == 1


def test_guessing_the_verify_token_is_limited(client, configured, monkeypatch) -> None:
    monkeypatch.setattr(whatsapp_webhook, "FAILURES_PER_WINDOW", 3)
    assert [_verify(client, f"chute-{n}").status_code for n in range(3)] == [403, 403, 403]
    assert _verify(client, VERIFY).status_code == 429


def test_invalid_json_is_400_and_other_objects_are_ignored(client, configured, companies, spy, session_factory) -> None:
    assert client.post(URL, content=b"{not json", headers=JSON_HEADERS).status_code == 400
    assert client.post(URL, content=b"[1, 2]", headers=JSON_HEADERS).status_code == 400
    assert client.post(URL, content=b"\xff\xfe", headers=JSON_HEADERS).status_code == 400
    response = client.post(URL, json={"object": "page", "entry": []})
    assert (response.status_code, response.json()) == (200, {"status": "ignored"})
    assert _events(session_factory) == []


# ---------- rotear, guardar uma vez, processar depois ----------

def test_one_post_with_two_numbers_routes_each_event_to_its_company(
    client, configured, companies, spy, session_factory
) -> None:
    payload = text_payload(NUMBER_A, wamid="wamid.A", wa_id=CUSTOMER, text="Oi, Pizzaria")
    payload["entry"] += text_payload(NUMBER_B, wamid="wamid.B", wa_id=CUSTOMER, text="empresa 1 aqui, Pizzaria Aurora")[
        "entry"
    ]
    response = _post(client, payload)
    assert response.json() == {"status": "received", "stored": 2, "duplicates": 0, "ignored": 0}
    assert {e.dedupe_key: e.workspace_id for e in _events(session_factory)} == {
        "message:wamid.A": companies["a"],
        "message:wamid.B": companies["b"],
    }
    # O processamento (tarefa de fundo) já rodou quando o client.post voltou, cada um na sua empresa.
    assert sorted((m["workspace_id"], m["message"]["id"]) for m in spy.messages) == sorted(
        [(companies["a"], "wamid.A"), (companies["b"], "wamid.B")]
    )
    assert {e.state for e in _events(session_factory)} == {"done"}


def test_the_same_payload_twice_dispatches_once(client, configured, companies, spy, session_factory) -> None:
    payload = text_payload(NUMBER_A, wamid="wamid.twice", wa_id=CUSTOMER, text="oi")
    assert _post(client, payload).json()["stored"] == 1
    again = _post(client, payload).json()
    assert (again["stored"], again["duplicates"]) == (0, 1)
    assert len(_events(session_factory)) == 1
    assert len(spy.messages) == 1


def test_sent_and_delivered_are_two_events_and_a_repeat_is_a_duplicate(client, configured, companies, spy) -> None:
    sent = status_payload(NUMBER_A, wamid="wamid.out.1", status="sent", recipient_id=CUSTOMER)
    delivered = status_payload(NUMBER_A, wamid="wamid.out.1", status="delivered", recipient_id=CUSTOMER)
    assert _post(client, sent).json()["stored"] == 1
    assert _post(client, delivered).json()["stored"] == 1
    assert _post(client, delivered).json()["duplicates"] == 1
    assert [s["status"]["status"] for s in spy.statuses] == ["sent", "delivered"]


def test_unknown_number_is_ignored_with_no_dispatch(client, configured, companies, spy, session_factory) -> None:
    response = _post(client, text_payload("9999999999999999", wamid="wamid.u", wa_id=CUSTOMER, text="segredo"))
    assert response.json() == {"status": "received", "stored": 0, "duplicates": 0, "ignored": 1}
    [event] = _events(session_factory)
    assert (event.state, event.workspace_id, event.payload) == ("ignored", None, {"id": "wamid.u"})
    assert spy.messages == []


def test_a_failing_inbox_still_answers_200(client, configured, companies, monkeypatch, session_factory) -> None:
    DispatchSpy(monkeypatch, raise_on=RuntimeError("caiu"))
    response = _post(client, text_payload(NUMBER_A, wamid="wamid.err", wa_id=CUSTOMER, text="oi"))
    assert response.status_code == 200
    [event] = _events(session_factory)
    # Tentou na hora e mais duas vezes; continua pendente para as próximas varreduras, com o conteúdo.
    assert (event.state, event.error, event.attempts) == ("pending", "RuntimeError", 1 + len(gate.RETRY_DELAYS))


# ---------- origem e logs ----------

def test_the_origin_check_lets_meta_in_and_still_guards_the_api(
    client, configured, companies, spy, monkeypatch
) -> None:
    payload = text_payload(NUMBER_A, wamid="wamid.origin", wa_id=CUSTOMER, text="oi")
    assert _post(client, payload).status_code == 200  # sem Origin nem Sec-Fetch-Site: servidor para servidor
    monkeypatch.setattr(settings, "whatsapp_app_secret", SECRET)
    cross = {"Sec-Fetch-Site": "cross-site", "Origin": "https://golpe.example"}
    payload2 = text_payload(NUMBER_A, wamid="wamid.origin2", wa_id=CUSTOMER, text="oi")
    # Assinado, entra mesmo com cabeçalhos de navegador: quem confere é a assinatura, não a origem.
    assert _post(client, payload2, secret=SECRET, headers=cross).status_code == 200
    api = client.post("/api/auth/logout-all", headers=cross)
    assert api.status_code == 403


@pytest.mark.parametrize(
    "browser",
    [
        {"Origin": "https://golpe.example"},
        {"Sec-Fetch-Site": "cross-site"},
        {"Sec-Fetch-Site": "same-origin"},
        {"Origin": "null", "Sec-Fetch-Site": "none"},
    ],
)
def test_unsigned_requests_from_a_browser_are_refused_in_development(
    client, configured, companies, spy, session_factory, browser
) -> None:
    """Sem o segredo (só em desenvolvimento) o webhook aceita aviso sem assinatura de quem fala servidor para servidor
    (a Meta, o curl, os testes). Uma página aberta no navegador manda Origin ou Sec-Fetch-Site: essa fica de fora."""
    payload = text_payload(NUMBER_A, wamid="wamid.browser", wa_id=CUSTOMER, text="oi")
    response = _post(client, payload, headers=browser)
    assert response.status_code == 403
    assert _events(session_factory) == [] and spy.messages == []


def test_a_body_with_too_many_events_is_400_and_stores_nothing(
    client, configured, companies, spy, session_factory
) -> None:
    changes = [{"field": "account_update", "value": {"i": n}} for n in range(gate.MAX_EVENTS_PER_BODY + 1)]
    body = {"object": "whatsapp_business_account", "entry": [{"id": "1", "changes": changes}]}
    response = _post(client, body)
    assert response.status_code == 400
    assert response.json() == {"detail": "Too many events"}
    assert _events(session_factory) == []


def test_lone_surrogates_in_other_changes_never_sink_the_message(
    client, configured, companies, monkeypatch, session_factory
) -> None:
    monkeypatch.setattr(gate, "process_events", lambda *_args: None)  # só o que o próprio pedido guardou
    payload = text_payload(NUMBER_A, wamid="wamid.good", wa_id=CUSTOMER, text="oi")
    payload["entry"][0]["changes"] += [
        {"field": "account_update", "value": {"x": "PLACEHOLDER"}},
        {"field": "PLACEHOLDERconta", "value": {"y": 1}},
    ]
    lone_surrogate = chr(92) + "ud800"  # no JSON, a barra invertida seguida de ud800, sem o par
    raw = json.dumps(payload).replace("PLACEHOLDER", lone_surrogate).encode("utf-8")
    response = client.post(URL, content=raw, headers=JSON_HEADERS)
    assert response.status_code == 200
    assert response.json() == {"status": "received", "stored": 1, "duplicates": 0, "ignored": 2}
    events = {e.dedupe_key: e for e in _events(session_factory)}
    assert events["message:wamid.good"].state == "pending"
    assert sorted(e.state for e in events.values()) == ["ignored", "ignored", "pending"]
    assert sorted(e.field for e in events.values()) == ["account_update", "messages", "unknown"]


def test_unknown_webhooks_paths_stay_backend_404(client, configured) -> None:
    response = client.get("/webhooks/outra-coisa")
    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/json")


def test_logs_never_carry_text_secrets_or_full_phones(client, monkeypatch, companies, spy, caplog) -> None:
    token = "EAAG-token-sentinela-0123456789"
    monkeypatch.setattr(settings, "whatsapp_verify_token", VERIFY)
    monkeypatch.setattr(settings, "whatsapp_app_secret", SECRET)
    monkeypatch.setattr(settings, "whatsapp_access_token", token)
    caplog.set_level(logging.DEBUG)
    text = "Meu CPF é 123.456.789-00 e quero pizza"
    payload = text_payload(NUMBER_A, wamid="wamid.log", wa_id=CUSTOMER, text=text, name="Maria Sigilo")
    payload["entry"] += text_payload("9999999999999999", wamid="wamid.log2", wa_id=CUSTOMER, text=text)["entry"]
    body = json.dumps(payload).encode("utf-8")
    good = sign(body, SECRET)
    assert client.post(URL, content=body, headers={**JSON_HEADERS, "X-Hub-Signature-256": good}).status_code == 200
    bad = "sha256=" + "0" * 64
    assert client.post(URL, content=body, headers={**JSON_HEADERS, "X-Hub-Signature-256": bad}).status_code == 403
    _verify(client, VERIFY)
    _verify(client, "token-errado-sentinela")
    # Só os logs do app: o cliente de teste (httpx) registra a URL que ele mesmo pediu, e isso não é do servidor.
    logged = "\n".join(record.getMessage() for record in caplog.records if record.name.startswith("app."))
    assert "whatsapp webhook received" in logged
    for secret in (text, "pizza", "Maria Sigilo", SECRET, token, VERIFY, good, bad, CUSTOMER, "9999999999999999",
                   "token-errado-sentinela"):
        assert secret not in logged, secret
