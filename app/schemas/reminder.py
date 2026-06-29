from datetime import date, datetime

from pydantic import BaseModel, Field


class ParsedReminder(BaseModel):
    intent: str = "unknown"
    description: str | None = None
    cancel_index: int | None = None
    cancel_query: str | None = None
    remind_at: datetime | None = None
    needs_clarification: bool = False
    clarification_question: str | None = None
    confidence: float = 0.0
    missing_fields: list[str] = Field(default_factory=list)
    pending_date: date | None = None
    pending_time: str | None = None


class ReminderCreate(BaseModel):
    user_id: int
    description: str
    remind_at: datetime
    source_type: str = "text"
    original_message: str | None = None
    title: str | None = None


class PendingReminderCreate(BaseModel):
    user_id: int
    description: str
    remind_at: datetime | None = None
    source_type: str = "text"
    original_message: str | None = None
    title: str | None = None
    state: str = "awaiting_confirmation"
    pending_date: date | None = None
    pending_time: str | None = None
