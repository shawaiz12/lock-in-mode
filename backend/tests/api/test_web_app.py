"""The web app at /app (ADR 0042): served from backend/web_app/ (built by CI, never
committed), a reload anywhere in it opens the app, the API always wins, and the
hosting rules lock it down. A small fake build stands in for the real one."""

import json
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from lock_in_mode_api.web import site

BACKEND = Path(__file__).resolve().parents[2]


def _fake_build(root: Path) -> Path:
    out = root / "web_app"
    (out / "_expo" / "static" / "js" / "web").mkdir(parents=True)
    (out / "index.html").write_text("<!doctype html><title>Lock In Mode</title><div id=root></div>")
    (out / "_expo" / "static" / "js" / "web" / "entry-abc.js").write_text("console.log('app')")
    return out


@pytest.fixture
async def web_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[AsyncClient]:
    """An app set up exactly like main.py's /app (same call, same settings) with one API
    route, over a small fake build, running from the build's folder like backend/."""
    _fake_build(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert site.web_app_built()
    web = FastAPI()

    @web.get("/api/v1/ping")
    async def ping() -> dict[str, str]:
        return {"pong": "yes"}

    @web.get("/app/api-wins")
    async def api_wins() -> dict[str, str]:
        return {"route": "api"}

    web.frontend(
        site.WEB_APP_PATH, directory=site.WEB_APP_DIR, fallback="index.html", check_dir=False
    )
    async with AsyncClient(transport=ASGITransport(app=web), base_url="http://test") as c:
        yield c


async def test_the_app_and_its_files_are_served(web_client: AsyncClient) -> None:
    root = await web_client.get("/app")
    assert root.status_code in (301, 307) and root.headers["location"].endswith("/app/")

    page = await web_client.get("/app/")
    assert page.status_code == 200 and "Lock In Mode" in page.text

    script = await web_client.get("/app/_expo/static/js/web/entry-abc.js")
    assert script.status_code == 200 and "javascript" in script.headers["content-type"]


async def test_a_reload_on_any_app_screen_opens_the_app(web_client: AsyncClient) -> None:
    for path in ("/app/settings", "/app/progress/123", "/app/lock-in-pro"):
        response = await web_client.get(path, headers={"Accept": "text/html"})
        assert response.status_code == 200, path
        assert "Lock In Mode" in response.text


async def test_a_missing_file_is_a_404_not_the_app(web_client: AsyncClient) -> None:
    response = await web_client.get("/app/_expo/static/js/web/gone.js", headers={"Accept": "*/*"})
    assert response.status_code == 404


async def test_api_routes_win_over_the_app(web_client: AsyncClient) -> None:
    assert (await web_client.get("/api/v1/ping")).json() == {"pong": "yes"}
    assert (await web_client.get("/app/api-wins")).json() == {"route": "api"}


def test_main_serves_it_with_the_index_fallback() -> None:
    """main.py's own call, as Vercel reads it: /app, the build folder, index.html."""
    source = (BACKEND / "src" / "lock_in_mode_api" / "main.py").read_text()
    guard = source.index("if site.web_app_built():")
    call = source[source.index("app.frontend(") :]
    call = call[: call.index(")") + 1]
    # Only with a build (a missing one would make FastAPI answer /app/... with an error),
    # then /app from the build folder with the index.html fallback.
    assert guard < source.index("app.frontend(")
    assert "site.WEB_APP_PATH" in call and "directory=site.WEB_APP_DIR" in call
    assert 'fallback="index.html"' in call


def test_no_build_means_no_web_app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)  # no web_app/ here: local runs, CI's backend tests
    assert not site.web_app_built()
    (tmp_path / "web_app").mkdir()  # a folder without its page isn't a build either
    assert not site.web_app_built()


def test_the_build_is_never_committed() -> None:
    ignored = (BACKEND.parent / ".gitignore").read_text()
    assert "backend/web_app/" in ignored
    # ... but it IS uploaded to Vercel: only .vercelignore decides that.
    assert "web_app" not in (BACKEND.parent / ".vercelignore").read_text()


def _headers_for(source: str) -> dict[str, str]:
    config = json.loads((BACKEND / "vercel.json").read_text())
    rule = next(r for r in config["headers"] if r["source"] == source)
    return {h["key"]: h["value"] for h in rule["headers"]}


def test_the_web_app_is_locked_down() -> None:
    """Sign-in tokens live in the browser's storage (vault.web.ts): no script may run
    but the app's own files, and no other site may frame it."""
    csp = _headers_for("/app/(.*)")["Content-Security-Policy"]
    rules = dict(part.strip().split(" ", 1) for part in csp.split(";"))
    assert rules["script-src"] == "'self'"  # no inline, no eval, no other site
    assert rules["default-src"] == "'self'"
    assert rules["connect-src"] == "'self'"  # the API on the same site, nothing else
    assert rules["frame-ancestors"] == "'none'"
    assert rules["object-src"] == "'none'"


def test_the_worker_and_its_list_are_never_cached_but_built_files_are() -> None:
    assert _headers_for("/app/sw.js")["Cache-Control"] == "no-cache"
    assert _headers_for("/app/precache.json")["Cache-Control"] == "no-cache"
    assert "immutable" in _headers_for("/app/_expo/static/(.*)")["Cache-Control"]
