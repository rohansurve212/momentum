"""Spec 002 Part 2: step gating, consent, readiness and clearing (Onboarding API tests 1-4)."""

import logging
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.config import REPO_ROOT
from app.models import Pause, User
from app.tools.onboarding import lock_user_at_step
from tests.integration.factories import CSRF, make_pause, sign_in

CONSENT = "/api/onboarding/consent"
READINESS = "/api/onboarding/readiness"
CLEAR = "/api/onboarding/readiness/clear"
VERSION = "2026-12-v1"
AGREE = {"consent_version": VERSION}
ALL_NO = {"answers": [False, False, False, False]}
ONE_YES = {"answers": [False, False, True, False]}
STEPS = ["consent", "readiness", "profile", "plan", "complete"]


def post(client: TestClient, path: str, body: Any) -> Any:
    return client.post(path, headers=CSRF, json=body)


def current_user_row(db: Session) -> User:
    return db.scalars(select(User).execution_options(populate_existing=True)).one()


def pauses(db: Session) -> list[Pause]:
    return list(db.scalars(select(Pause).execution_options(populate_existing=True)))


def add_pause(db: Session, **fields: Any) -> None:
    db.add(make_pause(current_user_row(db).id, **fields))
    db.commit()


@pytest.mark.parametrize(
    ("path", "body", "allowed"),
    [
        (CONSENT, AGREE, {"consent"}),
        (READINESS, ONE_YES, {"readiness"}),
        (CLEAR, {"confirmed": True}, {"profile", "plan", "complete"}),
    ],
)
@pytest.mark.parametrize("step", STEPS)
def test_step_gating(
    db: Session,
    client: TestClient,
    path: str,
    body: dict[str, Any],
    allowed: set[str],
    step: str,
) -> None:
    sign_in(db, client, onboarding_step=step)
    if path == CLEAR:
        add_pause(db, reason="readiness")

    response = post(client, path, body)

    if step in allowed:
        assert response.status_code == 200
        return
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "wrong_step"
    assert response.json()["error"]["current_step"] == step
    assert current_user_row(db).onboarding_step == step
    assert [p.cleared_at for p in pauses(db)] == ([None] if path == CLEAR else [])


@pytest.mark.parametrize(("path", "body"), [(CONSENT, AGREE), (READINESS, ALL_NO)])
def test_repeating_a_step_is_rejected(
    db: Session, client: TestClient, path: str, body: dict[str, Any]
) -> None:
    sign_in(db, client, onboarding_step="consent" if path == CONSENT else "readiness")
    assert post(client, path, body).status_code == 200

    response = post(client, path, body)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "wrong_step"


def test_step_check_reads_the_saved_row_not_a_cached_one(db: Session, client: TestClient) -> None:
    sign_in(db, client, onboarding_step="consent")
    cached = current_user_row(db)
    db.execute(text("UPDATE users SET onboarding_step = 'readiness'"))

    assert lock_user_at_step(db, cached.id, "readiness").onboarding_step == "readiness"


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("GET", CONSENT, None),
        ("POST", CONSENT, AGREE),
        ("POST", READINESS, ALL_NO),
        ("POST", CLEAR, {"confirmed": True}),
    ],
)
def test_signed_out_requests_are_rejected(
    client: TestClient, method: str, path: str, body: dict[str, Any] | None
) -> None:
    response = client.request(method, path, headers=CSRF, json=body)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "not_authenticated"


@pytest.mark.parametrize("step", STEPS)
def test_consent_text_is_served_at_any_step(db: Session, client: TestClient, step: str) -> None:
    sign_in(db, client, onboarding_step=step)

    response = client.get(CONSENT)

    path = REPO_ROOT / "docs" / "content" / f"consent-{VERSION}.md"
    assert response.status_code == 200
    assert response.json() == {"version": VERSION, "text_markdown": path.read_text("utf-8")}
    assert f"Version: {VERSION}" in response.json()["text_markdown"]


def test_consent_saves_both_columns_and_moves_on(db: Session, client: TestClient) -> None:
    sign_in(db, client)

    response = post(client, CONSENT, AGREE)

    assert response.json() == {"onboarding_step": "readiness"}
    user = current_user_row(db)
    assert (user.consent_version, user.onboarding_step) == (VERSION, "readiness")
    assert user.consent_at is not None


def test_wrong_consent_version_saves_nothing(db: Session, client: TestClient) -> None:
    sign_in(db, client)

    response = post(client, CONSENT, {"consent_version": "2025-01-v0"})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "consent_version_mismatch"
    user = current_user_row(db)
    assert (user.consent_version, user.consent_at, user.onboarding_step) == (None, None, "consent")


def test_wrong_step_is_reported_before_a_wrong_version(db: Session, client: TestClient) -> None:
    sign_in(db, client, onboarding_step="profile")

    response = post(client, CONSENT, {"consent_version": "2025-01-v0"})

    assert response.json()["error"]["code"] == "wrong_step"


@pytest.mark.parametrize(
    "answers", [[i == yes for i in range(4)] for yes in range(4)] + [[True] * 4]
)
def test_any_yes_creates_one_readiness_pause(
    db: Session, client: TestClient, answers: list[bool]
) -> None:
    sign_in(db, client, onboarding_step="readiness")

    response = post(client, READINESS, {"answers": answers})

    assert response.json() == {"paused": True, "onboarding_step": "profile"}
    assert [(p.reason, p.cleared_at) for p in pauses(db)] == [("readiness", None)]
    assert current_user_row(db).onboarding_step == "profile"


def test_all_no_creates_no_pause(db: Session, client: TestClient) -> None:
    sign_in(db, client, onboarding_step="readiness")

    response = post(client, READINESS, ALL_NO)

    assert response.json() == {"paused": False, "onboarding_step": "profile"}
    assert pauses(db) == []


@pytest.mark.parametrize("body", [ALL_NO, ONE_YES])
def test_an_existing_pause_stands(db: Session, client: TestClient, body: dict[str, Any]) -> None:
    sign_in(db, client, onboarding_step="readiness")
    add_pause(db, reason="travel")

    response = post(client, READINESS, body)

    assert response.json()["paused"] is True
    assert [p.reason for p in pauses(db)] == ["travel"]


@pytest.mark.parametrize(
    "body",
    [
        {"answers": [True] * 3},
        {"answers": [True] * 5},
        {"answers": [True, False, False, "yes"]},
        {"answers": [True, False, False, "true"]},
        {"answers": [True, False, False, 1]},
        {"answers": [True, False, False, None]},
        {"answers": "private-value"},
        {},
    ],
)
def test_invalid_answers_are_rejected_without_an_echo(
    db: Session, client: TestClient, body: dict[str, Any]
) -> None:
    sign_in(db, client, onboarding_step="readiness")

    response = post(client, READINESS, body)

    assert response.status_code == 422
    fields = response.json()["error"]["fields"]
    assert all(set(field) == {"loc", "msg"} for field in fields)
    assert "private-value" not in response.text
    assert pauses(db) == []
    assert current_user_row(db).onboarding_step == "readiness"


def test_answers_are_not_stored_logged_or_returned(
    db: Session, client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    sign_in(db, client, onboarding_step="readiness")

    response = post(client, READINESS, ONE_YES)

    assert set(response.json()) == {"paused", "onboarding_step"}
    assert "answers" not in caplog.text
    assert "False, False, True, False" not in caplog.text
    assert "false,false,true,false" not in caplog.text.replace(" ", "")
    for table in ("users", "pauses", "sessions"):
        dump = " ".join(db.scalars(text(f"SELECT t::text FROM {table} t")))
        assert "false,false,true,false" not in dump
        assert "{f,f,t,f}" not in dump


def test_clearing_sets_cleared_at(db: Session, client: TestClient) -> None:
    sign_in(db, client, onboarding_step="plan")
    add_pause(db, reason="readiness")

    response = post(client, CLEAR, {"confirmed": True})

    assert response.json() == {"paused": False}
    [pause] = pauses(db)
    assert pause.cleared_at is not None
    assert current_user_row(db).onboarding_step == "plan"


@pytest.mark.parametrize(
    "body", [{"confirmed": False}, {"confirmed": "true"}, {"confirmed": 1}, {}]
)
def test_clearing_needs_an_explicit_true(
    db: Session, client: TestClient, body: dict[str, Any]
) -> None:
    sign_in(db, client, onboarding_step="profile")
    add_pause(db, reason="readiness")

    response = post(client, CLEAR, body)

    assert response.status_code == 422
    assert [p.cleared_at for p in pauses(db)] == [None]


@pytest.mark.parametrize("other_reason", [None, "travel", "safety_flag", "user_choice"])
def test_clearing_without_a_readiness_pause(
    db: Session, client: TestClient, other_reason: str | None
) -> None:
    sign_in(db, client, onboarding_step="complete")
    if other_reason:
        add_pause(db, reason=other_reason)

    response = post(client, CLEAR, {"confirmed": True})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "no_active_readiness_pause"
    assert [p.cleared_at for p in pauses(db)] == ([None] if other_reason else [])
