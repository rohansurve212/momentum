import os
import uuid
from collections.abc import Generator
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.db import CONNECT_ARGS, get_session
from app.main import app
from app.models import Base, User

BACKEND_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BACKEND_DIR.parent / ".env")
TEST_DATABASE_URL = os.environ["TEST_DATABASE_URL"]

_test_engine = create_engine(TEST_DATABASE_URL, connect_args=CONNECT_ARGS)
_TestSessionLocal = sessionmaker(bind=_test_engine, autoflush=False, autocommit=False)


def _get_test_session() -> Generator[Session, None, None]:
    session = _TestSessionLocal()
    try:
        yield session
    finally:
        session.close()


def make_user(**overrides: Any) -> User:
    unique = uuid.uuid4().hex
    values: dict[str, Any] = {"google_sub": unique, "email": f"{unique}@example.com"}
    return User(**(values | overrides))


def add_user(db: Session, **overrides: Any) -> User:
    user = make_user(**overrides)
    db.add(user)
    db.flush()
    return user


def assert_rejected(db: Session, row: Base, constraint: str) -> None:
    db.add(row)
    with pytest.raises(IntegrityError) as error:
        db.flush()
    assert error.value.orig.diag.constraint_name == constraint  # type: ignore[union-attr]


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    config.set_main_option("sqlalchemy.url", TEST_DATABASE_URL)
    return config


@pytest.fixture(scope="session", autouse=True)
def migrated_test_database(alembic_config: Config) -> None:
    command.upgrade(alembic_config, "head")


@pytest.fixture
def db() -> Generator[Session, None, None]:
    """A session whose work is always rolled back."""
    with _test_engine.connect() as connection:
        transaction = connection.begin()
        with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
            yield session
        transaction.rollback()


@pytest.fixture(autouse=True)
def override_db_dependency() -> Generator[None, None, None]:
    app.dependency_overrides[get_session] = _get_test_session
    yield
    app.dependency_overrides.pop(get_session, None)
