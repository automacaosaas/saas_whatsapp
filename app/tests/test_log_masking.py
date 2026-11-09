"""Telefones mascarados nos logs do motor antigo de WhatsApp (F1.8): só os 4 últimos dígitos, nunca o texto."""

import json
import logging

import pytest
from fastapi.testclient import TestClient

from app.api.webhook import _webhook_context
from app.core.config import settings
from app.core.logging import mask_phone
from app.services.scheduler_service import _scheduler_context
from app.services.whatsapp_service import WhatsAppService

PHONE = "5511987654321"


@pytest.mark.parametrize(
    ("value", "masked"),
    [
        ("5511987654321", "***4321"),
        ("+55 (11) 98765-4321", "***4321"),
        ("15550007002", "***7002"),
        ("1234567", "***"),  # curto demais para saber o que é: nada aparece
        ("fake-guard-safety-user", "***"),
        ("", "***"),
        (None, "***"),
        (5511987654321, "***4321"),
    ],
)
def test_mask_phone(value, masked: str) -> None:
    assert mask_phone(value) == masked


def test_webhook_and_scheduler_log_contexts_mask_the_number() -> None:
    webhook = _webhook_context(wa_id=PHONE, msg_id="wamid.ABC", reminder_id=3, kind="inbound")
    scheduler = _scheduler_context(reminder_id=3, wa_id=PHONE)
    for line in (webhook, scheduler):
        assert PHONE not in line and "98765" not in line
        assert "whatsapp_id=***4321" in line
    assert "whatsapp_message_id=wamid.ABC" in webhook  # o id da mensagem continua, para achar o caso


def test_mock_sends_log_neither_the_number_nor_the_text(monkeypatch, caplog) -> None:
    monkeypatch.setattr(settings, "whatsapp_mock_mode", True)
    with caplog.at_level(logging.INFO, logger="app.services.whatsapp_service"):
        WhatsAppService().send_text_message(PHONE, "Seu boleto de R$ 230 vence amanhã")
        WhatsAppService().send_template_message(PHONE, "lembrete", "pt_BR")
    assert PHONE not in caplog.text and "boleto" not in caplog.text
    assert "to=***4321 chars=33" in caplog.text


def test_an_inbound_message_never_puts_the_number_in_the_logs(client: TestClient, monkeypatch, caplog) -> None:
    monkeypatch.setattr(settings, "whatsapp_require_signature", False)
    monkeypatch.setattr(settings, "whatsapp_mock_mode", True)
    payload = {
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "contacts": [{"profile": {"name": "Maria"}}],
                            "messages": [
                                {"from": PHONE, "id": "wamid.TESTE1", "type": "text", "text": {"body": "meus lembretes"}}
                            ],
                        }
                    }
                ]
            }
        ]
    }
    with caplog.at_level(logging.INFO):
        response = client.post("/webhook", content=json.dumps(payload), headers={"Content-Type": "application/json"})
    assert response.status_code == 200 and response.json()["handled"] == 1
    assert "whatsapp_id=***4321" in caplog.text
    assert PHONE not in caplog.text
