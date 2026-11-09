import re
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Layer = Literal["identity", "channels", "customers", "finance", "routines"]
ConnectorId = Literal["site", "google_maps", "whatsapp", "payments", "gmail", "instagram"]
Permission = Literal["read", "suggest", "approve", "auto"]
Plan = Literal["free", "pro", "studio"]
SlideKind = Literal["cover", "content", "list", "quote", "cta"]
CarouselGoal = Literal["sell", "teach", "engage"]
CarouselStyle = Literal["mira", "light", "night"]

_STRIP = ConfigDict(str_strip_whitespace=True)
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalize_email(value: str) -> str:
    value = value.strip().lower()
    if len(value) > 254 or not _EMAIL_RE.match(value):
        raise ValueError("e-mail inválido")
    return value


class SignupIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str
    password: str = Field(min_length=8, max_length=200)
    company: str = Field(min_length=1, max_length=120)

    _email = field_validator("email")(lambda cls, v: normalize_email(v))

    @field_validator("name", "company")
    @classmethod
    def strip(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("não pode ficar em branco")
        return value


class LoginIn(BaseModel):
    email: str
    password: str = Field(min_length=1, max_length=200)

    _email = field_validator("email")(lambda cls, v: normalize_email(v))


class PlanIn(BaseModel):
    plan: Plan


class SiteIn(BaseModel):
    url: str = Field(min_length=4, max_length=500)


# Onde o dono ensina na tela Cérebro. Rotinas fica de fora: ela espelha as rotinas aprovadas no chat.
TeachableLayer = Literal["identity", "channels", "customers", "finance"]
FACT_MAX_LENGTH = 500  # o tamanho da coluna brain_facts.text


def _one_line(value: str) -> str:
    return " ".join(value.split())


class FactIn(BaseModel):
    """Uma informação que o dono me ensina: uma linha só (quebras e espaços repetidos viram um espaço)."""

    model_config = _STRIP

    layer: TeachableLayer
    text: str = Field(min_length=1, max_length=FACT_MAX_LENGTH)
    # A resposta a um lugar que eu perguntei ("Ainda não sei seus horários · Me contar"), como hours.week (F1.2).
    key: str | None = Field(default=None, min_length=1, max_length=80)

    _text = field_validator("text")(lambda cls, v: _one_line(v))


class FactPatch(BaseModel):
    """O texto corrigido de uma informação do Cérebro."""

    model_config = _STRIP

    text: str = Field(min_length=1, max_length=FACT_MAX_LENGTH)

    _text = field_validator("text")(lambda cls, v: _one_line(v))


class ConnectionIn(BaseModel):
    connected: bool
    permission: Permission


class AutomationPatch(BaseModel):
    active: bool


class ScreenContextIn(BaseModel):
    """De onde o dono chamou a Mira (o painel que flutua sobre as telas manda): a tela, de uma lista fechada, e a coisa
    aberta nela. Aqui só se confere o formato (422); a coisa aberta é buscada no servidor, dentro da conta (404 se não
    for dela). A empresa nunca vem daqui."""

    model_config = ConfigDict(populate_by_name=True)

    screen: str = Field(min_length=1, max_length=20)
    entity_type: str | None = Field(default=None, alias="entityType", max_length=20)
    entity_id: str | None = Field(default=None, alias="entityId", max_length=64)

    @model_validator(mode="after")
    def closed_list(self) -> "ScreenContextIn":
        from app.services.business.screens import validate_context

        validate_context(self.screen, self.entity_type, self.entity_id)  # InvalidContext é um ValueError: vira 422
        return self


class TextIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    # Só o painel da Mira manda; sem ele, a conversa é a de sempre (o texto e nada mais).
    context: ScreenContextIn | None = None


# Motivos de um toque no "Agora não" (os mesmos de actions.DISMISS_REASONS).
DismissReason = Literal["not_now", "wrong", "already_doing", "not_needed"]


class ProposalDecisionIn(BaseModel):
    decision: Literal["accept", "dismiss"]
    # Só no "Agora não", e opcional. Descartar de novo uma proposta já descartada só acrescenta o motivo.
    reason: DismissReason | None = None


class ActionDecisionIn(BaseModel):
    decision: Literal["accept", "dismiss"]
    reason: DismissReason | None = None


class ActionCorrectIn(BaseModel):
    """O "Corrigir" do recibo de uma anotação: o texto certo, em uma linha."""

    model_config = _STRIP

    text: str = Field(min_length=1, max_length=FACT_MAX_LENGTH)

    _text = field_validator("text")(lambda cls, v: _one_line(v))


class FeedbackIn(BaseModel):
    """"Útil / não ajudou" numa resposta da Mira."""

    value: Literal["useful", "not_useful"]


class Proposal(BaseModel):
    """Ação que o agente propõe e o dono aprova. É o formato devolvido pela IA e pelo modo demo."""

    model_config = ConfigDict(extra="ignore")

    kind: Literal["automation", "connect", "brain"]
    title: str = Field(max_length=200)
    steps: list[str] = Field(default_factory=list, max_length=8)
    description: str | None = Field(default=None, max_length=500)
    schedule: str | None = Field(default=None, max_length=200)
    channel: str | None = Field(default=None, max_length=50)
    connector_id: ConnectorId | None = None
    url: str | None = Field(default=None, max_length=500)


MAX_TURN_ACTIONS = 3
MAX_SUGGESTIONS = 3
SUGGESTION_MAX_LENGTH = 40  # uma resposta rápida cabe num botão ("Sexta, 9h"); mais que isso fica de fora


class TurnAction(BaseModel):
    """Uma ação tipada da resposta (da IA ou do modo demonstração). A leitura aqui é tolerante: campo de outro tipo
    fica de lado e tipo desconhecido é descartado por quem registra. Quem confere e executa é o código
    (app/services/business/actions.py), nunca o modelo: nível, plano, empresa e datas são decididos no servidor."""

    model_config = ConfigDict(extra="ignore")

    type: str
    layer: str | None = None
    key: str | None = None
    text: str | None = None
    match: str | None = None  # o texto atual da informação que o dono quer corrigir ou apagar
    title: str | None = None
    due_at: str | None = None  # "2026-11-14T09:00", hora de Brasília
    repeat: str | None = None
    amount_cents: int | None = None
    payee: str | None = None
    job: str | None = None
    goal: str | None = None
    screen: str | None = None
    segment: str | None = None


class TurnGap(BaseModel):
    """O que falta para a Mira fazer o que o dono pediu (integração, recurso, plano ou conhecimento), num rótulo
    genérico, sem nomes nem valores. Vira sinal de uso e, se for conhecimento com lugar, lacuna do cérebro."""

    model_config = ConfigDict(extra="ignore")

    kind: Literal["integration", "knowledge", "feature", "plan"]
    label: str
    key: str | None = None


class AgentTurn(BaseModel):
    """Resposta estruturada v2: o texto, a proposta do fluxo antigo (rotina, conexão, leitura do site), até 3 ações
    tipadas, até 3 respostas rápidas e o que falta."""

    reply: str
    proposal: Proposal | None = None
    actions: list[TurnAction] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    gap: TurnGap | None = None
    # Interno: por que a IA falhou (para o sinal de falha). Nunca vem do modelo nem vai para a tela.
    failure: str | None = Field(default=None, exclude=True)

    @field_validator("actions", mode="before")
    @classmethod
    def at_most_three_actions(cls, value: object) -> object:
        return value[:MAX_TURN_ACTIONS] if isinstance(value, list) else value

    @field_validator("suggestions", mode="before")
    @classmethod
    def short_suggestions(cls, value: object) -> object:
        if not isinstance(value, list):
            return value
        kept: list[str] = []
        for item in value:
            text = _one_line(item) if isinstance(item, str) else ""
            if text and len(text) <= SUGGESTION_MAX_LENGTH and text.casefold() not in {k.casefold() for k in kept}:
                kept.append(text)
        return kept[:MAX_SUGGESTIONS]


# ---------- sugestão de resposta para clientes ----------

class AssistMessage(BaseModel):
    model_config = _STRIP

    sender: Literal["customer", "agent", "human"] = Field(alias="from")
    text: str = Field(min_length=1, max_length=1000)


class AssistReplyIn(BaseModel):
    model_config = _STRIP

    customer_name: str = Field(alias="customerName", min_length=1, max_length=80)
    messages: list[AssistMessage] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def last_from_customer(self) -> "AssistReplyIn":
        if self.messages[-1].sender != "customer":
            raise ValueError("a última mensagem precisa ser do cliente")
        return self


# ---------- carrosséis (Criar) ----------

CAPTION_MAX = 2200  # limite de legenda do Instagram


class Slide(BaseModel):
    """Lâmina do carrossel. É o formato gravado no banco, devolvido pela IA e editado pelo dono."""

    model_config = _STRIP

    kind: SlideKind
    headline: str = Field(min_length=1, max_length=120)
    body: str = Field(default="", max_length=400)
    bullets: list[Annotated[str, Field(max_length=120)]] = Field(default_factory=list, max_length=6)
    emoji: str | None = Field(default=None, max_length=8)

    @field_validator("bullets")
    @classmethod
    def drop_blank_bullets(cls, value: list[str]) -> list[str]:
        return [item for item in value if item]

    @field_validator("emoji")
    @classmethod
    def blank_emoji_is_none(cls, value: str | None) -> str | None:
        return value or None


class CarouselIn(BaseModel):
    model_config = _STRIP

    topic: str = Field(min_length=3, max_length=300)
    goal: CarouselGoal
    slides: int = Field(default=7, ge=3, le=10)
    style: CarouselStyle = "mira"


class CarouselPatch(BaseModel):
    model_config = _STRIP

    title: str | None = Field(default=None, min_length=1, max_length=200)
    caption: str | None = Field(default=None, max_length=CAPTION_MAX)
    style: CarouselStyle | None = None
    slides: list[Slide] | None = Field(default=None, min_length=1, max_length=10)


class CarouselDraft(BaseModel):
    """Carrossel recém-escrito (pela IA ou pelo modo demonstração), antes de ser gravado."""

    model_config = _STRIP

    title: str = Field(min_length=1, max_length=200)
    caption: str = Field(max_length=CAPTION_MAX)
    slides: list[Slide]
