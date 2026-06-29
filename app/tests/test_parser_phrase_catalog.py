import json
from pathlib import Path

import pytest

from app.services.parser_service import parser_service


def _load_supported_cases() -> list[dict]:
    fixture_path = Path(__file__).parent / "fixtures" / "reminder_phrases.json"
    cases = json.loads(fixture_path.read_text(encoding="utf-8"))
    return [case for case in cases if case["supported_now"] is True]


@pytest.mark.parametrize("case", _load_supported_cases(), ids=lambda case: case["id"])
def test_parser_supported_phrase_catalog(case: dict):
    parsed = parser_service.parse(case["input"])

    assert parsed.intent == case["expected_intent"]
    assert parsed.needs_clarification is case["expected_needs_clarification"]
    if case["expected_needs_clarification"] is False:
        assert parsed.remind_at is not None

    expected_description_contains = case.get("expected_description_contains")
    if expected_description_contains:
        assert parsed.description is not None
        assert expected_description_contains.lower() in parsed.description.lower()
