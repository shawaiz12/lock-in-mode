"""Every icon of the app, drawn from one mark: the Lock In switch (ADR 0059).

    pip install cairosvg
    python3 art/brand/export_icons.py

Writes mobile/assets/*.png and art/store/icon-512.png. Same mark as the website's
web/static/icon.svg. Never edit the PNGs by hand.
"""

from pathlib import Path

import cairosvg

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "mobile" / "assets"
ORANGE, BLACK, WHITE = "#E14705", "#000000", "#FFFFFF"


def mark(width: float, ring: str, knob: str, background: str | None = None) -> str:
    """The switch in the middle of a 1024 square, `width` wide (its outline included)."""
    scale = width / 50
    x, y = 512 - 25 * scale, 512 - 14 * scale
    back = f'<rect width="1024" height="1024" fill="{background}"/>' if background else ""
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024">'
        f'{back}<g transform="translate({x} {y}) scale({scale})">'
        f'<rect x="2" y="2" width="46" height="24" rx="12" fill="none" stroke="{ring}" '
        f'stroke-width="4"/><circle cx="36" cy="14" r="8" fill="{knob}"/></g></svg>'
    )


# Android cuts its launcher icons and the splash logo to a circle (or another shape). Only the
# middle is always seen: 66 of 108 for the launcher, so the switch stays 500 of 1024 wide.
FILES = {
    APP / "icon.png": (1024, mark(800, WHITE, ORANGE, BLACK)),
    APP / "android-icon-foreground.png": (1024, mark(500, WHITE, ORANGE)),
    APP / "android-icon-monochrome.png": (1024, mark(500, WHITE, WHITE)),  # themed icons
    APP / "splash-icon.png": (1024, mark(820, WHITE, ORANGE)),
    APP / "notification-icon.png": (96, mark(960, WHITE, WHITE)),  # Android only uses its shape
    ROOT / "art" / "store" / "icon-512.png": (512, mark(800, WHITE, ORANGE, BLACK)),
}

if __name__ == "__main__":
    for path, (size, svg) in FILES.items():
        cairosvg.svg2png(svg.encode(), write_to=str(path), output_width=size, output_height=size)
        print(path.relative_to(ROOT), size)
