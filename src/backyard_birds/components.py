"""Shared field-guide chrome: deterministic header, timestamp and real QR."""

from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw

from backyard_birds.artwork import house_study
from backyard_birds.config import SCREEN_MODE, SCREEN_SIZE
from backyard_birds.fixture import BackyardDay
from backyard_birds.presentation import clock_time, field_date
from backyard_birds.qr import make_qr
from backyard_birds.typography import font, text_box


def new_plate(day: BackyardDay) -> Image.Image:
    image = Image.new(SCREEN_MODE, SCREEN_SIZE, 1)
    draw_header(image, day)
    return image


def draw_header(image: Image.Image, day: BackyardDay) -> None:
    draw = ImageDraw.Draw(image)

    def text(value: str, box: tuple[int, int, int, int], size: int = 18,
             style: str = "sans") -> None:
        text_box(draw, value, box, size, style)

    def centered(value: str, left: int, right: int, top: int, bottom: int,
                 size: int, style: str) -> None:
        # Fit a single line before centering, including unusually large counts.
        while size > 14 and font(size, style).getlength(value) > right - left:
            size -= 1
        width = min(right - left, font(size, style).getlength(value))
        text(value, (left + int((right - left - width) / 2), top, right, bottom), size, style)

    text("Our Backyard Birds", (18, 8, 388, 57), 44, "bold")
    text("A living field guide to the birds around our home.",
         (20, 61, 388, 83), 19, "italic")
    if day.as_of is None:
        local_date = day.date
        status = f"SAMPLE · {day.timezone}"
    else:
        local = day.as_of.astimezone(ZoneInfo(day.timezone))
        local_date = local.date()
        status = f"SAMPLE · {clock_time(local)} {local:%Z}"
        if not day.sample_data:
            label = "Last available · STALE" if day.stale else "Updated"
            status = f"{label} · {clock_time(local)} {local:%Z}"
    text(status, (20, 86, 388, 104), 14)
    house = house_study((192, 81))
    if house is not None:
        image.paste(house, (394 + (192 - house.width) // 2, 2))
        centered("HOUSE STUDY", 394, 586, 86, 104, 14, "sans")
    else:
        draw.rectangle((394, 8, 586, 81), outline=0)
        centered("HOUSE ART", 394, 586, 24, 45, 14, "sans")
        centered("placeholder", 394, 586, 51, 72, 14, "sans")
    assessed = day.sample_data or day.rarity_assessed
    for x, count, labels in [(600, sum(day.hourly), ("24h", "sounds")),
                              (664, day.species, ("species", "24h")),
                              (728, len(day.rare) if assessed else "—",
                               ("rare", "here") if assessed else ("rarity", "unknown"))]:
        centered(str(count), x, x + 56, 10, 56, 42, "bold")
        for i, label in enumerate(labels):
            centered(label, x, x + 56, 55 + i * 17, 75 + i * 17, 16, "serif")
    for x in (660, 724):
        draw.line((x, 15, x, 79), fill=0)
    centered(f"{local_date:%a}, {field_date(local_date)}", 600, 784, 86, 104, 16, "serif")
    draw.line((18, 106, 784, 106), fill=0)


def draw_know_more(image: Image.Image, target: str) -> None:
    """Identical reserved space on every plate; no resampling or ornament in quiet zone."""
    qr = make_qr(target, available=124)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((632, 328, 784, 478), radius=4, outline=0)
    text_box(draw, "Know More", (644, 331, 774, 355), 21, "serif")
    image.paste(qr, (708 - qr.width // 2, 353))
