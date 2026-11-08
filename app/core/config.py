from pydantic_settings import BaseSettings, SettingsConfigDict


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
    whatsapp_api_version: str = "v20.0"
    whatsapp_mock_mode: bool = True
    whatsapp_real_send_enabled: bool = False
    whatsapp_template_reminder_name: str = ""
    whatsapp_template_language: str = "pt_BR"
    whatsapp_customer_service_window_hours: int = 24
    whatsapp_allow_freeform_outside_window: bool = False
    outbox_sending_stale_after_minutes: int = 15
    scheduler_enabled: bool = True
    # Agente da empresa (painel web)
    anthropic_api_key: str = ""
    agent_model: str = "claude-opus-5-5"
    agent_effort: str = "medium"
    session_ttl_days: int = 30
    session_cookie_name: str = "nexo_session"
    # Troca de plano sem pagamento só existe fora de produção, até o checkout real entrar.
    allow_plan_switch_without_payment: bool = True

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def agent_ai_enabled(self) -> bool:
        return bool(self.anthropic_api_key)

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
