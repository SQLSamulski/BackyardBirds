"""Offline catalog plate: supplied history, never inferred first-ever discoveries."""

from PIL import Image, ImageDraw

from backyard_birds.artwork import draw_placeholder
from backyard_birds.components import draw_know_more, new_plate
from backyard_birds.fixture import BackyardDay, CatalogEntry
from backyard_birds.typography import text_box


def featured_entry(day: BackyardDay) -> CatalogEntry | None:
    key = day.guide_feature or day.featured.scientific_name
    return next((e for e in day.catalog if e.bird.scientific_name == key), None)


def render_field_guide(day: BackyardDay) -> Image.Image:
    image = new_plate(day)
    draw = ImageDraw.Draw(image)
    entry = featured_entry(day)
    bird, fact = (entry.bird, entry.fact) if entry else (day.featured, day.fact)

    def text(value: str, box: tuple[int, int, int, int], size: int = 18,
             style: str = "sans") -> None:
        text_box(draw, value, box, size, style)

    draw.rounded_rectangle((16, 114, 492, 360), radius=4, outline=0)
    text("Field Guide", (28, 122, 218, 160), 30, "serif")
    context = (day.feature_context if day.catalog_history
               else entry.context if entry else "History not supplied")
    text(context, (28, 160, 214, 180), 14)
    draw_placeholder(draw, (26, 184))
    text("ART PLACEHOLDER", (28, 309, 214, 329), 14)
    draw.line((222, 128, 222, 348), fill=0)
    text(bird.common_name, (236, 137, 480, 210), 29, "serif")
    text(bird.scientific_name, (236, 214, 480, 241), 21, "italic")
    text(fact, (236, 246, 480, 337), 18)
    if entry:
        label = "Record" if day.catalog_history else "Since" if day.sample_data else "In window"
        text(f"{label} {entry.recorded_since.isoformat()}", (28, 329, 214, 347), 14)
        text(f"Last {entry.last_recorded.isoformat()}", (28, 346, 214, 364), 14)
        label = "history" if day.sample_data or day.catalog_history else "24h"
        text(f"{entry.events} {label} sound events", (236, 340, 480, 358), 14)
    else:
        text("No catalog dates available", (28, 335, 214, 358), 14)

    draw.rounded_rectangle((508, 114, 784, 316), radius=4, outline=0)
    text("Backyard Catalog" if day.sample_data or day.catalog_history else "24h Species",
         (520, 122, 728, 154), 25, "serif")
    text(f"{min(4, len(day.catalog))}/{len(day.catalog)}", (737, 129, 774, 150), 14)
    if not day.catalog:
        text("No catalog history supplied", (520, 174, 772, 232), 19)
    ordered = sorted(day.catalog, key=lambda e: (e.catalog_id, e.bird.scientific_name))
    for i, record in enumerate(ordered[:4]):
        y = 158 + i * 38
        text(record.catalog_id, (520, y + 3, 552, y + 24), 14)
        text(record.bird.common_name, (558, y, 774, y + 21), 17, "serif")
        text(record.bird.scientific_name, (558, y + 20, 774, y + 38), 14, "italic")

    draw.rounded_rectangle((16, 372, 616, 478), radius=4, outline=0)
    history_title = ("Recorded since · sample history" if day.sample_data else
                     "Retained history · earliest dates" if day.catalog_history else
                     "Heard in last 24h · window dates")
    text(history_title, (28, 380, 604, 410), 23, "serif")
    recent = sorted(day.catalog, key=lambda e: (e.recorded_since, e.bird.scientific_name),
                    reverse=True)[:3]
    if not recent:
        text("No catalog history supplied", (28, 425, 604, 464), 18)
    for i, record in enumerate(recent):
        x = 28 + i * 194
        if i:
            draw.line((x - 8, 417, x - 8, 466), fill=0)
        text(record.bird.common_name, (x, 415, x + 178, 458), 18, "serif")
        text(record.recorded_since.isoformat(), (x, 459, x + 178, 477), 14)
    draw_know_more(image, entry.qr_target if entry else day.qr_target)
    return image
