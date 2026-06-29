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

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
