"""Bundled licensed fonts and bounded text for the native pixel grid."""

from pathlib import Path

from PIL import ImageDraw, ImageFont

FONTS = Path(__file__).with_name("fonts")


def font(size: int, style: str = "sans") -> ImageFont.FreeTypeFont:
    name = {"sans": "LiberationSans-Regular.ttf", "serif": "CrimsonText-Regular.ttf",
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
    size: int = 18, style: str = "sans", minimum: int = 14,
) -> tuple[str, ...]:
    """Fit without spilling; ellipsize pathological content at the readable floor."""
    x, y, right, bottom = box
    for px in range(size, minimum - 1, -1):
        face = font(px, style)
        wrapped = lines(text, face, right - x)
        step = px + 3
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
