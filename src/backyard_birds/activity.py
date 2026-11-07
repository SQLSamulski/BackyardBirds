"""Offline per-species activity plate with a truly monochrome heatmap."""

from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw

from backyard_birds.components import draw_know_more, new_plate
from backyard_birds.fixture import ActivitySpecies, BackyardDay
from backyard_birds.typography import text_box


def ranked_species(day: BackyardDay, limit: int = 6) -> tuple[ActivitySpecies, ...]:
    """Rank supplied totals with a stable scientific-name tie break; no novelty rules."""
    ordered = sorted((r for r in day.activity_species if sum(r.hourly)),
                     key=lambda r: (-sum(r.hourly), r.bird.scientific_name))
    return tuple(ordered[:limit])


def hour_labels(day: BackyardDay) -> tuple[str, ...]:
    if day.bin_starts:
        zone = ZoneInfo(day.timezone)
        pattern = "%H" if day.sample_data else "%H:%M"
        return tuple(t.astimezone(zone).strftime(pattern) for t in day.bin_starts)
    return tuple(str(i + 1) for i in range(24))


def draw_cell(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], count: int) -> None:
    """Absolute event-count levels: blank, one dot, two dots, stripes, solid."""
    x, y, right, bottom = box
    draw.rectangle(box, fill=1, outline=0)
    middle = (x + right) // 2
    if count == 1:
        cy = (y + bottom) // 2
        draw.rectangle((middle - 1, cy - 1, middle + 1, cy + 1), fill=0)
    elif count == 2:
        for cy in (y + 7, bottom - 7):
            draw.rectangle((middle - 1, cy - 1, middle + 1, cy + 1), fill=0)
    elif count == 3:
        for stripe in range(x + 3, right - 1, 4):
            draw.line((stripe, y + 3, stripe, bottom - 3), fill=0)
    elif count >= 4:
        draw.rectangle((x + 2, y + 2, right - 2, bottom - 2), fill=0)


def render_activity(day: BackyardDay) -> Image.Image:
    if day.activity_qr is None:
        raise ValueError("Activity needs qr_targets.activity; use sample_collection.json")
    image = new_plate(day)
    draw = ImageDraw.Draw(image)

    def text(value: str, box: tuple[int, int, int, int], size: int = 18,
             style: str = "sans") -> None:
        text_box(draw, value, box, size, style)

    draw.rounded_rectangle((16, 114, 616, 478), radius=4, outline=0)
    text("Bird Activity", (28, 123, 604, 161), 31, "serif")
    if day.bin_starts and day.as_of:
        zone = ZoneInfo(day.timezone)
        start, end = day.bin_starts[0].astimezone(zone), day.as_of.astimezone(zone)
        caption = f"{start:%m-%d %H:%M %Z} → {end:%m-%d %H:%M %Z} · UTC order"
    else:
        caption = "24 supplied hourly bins · fixture order; clock times unavailable"
    text(caption, (28, 164, 604, 187), 14)
    text("Species", (28, 191, 180, 213), 16)
    text("N", (196, 191, 221, 213), 16)
    draw.line((187, 215, 187, 421), fill=0)
    ticks = (0, 4, 8, 12, 16, 20, 23) if day.sample_data else (0, 4, 8, 12, 16, 20)
    labels = hour_labels(day)
    for i in ticks:
        width = 26 if day.sample_data else 47
        text(labels[i], (224 + i * 15, 191, 224 + i * 15 + width, 213), 14)
    rows = ranked_species(day)
    if not rows:
        message = (("No sound events in sample" if day.sample_data else "No sound events in 24h")
                   if not sum(day.hourly)
                   else "Per-species activity not supplied")
        text(message, (28, 256, 604, 302), 22, "serif")
    for row_index, row in enumerate(rows):
        y = 218 + row_index * 35
        text(row.bird.common_name, (28, y, 182, y + 34), 16)
        text(str(sum(row.hourly)), (196, y + 3, 221, y + 27), 16)
        for i, count in enumerate(row.hourly):
            draw_cell(draw, (224 + i * 15, y, 236 + i * 15, y + 26), count)

    text("Events/bin", (28, 438, 114, 459), 14)
    for i, label in enumerate(("0", "1", "2", "3", "4+")):
        x = 120 + i * 59
        draw_cell(draw, (x, 436, x + 12, 458), i)
        text(label, (x + 18, 439, x + 52, 459), 14)
    text(f"Top {len(rows)} of {day.species} · row N = 24h sound events",
         (28, 460, 604, 477), 14)

    draw.rounded_rectangle((632, 114, 784, 316), radius=4, outline=0)
    text("Recently heard", (644, 123, 774, 151), 22, "serif")
    if not day.recent:
        text("No recent detections", (644, 167, 774, 228), 17)
    for i, bird in enumerate(day.recent[:3] if day.sample_data else day.recent[:2]):
        y = 164 + i * (48 if day.sample_data else 72)
        text(bird.common_name, (644, y, 774, y + (23 if day.sample_data else 39)), 16)
        text(bird.detail, (644, y + (24 if day.sample_data else 40),
                           774, y + (44 if day.sample_data else 72)), 14)
    draw_know_more(image, day.activity_qr)
    return image
