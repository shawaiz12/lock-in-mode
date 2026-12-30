"""The waitlist page at / (ADR 0037), served by the API itself.

Same address as the API, so the page's calls to /api/v1/waitlist need no CORS, and one
deploy ships both. The HTML is one template; everything it promises (the founding offer,
early access for the top of the line, when it launches) comes from settings, so a change
of plan is a setting, not an edit to the page.

.NET: like an ASP.NET Core Razor Page in the same app as the API, with UseStaticFiles for
the css, js and fonts.
"""

import html
import mimetypes
from functools import cache
from pathlib import Path
from string import Template

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from starlette.responses import Response
from starlette.types import Scope

from lock_in_mode_api.core.config import settings
from lock_in_mode_api.services import ads
from lock_in_mode_api.services.account import DELETION_GRACE_DAYS

HERE = Path(__file__).resolve().parent
STATIC_DIR = HERE / "static"

# The web app (ADR 0042), served by main.py when CI has built it into backend/web_app/.
WEB_APP_PATH = "/app"
WEB_APP_DIR = "web_app"


def web_app_built() -> bool:
    """Is there a web app build next to the API (relative to where it runs: backend/)?"""
    return (Path(WEB_APP_DIR) / "index.html").is_file()


# The content types the page's files are served with, fixed here: Python asks the system,
# and Windows can answer "application/octet-stream" for .woff2 or "text/plain" for .js
# (a browser refuses to run a script sent as text/plain, given nosniff). Linux, where the
# API runs, already agrees; this makes every machine agree.
for _type, _ext in (
    ("text/css", ".css"),
    ("text/javascript", ".js"),
    ("image/svg+xml", ".svg"),
    ("image/png", ".png"),
    ("font/woff2", ".woff2"),
):
    mimetypes.add_type(_type, _ext)

# The browser may only load what this server sends: no third-party scripts, fonts or
# trackers, no framing (clickjacking), forms only post here.
SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
        "font-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; "
        "form-action 'self'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}
LOCAL_HOSTS = {"localhost", "127.0.0.1", "test"}

router = APIRouter(include_in_schema=False)


@cache
def _template(name: str = "page.html") -> Template:
    return Template((HERE / name).read_text(encoding="utf-8"))


def _offer_parts() -> dict[str, str]:
    """The founding-member offer in the places it shows, or nothing at all when the discount
    is 0 (the page never mentions an offer that isn't there)."""
    pct = settings.waitlist_founding_discount_percent
    if pct == 0:
        return {
            "offer_strip": "",
            "founding_note": "",
            "faq_discount": "",
            "share_pitch": "Each friend who joins with your link moves you up the line.",
        }
    return {
        "offer_strip": (
            f'<p class="offer"><strong>Join before launch: {pct}% off</strong> '
            "your first year of Pro, plus a Founding badge.</p>"
        ),
        "founding_note": (
            '<p class="founding">Founding member: your '
            f"{pct}% off the first year of Pro is saved. Your launch email says how to "
            "claim it.</p>"
        ),
        "faq_discount": f" Everyone who joins before launch gets {pct}% off the first year.",
        "share_pitch": (
            f"Bring your friends: everyone who joins before launch gets {pct}% off too, and "
            "each one who joins with your link moves you up the line."
        ),
    }


def _origin(request: Request) -> str:
    """For the link-preview image, which needs a full address. Hosted, it's always https
    (the platform's proxy talks plain http to us, so the request itself can't tell)."""
    host = request.url.netloc
    scheme = request.url.scheme if request.url.hostname in LOCAL_HOSTS else "https"
    return f"{scheme}://{host}"


def render_page(request: Request) -> str:
    return _template().substitute(
        origin=html.escape(_origin(request), quote=True),
        version=html.escape(settings.app_version, quote=True),
        launch=html.escape(settings.waitlist_launch_label),
        top=str(settings.waitlist_top_spots),
        discount=str(settings.waitlist_founding_discount_percent),
        **_offer_parts(),
    )


@router.get("/", response_class=HTMLResponse)
async def waitlist_page(request: Request) -> HTMLResponse:
    return HTMLResponse(
        render_page(request),
        headers={**SECURITY_HEADERS, "Cache-Control": "public, max-age=300"},
    )


# When the privacy policy last changed: change it with the words.
PRIVACY_UPDATED = "30 December 2026"
# The same for the terms (ADR 0058).
TERMS_UPDATED = "29 December 2026"


def _document(name: str, updated: str = PRIVACY_UPDATED) -> HTMLResponse:
    """A page of text (ADR 0052), locked down like the waitlist page."""
    page = _template(name).substitute(
        version=html.escape(settings.app_version, quote=True),
        email=html.escape(settings.contact_email, quote=True),
        updated=updated,
        trial_days=str(settings.pro_trial_days),
        grace=str(DELETION_GRACE_DAYS),
        guest_days=str(settings.guest_refresh_token_ttl_days),
    )
    return HTMLResponse(page, headers={**SECURITY_HEADERS, "Cache-Control": "public, max-age=300"})


@router.get("/privacy", response_class=HTMLResponse)
async def privacy_page() -> HTMLResponse:
    return _document("privacy.html")


@router.get("/terms", response_class=HTMLResponse)
async def terms_page() -> HTMLResponse:
    return _document("terms.html", TERMS_UPDATED)


@router.get("/delete-account", response_class=HTMLResponse)
async def delete_account_page() -> HTMLResponse:
    return _document("delete-account.html")


@router.get("/app-ads.txt", response_class=PlainTextResponse)
async def app_ads() -> PlainTextResponse:
    """Who may sell ads in our app (ADR 0062): Google looks here, on the website named in the
    store listing, so nobody else can sell space pretending to be us. f08c47fec0942fa0 is
    Google's own number, the same for everyone. 404 until an ad unit is set."""
    publisher = ads.publisher()
    if publisher is None:
        return PlainTextResponse("", status_code=404)
    return PlainTextResponse(f"google.com, {publisher}, DIRECT, f08c47fec0942fa0\n")


class CachedStatic(StaticFiles):
    """css and js change with each deploy (the page asks for ?v=<commit>), fonts and
    images almost never: a day in the browser for all of them."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        response = await super().get_response(path, scope)
        if response.status_code == 200:
            response.headers["Cache-Control"] = "public, max-age=86400"
            response.headers["X-Content-Type-Options"] = "nosniff"
        return response


static_files = CachedStatic(directory=STATIC_DIR)
