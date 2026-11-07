"""Deliberate schematic fallback, never presented as approved species artwork."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

HOUSE_STUDY = Path(__file__).with_name("assets") / "house-study.png"


def house_study(size: tuple[int, int] = (160, 81)) -> Image.Image | None:
    """A provisional crop of the owner-supplied updated mock, never a photo upload."""
    try:
        with Image.open(HOUSE_STUDY) as source:
            fitted = ImageOps.contain(source.convert("L"), size, Image.Resampling.LANCZOS)
            return fitted.point(lambda p: 255 if p >= 185 else 0, mode="1")
    except OSError:
        return None


def draw_placeholder(draw: ImageDraw.ImageDraw, origin: tuple[int, int]) -> None:
    """A generic perched bird study, without identifying plumage claims."""
    x, y = origin

    def points(coords: list[tuple[int, int]]) -> list[tuple[int, int]]:
        return [(x + a, y + b) for a, b in coords]

    draw.line(points([(0, 120), (194, 120)]), fill=0, width=2)
    draw.polygon(points([(71, 76), (29, 114), (78, 99)]), fill=1, outline=0, width=2)
    draw.ellipse((x + 61, y + 32, x + 141, y + 103), fill=1, outline=0, width=2)
    draw.ellipse((x + 111, y + 7, x + 156, y + 52), fill=1, outline=0, width=2)
    draw.polygon(points([(154, 22), (180, 30), (154, 34)]), fill=1, outline=0, width=2)
    draw.ellipse((x + 140, y + 21, x + 144, y + 25), fill=0)
    draw.arc((x + 71, y + 44, x + 130, y + 90), 25, 260, fill=0, width=2)
    for offset in range(0, 25, 6):
        draw.line(points([(81 + offset, 55), (75 + offset, 80)]), fill=0)
    draw.line(points([(104, 102), (104, 120), (116, 120)]), fill=0, width=2)
    draw.line(points([(122, 100), (129, 120), (141, 120)]), fill=0, width=2)
