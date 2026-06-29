from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

UTC = ZoneInfo("UTC")


def now_utc() -> datetime:
    return datetime.now(tz=UTC)


def now_local(timezone_name: str) -> datetime:
    return datetime.now(tz=ZoneInfo(timezone_name))


def ensure_timezone(value: datetime, timezone_name: str) -> datetime:
    if value.tzinfo is not None:
        return value.astimezone(ZoneInfo(timezone_name))
    return value.replace(tzinfo=ZoneInfo(timezone_name))


def to_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def next_weekday_date(base_date: date, weekday: int, include_today: bool = True) -> date:
    days_ahead = weekday - base_date.weekday()
    if days_ahead < 0 or (days_ahead == 0 and not include_today):
        days_ahead += 7
    return base_date + timedelta(days=days_ahead)


def format_datetime_br(value: datetime, timezone_name: str) -> str:
    localized = ensure_timezone(to_utc(value), timezone_name)
    return localized.strftime("%d/%m/%Y às %H:%M")
