"""Mira com IA (Claude). A IA propõe; quem confere, executa e registra é o backend (app/services/business/actions.py).

Saída estruturada v2 (JSON Schema estrito): o texto, a proposta do fluxo antigo (rotina, conexão, leitura do site),
até 3 ações tipadas, até 3 respostas rápidas e o que falta (`gap`). O esquema respeita os limites das saídas
estruturadas lidos na documentação oficial em 09/11/2026: todo objeto fecha `additionalProperties`, todo campo é
obrigatório e no máximo 16 campos usam `anyOf` (aqui são 12: as ações vêm como variantes, uma por tipo, sem nulos
que não se aplicam). Sem minItems/maxItems: os tetos (3 ações, 3 respostas rápidas) são do servidor.

As instruções ficam em app/prompts/owner_chat.md e app/prompts/site_read.md (carregador da F1.1, com versão e hash).
Na conversa com o dono, o pedido vai em camadas (ai_router): instruções fixas, o roteiro do ramo e a foto da empresa
congelada na conversa; o que muda a cada mensagem vai nas notas das mensagens (app/services/business/conversation.py).
"""

from typing import Any

from pydantic import BaseModel, field_validator

from sqlalchemy.orm import Session

from app import prompts
from app.schemas.business import AgentTurn
from app.services.business.ai_router import (
    AIError,
    AIInvalidOutput,
    AIRefused,
    AITimeout,
    AIUnavailable,
    AIUsagePaused,
    run_structured,
)
from app.services.business.company import SEGMENTS
from app.services.business.screens import SCREENS

_STRING = {"type": "string"}
_NULLABLE_STRING = {"anyOf": [{"type": "string"}, {"type": "null"}]}
# Teto do conteúdo de cada página lida pelo web_fetch (até 3 por leitura), para o custo de uma leitura ter limite.
SITE_PAGE_MAX_TOKENS = 20000
# Ramos piloto que a Mira pode sugerir ("Acertei?"). O genérico nunca é palpite: é o que fica quando ninguém confirmou.
PILOT_SEGMENTS = [segment for segment in SEGMENTS if segment != "generico"]
TEACHABLE_LAYERS = ["identity", "channels", "customers", "finance"]
REPEATS = ["none", "daily", "weekly", "monthly", "yearly"]

PROPOSAL_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "kind": {"type": "string", "enum": ["automation", "connect", "brain"]},
        "title": _STRING,
        "steps": {"type": "array", "items": _STRING},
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


def _variant(action_type: str, **fields: dict[str, Any]) -> dict[str, Any]:
    properties = {"type": {"type": "string", "enum": [action_type]}, **fields}
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


_REPEAT = {"type": "string", "enum": REPEATS}
ACTION_SCHEMA: dict[str, Any] = {
    "anyOf": [
        _variant("remember_fact", layer={"type": "string", "enum": TEACHABLE_LAYERS}, key=_NULLABLE_STRING, text=_STRING),
        _variant("correct_fact", match=_STRING, text=_STRING),
        _variant("forget_fact", match=_STRING),
        _variant("create_reminder", title=_STRING, due_at=_STRING, repeat=_REPEAT),
        _variant(
            "create_payable",
            title=_STRING,
            due_at=_STRING,
            repeat=_REPEAT,
            amount_cents={"anyOf": [{"type": "integer"}, {"type": "null"}]},
            payee=_NULLABLE_STRING,
        ),
        # O id do trabalho vem da lista do roteiro do ramo (cada ramo pode ter os seus); o servidor confere.
        _variant("show_requirements", job=_STRING, goal=_STRING),
        _variant("open_screen", screen={"type": "string", "enum": list(SCREENS)}),
        _variant("confirm_segment", segment={"type": "string", "enum": PILOT_SEGMENTS}),
    ]
}

GAP_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "kind": {"type": "string", "enum": ["integration", "knowledge", "feature", "plan"]},
        "label": _STRING,
        "key": _NULLABLE_STRING,
    },
    "required": ["kind", "label", "key"],
    "additionalProperties": False,
}

TURN_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "reply": _STRING,
        "proposal": {"anyOf": [PROPOSAL_SCHEMA, {"type": "null"}]},
        "actions": {"type": "array", "items": ACTION_SCHEMA},
        "suggestions": {"type": "array", "items": _STRING},
        "gap": {"anyOf": [GAP_SCHEMA, {"type": "null"}]},
    },
    "required": ["reply", "proposal", "actions", "suggestions", "gap"],
    "additionalProperties": False,
}

SITE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "readable": {"type": "boolean"},
        "summary": _STRING,
        "identity": {"type": "array", "items": _STRING},
        "channels": {"type": "array", "items": _STRING},
        "finance": {"type": "array", "items": _STRING},
        "segment": {"anyOf": [{"type": "string", "enum": PILOT_SEGMENTS}, {"type": "null"}]},
    },
    "required": ["readable", "summary", "identity", "channels", "finance", "segment"],
    "additionalProperties": False,
}

# As instruções fixas moram em arquivos com versão e hash (app/prompts, o carregador da F1.1); a versão vai para o
# registro de cada chamada (ai_usage.prompt_version).
OWNER_PROMPT = prompts.load("owner_chat")
SITE_PROMPT = prompts.load("site_read")
MIRA_SYSTEM = OWNER_PROMPT.text
SITE_SYSTEM = SITE_PROMPT.text


class SiteFacts(BaseModel):
    readable: bool
    summary: str
    identity: list[str]
    channels: list[str]
    finance: list[str]
    segment: str | None = None

    @field_validator("segment")
    @classmethod
    def pilot_only(cls, value: str | None) -> str | None:
        return value if value in PILOT_SEGMENTS else None


class SiteReadError(Exception):
    pass


def _failure_code(exc: AIError) -> str:
    if isinstance(exc, AIRefused):
        return "refused"
    if isinstance(exc, AIInvalidOutput):
        return "invalid_output"
    if isinstance(exc, AITimeout):
        return "timeout"
    if isinstance(exc, AIUnavailable):
        # "unavailable" devolve o pedido da franquia (agent_service.UNBILLED_FAILURES): só quando nada foi cobrado.
        return "unavailable" if not exc.charged else "error"
    return "error"


def claude_turn(
    history: list[dict[str, Any]],
    photo: str,
    *,
    playbook: str | None = None,
    playbook_version: str | None = None,
    plan: str | None = None,
    db: Session | None = None,
    workspace_id: int | None = None,
    economy: bool | None = None,
) -> AgentTurn:
    """Um turno da conversa com o dono: a foto congelada e o roteiro do ramo vão nas camadas em cache; o histórico (com
    as notas) em `history`. `economy` diz para que modelo o histórico foi montado (o modo econômico da lua: Haiku).
    Falha da IA vira a própria resposta da Luvela, em pt-BR, com o motivo em `failure` (para o sinal de falha; nunca vai
    para a tela). A lua que encheu no meio do caminho (rara: a rota já conferiu) vira a frase dela, e o pedido volta para
    o trilho ("unavailable")."""
    try:
        return run_structured(
            "owner_chat",
            system_fixed=MIRA_SYSTEM,
            context=None,
            snapshot=photo,
            playbook=playbook,
            messages=history,
            schema=TURN_SCHEMA,
            model_cls=AgentTurn,
            plan=plan,
            prompt_version=OWNER_PROMPT.ref,
            playbook_version=playbook_version,
            db=db,
            workspace_id=workspace_id,
            economy=economy,
        )
    except AIUsagePaused as exc:
        return AgentTurn(reply=str(exc), failure="unavailable")
    except AIRefused as exc:
        return AgentTurn(
            reply="Esse pedido eu não consigo fazer. Posso te ajudar com outra coisa da empresa?", failure=_failure_code(exc)
        )
    except AIInvalidOutput as exc:
        return AgentTurn(reply="Me perdi na resposta. Pode repetir o pedido?", failure=_failure_code(exc))
    except AIError as exc:
        return AgentTurn(reply=str(exc), failure=_failure_code(exc))


def read_site(url: str, host: str, company: str, *, plan: str | None = None) -> SiteFacts:
    """Lê o site com a ferramenta web_fetch da Anthropic (a busca roda na infraestrutura deles, não no nosso servidor)."""
    allowed = host[4:] if host.startswith("www.") else host
    try:
        facts = run_structured(
            "site_read",
            plan=plan,
            prompt_version=SITE_PROMPT.ref,
            system_fixed=SITE_SYSTEM,
            context=f"Empresa: {company}\nSite: {url}",
            # O link precisa estar na conversa para a ferramenta poder abri-lo.
            messages=[{"role": "user", "content": f"Leia {url} e me passe os fatos para o cérebro da empresa."}],
            schema=SITE_SCHEMA,
            model_cls=SiteFacts,
            tools=[
                {
                    "type": "web_fetch_20260209",
                    "name": "web_fetch",
                    "max_uses": 3,
                    "allowed_domains": [allowed],
                    "max_content_tokens": SITE_PAGE_MAX_TOKENS,
                }
            ],
            # A resposta veio, mas o site não deu para ler: é uma leitura que falhou (ai_usage.outcome "unreadable"),
            # medida como toda chamada que falha (por nossa conta até a cortesia do mês; depois, conta na lua).
            outcome_of=lambda facts: None if facts.readable else "unreadable",
        )
    except AIUsagePaused as exc:  # a lua encheu entre a conferência da rota e a chamada: a frase dela
        raise SiteReadError(str(exc)) from exc
    except AIRefused as exc:
        raise SiteReadError("Não consegui ler esse site.") from exc
    except AIInvalidOutput as exc:
        raise SiteReadError("Não consegui entender o conteúdo do site.") from exc
    except AITimeout as exc:
        raise SiteReadError("Demorei demais lendo o site. Tenta de novo daqui a pouco?") from exc
    except AIError as exc:
        raise SiteReadError("Não consegui ler o site agora. Tente de novo daqui a pouco.") from exc
    if not facts.readable:
        raise SiteReadError(facts.summary or "Não consegui ler esse site.")
    return facts
