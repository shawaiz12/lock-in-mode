"""The Google Play graphics: 8 phone screenshots and the feature graphic (ADR 0060).

    npm ci --prefix mobile          (once: the Rubik font comes from there)
    pip install pillow
    python3 art/store/make_store.py

Reads the app's own screens in art/store/raw and writes art/store/*.png. To change a caption or
the order, edit SHOTS and run it again; never edit the PNGs by hand. The icon is drawn by
art/brand/export_icons.py. The words and order come from lock-in-mode/aso-knowledge.md.
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FONTS = ROOT / "mobile" / "node_modules" / "@expo-google-fonts" / "rubik"
ORANGE, CREAM, PAPER, INK, WHITE = "#E14705", "#FFF6E3", "#FFE9BD", "#2A1F14", "#FFFFFF"

SIZE = (1080, 1920)
PHONE_LEFT, PHONE_TOP, PHONE_WIDTH, EDGE, CORNER = 140, 338, 800, 8, 62

# file, the caption's two lines, its raw screen, and a card of that screen shown bigger on top:
# (raw file, the card's box in it, where its top goes on the picture).
# Google wants the app's own screen first in pictures 1 to 3, and captions under 20% of a picture.
SHOTS = [
    (("A workout plan", "made for you."), "plan", ("answers", (48, 396, 1122, 1257), 668)),
    (("Starts at your level.", "Steps up as you do."), "finish", ("stepping-up", (48, 1145, 1122, 2064), 952)),
    (("One step at a time.", "Tick the set, go again."), "set", None),
    (("Home or gym,", "with what you have."), "where", None),
    (("Busy week?", "The plan fits around it."), "this-week", None),
    (("Your workout.", "Change anything in it."), "change", None),
    (("See which muscles", "you trained this week."), "muscles", None),
    (("A weekly streak.", "Miss a day, keep it."), "home", None),
]


def font(size: int, weight: str = "800ExtraBold") -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / weight / f"Rubik_{weight}.ttf"), size)


def rounded(size: tuple[int, int], radius: int) -> Image.Image:
    """A smooth rounded mask: drawn 4 times bigger, then shrunk."""
    big = Image.new("L", (size[0] * 4, size[1] * 4), 0)
    ImageDraw.Draw(big).rounded_rectangle((0, 0, big.width - 1, big.height - 1), radius * 4, 255)
    return big.resize(size, Image.Resampling.LANCZOS)


def raw(name: str) -> Image.Image:
    return Image.open(HERE / "raw" / f"{name}.png").convert("RGB")


def shot(number: int, words: tuple[str, str], name: str, pop: tuple | None) -> None:
    dark = number % 2 == 1  # orange, cream, orange, ...
    picture = Image.new("RGB", SIZE, ORANGE if dark else CREAM)
    pen = ImageDraw.Draw(picture)
    for line, y in zip(words, (134, 220), strict=True):
        pen.text((540, y), line, font=font(76), fill=WHITE if dark else INK, anchor="mm")

    # The phone runs off the bottom of the picture, so only its top corners are round.
    outer = (PHONE_WIDTH, SIZE[1] - PHONE_TOP + 100)
    picture.paste(INK, (PHONE_LEFT, PHONE_TOP), rounded(outer, CORNER))
    width = PHONE_WIDTH - 2 * EDGE
    screen = raw(name)
    screen = screen.resize((width, round(screen.height * width / screen.width)), Image.Resampling.LANCZOS)
    inner = Image.new("RGB", (width, outer[1]), PAPER)
    inner.paste(screen, (0, 0))
    picture.paste(inner, (PHONE_LEFT + EDGE, PHONE_TOP + EDGE), rounded(inner.size, CORNER - EDGE))

    if pop:
        source, box, top = pop
        page = raw(source)
        card = page.crop(box)
        card = card.resize((940, round(card.height * 940 / card.width)), Image.Resampling.LANCZOS)
        mask = rounded(card.size, 46)
        shadow = Image.new("L", SIZE, 0)
        shadow.paste(110, (70, top + 22), mask)
        picture.paste(INK, (0, 0), shadow.filter(ImageFilter.GaussianBlur(26)))
        frame = (card.width + 2 * EDGE, card.height + 2 * EDGE)
        picture.paste(INK, (70 - EDGE, top - EDGE), rounded(frame, 46 + EDGE))
        picture.paste(card, (70, top), mask)
    picture.save(HERE / f"phone-{number}.png", optimize=True)


def feature() -> None:
    """1024 x 500, shown big in some places and cut at the edges in others: words and figure
    stay near the middle. Google asks for few words, and not black, white or grey."""
    picture = Image.new("RGB", (1024, 500), PAPER)
    pen = ImageDraw.Draw(picture)
    pen.text((84, 128), "LOCK IN MODE", font=font(32), fill=INK, anchor="lm")
    pen.text((80, 212), "A workout plan", font=font(68), fill=INK, anchor="lm")
    pen.text((80, 288), "made for you", font=font(68), fill=ORANGE, anchor="lm")
    pen.text((84, 368), "Your level. Your goal. Your time.", font=font(27, "600SemiBold"), fill=INK, anchor="lm")
    figure = raw("squat")
    picture.paste(figure, (1024 - 44 - figure.width, 500 - figure.height))
    picture.save(HERE / "feature-graphic.png", optimize=True)


if __name__ == "__main__":
    feature()
    print("feature-graphic.png")
    for number, (words, name, pop) in enumerate(SHOTS, start=1):
        shot(number, words, name, pop)
        print(f"phone-{number}.png")
