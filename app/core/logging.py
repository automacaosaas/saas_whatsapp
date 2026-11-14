import logging
import re

_DIGITS = re.compile(r"[0-9]")

# Os loggers que escrevem em INFO o endereço inteiro de cada pedido HTTP que o app faz: "httpx" (o httpx, usado pelo
# cliente da Meta e pelo Deepgram) e "httpx2" (o httpx2, usado pelo SDK da Anthropic e pelo TestClient do Starlette).
# O endereço da mídia da Meta leva uma assinatura (hash=...) que basta para baixar o áudio do cliente.
REQUEST_URL_LOGGERS = ("httpx", "httpx2")
# As rotas de webhook recebem o token de verificação da Meta na query (hub.verify_token=...).
WEBHOOK_PATH_PREFIX = "/webhook"
_ACCESS_PATH_ARG = 2  # uvicorn: (cliente, método, caminho com query, versão do HTTP, status)


class HideWebhookQuery(logging.Filter):
    """No registro de acessos do uvicorn, tira a query das rotas /webhook... (a verificação da Meta manda o token
    nela); o resto do registro fica como era."""

    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and len(args) > _ACCESS_PATH_ARG:
            path = args[_ACCESS_PATH_ARG]
            if isinstance(path, str) and path.startswith(WEBHOOK_PATH_PREFIX) and "?" in path:
                record.args = (*args[:_ACCESS_PATH_ARG], path.split("?", 1)[0], *args[_ACCESS_PATH_ARG + 1 :])
        return True


def configure_logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    for name in REQUEST_URL_LOGGERS:
        # Só avisos e erros: a linha "HTTP Request: GET https://..." de cada pedido não vai mais para o log.
        logging.getLogger(name).setLevel(logging.WARNING)
    access = logging.getLogger("uvicorn.access")
    if not any(isinstance(existing, HideWebhookQuery) for existing in access.filters):
        access.addFilter(HideWebhookQuery())


def mask_phone(value: object) -> str:
    """Telefone (ou id do WhatsApp, que é o próprio número) para os logs: só os 4 últimos dígitos, como "***1234".
    Com menos de 8 dígitos não dá para saber o que é, e nada do original aparece: "***"."""
    digits = _DIGITS.findall(str(value or ""))
    return f"***{''.join(digits[-4:])}" if len(digits) >= 8 else "***"
