"""The offline Backyard plate, laid out directly at 800 × 480."""

from pathlib import Path

from PIL import Image, ImageDraw

from backyard_birds.artwork import draw_placeholder, house_study
from backyard_birds.config import SCREEN_MODE, SCREEN_SIZE
from backyard_birds.fixture import BackyardDay
from backyard_birds.qr import make_qr
from backyard_birds.typography import text_box


def activity_bars(counts: tuple[int, ...]) -> list[tuple[int, int, int, int] | None]:
    """Zero bins stay blank; nonzero bars share a labelled maximum scale."""
    peak = max(counts, default=0)
    return [
        (38 + i * 23, 428 - max(1, round(n / peak * 48)), 53 + i * 23, 428)
        if n else None for i, n in enumerate(counts)
    ]


def render_backyard(day: BackyardDay) -> Image.Image:
    image = Image.new(SCREEN_MODE, SCREEN_SIZE, 1)
    draw = ImageDraw.Draw(image)

    def text(value: str, box: tuple[int, int, int, int], size: int = 18,
             style: str = "sans") -> None:
        text_box(draw, value, box, size, style)

    text("Brittany's Backyard Birds", (18, 8, 426, 53), 38, "serif")
    text("A living field guide to our home", (20, 55, 426, 79), 19, "italic")
    text(f"SAMPLE · {day.date.isoformat()} · {day.timezone}", (20, 82, 426, 102), 14)
    house = house_study()
    if house is not None:
        image.paste(house, (438, 2))
        text("HOUSE STUDY", (450, 84, 614, 102), 14)
    else:
        draw.rectangle((438, 8, 606, 98), outline=0)
        text("HOUSE ART", (458, 30, 600, 50), 14)
        text("placeholder", (458, 55, 600, 75), 14)
    for x, count, label in [(628, sum(day.hourly), "24h sounds"),
                            (684, day.species, "species"), (740, len(day.rare), "rare here")]:
        text(str(count), (x, 14, x + 48, 54), 32, "serif")
        text(label, (x, 59, x + 48, 100), 14)
    draw.line((18, 106, 784, 106), fill=0)

    draw.rounded_rectangle((16, 114, 514, 316), radius=4, outline=0)
    draw.line((222, 128, 222, 302), fill=0)
    draw_placeholder(draw, (26, 153))
    text("ART PLACEHOLDER", (28, 291, 214, 311), 14)
    text("Featured sound", (238, 122, 502, 143), 16)
    text(day.featured.common_name, (238, 147, 502, 185), 31, "serif")
    text(day.featured.scientific_name, (238, 188, 502, 215), 22, "italic")
    text(day.fact, (238, 222, 502, 310), 18)

    draw.rounded_rectangle((530, 114, 784, 240), radius=4, outline=0)
    text("Recently heard", (542, 120, 774, 150), 25, "serif")
    draw.line((542, 149, 772, 149), fill=0)
    if not day.recent:
        text("No recent detections", (542, 164, 772, 214), 18)
    for i, bird in enumerate(day.recent[:3]):
        y = 157 + i * 26
        text(bird.common_name, (542, y, 704, y + 24), 17)
        text(bird.detail, (712, y + 1, 774, y + 22), 14)

    draw.rounded_rectangle((530, 252, 784, 316), radius=4, outline=0)
    text("Rare in this yard", (542, 257, 704, 282), 21, "serif")
    if day.rare:
        bird = day.rare[0]
        text(bird.detail, (712, 260, 774, 281), 14)
        text(bird.common_name, (542, 286, 774, 310), 18)
    else:
        text("No rare finds in sample", (542, 286, 774, 310), 18)

    draw.rounded_rectangle((16, 328, 616, 478), radius=4, outline=0)
    text("24-hour activity", (28, 338, 234, 371), 25, "serif")
    text("24 bins · fixture order", (266, 345, 604, 368), 16, "italic")
    for bar in activity_bars(day.hourly):
        if bar:
            draw.rectangle(bar, fill=0)
    draw.line((36, 429, 590, 429), fill=0)
    text(f"Peak {max(day.hourly)} sound events/hour", (28, 436, 604, 456), 14)
    text("Updated: sample date only · QR: example URL", (28, 459, 604, 477), 14)
    draw.rounded_rectangle((632, 328, 784, 478), radius=4, outline=0)
    text("Know More", (644, 331, 774, 355), 21, "serif")
    qr = make_qr(day.qr_target, available=124)
    image.paste(qr, (708 - qr.width // 2, 353))
    return image


def save_png(day: BackyardDay, output: Path) -> None:
    """Render completely before touching the requested output file."""
    image = render_backyard(day)
    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(output, format="PNG", optimize=False)
