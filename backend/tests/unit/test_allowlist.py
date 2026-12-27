"""Spec 002 Part 1: the allowlist."""

import pytest

from app.tools.auth import is_email_allowed, parse_allowed_emails


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("", set()),
        (" , ,", set()),
        (" Ana@Example.com ,, bo@example.com,", {"ana@example.com", "bo@example.com"}),
    ],
)
def test_parsing_trims_lowercases_and_drops_empties(raw: str, expected: set[str]) -> None:
    assert parse_allowed_emails(raw) == expected


def test_only_listed_emails_are_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.tools.auth._ALLOWED_EMAILS", parse_allowed_emails("ana@example.com"))

    assert is_email_allowed("ANA@example.com")
    assert not is_email_allowed("bo@example.com")
    assert not is_email_allowed("")


def test_an_empty_list_admits_nobody(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.tools.auth._ALLOWED_EMAILS", parse_allowed_emails(""))

    assert not is_email_allowed("ana@example.com")
    assert not is_email_allowed("")
