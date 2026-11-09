import logging
import re
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

Effort = Literal["low", "medium", "high", "xhigh", "max"]
# Transcrição de voz, trocável por variável de ambiente. Na Fase 1 só existe o Deepgram (o falso fica nos testes).
SpeechProvider = Literal["deepgram"]
PROJECT_ROOT = Path(__file__).resolve().parents[2]

logger = logging.getLogger(__name__)

# O token de verificação do webhook que vem no .env.example: com ele, qualquer um passa na verificação da Meta.
DEFAULT_WHATSAPP_VERIFY_TOKEN = "change-me"
# A Meta aposenta versões da Graph API (a v20.0 parou em 24/09/2026): envio real só da v26.0 em diante.
MIN_WHATSAPP_API_VERSION = (26, 0)
_GRAPH_API_VERSION = re.compile(r"v(\d{1,3})\.(\d{1,2})")
SESSION_COOKIE_PREFIX = "__Host-"
DEVICE_COOKIE_NAME = "mira_device"


class Settings(BaseSettings):
    app_name: str = "whatsapp-reminder-mvp"
    app_env: str = "development"
    app_debug: bool = True
    app_timezone: str = "America/Sao_Paulo"
    app_base_url: str = ""
    database_url: str = "sqlite:///./app.db"
    db_auto_create_tables: bool = False
    whatsapp_verify_token: str = "change-me"
    whatsapp_app_secret: str = ""
    whatsapp_require_signature: bool = False
    whatsapp_access_token: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_api_version: str = "v26.0"  # a v20.0 da Graph API expirou em 24/09/2026
    whatsapp_mock_mode: bool = True
    whatsapp_real_send_enabled: bool = False
    whatsapp_template_reminder_name: str = ""
    whatsapp_template_language: str = "pt_BR"
    whatsapp_customer_service_window_hours: int = 24
    whatsapp_allow_freeform_outside_window: bool = False
    outbox_sending_stale_after_minutes: int = 15
    scheduler_enabled: bool = True
    # Mira (painel web). Cada nível de IA tem modelo e esforço próprios; veja app/services/business/ai_router.py.
    anthropic_api_key: str = ""
    ai_model_fast: str = "claude-haiku-5-5"
    ai_model_reply: str = "claude-sonnet-5-5"
    ai_model_deep: str = "claude-opus-5-5"
    ai_model_creative: str = "claude-fable-5-1"
    ai_effort_fast: Effort = "low"
    ai_effort_reply: Effort = "low"
    ai_effort_deep: Effort = "medium"
    ai_effort_creative: Effort = "medium"
    session_ttl_days: int = 30
    session_cookie_name: str = "mira_session"
    # Troca de plano sem pagamento só existe fora de produção, até o checkout real entrar.
    allow_plan_switch_without_payment: bool = True
    # Build do front (Vite). Caminho relativo vale a partir da raiz do repositório; sem index.html, nada é servido.
    web_dist_dir: str = "web/dist"
    # Versão publicada (tag ou commit), gravada no uso de IA e nos sinais para comparar uma versão com a outra.
    app_release: str = ""
    # Voz do dono: o áudio vira texto e nunca é guardado. Sem a chave, o microfone não aparece.
    stt_provider: SpeechProvider = "deepgram"
    deepgram_api_key: str = ""
    deepgram_model: str = "nova-3"
    voice_max_seconds: int = 60
    voice_max_bytes: int = 3_000_000  # 3 MB
    # Arquivos guardados (notas e comprovantes). Caminho relativo vale a partir da raiz do repositório; fora do git.
    files_dir: str = "data/files"
    document_max_bytes: int = 10_000_000  # 10 MB
    document_max_pages: int = 10
    # Quem o uvicorn aceita como proxy (--forwarded-allow-ips, no Dockerfile). Lido aqui só para o aviso de produção:
    # com "*", qualquer cliente escolhe o próprio IP no X-Forwarded-For e escapa dos limites por IP.
    forwarded_allow_ips: str = "127.0.0.1"

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def agent_ai_enabled(self) -> bool:
        return bool(self.anthropic_api_key)

    @property
    def voice_enabled(self) -> bool:
        """A voz liga só com a chave do provedor de transcrição; sem ela, o painel nem mostra o microfone."""
        return self.stt_provider == "deepgram" and bool(self.deepgram_api_key)

    @property
    def files_path(self) -> Path:
        path = Path(self.files_dir)
        return path if path.is_absolute() else PROJECT_ROOT / path

    @property
    def session_cookie(self) -> str:
        """Nome do cookie de sessão. Em produção (só HTTPS) leva o prefixo __Host-: o navegador só aceita o cookie com
        Secure, Path=/ e sem Domain, então nenhum subdomínio consegue plantar ou trocar a sessão (ASVS 5.0, 3.3.1). Em
        desenvolvimento (http://localhost) fica sem o prefixo, que exige Secure: "mira_session"."""
        name = self.session_cookie_name.removeprefix(SESSION_COOKIE_PREFIX)
        return f"{SESSION_COOKIE_PREFIX}{name}" if self.is_production else name

    @property
    def device_cookie(self) -> str:
        """Nome do cookie de aparelho (app/api/deps.py), com o mesmo prefixo __Host- da sessão em produção."""
        return f"{SESSION_COOKIE_PREFIX}{DEVICE_COOKIE_NAME}" if self.is_production else DEVICE_COOKIE_NAME

    @property
    def webhook_signature_required(self) -> bool:
        """Em produção o webhook do WhatsApp sempre confere a assinatura da Meta (X-Hub-Signature-256), mesmo com
        WHATSAPP_REQUIRE_SIGNATURE=false: sem ela, qualquer um inventaria mensagens de clientes."""
        return self.whatsapp_require_signature or self.is_production

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()


def whatsapp_api_version(value: str) -> tuple[int, int] | None:
    """Converte "v26.0" em (26, 0); qualquer outra coisa (que iria parar no endereço da Meta) vira None."""
    match = _GRAPH_API_VERSION.fullmatch(value.strip())
    return (int(match[1]), int(match[2])) if match else None


def _default_verify_token(config: Settings) -> bool:
    return config.whatsapp_verify_token.strip().lower() in ("", DEFAULT_WHATSAPP_VERIFY_TOKEN)


def whatsapp_real_send_problems(config: Settings | None = None) -> list[str]:
    """Por que um envio real pelo WhatsApp não seria seguro agora (lista vazia: pode). O webhook precisa conferir a
    assinatura da Meta, com o segredo do app, e ter um token de verificação próprio; a versão da Graph API precisa
    ser uma que a Meta ainda atende. O cliente (whatsapp_service) recusa o envio enquanto houver algum problema."""
    config = config or settings
    problems = []
    version = whatsapp_api_version(config.whatsapp_api_version)
    if version is None:
        problems.append(f"WHATSAPP_API_VERSION={config.whatsapp_api_version!r} is not a Graph API version like v26.0")
    elif version < MIN_WHATSAPP_API_VERSION:
        problems.append(f"WHATSAPP_API_VERSION={config.whatsapp_api_version} is retired by Meta; use v26.0 or newer")
    if not config.webhook_signature_required:
        problems.append("WHATSAPP_REQUIRE_SIGNATURE must be true, so the webhook checks the Meta signature")
    if not config.whatsapp_app_secret:
        problems.append("WHATSAPP_APP_SECRET is empty, so the webhook signature cannot be checked")
    if _default_verify_token(config):
        problems.append("WHATSAPP_VERIFY_TOKEN is empty or the default 'change-me'")
    return problems


def production_warnings(config: Settings | None = None) -> list[str]:
    """O que ainda não está pronto para produção. Na Fase 1 vira só aviso no log: a recusa do SQLite entra com o
    Postgres, na Fase 2, e o envio real inseguro pelo WhatsApp já é recusado pelo próprio cliente."""
    config = config or settings
    if not config.is_production:
        return []
    warnings = []
    if config.database_url.startswith("sqlite"):
        warnings.append("DATABASE_URL uses SQLite; move to a managed PostgreSQL with backups before real customers")
    if not config.whatsapp_require_signature:
        warnings.append("WHATSAPP_REQUIRE_SIGNATURE=false is ignored: the webhook always checks the Meta signature")
    if _default_verify_token(config):
        warnings.append("WHATSAPP_VERIFY_TOKEN is empty or the default 'change-me'; set a long random value")
    if "*" in config.forwarded_allow_ips:
        warnings.append(
            "FORWARDED_ALLOW_IPS contains '*': any client can pick its own IP in X-Forwarded-For and skip the per-IP "
            "login limits; set it to the reverse proxy's IP"
        )
    if not config.whatsapp_mock_mode:
        warnings.extend(f"real WhatsApp sends will be refused: {problem}" for problem in whatsapp_real_send_problems(config))
    return warnings


def log_production_warnings(config: Settings | None = None) -> list[str]:
    found = production_warnings(config)
    for message in found:
        logger.warning("production check: %s", message)
    return found
