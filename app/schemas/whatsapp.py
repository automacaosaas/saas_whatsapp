from typing import Any

from pydantic import BaseModel, Field


class IncomingTextMessage(BaseModel):
    id: str | None = None
    from_: str | None = Field(default=None, alias="from")
    type: str | None = None
    text: dict[str, Any] | None = None


class WebhookPayload(BaseModel):
    object: str | None = None
    entry: list[dict[str, Any]] = Field(default_factory=list)
