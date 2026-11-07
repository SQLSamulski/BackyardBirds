"""The offline Backyard plate, laid out directly at 800 × 480."""

from pathlib import Path

from PIL import Image, ImageDraw

from backyard_birds.artwork import draw_placeholder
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

    text("Brittany's Backyard Birds", (22, 12, 650, 52), 34, "serif")
    text(f"SAMPLE DATA · {day.date.isoformat()} · {day.timezone}", (24, 53, 655, 74), 14)
    draw.rectangle((674, 14, 776, 68), outline=0)
    text("HOUSE ART", (684, 22, 770, 42), 14)
    text("placeholder", (686, 44, 770, 64), 14)
    draw.line((24, 80, 776, 80), fill=0, width=2)
    text("THE BACKYARD  /  FEATURED SOUND", (24, 90, 490, 110), 14)
    text(day.featured.common_name, (24, 113, 490, 153), 30, "serif")
    text(day.featured.scientific_name, (24, 154, 490, 182), 22, "italic")
    draw_placeholder(draw, (29, 177))
    text("ART PLACEHOLDER", (28, 308, 223, 328), 14)
    text(day.fact, (244, 190, 490, 324), 18)
    draw.line((510, 94, 510, 316), fill=0)
    text("Recently heard", (532, 88, 776, 120), 25, "serif")
    if not day.recent:
        text("No recent detections", (532, 130, 776, 180), 18)
    for i, bird in enumerate(day.recent[:3]):
        y = 126 + i * 40
        text(bird.common_name, (532, y, 776, y + 24), 18)
        text(bird.detail, (532, y + 23, 776, y + 42), 14)
    draw.line((532, 250, 776, 250), fill=0)
    text("Backyard rare find", (532, 255, 776, 283), 23, "serif")
    if day.rare:
        bird = day.rare[0]
        text(bird.common_name, (532, 283, 776, 307), 18)
        text(f"{bird.detail} · Infrequent here", (532, 307, 776, 327), 14)
    else:
        text("No rare finds in sample", (532, 283, 776, 327), 18)
    draw.line((24, 336, 602, 336), fill=0)
    text("24-hour activity", (24, 343, 218, 373), 24, "serif")
    text(f"{sum(day.hourly)} sound events · {day.species} species",
         (240, 346, 602, 369), 17)
    for bar in activity_bars(day.hourly):
        if bar:
            draw.rectangle(bar, fill=0)
    draw.line((36, 429, 590, 429), fill=0)
    text(f"24 hourly bins · fixture order · peak {max(day.hourly)}/hour",
         (24, 435, 604, 455), 14)
    text("Updated: sample date only · QR: example URL", (24, 459, 610, 479), 14)
    qr = make_qr(day.qr_target, available=128)
    image.paste(qr, (706 - qr.width // 2, 354))
    text("Know More", (640, 328, 777, 355), 23, "serif")
    return image


def save_png(day: BackyardDay, output: Path) -> None:
    """Render completely before touching the requested output file."""
    image = render_backyard(day)
    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(output, format="PNG", optimize=False)
