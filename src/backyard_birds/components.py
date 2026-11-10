"""Shared field-guide chrome: deterministic header, timestamp and real QR."""

from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw

from backyard_birds.artwork import house_illustration, house_study
from backyard_birds.config import SCREEN_MODE, SCREEN_SIZE
from backyard_birds.fixture import BackyardDay, Bird
from backyard_birds.presentation import clock_time, field_date
from backyard_birds.qr import make_qr
from backyard_birds.rarity import notable_count, notable_species, rating_label
from backyard_birds.recent import MAX_RECENT_SPECIES, observation_label
from backyard_birds.typography import font, lines, text_box

QR_TOP = 354


def light_divider(draw: ImageDraw.ImageDraw, left: int, right: int, y: int) -> None:
    """Sparse one-pixel ink rule: visually light while staying genuinely 1-bit."""
    for x in range(left, right + 1, 3):
        draw.point((x, y), fill=0)


def draw_recent_birds(image: Image.Image, birds: tuple[Bird, ...], *,
                      empty: str = "No recent detections", day: BackyardDay | None = None) -> None:
    """Up to five complete 12px name/time groups, packed by actual wrapped height."""
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((632, 114, 784, 316), radius=4, outline=0)
    text_box(draw, "Recently heard", (644, 124, 774, 151), 20, "serif")
    if not birds:
        text_box(draw, empty, (644, 166, 774, 236), 12)
    y = 151
    for i, bird in enumerate(birds[:MAX_RECENT_SPECIES]):
        marked = day is not None and bird.scientific_name in notable_species(day)
        name_width = 116 if marked else 130
        name_rows = min(2, max(1, len(lines(bird.common_name, font(12), name_width))))
        label = observation_label(bird)
        category = rating_label(day, bird.scientific_name) if day else None
        if category:
            label = f"{category} · {label}"
        time_rows = min(2, max(1, len(lines(label, font(12), 130))))
        time_y = y + name_rows * 14
        bottom = time_y + time_rows * 14
        if bottom > 312:
            break  # Never paint a partial name/time group or intrude on the QR panel.
        if i:
            light_divider(draw, 644, 774, y - 2)
        text_box(draw, bird.common_name, (644, y, 644 + name_width, time_y), 12)
        if marked:
            from backyard_birds.field_guide import draw_star
            draw_star(draw, 768, y + 6)
        text_box(draw, label, (644, time_y, 774, bottom), 12)
        y = bottom + 1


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

    text("Our Backyard Birds", (18, 8, 378, 57), 42, "bold")
    text("A living field guide to the birds around our home.",
         (20, 61, 378, 83), 19, "italic")
    if day.as_of is None:
        status = f"SAMPLE · {field_date(day.date)} · {day.timezone}"
    else:
        local = day.as_of.astimezone(ZoneInfo(day.timezone))
        stamp = f"{field_date(local.date())} · {clock_time(local)} {local:%Z}"
        status = f"SAMPLE · {stamp}"
        if not day.sample_data:
            label = ("REPLAY" if day.historical_replay else
                     "Last available · STALE" if day.stale else "Updated")
            status = f"{label} · {stamp}"
    text(status, (20, 86, 378, 104), 14)
    house = house_illustration((208, 104))
    if house is not None:
        image.paste(house, (382 + (208 - house.width) // 2, 1))
    else:
        house = house_study((192, 81))
        if house is not None:
            image.paste(house, (390 + (192 - house.width) // 2, 2))
            centered("HOUSE STUDY", 382, 590, 86, 104, 14, "sans")
        else:
            draw.rectangle((382, 8, 590, 81), outline=0)
            centered("HOUSE ART", 382, 590, 24, 45, 14, "sans")
            centered("placeholder", 382, 590, 51, 72, 14, "sans")
    for x, count, labels in [(600, sum(day.hourly), ("24h", "sounds")),
                              (664, day.species, ("species", "24h")),
                              (728, notable_count(day), ("notable", "24h"))]:
        centered(str(count), x, x + 56, 12, 62, 46, "bold")
        for i, label in enumerate(labels):
            centered(label, x, x + 56, 62 + i * 20, 85 + i * 20, 18, "serif")
    for x in (660, 724):
        draw.line((x, 15, x, 100), fill=0)
    draw.line((18, 106, 784, 106), fill=0)


def draw_know_more(image: Image.Image, target: str, *, title: str = "Detection Details",
                   frame: bool = True) -> None:
    """Shared QR geometry; labels/frame adapt without touching the code or quiet zone."""
    qr = make_qr(target, available=124)
    draw = ImageDraw.Draw(image)
    if frame:
        draw.rounded_rectangle((632, 320, 784, 478), radius=4, outline=0)
    size = 20
    while font(size, "serif").getlength(title) > 140:
        size -= 1
    bounds = font(size, "serif").getbbox(title, anchor="lt")
    left = round(708 - (bounds[0] + bounds[2]) / 2)
    text_box(draw, title, (left, 326, 778, 350), size, "serif")
    image.paste(qr, (708 - qr.width // 2, QR_TOP))
