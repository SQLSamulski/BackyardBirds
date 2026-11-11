"""Bundled licensed fonts and bounded text for the native pixel grid."""

import re
from pathlib import Path

from PIL import ImageDraw, ImageFont

FONTS = Path(__file__).with_name("fonts")


def font(size: int, style: str = "sans") -> ImageFont.FreeTypeFont:
    if style == "sans":
        # Pixel fonts must never be interpolated to arbitrary point sizes.
        size = 16 if size >= 16 else 12
    name = {"sans": f"TRMNL{size}-Regular.ttf", "serif": "CrimsonText-Regular.ttf",
            "bold": "CrimsonText-Bold.ttf",
            "italic": "CrimsonText-Italic.ttf"}[style]
    # Pillow's default depends on optional Raqm availability. Keep this English
    # field guide on the same layout engine as the approved Windows M1 preview.
    return ImageFont.truetype(str(FONTS / ("Backyard" + name)), size,
                              layout_engine=ImageFont.Layout.BASIC)


def lines(text: str, face: ImageFont.FreeTypeFont, width: int) -> list[str]:
    """Wrap only at whitespace; keep hyphenated names and individual words intact."""
    result: list[str] = []
    line = ""
    for word in re.findall(r"\S+(?:\u00a0\S+)*", text):
        word = word.replace("\u00a0", " ")
        if line and face.getlength(f"{line} {word}") <= width:
            line += " " + word
            continue
        if line:
            result.append(line)
        line = word
    if line:
        result.append(line)
    return result


def text_box(
    draw: ImageDraw.ImageDraw, text: str, box: tuple[int, int, int, int],
    size: int = 18, style: str = "sans", minimum: int = 14, *, rarity: str | None = None,
) -> tuple[str, ...]:
    """Fit without spilling; ellipsize pathological content at the readable floor.

    Sans uses only native 16/12px strikes (legacy 14/15px requests select 12).
    Serif styles retain continuous size fitting and the supplied minimum.
    """
    x, y, right, bottom = box
    text = rarity_text(text, rarity)
    sizes = ([16, 12] if size >= 16 else [12]) if style == "sans" else range(
        size, minimum - 1, -1)
    for px in sizes:
        face = font(px, style)
        wrapped = lines(text, face, right - x)
        step = px + (2 if style == "sans" else 3)
        capacity = (bottom - y) // step
        if len(wrapped) <= capacity and all(face.getlength(line) <= right - x for line in wrapped):
            break
    if capacity < 1:
        raise ValueError("text box has no room at minimum font size")
    if len(wrapped) > capacity:
        wrapped = wrapped[:capacity]
        last = wrapped[-1]
        while last and face.getlength(last + "…") > right - x:
            last = last[:-1]
        wrapped[-1] = last + "…"
    # A pathological token may still be too wide at the readable floor. Truncate
    # visibly instead of inventing a word break or painting over another panel.
    for i, line in enumerate(wrapped):
        if face.getlength(line) > right - x:
            while line and face.getlength(line + "…") > right - x:
                line = line[:-1]
            wrapped[i] = line + "…"
    for i, line in enumerate(wrapped):
        draw.text((x, y + i * step), line, font=face, fill=0, anchor="lt")
    return tuple(wrapped)


def rarity_text(text: str, rarity: str | None) -> str:
    """Attach a glyph with a nonbreaking ordinary text space."""
    return text + ({"rare": "\u00a0☆", "very_rare": "\u00a0★"}.get(rarity, ""))
