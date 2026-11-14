import logging
import os
import re
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

Effort = Literal["low", "medium", "high", "xhigh", "max"]
# Duração das marcas de cache: "5m" (padrão da API) ou "1h" (2× para gravar; vale quando o mesmo prefixo volta mais de
# ~0,55 vez por hora). Vazio no conselheiro: sem cache.
CacheTTL = Literal["5m", "1h"]
AdvisorCacheTTL = Literal["", "5m", "1h"]
# Transcrição de voz, trocável por variável de ambiente. Na Fase 1 só existe o Deepgram (o falso fica nos testes).
SpeechProvider = Literal["deepgram"]
MICRO_USD = 1_000_000
# A Rede Mira nunca mostra uma contagem com menos de 5 empresas, nem se o ambiente pedir menos.
MIN_NETWORK_WORKSPACES = 5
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
    # O robô de lembretes da primeira versão manda pelo mesmo número da Meta sem a aprovação do dono: desligado, o
    # trabalho 'due-reminders' nem entra no agendador (app/services/scheduler_service.py).
    legacy_reminder_bot_enabled: bool = False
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

    # ---------- A IA que evolui (docs/MIRA_IA_EVOLUCAO.md) ----------
    # Tudo que gasta IA sem ninguém esperando começa DESLIGADO, em qualquer ambiente; produção só liga com o ok do Luiz.
    # Chave mestra de qualquer IA em segundo plano: lotes (Batch API), tarefas agendadas e novas tentativas.
    ai_background_enabled: bool = False
    # Chave de outra área de trabalho da Anthropic, com limite de gasto baixo, só para os lotes. Vazia: a principal.
    # Sem ANTHROPIC_API_KEY, nenhuma IA roda (nem esta).
    anthropic_background_api_key: str = ""
    # Orçamento do mês da conta inteira da Anthropic (todas as empresas e scripts), em US$, no mês de São Paulo.
    # 80%: aviso; 100%: para o segundo plano, as avaliações e a IA do Grátis; 120%: para tudo.
    # 0 (o padrão, até o Luiz decidir o valor): sem níveis; quem espera nunca é barrado pelo orçamento, e o segundo
    # plano e as avaliações não rodam.
    ai_monthly_budget_usd: float = 0.0
    ai_budget_warn_percent: int = 80
    ai_budget_soft_stop_percent: int = 100
    ai_budget_hard_stop_percent: int = 120
    # A lua do mês de cada empresa (app/services/business/spend.py): o uso de IA dela contra o que o plano inclui.
    # false (só em emergência, se uma conta errada encher luas de mentira) mede e mostra a lua, mas nunca pausa nem
    # troca de modelo. Com false, o estado que a tela recebe para em "warning" (perto do limite) e a porcentagem para
    # em 99: como nada está pausado, a tela nunca diz "mês cheio", "modo econômico" nem "pausado", nada fica na lista de
    # pausados, a reserva do modo econômico vem vazia e o aviso do Início continua sendo o de 80% (decisão de
    # 12/11/2026). O valor de verdade continua no relatório de custo (scripts/cost_report.py).
    usage_meter_enforced: bool = True
    # Teto diário de IA em segundo plano por empresa, conforme o plano (a empresa pode ter um teto próprio).
    ai_background_daily_cap_usd_free: float = 0.02
    ai_background_daily_cap_usd_pro: float = 0.25
    ai_background_daily_cap_usd_studio: float = 0.40
    # De quanto em quanto tempo os lotes enviados são consultados.
    ai_batch_poll_minutes: int = 5
    # Cache das camadas iguais para todas as empresas (instruções fixas e roteiro do ramo). "5m" volta ao de antes.
    ai_cache_shared_ttl: CacheTTL = "1h"
    # Tarefas em que a foto da empresa também fica 1 hora no cache (separadas por vírgula).
    ai_cache_company_1h_tasks: str = "customer_reply"
    # Conselheiro (ferramenta "advisor"): desligado. Só as variantes do estudo pago (avaliações) ligam, por tarefa.
    ai_advisor_tasks: str = ""
    ai_advisor_model: str = "claude-sonnet-5-5"
    ai_advisor_max_uses: int = 1
    ai_advisor_max_tokens: int = 1024  # o mínimo que a API aceita
    ai_advisor_cache_ttl: AdvisorCacheTTL = ""
    # Resposta a cliente: Haiku primeiro e Sonnet quando o Haiku não tem certeza (desligar só nas variantes do estudo).
    ai_customer_reply_cascade: bool = True
    # Aprendizado. A chave mestra vale também para o que não gasta IA (regras da noite, resumo da semana, contagens).
    mira_learning_enabled: bool = False
    mira_sleep_enabled: bool = False  # "Sono da Mira": arrumar o Cérebro de cada empresa à noite
    mira_weekly_summary_enabled: bool = False  # aviso "Sua semana com a Luvela" (sem IA)
    mira_sleep_workspace_allowlist: str = ""  # piloto: ids de empresas separados por vírgula (vazio: todas)
    mira_sleep_max_items_per_night: int = 500
    mira_sleep_max_cost_usd_per_night: float = 2.0
    # Rede Mira: só depois do parecer do advogado (teste de legítimo interesse e Política publicada).
    mira_network_enabled: bool = False
    mira_network_min_workspaces: int = MIN_NETWORK_WORKSPACES
    mira_network_max_cost_usd_per_week: float = 1.0

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def agent_ai_enabled(self) -> bool:
        return bool(self.anthropic_api_key)

    @property
    def background_api_key(self) -> str:
        """A chave dos lotes e de outras chamadas em segundo plano: a própria (ANTHROPIC_BACKGROUND_API_KEY) ou a
        principal. Sem a principal, nenhuma: apagar ANTHROPIC_API_KEY desliga toda a IA."""
        if not self.anthropic_api_key:
            return ""
        return self.anthropic_background_api_key or self.anthropic_api_key

    @property
    def background_key_slot(self) -> str:
        """Qual chave os lotes usam ("background" ou "main"): o lote só existe na área de trabalho que o criou."""
        return "background" if self.anthropic_api_key and self.anthropic_background_api_key else "main"

    @property
    def ai_background_active(self) -> bool:
        """IA em segundo plano pode gastar agora? (O orçamento do mês e o teto diário se conferem à parte.)"""
        return self.ai_background_enabled and bool(self.background_api_key)

    @property
    def ai_monthly_budget_micro_usd(self) -> int:
        return usd_to_micro(self.ai_monthly_budget_usd)

    @property
    def ai_advisor_task_set(self) -> frozenset[str]:
        return _names(self.ai_advisor_tasks)

    @property
    def ai_cache_company_1h_task_set(self) -> frozenset[str]:
        return _names(self.ai_cache_company_1h_tasks)

    @property
    def mira_sleep_allowlist(self) -> frozenset[int]:
        """Empresas do piloto do Sono da Mira (vazio: todas). Um valor que não é número é ignorado."""
        return frozenset(int(item) for item in _names(self.mira_sleep_workspace_allowlist) if item.isdigit())

    @property
    def network_min_workspaces(self) -> int:
        """O mínimo de empresas por contagem da Rede Mira: nunca abaixo de 5."""
        return max(MIN_NETWORK_WORKSPACES, self.mira_network_min_workspaces)

    def background_daily_cap_micro_usd(self, plan: str | None) -> int:
        """O teto diário de IA em segundo plano de uma empresa do plano (sem plano conhecido, o do Grátis)."""
        caps = {
            "free": self.ai_background_daily_cap_usd_free,
            "pro": self.ai_background_daily_cap_usd_pro,
            "studio": self.ai_background_daily_cap_usd_studio,
        }
        return usd_to_micro(caps.get(plan or "free", self.ai_background_daily_cap_usd_free))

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

    @property
    def whatsapp_signature_enforced(self) -> bool:
        """O webhook multiempresa (/webhooks/whatsapp) confere a assinatura da Meta sempre que o segredo do app está
        configurado, e sempre em produção (aí, sem o segredo, recusa tudo)."""
        return bool(self.whatsapp_app_secret) or self.webhook_signature_required

    # MIRA_ENV_FILE troca o arquivo de configuração; vazio, não lê arquivo nenhum (os testes fazem isso no conftest,
    # para nunca herdar as chaves reais e os interruptores ligados no .env do computador).
    model_config = SettingsConfigDict(
        env_file=os.environ.get("MIRA_ENV_FILE", ".env") or None, env_file_encoding="utf-8", extra="ignore"
    )


def usd_to_micro(value: float) -> int:
    """Dólares (do ambiente) em micro-dólares inteiros; negativo vira zero."""
    return max(0, round(value * MICRO_USD))


def _names(raw: str) -> frozenset[str]:
    return frozenset(item.strip() for item in raw.split(",") if item.strip())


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
    if config.ai_monthly_budget_micro_usd <= 0:
        warnings.append(
            "AI_MONTHLY_BUDGET_USD is not set: no monthly brake for owner chat and customer replies, and background AI "
            "and evals stay off until it has a value"
        )
    if not config.usage_meter_enforced:
        warnings.append(
            "USAGE_METER_ENFORCED=false: each company's monthly usage is measured and shown, but never pauses nor "
            "switches to the economy model; turn it back on once the counters are checked"
        )
    if config.ai_background_enabled and not config.anthropic_background_api_key:
        warnings.append(
            "AI_BACKGROUND_ENABLED=true uses the main ANTHROPIC_API_KEY; set ANTHROPIC_BACKGROUND_API_KEY from a "
            "separate Anthropic workspace with a low spend limit"
        )
    if config.ai_advisor_tasks.strip():
        warnings.append("AI_ADVISOR_TASKS is set: the advisor is for the approved eval variants only, not for customers")
    return warnings


def log_production_warnings(config: Settings | None = None) -> list[str]:
    found = production_warnings(config)
    for message in found:
        logger.warning("production check: %s", message)
    return found
