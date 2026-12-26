from pathlib import Path

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[2]
MIN_SESSION_SECRET_BYTES = 32


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        # Startup errors must never print secret values.
        hide_input_in_errors=True,
    )

    database_url: str
    app_env: str = "development"
    anthropic_api_key: str | None = None

    google_client_id: str
    google_client_secret: SecretStr
    google_redirect_uri: str
    session_secret: SecretStr
    allowed_emails: str
    frontend_url: str

    @field_validator("session_secret")
    @classmethod
    def session_secret_is_long_enough(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value().encode()) < MIN_SESSION_SECRET_BYTES:
            raise ValueError(f"SESSION_SECRET must be at least {MIN_SESSION_SECRET_BYTES} bytes")
        return value


settings = Settings()
