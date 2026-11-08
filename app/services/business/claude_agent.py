"""Agente com IA (Claude). A IA só propõe; quem executa é o backend, depois da aprovação do dono."""

import json
import logging
from typing import Any

import anthropic
from pydantic import ValidationError

from app.core.config import settings
from app.schemas.business import AgentTurn

logger = logging.getLogger(__name__)

FALLBACK_BETA = "server-side-fallback-2026-07-01"

_NULLABLE_STRING = {"anyOf": [{"type": "string"}, {"type": "null"}]}

PROPOSAL_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "kind": {"type": "string", "enum": ["automation", "connect", "brain"]},
        "title": {"type": "string"},
        "steps": {"type": "array", "items": {"type": "string"}},
        "description": _NULLABLE_STRING,
        "schedule": _NULLABLE_STRING,
        "channel": _NULLABLE_STRING,
        "connector_id": {
            "anyOf": [
                {"type": "string", "enum": ["site", "google_maps", "whatsapp", "payments", "gmail", "instagram"]},
                {"type": "null"},
            ]
        },
        "url": _NULLABLE_STRING,
    },
    "required": ["kind", "title", "steps", "description", "schedule", "channel", "connector_id", "url"],
    "additionalProperties": False,
}

TURN_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "reply": {"type": "string"},
        "proposal": {"anyOf": [PROPOSAL_SCHEMA, {"type": "null"}]},
    },
    "required": ["reply", "proposal"],
    "additionalProperties": False,
}

SITE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "readable": {"type": "boolean"},
        "summary": {"type": "string"},
        "identity": {"type": "array", "items": {"type": "string"}},
        "channels": {"type": "array", "items": {"type": "string"}},
        "finance": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["readable", "summary", "identity", "channels", "finance"],
    "additionalProperties": False,
}

# Parte fixa do prompt (fica em cache). O contexto da empresa vai num bloco separado, depois dela.
AGENT_SYSTEM = """Você é o agente de IA de uma pequena empresa brasileira, dentro do painel onde o dono do negócio conversa com você.

Seu papel é entender como a empresa funciona e cuidar da operação dela: atendimento, cobranças, lembretes, confirmações e avaliações. Você conhece a empresa pelo "cérebro", um conjunto de fatos organizado em camadas (Identidade, Canais, Clientes, Financeiro, Rotinas) que aparece no contexto abaixo.

Como responder:
- Português do Brasil, tom próximo e direto, frases curtas. Você fala com o dono, não com o cliente final.
- Use só o que está no cérebro sobre a empresa. Se falta uma informação para fazer algo bem feito, pergunte.
- Nesta conversa você não executa nada. Quando sugerir uma ação concreta, devolva-a em `proposal` para o dono aprovar; o sistema executa depois do ok dele. Sem ação concreta, `proposal` é null.

Tipos de proposta:
- "automation": uma rotina recorrente (cobrança, lembrete, confirmação de horário, resposta a avaliações, follow-up). Preencha title, description, schedule (quando roda, em linguagem simples), channel ("WhatsApp", "Google Maps" ou "E-mail") e 3 a 5 steps curtos. Só proponha se o conector do canal estiver conectado; se não estiver, proponha "connect".
- "connect": pedir para o dono conectar uma ferramenta. Preencha connector_id e 2 a 3 steps.
- "brain": o dono mandou um link para você aprender sobre a empresa. Preencha url com o link exato que ele mandou.
Campos que não se aplicam ao tipo ficam null.

Conectores que existem hoje: site, google_maps, whatsapp, payments. Gmail e Instagram ainda não estão disponíveis; diga isso se pedirem. Automações e conectores do WhatsApp e de pagamentos exigem o plano Pro."""


def _client() -> anthropic.Anthropic:
    return anthropic.Anthropic(api_key=settings.anthropic_api_key, timeout=90.0, max_retries=2)


def _first_text(response: Any) -> str | None:
    for block in response.content:
        if block.type == "text":
            return block.text
    return None


def claude_turn(history: list[dict[str, str]], context: str) -> AgentTurn:
    try:
        response = _client().beta.messages.create(
            model=settings.agent_model,
            max_tokens=16000,
            betas=[FALLBACK_BETA],
            fallbacks="default",
            output_config={"effort": settings.agent_effort, "format": {"type": "json_schema", "schema": TURN_SCHEMA}},
            system=[
                {"type": "text", "text": AGENT_SYSTEM, "cache_control": {"type": "ephemeral"}},
                {"type": "text", "text": context},
            ],
            messages=history,
        )
    except anthropic.RateLimitError:
        logger.warning("agent rate limited")
        return AgentTurn(reply="Estou recebendo muitos pedidos agora. Tenta de novo em alguns segundos?")
    except anthropic.APIStatusError as exc:
        logger.error("agent api error status=%s request_id=%s", exc.status_code, getattr(exc, "request_id", None))
        return AgentTurn(reply="Tive um problema para responder agora. Tenta de novo daqui a pouco.")
    except anthropic.APIConnectionError:
        logger.error("agent connection error")
        return AgentTurn(reply="Não consegui me conectar agora. Tenta de novo daqui a pouco.")

    if response.stop_reason == "refusal":
        return AgentTurn(reply="Esse pedido eu não consigo fazer. Posso te ajudar com outra coisa da empresa?")

    text = _first_text(response)
    try:
        return AgentTurn.model_validate(json.loads(text or ""))
    except (json.JSONDecodeError, ValidationError):
        logger.error("agent returned invalid output stop_reason=%s", response.stop_reason)
        return AgentTurn(reply="Me perdi na resposta. Pode repetir o pedido?")


class SiteReadError(Exception):
    pass


def read_site(url: str, host: str, company: str) -> dict[str, Any]:
    """Lê o site com a ferramenta web_fetch da Anthropic (a busca roda na infraestrutura deles, não no nosso servidor)."""
    allowed = host[4:] if host.startswith("www.") else host
    messages: list[dict[str, Any]] = [
        {
            "role": "user",
            "content": (
                f"Leia {url} (o site da empresa {company}) e extraia fatos curtos e verificáveis para o cérebro da empresa.\n"
                "- identity: o que a empresa faz, serviços e preços, horários, endereço, público, tom de voz.\n"
                "- channels: formas de contato (telefone, WhatsApp, e-mail, formulário, redes sociais).\n"
                "- finance: formas de pagamento, planos ou mensalidades.\n"
                "Cada fato com no máximo uma frase. Só o que está na página; nada de suposições. "
                "Se não conseguir ler a página, readable=false e explique em summary."
            ),
        }
    ]
    client = _client()
    response = None
    for _ in range(3):  # pause_turn: o servidor pausou um turno longo; continuamos de onde parou
        try:
            response = client.beta.messages.create(
                model=settings.agent_model,
                max_tokens=16000,
                betas=[FALLBACK_BETA],
                fallbacks="default",
                output_config={"effort": "medium", "format": {"type": "json_schema", "schema": SITE_SCHEMA}},
                tools=[{"type": "web_fetch_20260209", "name": "web_fetch", "max_uses": 3, "allowed_domains": [allowed]}],
                messages=messages,
            )
        except anthropic.APIStatusError as exc:
            logger.error("site read api error status=%s", exc.status_code)
            raise SiteReadError("Não consegui ler o site agora.") from exc
        except anthropic.APIConnectionError as exc:
            raise SiteReadError("Não consegui me conectar para ler o site.") from exc
        if response.stop_reason != "pause_turn":
            break
        messages.append({"role": "assistant", "content": response.content})

    if response is None or response.stop_reason == "refusal":
        raise SiteReadError("Não consegui ler esse site.")
    try:
        data = json.loads(_first_text(response) or "")
    except json.JSONDecodeError as exc:
        raise SiteReadError("Não consegui entender o conteúdo do site.") from exc
    if not data.get("readable"):
        raise SiteReadError(data.get("summary") or "Não consegui ler esse site.")
    return data
