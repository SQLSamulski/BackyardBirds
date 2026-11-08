"""Shared field-guide chrome: deterministic header, timestamp and real QR."""

from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw

from backyard_birds.artwork import house_study
from backyard_birds.config import SCREEN_MODE, SCREEN_SIZE
from backyard_birds.fixture import BackyardDay
from backyard_birds.presentation import field_stamp
from backyard_birds.qr import make_qr
from backyard_birds.typography import text_box


def new_plate(day: BackyardDay) -> Image.Image:
    image = Image.new(SCREEN_MODE, SCREEN_SIZE, 1)
    draw_header(image, day)
    return image


def draw_header(image: Image.Image, day: BackyardDay) -> None:
    draw = ImageDraw.Draw(image)

    def text(value: str, box: tuple[int, int, int, int], size: int = 18,
             style: str = "sans") -> None:
        text_box(draw, value, box, size, style)

    text("Brittany's Backyard Birds", (18, 8, 426, 53), 38, "serif")
    text("A living field guide to our home", (20, 55, 426, 79), 19, "italic")
    if day.as_of is None:
        status = f"SAMPLE · {day.date.isoformat()} · {day.timezone}"
    else:
        local = day.as_of.astimezone(ZoneInfo(day.timezone))
        status = f"SAMPLE · {field_stamp(local)}"
        if not day.sample_data:
            label = "Last available" if day.stale else "Updated"
            status = f"{label} · {field_stamp(local)}"
    text(status, (20, 82, 426, 102), 14)
    house = house_study()
    if house is not None:
        image.paste(house, (438, 2))
        text("HOUSE STUDY", (450, 84, 614, 102), 14)
    else:
        draw.rectangle((438, 8, 606, 98), outline=0)
        text("HOUSE ART", (458, 30, 600, 50), 14)
        text("placeholder", (458, 55, 600, 75), 14)
    for x, count, label in [(628, sum(day.hourly), "24h sounds"),
                            (684, day.species, "species"),
                            (740, len(day.rare) if day.sample_data or day.rarity_assessed else "—",
                             "rare here" if day.sample_data or day.rarity_assessed
                             else "rarity")]:
        text(str(count), (x, 14, x + 48, 54), 32, "serif")
        text(label, (x, 59, x + 48, 100), 14)
    draw.line((18, 106, 784, 106), fill=0)


def draw_know_more(image: Image.Image, target: str) -> None:
    """Identical reserved space on every plate; no resampling or ornament in quiet zone."""
    qr = make_qr(target, available=124)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((632, 328, 784, 478), radius=4, outline=0)
    text_box(draw, "Know More", (644, 331, 774, 355), 21, "serif")
    image.paste(qr, (708 - qr.width // 2, 353))
