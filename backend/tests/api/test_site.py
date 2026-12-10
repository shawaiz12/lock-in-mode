"""The waitlist page at / (ADR 0037): served with its settings, locked down, honest."""

import importlib
import re
import sys
from pathlib import Path

import pytest
from httpx import AsyncClient

from lock_in_mode_api.core.config import settings
from lock_in_mode_api.main import app
from lock_in_mode_api.web import site

STATIC = site.STATIC_DIR


async def _page(client: AsyncClient) -> str:
    response = await client.get("/")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
    return response.text


async def test_the_page_shows_the_offer_the_top_spots_and_the_launch(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "waitlist_founding_discount_percent", 40)
    monkeypatch.setattr(settings, "waitlist_top_spots", 25)
    monkeypatch.setattr(settings, "waitlist_launch_label", "January 2027")

    page = await _page(client)

    assert "40% off</strong> your first year of Pro" in page
    assert "top 25" in page
    assert "Launching January 2027 &middot; Android &amp; iPhone" in page
    assert "Join before launch: 40% off" in page  # first thing in the form card
    assert page.index("Join before launch") < page.index('id="email"')
    assert "everyone who joins before launch gets 40% off too" in page
    assert 'data-discount="40"' in page
    assert "$" not in page  # every placeholder filled


async def test_the_page_says_launching_soon_until_there_is_a_date(client: AsyncClient) -> None:
    """ADR 0040: no month on the page until the date is firm (a missed date costs trust)."""
    page = await _page(client)

    assert "Launching soon &middot; Android &amp; iPhone" in page
    assert "Launching soon, on Android and iPhone at the same time." in page
    assert "December" not in page


async def test_the_page_shows_home_with_both_buddies(client: AsyncClient) -> None:
    """ADR 0040: the page looks like the app's Home: HUD, world card, him and her."""
    page = await _page(client)

    assert page.index('class="hud"') < page.index('class="world"') < page.index('id="email"')
    assert 'src="/static/buddy-him.svg"' in page
    assert 'src="/static/buddy-her.svg"' in page
    assert page.count('alt="M') == 2  # each buddy is described for screen readers


async def test_no_discount_means_no_offer_anywhere(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "waitlist_founding_discount_percent", 0)

    page = await _page(client)

    assert "Founding" not in page
    assert "% off" not in page
    assert "Each friend who joins with your link moves you up the line." in page


async def test_the_launch_label_is_escaped(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "waitlist_launch_label", "<b>soon</b>")

    page = await _page(client)

    assert "<b>soon</b>" not in page
    assert "&lt;b&gt;soon&lt;/b&gt;" in page


async def test_the_page_is_locked_down(client: AsyncClient) -> None:
    response = await client.get("/")

    csp = response.headers["content-security-policy"]
    assert "default-src 'self'" in csp
    assert "script-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert "unsafe-inline" not in csp
    assert response.headers["x-content-type-options"] == "nosniff"
    # Nothing on the page comes from another site (no trackers, no font CDNs).
    assert not re.search(r'(src|href)="https?://(?!www\.(tiktok|instagram)\.com)', response.text)
    assert "<script>" not in response.text  # no inline script (the CSP would block it)
    assert " style=" not in response.text


async def test_the_preview_image_link_is_https_when_hosted(client: AsyncClient) -> None:
    hosted = await client.get("/", headers={"host": "lockinmode.app"})
    local = await client.get("/")

    assert 'content="https://lockinmode.app/static/og.png"' in hosted.text
    assert 'content="http://test/static/og.png"' in local.text


@pytest.mark.parametrize(
    ("path", "kind"),
    [
        ("site.css", "text/css"),
        ("site.js", "javascript"),
        ("icon.svg", "image/svg+xml"),
        ("og.png", "image/png"),
        ("buddy-him.svg", "image/svg+xml"),
        ("buddy-her.svg", "image/svg+xml"),
        ("fonts/rubik-800.woff2", "font/woff2"),
    ],
)
async def test_the_page_files_are_served_and_cached(
    client: AsyncClient, path: str, kind: str
) -> None:
    response = await client.get(f"/static/{path}")

    assert response.status_code == 200
    assert kind in response.headers["content-type"]
    assert response.headers["cache-control"] == "public, max-age=86400"


async def test_a_missing_file_is_a_problem_document(client: AsyncClient) -> None:
    response = await client.get("/static/nope.js")

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"


def test_every_file_the_page_asks_for_exists() -> None:
    page = (site.HERE / "page.html").read_text()
    css = (STATIC / "site.css").read_text()
    wanted = re.findall(r'"/static/([^"?]+)', page) + re.findall(r'url\("/static/([^"]+)"\)', css)

    assert wanted
    assert [p for p in wanted if not (STATIC / p).is_file()] == []


@pytest.mark.parametrize("who", ["him", "her"])
def test_the_buddies_are_the_rigs_own_drawing(who: str) -> None:
    """The page's buddies come from the rig (art/character/export_site.py), never edited by
    hand: running the exporter again gives the same files."""
    rig = Path(__file__).resolve().parents[3] / "art" / "character"
    sys.path.insert(0, str(rig))
    try:
        export_site = importlib.import_module("export_site")
        assert (STATIC / f"buddy-{who}.svg").read_text() == export_site.export(who)
    finally:
        sys.path.remove(str(rig))


def test_the_buddies_move_but_respect_reduce_motion() -> None:
    for who in ("him", "her"):
        svg = (STATIC / f"buddy-{who}.svg").read_text()
        assert "@keyframes" in svg
        assert "prefers-reduced-motion:reduce" in svg
        assert "<script" not in svg  # an image can't run script anyway; keep it that way


def test_the_font_licence_ships_with_the_fonts() -> None:
    assert "SIL Open Font License" in (STATIC / "fonts" / "OFL.txt").read_text()


@pytest.mark.parametrize("file", ["page.html", "static/site.js"])
def test_the_copy_has_no_em_dashes(file: str) -> None:
    """House style for anything people read (marketing notes, ig-human)."""
    assert "—" not in (site.HERE / file).read_text()


def test_the_page_says_nothing_the_app_cant_back_up() -> None:
    """Promises on the page must match what's built (build lessons). A promised split by
    days alone, or "every workout hits every head", would not be true."""
    text = Path(site.HERE / "page.html").read_text().lower()

    assert "built to train every one" in text  # what the templates do; not "every workout"
    assert "every workout hits" not in text
    assert "weekly streak" in text  # the streak is weekly (ADR 0034), never daily
    # The buddy grows with kept weeks (ADR 0038), not with any single workout.
    assert "grows with every week you keep" in text
    assert "daily streak" not in text
    # Launch is on both stores at once (his call, 2026-11-28), and the top of the line
    # gets early access, not a test invite.
    assert "android and iphone at the same time" in text
    assert "android first" not in text
    assert "test invite" not in text


def test_the_script_promises_early_access_not_a_test_invite() -> None:
    script = (STATIC / "site.js").read_text().lower()

    assert "get the app before everyone else" in script
    assert "android" not in script


def test_the_page_is_not_in_the_api_docs() -> None:
    paths = app.openapi()["paths"]

    assert "/" not in paths
    assert "/api/v1/waitlist" in paths


async def test_the_page_offers_the_web_app_today(client: AsyncClient) -> None:
    """ADR 0042: "Try it now" opens the web app; the waitlist (and its offer) stays."""
    page = (await client.get("/")).text
    assert '<a class="button try" href="/app/">Try it now in your browser' in page
    assert 'id="join-form"' in page
