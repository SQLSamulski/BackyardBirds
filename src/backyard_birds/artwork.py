"""Deliberate schematic fallback, never presented as approved species artwork."""

import hashlib
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

HOUSE_STUDY = Path(__file__).with_name("assets") / "house-study.png"
HOUSE_ILLUSTRATION = Path(__file__).with_name("assets") / "property-engraving.png"


def house_illustration(size: tuple[int, int] = (208, 104)) -> Image.Image | None:
    """Owner-accepted property engraving, derived from its full-resolution master."""
    try:
        with Image.open(HOUSE_ILLUSTRATION) as source:
            fitted = ImageOps.contain(source.convert("L"), size, Image.Resampling.LANCZOS)
            # Preserve fine architectural contours at native size without noisy dithering.
            return fitted.point(lambda p: 255 if p >= 230 else 0, mode="1")
    except OSError:
        return None


def bundled_illustration(scientific_name: str, *,
                         ink_style: str = "threshold") -> tuple[Image.Image, str] | None:
    """Only the owner's approved native display assets ship with the application."""
    from backyard_birds.illustrations import HERO_ART_SIZE, derivative, species_key

    try:
        key = species_key(scientific_name)
        root = Path(__file__).with_name("assets") / "illustrations"
        metadata = json.loads((root / f"{key}.json").read_text(encoding="utf-8"))
        value = (root / f"{key}.png").read_bytes()
        if (metadata["species_key"] != key or metadata["status"] != "approved"
                or not all(metadata["review"][flag] for flag in
                           ("field_marks", "license_checked", "native_preview"))
                or hashlib.sha256(value).hexdigest() != metadata["display_sha256"]):
            return None
        with Image.open(root / f"{key}.png") as image:
            if image.mode == "1" and image.size == HERO_ART_SIZE:
                if ink_style != "threshold" and metadata.get("original_file"):
                    original = (root / f"{key}.original.png").read_bytes()
                    if hashlib.sha256(original).hexdigest() != metadata["original_sha256"]:
                        return None
                    return (derivative(original, size=HERO_ART_SIZE, ink_style=ink_style),
                            "Reviewed illustration")
                return image.copy(), "Reviewed illustration"
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return None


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
