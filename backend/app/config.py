"""Configuración privada del proceso."""

from typing import Literal
from urllib.parse import urlsplit

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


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

    @model_validator(mode="after")
    def validate_environment(self):
        site = urlsplit(self.frontend_url)
        origins = self.cors_origins.split(",")
        if (
            not site.hostname
            or site.query
            or site.fragment
            or not site.path.endswith("/")
            or f"{site.scheme}://{site.netloc}" not in origins
        ):
            raise ValueError("FRONTEND_URL requiere barra final y origen autorizado")
        for origin in origins:
            parsed = urlsplit(origin)
            if (
                not parsed.hostname
                or parsed.username
                or "*" in origin
                or origin != f"{parsed.scheme}://{parsed.netloc}"
                or parsed.scheme
                not in (
                    ["https"] if self.app_env == "production" else ["http", "https"]
                )
            ):
                raise ValueError("Origen CORS inválido")
        if self.app_env == "production":
            db = make_url(self.database_url)
            if (
                self.mail_provider != "resend"
                or not self.mail_api_key.strip()
                or "@" not in self.mail_from
                or self.mail_from.lower().endswith(".test")
                or db.drivername != "postgresql+psycopg"
                or db.query.get("sslmode") != "verify-full"
                or not db.query.get("sslrootcert")
            ):
                raise ValueError("Configuración de producción incompleta")
        return self


settings = Settings()
