import logging
import re

_DIGITS = re.compile(r"[0-9]")


def configure_logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


def mask_phone(value: object) -> str:
    """Telefone (ou id do WhatsApp, que é o próprio número) para os logs: só os 4 últimos dígitos, como "***1234".
    Com menos de 8 dígitos não dá para saber o que é, e nada do original aparece: "***"."""
    digits = _DIGITS.findall(str(value or ""))
    return f"***{''.join(digits[-4:])}" if len(digits) >= 8 else "***"
