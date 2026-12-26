import pytest
from pydantic import ValidationError

from app.config import Settings

VALUES = {
    "DATABASE_URL": "postgresql+psycopg://x:x@localhost/x",
    "GOOGLE_CLIENT_ID": "client-id",
    "GOOGLE_CLIENT_SECRET": "client-secret-value",
    "GOOGLE_REDIRECT_URI": "http://localhost:5173/api/auth/google/callback",
    "SESSION_SECRET": "s" * 32,
    "ALLOWED_EMAILS": "",
    "FRONTEND_URL": "http://localhost:5173",
}
NEW_VARIABLES = [name for name in VALUES if name != "DATABASE_URL"]


@pytest.fixture(autouse=True)
def environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name, value in VALUES.items():
        monkeypatch.setenv(name, value)


def load() -> Settings:
    return Settings(_env_file=None)  # type: ignore[call-arg]


def test_valid_settings_load_and_secrets_are_masked() -> None:
    settings = load()

    assert settings.allowed_emails == ""
    assert "client-secret-value" not in repr(settings)
    assert "s" * 32 not in repr(settings)


def test_short_session_secret_fails_without_printing_it(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SESSION_SECRET", "q" * 31)

    with pytest.raises(ValidationError) as error:
        load()

    assert "SESSION_SECRET must be at least 32 bytes" in str(error.value)
    assert "q" * 31 not in str(error.value)


@pytest.mark.parametrize("name", NEW_VARIABLES)
def test_missing_variable_fails_without_printing_others(
    monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    monkeypatch.delenv(name)

    with pytest.raises(ValidationError) as error:
        load()

    assert name.lower() in str(error.value)
    assert "client-secret-value" not in str(error.value)
