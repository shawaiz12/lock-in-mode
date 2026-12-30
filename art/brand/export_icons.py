"""Every icon of the app, drawn from one mark: the dumbbell switch (ADR 0060).

    pip install cairosvg pillow
    python3 art/brand/export_icons.py

Writes mobile/assets/*.png and art/store/icon-512.png. The website and
the web app still use the plain switch (web/static/icon.svg). Never edit the PNGs by hand.
"""

from pathlib import Path

import cairosvg
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "mobile" / "assets"
ORANGE, BLACK, WHITE = "#E14705", "#000000", "#FFFFFF"


def mark(width: float, ink: str, knob: str, background: str | None = None) -> str:
    """The dumbbell switch in the middle of a 1024 square, `width` wide: the Lock In switch
    is the handle, with two weight plates on each side (ADR 0060)."""
    k = width / 88  # the drawing is 88 wide and 46 high, in the switch's own units
    plates = "".join(
        f'<rect x="{x}" y="{23 - h / 2}" width="{w}" height="{h}" rx="{w / 2.4}" fill="{ink}"/>'
        for x, w, h in ((0, 7, 27), (8.5, 9, 46), (70.5, 9, 46), (81, 7, 27))
    )
    back = f'<rect width="1024" height="1024" fill="{background}"/>' if background else ""
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024">'
        f'{back}<g transform="translate({512 - 44 * k} {512 - 23 * k}) scale({k})">{plates}'
        f'<rect x="15.5" y="8.5" width="57" height="29" rx="14.5" fill="none" stroke="{ink}" '
        f'stroke-width="5"/><circle cx="57.5" cy="23" r="8.6" fill="{knob}"/></g></svg>'
    )


# Android cuts its launcher icons and the splash logo to a circle (or another shape). Only the
# middle is always seen: 66 of 108 for the launcher, so the dumbbell stays 550 of 1024 wide.
# The launcher's orange comes from app.json (adaptiveIcon.backgroundColor).
FILES = {
    APP / "icon.png": (1024, mark(850, WHITE, WHITE, ORANGE)),
    APP / "android-icon-foreground.png": (1024, mark(550, WHITE, WHITE)),
    APP / "android-icon-monochrome.png": (1024, mark(550, WHITE, WHITE)),  # themed icons
    APP / "splash-icon.png": (1024, mark(620, WHITE, ORANGE)),  # on the splash's black
    APP / "notification-icon.png": (96, mark(1000, WHITE, WHITE)),  # Android only uses its shape
    ROOT / "art" / "store" / "icon-512.png": (512, mark(850, WHITE, WHITE, ORANGE)),
}

if __name__ == "__main__":
    for path, (size, svg) in FILES.items():
        cairosvg.svg2png(svg.encode(), write_to=str(path), output_width=size, output_height=size)
        Image.open(path).convert("RGBA").save(path)  # Google Play asks for 32-bit PNG
        print(path.relative_to(ROOT), size)
