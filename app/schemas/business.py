import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Layer = Literal["identity", "channels", "customers", "finance", "routines"]
ConnectorId = Literal["site", "google_maps", "whatsapp", "payments", "gmail", "instagram"]
Permission = Literal["read", "suggest", "approve", "auto"]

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
    plan: Literal["free", "pro"]


class SiteIn(BaseModel):
    url: str = Field(min_length=4, max_length=500)


class ConnectionIn(BaseModel):
    connected: bool
    permission: Permission


class AutomationPatch(BaseModel):
    active: bool


class TextIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class ProposalDecisionIn(BaseModel):
    decision: Literal["accept", "dismiss"]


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


class AgentTurn(BaseModel):
    reply: str
    proposal: Proposal | None = None
