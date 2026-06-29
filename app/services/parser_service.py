import re
from datetime import date, datetime, time, timedelta

from app.core.config import settings
from app.schemas.reminder import ParsedReminder
from app.utils.datetime_utils import ensure_timezone, next_weekday_date, now_local
from app.utils.text_utils import normalize_text


class ParserService:
    SELECTION_BY_NUMBER_PATTERNS = (
        r"^(\d+)$",
        r"^o\s+(\d+)$",
        r"^numero\s+(\d+)$",
        r"^n[úu]mero\s+(\d+)$",
    )
    CANCEL_BY_NUMBER_PATTERNS = (
        r"^cancela(?:r)?\s+(?:o\s+)?(\d+)$",
        r"^apaga\s+(?:o\s+)?(\d+)$",
        r"^remove\s+(?:o\s+)?(\d+)$",
        r"^excluir\s+(?:o\s+)?(\d+)$",
    )
    CANCEL_BY_QUERY_PATTERNS = (
        r"^cancela(?:r)?\s+(?:o|a)?\s*(?:lembrete\s+)?(?:do|da|de)?\s*(.+)$",
        r"^apaga\s+(?:o|a)?\s*(?:lembrete\s+)?(?:do|da|de)?\s*(.+)$",
        r"^remove\s+(?:o|a)?\s*(?:lembrete\s+)?(?:do|da|de)?\s*(.+)$",
        r"^excluir\s+(?:o|a)?\s*(?:lembrete\s+)?(?:do|da|de)?\s*(.+)$",
        r"^nao precisa mais me lembrar\s+(?:do|da|de)\s+(.+)$",
    )
    LIST_REMINDER_TERMS = (
        "quais sao meus lembretes",
        "meus lembretes",
        "me mostra meus lembretes",
        "listar lembretes",
        "tenho algum lembrete",
        "o que tenho marcado",
        "o que eu tenho marcado",
        "me mostra o que tenho marcado",
        "ver meus lembretes",
    )
    STRONG_NEW_REMINDER_PREFIXES = (
        "me lembre",
        "me lembra",
        "me avise",
        "me avisa",
        "cria um lembrete",
        "novo lembrete",
    )
    RELATIVE_WORD_NUMBERS = {
        "um": 1,
        "uma": 1,
        "dois": 2,
        "duas": 2,
    }
    ORDINAL_SELECTION_WORDS = {
        "primeiro": 1,
        "segundo": 2,
        "terceiro": 3,
        "quarto": 4,
        "quinto": 5,
    }

    WEEKDAYS = {
        "segunda": 0,
        "segunda-feira": 0,
        "terca": 1,
        "terça": 1,
        "quarta": 2,
        "quinta": 3,
        "sexta": 4,
        "sabado": 5,
        "sábado": 5,
        "domingo": 6,
    }

    def __init__(self) -> None:
        self.now_provider = lambda: now_local(settings.app_timezone)

    def parse(self, message: str) -> ParsedReminder:
        original_text = message.strip()
        text = normalize_text(original_text)
        current = self.now_provider()

        if self.is_list_reminders_intent(text):
            return ParsedReminder(intent="list_reminders", confidence=0.95)

        cancel_index = self.extract_cancel_index(text)
        if cancel_index is not None:
            return ParsedReminder(intent="cancel_reminder", cancel_index=cancel_index, confidence=0.95)

        cancel_query = self.extract_cancel_query(text)
        if cancel_query is not None:
            return ParsedReminder(intent="cancel_reminder", cancel_query=cancel_query, confidence=0.95)

        description = self.extract_description(original_text)
        relative_datetime = self.extract_relative_datetime(text, current)
        date_part = self.extract_date_part(text, current)
        time_part = self.extract_time_part(text)

        if not description:
            return ParsedReminder(
                intent="create_reminder",
                needs_clarification=True,
                clarification_question="Claro. O que você quer que eu te lembre?",
                confidence=0.4,
            )

        if relative_datetime is not None:
            return ParsedReminder(
                intent="create_reminder",
                description=description,
                remind_at=relative_datetime,
                confidence=0.88,
                pending_date=relative_datetime.date(),
                pending_time=relative_datetime.strftime("%H:%M"),
            )

        if date_part and time_part:
            remind_at = self.combine_date_and_time(date_part, time_part, current)
            return ParsedReminder(
                intent="create_reminder",
                description=description,
                remind_at=remind_at,
                confidence=0.88,
                pending_date=date_part,
                pending_time=time_part.strftime("%H:%M"),
            )

        if date_part and not time_part:
            question = (
                "Claro. Em qual dia e horário da semana que vem você quer esse lembrete?"
                if self.has_ambiguous_week_hint(text)
                else "Claro. Qual horário você quer que eu te lembre?"
            )
            return ParsedReminder(
                intent="create_reminder",
                description=description,
                needs_clarification=True,
                clarification_question=question,
                confidence=0.55,
                missing_fields=["time"],
                pending_date=date_part,
            )

        if time_part and not date_part:
            return ParsedReminder(
                intent="create_reminder",
                description=description,
                needs_clarification=True,
                clarification_question="Claro. Para qual dia devo marcar esse lembrete?",
                confidence=0.55,
                missing_fields=["date"],
                pending_time=time_part.strftime("%H:%M"),
            )

        question = (
            "Claro. Em qual dia e horário da semana que vem você quer esse lembrete?"
            if self.has_ambiguous_week_hint(text)
            else "Claro. Qual dia e horário você quer que eu te lembre?"
        )
        return ParsedReminder(
            intent="create_reminder",
            description=description,
            needs_clarification=True,
            clarification_question=question,
            confidence=0.55,
            missing_fields=["date", "time"],
        )

    def extract_description(self, text: str) -> str | None:
        cleaned = re.sub(
            r"\b(me lembre|me lembra|me avise|me avisa|tenho)\b",
            "",
            text,
            flags=re.IGNORECASE,
        ).strip(" .")
        cleaned = re.sub(
            r"\b(amanh[ãa]|hoje|semana que vem|dia\s+\d{1,2}|segunda(?:-feira)?(?:\s+que\s+vem)?|ter[cç]a(?:\s+que\s+vem)?|quarta(?:\s+que\s+vem)?|quinta(?:\s+que\s+vem)?|sexta(?:\s+que\s+vem)?|s[áa]bado(?:\s+que\s+vem)?|domingo(?:\s+que\s+vem)?)\b",
            "",
            cleaned,
            flags=re.IGNORECASE,
        )
        cleaned = re.sub(
            r"\b(cedo|de manh[ãa]|à noite|a noite|de noite|daqui\s+(?:a\s+)?(?:uma|um|duas|dois|\d+)\s+horas?|daqui\s+(?:a\s+)?\d+\s+minutos?)\b",
            "",
            cleaned,
            flags=re.IGNORECASE,
        )
        cleaned = re.sub(r"\b(às|as|a)\s*\d{1,2}(?:[:h]\d{2})?\s*h?", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s+", " ", cleaned).strip(" .:-")
        if normalize_text(cleaned).startswith("de "):
            cleaned = cleaned[3:]
        return cleaned or None

    def extract_relative_datetime(self, text: str, current: datetime | None = None) -> datetime | None:
        reference = current or self.now_provider()
        hour_match = re.search(
            r"\bdaqui\s+(?:a\s+)?(\d+|uma|um|duas|dois)\s+horas?\b",
            text,
            flags=re.IGNORECASE,
        )
        if hour_match:
            value = self._parse_relative_number(hour_match.group(1))
            if value is not None:
                return reference + timedelta(hours=value)

        minute_match = re.search(
            r"\bdaqui\s+(?:a\s+)?(\d+)\s+minutos?\b",
            text,
            flags=re.IGNORECASE,
        )
        if minute_match:
            return reference + timedelta(minutes=int(minute_match.group(1)))

        return None

    def extract_date_part(self, text: str, current: datetime | None = None) -> date | None:
        reference = current or self.now_provider()
        if self.has_ambiguous_week_hint(text):
            return None
        if self.has_next_week_hint(text):
            for name, weekday in self.WEEKDAYS.items():
                if name in text:
                    return next_weekday_date(reference.date(), weekday, include_today=False)
        if "amanha" in text:
            return (reference + timedelta(days=1)).date()
        if "hoje" in text:
            return reference.date()

        day_match = re.search(r"dia\s+(\d{1,2})", text)
        if day_match:
            day = int(day_match.group(1))
            month = reference.month
            year = reference.year
            if day < reference.day:
                month = month + 1 if month < 12 else 1
                year = year + 1 if month == 1 else year
            try:
                return reference.replace(year=year, month=month, day=day).date()
            except ValueError:
                return None

        for name, weekday in self.WEEKDAYS.items():
            if name in text:
                return next_weekday_date(reference.date(), weekday)

        return None

    def extract_time_part(self, text: str) -> time | None:
        explicit_time = re.search(r"\b(?:as|a)\s*(\d{1,2})(?:[:h](\d{2}))?\s*h?\b", text)
        if explicit_time:
            return time(hour=int(explicit_time.group(1)), minute=int(explicit_time.group(2) or 0))

        shorthand_time = re.search(r"\b(\d{1,2})h(?:(\d{2}))?\b", text)
        if shorthand_time:
            return time(hour=int(shorthand_time.group(1)), minute=int(shorthand_time.group(2) or 0))

        if self.has_morning_hint(text):
            return time(hour=8, minute=0)
        if self.has_night_hint(text):
            return time(hour=19, minute=0)
        return None

    def combine_date_and_time(
        self,
        target_date: date,
        target_time: time,
        current: datetime | None = None,
    ) -> datetime:
        reference = current or self.now_provider()
        combined = datetime.combine(target_date, target_time)
        localized = ensure_timezone(combined, settings.app_timezone)
        if target_date == reference.date() and localized <= reference:
            localized = localized + timedelta(days=7)
        return localized

    def has_date_hint(self, text: str) -> bool:
        return any(
            token in text
            for token in [
                "hoje",
                "amanha",
                "segunda",
                "terca",
                "quarta",
                "quinta",
                "sexta",
                "sabado",
                "domingo",
                "dia ",
                "semana que vem",
            ]
        )

    def has_ambiguous_week_hint(self, text: str) -> bool:
        return "semana que vem" in text and not any(name in text for name in self.WEEKDAYS)

    def has_morning_hint(self, text: str) -> bool:
        return "cedo" in text or "de manha" in text

    def has_night_hint(self, text: str) -> bool:
        return "a noite" in text or "de noite" in text

    def has_next_week_hint(self, text: str) -> bool:
        return "que vem" in text and any(name in text for name in self.WEEKDAYS)

    def has_strong_new_reminder_intent(self, text: str) -> bool:
        normalized = normalize_text(text).strip()
        return any(normalized.startswith(prefix) for prefix in self.STRONG_NEW_REMINDER_PREFIXES)

    def is_list_reminders_intent(self, text: str) -> bool:
        normalized = normalize_text(text).strip()
        return any(term in normalized for term in self.LIST_REMINDER_TERMS)

    def extract_cancel_index(self, text: str) -> int | None:
        normalized = normalize_text(text).strip()
        for pattern in self.CANCEL_BY_NUMBER_PATTERNS:
            match = re.match(pattern, normalized)
            if match:
                return int(match.group(1))
        return None

    def extract_cancel_query(self, text: str) -> str | None:
        normalized = normalize_text(text).strip(" .?!")
        for pattern in self.CANCEL_BY_QUERY_PATTERNS:
            match = re.match(pattern, normalized)
            if not match:
                continue
            query = self._sanitize_cancel_query(match.group(1))
            if query:
                return query
        return None

    def _sanitize_cancel_query(self, query: str) -> str | None:
        cleaned = normalize_text(query).strip(" .?!")
        cleaned = re.sub(r"^(o|a|os|as)\s+", "", cleaned)
        cleaned = re.sub(r"^(lembrete)\s+", "", cleaned)
        cleaned = re.sub(r"^(do|da|de)\s+", "", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip(" .:-")
        return cleaned or None

    def extract_selection_index(self, text: str) -> int | None:
        normalized = normalize_text(text).strip(" .?!")
        if normalized in self.ORDINAL_SELECTION_WORDS:
            return self.ORDINAL_SELECTION_WORDS[normalized]
        for pattern in self.SELECTION_BY_NUMBER_PATTERNS:
            match = re.match(pattern, normalized)
            if match:
                return int(match.group(1))
        return None

    def _parse_relative_number(self, raw_value: str) -> int | None:
        if raw_value.isdigit():
            return int(raw_value)
        return self.RELATIVE_WORD_NUMBERS.get(raw_value)


parser_service = ParserService()
