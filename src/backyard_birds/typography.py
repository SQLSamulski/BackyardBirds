"""Bundled licensed fonts and bounded text for the native pixel grid."""

from pathlib import Path

from PIL import ImageDraw, ImageFont

from backyard_birds.markers import draw_rarity_star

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
    return ImageFont.truetype(str(FONTS / name), size, layout_engine=ImageFont.Layout.BASIC)


def lines(text: str, face: ImageFont.FreeTypeFont, width: int) -> list[str]:
    """Wrap only at whitespace; keep hyphenated names and individual words intact."""
    result: list[str] = []
    line = ""
    for word in text.split():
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
    if rarity:
        right -= 18  # 12px star and a consistent 6px gap after the final line.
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
    if rarity and len(wrapped) == 1:
        ink_bounds = face.getbbox(wrapped[0], anchor="lt")
        y += max(0, 13-(ink_bounds[3]-ink_bounds[1]))
    for i, line in enumerate(wrapped):
        draw.text((x, y + i * step), line, font=face, fill=0, anchor="lt")
    if rarity and wrapped:
        last_y = y + (len(wrapped)-1)*step
        bounds = draw.textbbox((x, last_y), wrapped[-1], font=face, anchor="lt")
        ink = face.getmask(wrapped[-1]).getbbox()
        draw_rarity_star(draw, bounds[0]+ink[2]+6, bounds[3]-1,
                         filled=rarity == "very_rare")
    return tuple(wrapped)
