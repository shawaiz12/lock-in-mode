"""Exports the buddies for the waitlist page (ADR 0040).

The page shows Home's world card with both buddies standing ready, so it uses the rig's own
animated SVG (CSS keyframes inside the file, a still pose with "reduce motion"), the same
drawing the app plays. Athletic is the stage shown: the middle of the story, not the start.

Each file is loaded with <img>, so its ids and classes can't clash with the page's, and the
page's strict Content-Security-Policy doesn't apply inside it.

Run from the repo root:  python3 art/character/export_site.py
It rewrites backend/src/lock_in_mode_api/web/static/buddy-him.svg and buddy-her.svg.
Never edit those by hand.
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import chibi_anim as A  # noqa: E402

OUT = HERE.parent.parent / "backend" / "src" / "lock_in_mode_api" / "web" / "static"
STAGE = 2  # Athletic
PATH = "lean"


def export(who: str) -> str:
    svg = A.idle(STAGE, PATH, uid=f"{who[0]}web", shadow=True, who=who)
    label = "Mr. Locked-In" if who == "him" else "Ms. Locked-In"
    # A title for anyone opening the file on its own; the page's <img> has its own alt text.
    return svg.replace(">", f"><title>{label}</title>", 1) + "\n"


def main() -> None:
    for who in ("him", "her"):
        target = OUT / f"buddy-{who}.svg"
        target.write_text(export(who), encoding="utf-8")
        print(f"{target.name}: {target.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
