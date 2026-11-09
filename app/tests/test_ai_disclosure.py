"""A Mira nunca se passa por pessoa: as instruções que falam com clientes precisam assumir que ela é uma IA."""

import re

from app.services.business import assist, claude_agent

HIDE_AI = re.compile(
    r"n[aã]o (diga|revele|mencione|conte)[^.\n]*\b(IA|intelig[eê]ncia artificial|rob[oô])\b"
    r"|finja ser (uma )?pessoa|como se fosse (uma )?pessoa",
    re.IGNORECASE,
)


def _customer_facing_prompts() -> dict[str, str]:
    return {"assist.REPLY_SYSTEM": assist.REPLY_SYSTEM}


def _all_prompts() -> dict[str, str]:
    prompts = _customer_facing_prompts()
    for name in dir(claude_agent):
        value = getattr(claude_agent, name)
        if name.endswith("_SYSTEM") and isinstance(value, str):
            prompts[f"claude_agent.{name}"] = value
    return prompts


def test_no_prompt_tells_mira_to_hide_that_it_is_an_ai():
    offenders = [name for name, text in _all_prompts().items() if HIDE_AI.search(text)]
    assert offenders == []


def test_customer_reply_prompt_discloses_ai_and_never_claims_to_be_human():
    text = assist.REPLY_SYSTEM
    assert "assistente virtual" in text
    assert "(uma IA)" in text
    assert "Nunca diga nem dê a entender que é uma pessoa" in text
