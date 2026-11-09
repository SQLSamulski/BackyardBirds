"""Cached seasonal garden studies for reserved E1003 whitespace only."""

import hashlib
import io
import json
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont, ImageOps

from backyard_birds.fixture import BackyardDay
from backyard_birds.typography import FONTS

ASSETS = Path(__file__).with_name("assets") / "botanicals"


def _local_date(day: BackyardDay):
    return day.as_of.astimezone(ZoneInfo(day.timezone)).date() if day.as_of else day.date


def season_for(day: BackyardDay) -> str:
    return ("winter", "spring", "summer", "autumn")[(_local_date(day).month % 12) // 3]


@lru_cache(maxsize=24)
def _master(season: str, day_index: int, root: Path) -> tuple[Image.Image, str] | None:
    try:
        metadata = json.loads((root / "provenance.json").read_text("utf-8"))
        variants = metadata["seasons"][season]["variants"]
        if not variants:
            return None
        selected = variants[day_index % len(variants)]
        filename = selected["file"]
        if Path(filename).name != filename or not filename.endswith(".png"):
            return None
        data = (root / filename).read_bytes()
        if hashlib.sha256(data).hexdigest() != selected["sha256"]:
            return None
        caption = selected["caption"]
        if not isinstance(caption, str) or not caption.strip():
            return None
        with Image.open(io.BytesIO(data)) as image:
            return image.convert("RGB"), caption
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return None


def draw_botanical(image: Image.Image, day: BackyardDay,
                   box: tuple[int, int, int, int], *, root: Path = ASSETS) -> bool:
    """Never shrink, crop, obscure or paint through existing bird/data ink to add decoration."""
    left, top, right, bottom = box
    guard = (max(0, left-8), max(0, top-8), min(image.width, right+8),
             min(image.height, bottom+8))
    if image.crop(guard).convert("L").getextrema()[0] < 245:
        return False
    selected = _master(season_for(day), (_local_date(day).day-1) % 6, root)
    if selected is None:
        return False
    master, caption = selected
    face = ImageFont.truetype(str(FONTS / "CrimsonText-Italic.ttf"), 24,
                              layout_engine=ImageFont.Layout.BASIC)
    if face.getlength(caption) > right-left:
        face = ImageFont.truetype(str(FONTS / "CrimsonText-Italic.ttf"), 20,
                                  layout_engine=ImageFont.Layout.BASIC)
    if face.getlength(caption) > right-left:
        return False
    ink = master.convert("L").point(lambda value: 255 if value < 245 else 0).getbbox()
    if ink is None:
        return False
    master = master.crop(ink)
    ornament = ImageOps.contain(master, (right-left, bottom-top-34), Image.Resampling.LANCZOS)
    art_left = right-ornament.width
    image.paste(ornament, (art_left,
                           top+(bottom-top-34-ornament.height)//2))
    caption_left = max(left, min(right-face.getlength(caption),
                                art_left+(ornament.width-face.getlength(caption))/2))
    ImageDraw.Draw(image).text((caption_left, bottom-26),
                               caption, font=face, fill="black", anchor="lt")
    return True
