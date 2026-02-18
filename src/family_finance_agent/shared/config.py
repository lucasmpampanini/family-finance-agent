from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    telegram_bot_token: str = Field(alias="TELEGRAM_BOT_TOKEN")
    telegram_allowed_chat_ids: str = Field(default="", alias="TELEGRAM_ALLOWED_CHAT_IDS")

    llm_provider: str = Field(default="openrouter", alias="LLM_PROVIDER")
    agno_model: str = Field(default="openai/gpt-4.1-mini", alias="AGNO_MODEL")
    agno_temperature: float = Field(default=0.1, alias="AGNO_TEMPERATURE")
    agno_max_tokens: int = Field(default=1024, alias="AGNO_MAX_TOKENS")
    agno_timeout_seconds: float = Field(default=45.0, alias="AGNO_TIMEOUT_SECONDS")

    openrouter_api_key: str = Field(default="", alias="OPENROUTER_API_KEY")
    openrouter_base_url: str = Field(
        default="https://openrouter.ai/api/v1",
        alias="OPENROUTER_BASE_URL",
    )
    openrouter_http_referer: str = Field(default="", alias="OPENROUTER_HTTP_REFERER")
    openrouter_app_name: str = Field(default="family-finance-agent", alias="OPENROUTER_APP_NAME")

    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_base_url: str = Field(default="", alias="OPENAI_BASE_URL")

    finance_api_base_url: str = Field(alias="FINANCE_API_BASE_URL")
    finance_api_email: str = Field(alias="FINANCE_API_EMAIL")
    finance_api_password: str = Field(alias="FINANCE_API_PASSWORD")
    finance_api_timeout_seconds: float = Field(default=15.0, alias="FINANCE_API_TIMEOUT_SECONDS")
    display_timezone: str = Field(default="America/Sao_Paulo", alias="DISPLAY_TIMEZONE")

    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    audit_log_file: str = Field(default="logs/audit.log", alias="AUDIT_LOG_FILE")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def allowed_chat_ids(self) -> set[int]:
        if not self.telegram_allowed_chat_ids.strip():
            return set()

        allowed: set[int] = set()
        for raw in self.telegram_allowed_chat_ids.split(","):
            item = raw.strip()
            if not item:
                continue
            allowed.add(int(item))
        return allowed
