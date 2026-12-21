"""Configuración privada del proceso."""

from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", hide_input_in_errors=True
    )
    app_env: Literal["production", "development"]
    database_url: str
    frontend_url: str
    cors_origins: str
    mail_provider: Literal["mailpit", "resend"]
    mail_from: str
    mail_api_key: str = ""
    smtp_host: str = "localhost"
    smtp_port: int = 1025


settings = Settings()
if settings.app_env == "production" and (
    settings.mail_provider != "resend"
    or not settings.mail_api_key
    or not settings.frontend_url.startswith("https://")
    or not settings.cors_origins.startswith("https://")
    or not settings.mail_from
    or settings.mail_from.endswith(".test")
    or "sslmode=verify-full" not in settings.database_url
):
    raise RuntimeError("Configuración de producción incompleta")
