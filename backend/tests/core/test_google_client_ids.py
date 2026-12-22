"""GOOGLE_CLIENT_IDS as people really paste it: it must never stop the server (2026-12-22)."""

import pytest

from lock_in_mode_api.core.config import Settings

ID = "1234-abc_x.apps.googleusercontent.com"
OTHER = "1234-ios.apps.googleusercontent.com"


@pytest.mark.parametrize(
    ("pasted", "ids"),
    [
        (f'["{ID}"]', [ID]),
        (f'["{ID}", "{OTHER}"]', [ID, OTHER]),  # the web client stays first
        (ID, [ID]),
        (f"[{ID}]", [ID]),
        (f'"{ID}"', [ID]),
        (f"[“{ID}”]", [ID]),
        (f" {ID},{OTHER}\n", [ID, OTHER]),
        ("", []),
        ("[]", []),
        ("not an id", []),
        ('["GOCSPX-a-client-secret"]', []),  # never public by mistake
    ],
)
def test_any_way_of_pasting_it_starts_the_server(
    monkeypatch: pytest.MonkeyPatch, pasted: str, ids: list[str]
) -> None:
    monkeypatch.setenv("GOOGLE_CLIENT_IDS", pasted)
    assert Settings().google_client_ids == ids


def test_a_wrong_value_says_so_in_the_log_without_repeating_it(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("GOOGLE_CLIENT_IDS", "GOCSPX-a-client-secret")
    Settings()
    assert "Google sign-in is off" in caplog.text
    assert "GOCSPX" not in caplog.text
