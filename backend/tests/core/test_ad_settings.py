"""The ad settings as people really paste them (ADR 0062): a wrong one only means fewer ads,
never a stopped server."""

import pytest

from lock_in_mode_api.core.config import Settings

UNIT = "ca-app-pub-" + "1" * 16 + "/" + "2" * 10


@pytest.mark.parametrize(
    ("pasted", "mode"),
    [("test", "test"), ('"real"', "real"), (" Real\n", "real"), ("off", "off"), ("", "off")]
    + [("true", "off"), ("on", "off")],
)
def test_the_switch(monkeypatch: pytest.MonkeyPatch, pasted: str, mode: str) -> None:
    monkeypatch.setenv("ADS_MODE", pasted)
    assert Settings().ads_mode == mode


def test_a_mode_nobody_knows_is_named_in_the_log(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("ADS_MODE", "yes please")
    Settings()
    assert "ADS_MODE" in caplog.text


@pytest.mark.parametrize(
    ("pasted", "unit"),
    [
        (UNIT, UNIT),
        (f' "{UNIT}"\n', UNIT),
        ("", None),
        (UNIT.replace("/", "~"), None),  # the app's id, not an ad unit
        (UNIT[:-1], None),
        ("banner", None),
    ],
)
@pytest.mark.parametrize("name", ["full_screen", "card", "video"])
def test_only_a_real_ad_unit_gets_through(
    monkeypatch: pytest.MonkeyPatch, name: str, pasted: str, unit: str | None
) -> None:
    monkeypatch.setenv(f"ADMOB_{name}_UNIT".upper(), pasted)
    assert getattr(Settings(), f"admob_{name}_unit") == unit
