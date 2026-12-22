"""The billing settings as people really paste them (ADR 0054): a wrong one keeps buying
closed, never stops the server, never makes a secret public, and never shows up in a log."""

import pytest

from lock_in_mode_api.core.config import Settings

ALL = {
    "PRO_BUYING_OPEN": "true",
    "REVENUECAT_PUBLIC_KEY": "goog_public",
    "REVENUECAT_SECRET_KEY": "sk_secret",
}


def _settings(monkeypatch: pytest.MonkeyPatch, **changes: str) -> Settings:
    for name, value in {**ALL, **changes}.items():
        monkeypatch.setenv(name, value)
    return Settings()


def test_the_switch_and_both_keys_open_buying(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _settings(monkeypatch).buying_ready is True


@pytest.mark.parametrize(
    "missing",
    [
        {"PRO_BUYING_OPEN": "false"},
        {"PRO_BUYING_OPEN": "maybe"},
        {"PRO_BUYING_OPEN": ""},
        {"REVENUECAT_PUBLIC_KEY": ""},
        {"REVENUECAT_PUBLIC_KEY": "sk_secret"},
        {"REVENUECAT_SECRET_KEY": ""},
        {"REVENUECAT_SECRET_KEY": "goog_public"},
    ],
)
def test_anything_missing_or_wrong_keeps_it_closed(
    monkeypatch: pytest.MonkeyPatch, missing: dict[str, str]
) -> None:
    assert _settings(monkeypatch, **missing).buying_ready is False


@pytest.mark.parametrize("pasted", ['"goog_public"', " goog_public\n", "goog_public"])
def test_quotes_and_spaces_around_a_key_are_fine(
    monkeypatch: pytest.MonkeyPatch, pasted: str
) -> None:
    assert _settings(monkeypatch, REVENUECAT_PUBLIC_KEY=pasted).revenuecat_public_key == (
        "goog_public"
    )


def test_a_secret_in_the_public_place_is_dropped_and_not_logged(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    found = _settings(monkeypatch, REVENUECAT_PUBLIC_KEY="sk_very_secret")
    assert found.revenuecat_public_key is None
    assert "REVENUECAT_PUBLIC_KEY" in caplog.text
    assert "very_secret" not in caplog.text
    assert "sk_secret" not in repr(found)


def test_a_short_webhook_password_switches_the_webhook_off(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert _settings(monkeypatch, REVENUECAT_WEBHOOK_AUTH="short").revenuecat_webhook_auth is None
    long = _settings(monkeypatch, REVENUECAT_WEBHOOK_AUTH=" " + "x" * 24).revenuecat_webhook_auth
    assert long is not None and long.get_secret_value() == "x" * 24


@pytest.mark.parametrize(
    ("pasted", "kept"),
    [("2027-02-01T00:00:00+05:00", True), ("2027-02-01", False), ("soon", False), ("", False)],
)
def test_founding_until_needs_a_time_zone(
    monkeypatch: pytest.MonkeyPatch, pasted: str, kept: bool
) -> None:
    found = _settings(monkeypatch, WAITLIST_FOUNDING_UNTIL=pasted).waitlist_founding_until
    assert (found is not None) is kept
