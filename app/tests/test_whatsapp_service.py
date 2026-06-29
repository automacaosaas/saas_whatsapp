import logging

import httpx

from app.core.config import settings
from app.services.whatsapp_service import WhatsAppService


def _set_real_mode(monkeypatch, *, access_token: str = "secret-token", phone_number_id: str = "123456", api_version: str = "v20.0", real_send_enabled: bool = True):
    monkeypatch.setattr(settings, "whatsapp_mock_mode", False)
    monkeypatch.setattr(settings, "whatsapp_access_token", access_token)
    monkeypatch.setattr(settings, "whatsapp_phone_number_id", phone_number_id)
    monkeypatch.setattr(settings, "whatsapp_api_version", api_version)
    monkeypatch.setattr(settings, "whatsapp_real_send_enabled", real_send_enabled)


def test_whatsapp_service_returns_mock_payload_when_mock_mode_enabled(monkeypatch):
    called = {"value": False}

    def fake_post(*args, **kwargs):
        called["value"] = True
        raise AssertionError("Network should not be called in mock mode")

    monkeypatch.setattr(settings, "whatsapp_mock_mode", True)
    monkeypatch.setattr(settings, "whatsapp_access_token", "")
    monkeypatch.setattr(settings, "whatsapp_phone_number_id", "")
    monkeypatch.setattr(httpx, "post", fake_post)

    service = WhatsAppService()
    response = service.send_text_message("5511999999999", "teste")

    assert response == {"mock": True, "to": "5511999999999", "message_type": "text", "body": "teste"}
    assert called["value"] is False


def test_whatsapp_service_returns_mock_template_payload_when_mock_mode_enabled(monkeypatch):
    called = {"value": False}

    def fake_post(*args, **kwargs):
        called["value"] = True
        raise AssertionError("Network should not be called in mock mode")

    monkeypatch.setattr(settings, "whatsapp_mock_mode", True)
    monkeypatch.setattr(httpx, "post", fake_post)

    service = WhatsAppService()
    response = service.send_template_message(
        "5511999999999",
        "reminder_due",
        "pt_BR",
        components=[{"type": "body", "parameters": [{"type": "text", "text": "tomar remedio"}]}],
    )

    assert response["mock"] is True
    assert response["message_type"] == "template"
    assert response["template_name"] == "reminder_due"
    assert response["language_code"] == "pt_BR"
    assert called["value"] is False


def test_whatsapp_service_raises_clear_error_when_real_mode_lacks_credentials(monkeypatch):
    monkeypatch.setattr(settings, "whatsapp_mock_mode", False)
    monkeypatch.setattr(settings, "whatsapp_access_token", "")
    monkeypatch.setattr(settings, "whatsapp_phone_number_id", "")
    monkeypatch.setattr(settings, "whatsapp_api_version", "v20.0")
    monkeypatch.setattr(settings, "whatsapp_real_send_enabled", True)

    service = WhatsAppService()

    try:
        service.send_text_message("5511999999999", "teste")
    except RuntimeError as exc:
        assert "WHATSAPP_ACCESS_TOKEN" in str(exc)
        assert "WHATSAPP_PHONE_NUMBER_ID" in str(exc)
    else:
        raise AssertionError("Expected RuntimeError when real mode credentials are missing")


def test_whatsapp_service_blocks_real_send_when_trava_is_disabled(monkeypatch):
    _set_real_mode(monkeypatch, real_send_enabled=False)

    service = WhatsAppService()

    try:
        service.send_text_message("5511999999999", "teste")
    except RuntimeError as exc:
        assert "WHATSAPP_REAL_SEND_ENABLED=true" in str(exc)
    else:
        raise AssertionError("Expected RuntimeError when real send is disabled")


def test_whatsapp_service_builds_cloud_api_request_correctly(monkeypatch):
    captured: dict[str, object] = {}

    def fake_post(url, headers=None, json=None, timeout=None):
        captured["url"] = url
        captured["headers"] = headers
        captured["json"] = json
        captured["timeout"] = timeout
        request = httpx.Request("POST", url, headers=headers)
        return httpx.Response(200, json={"messages": [{"id": "wamid-123"}]}, request=request)

    _set_real_mode(monkeypatch, access_token="secret-token", phone_number_id="999888", api_version="v22.0", real_send_enabled=True)
    monkeypatch.setattr(httpx, "post", fake_post)

    service = WhatsAppService()
    response = service.send_text_message("5511999999999", "ola mundo")

    assert captured["url"] == "https://graph.facebook.com/v22.0/999888/messages"
    assert captured["headers"]["Authorization"] == "Bearer secret-token"
    assert captured["headers"]["Content-Type"] == "application/json"
    assert captured["json"] == {
        "messaging_product": "whatsapp",
        "to": "5511999999999",
        "type": "text",
        "text": {"body": "ola mundo"},
    }
    assert captured["timeout"] == 20.0
    assert response == {"messages": [{"id": "wamid-123"}]}


def test_whatsapp_service_returns_success_payload_on_real_send(monkeypatch):
    def fake_post(url, headers=None, json=None, timeout=None):
        request = httpx.Request("POST", url, headers=headers)
        return httpx.Response(200, json={"messages": [{"id": "wamid-success"}]}, request=request)

    _set_real_mode(monkeypatch, real_send_enabled=True)
    monkeypatch.setattr(httpx, "post", fake_post)

    service = WhatsAppService()
    response = service.send_text_message("5511999999999", "teste")

    assert response["messages"][0]["id"] == "wamid-success"


def test_whatsapp_service_builds_cloud_api_template_request_correctly(monkeypatch):
    captured: dict[str, object] = {}

    def fake_post(url, headers=None, json=None, timeout=None):
        captured["url"] = url
        captured["headers"] = headers
        captured["json"] = json
        captured["timeout"] = timeout
        request = httpx.Request("POST", url, headers=headers)
        return httpx.Response(200, json={"messages": [{"id": "wamid-template-123"}]}, request=request)

    _set_real_mode(monkeypatch, access_token="secret-token", phone_number_id="999888", api_version="v22.0", real_send_enabled=True)
    monkeypatch.setattr(httpx, "post", fake_post)

    service = WhatsAppService()
    response = service.send_template_message(
        "5511999999999",
        "reminder_due",
        "pt_BR",
        components=[{"type": "body", "parameters": [{"type": "text", "text": "tomar remedio"}]}],
    )

    assert captured["url"] == "https://graph.facebook.com/v22.0/999888/messages"
    assert captured["headers"]["Authorization"] == "Bearer secret-token"
    assert captured["json"] == {
        "messaging_product": "whatsapp",
        "to": "5511999999999",
        "type": "template",
        "template": {
            "name": "reminder_due",
            "language": {"code": "pt_BR"},
            "components": [{"type": "body", "parameters": [{"type": "text", "text": "tomar remedio"}]}],
        },
    }
    assert captured["timeout"] == 20.0
    assert response == {"messages": [{"id": "wamid-template-123"}]}


def test_whatsapp_service_converts_http_error_without_logging_token(monkeypatch, caplog):
    def fake_post(url, headers=None, json=None, timeout=None):
        request = httpx.Request("POST", url, headers=headers)
        return httpx.Response(401, json={"error": {"message": "Unauthorized"}}, request=request)

    _set_real_mode(monkeypatch, access_token="super-secret-token", real_send_enabled=True)
    monkeypatch.setattr(httpx, "post", fake_post)
    caplog.set_level(logging.ERROR)

    service = WhatsAppService()

    try:
        service.send_text_message("5511999999999", "teste")
    except RuntimeError as exc:
        assert "status 401" in str(exc)
    else:
        raise AssertionError("Expected RuntimeError for HTTP status error")

    assert "super-secret-token" not in caplog.text


def test_whatsapp_service_converts_timeout_error(monkeypatch, caplog):
    def fake_post(url, headers=None, json=None, timeout=None):
        raise httpx.TimeoutException("timeout")

    _set_real_mode(monkeypatch, real_send_enabled=True)
    monkeypatch.setattr(httpx, "post", fake_post)
    caplog.set_level(logging.ERROR)

    service = WhatsAppService()

    try:
        service.send_text_message("5511999999999", "teste")
    except RuntimeError as exc:
        assert "timed out" in str(exc)
    else:
        raise AssertionError("Expected RuntimeError for timeout")


def test_whatsapp_service_converts_transport_error(monkeypatch, caplog):
    def fake_post(url, headers=None, json=None, timeout=None):
        request = httpx.Request("POST", url)
        raise httpx.RequestError("network down", request=request)

    _set_real_mode(monkeypatch, real_send_enabled=True)
    monkeypatch.setattr(httpx, "post", fake_post)
    caplog.set_level(logging.ERROR)

    service = WhatsAppService()

    try:
        service.send_text_message("5511999999999", "teste")
    except RuntimeError as exc:
        assert "transport error" in str(exc)
    else:
        raise AssertionError("Expected RuntimeError for transport error")
