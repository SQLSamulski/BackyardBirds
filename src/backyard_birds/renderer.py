"""A spacious Backyard portrait of the latest recorded species."""

from pathlib import Path

from PIL import Image, ImageDraw

from backyard_birds.artwork import bundled_illustration
from backyard_birds.components import draw_know_more, draw_recent_birds, new_plate
from backyard_birds.fixture import BackyardDay
from backyard_birds.illustrations import HERO_ART_SIZE, INK_STYLES, IllustrationCatalog
from backyard_birds.recent import earlier_species
from backyard_birds.typography import text_box


def render_backyard(day: BackyardDay) -> Image.Image:
    if day.artwork_ink_style not in INK_STYLES:
        raise ValueError("Unknown illustration ink style")
    image = new_plate(day)
    draw = ImageDraw.Draw(image)

    def text(value: str, box: tuple[int, int, int, int], size: int = 18,
             style: str = "sans") -> None:
        text_box(draw, value, box, size, style)

    draw.rounded_rectangle((16, 114, 616, 478), radius=4, outline=0)
    artwork = (IllustrationCatalog(day.artwork_dir).resolve(
        day.featured.scientific_name, size=HERO_ART_SIZE,
        ink_style=day.artwork_ink_style) if day.artwork_dir else None)
    if not artwork or artwork[1] != "Reviewed illustration":
        artwork = bundled_illustration(day.featured.scientific_name,
                                       ink_style=day.artwork_ink_style) or artwork
    if artwork:
        image.paste(artwork[0], (28, 126))
        draw.line((426, 128, 426, 461), fill=0)
    left = 440 if artwork else 28
    text("Latest bird heard", (left, 124, 604, 151), 20, "serif")
    text(day.featured.common_name, (left, 157, 604, 221), 29 if artwork else 34, "serif")
    text(day.featured.scientific_name, (left, 226, 604, 261), 18, "italic")
    if day.recent:
        text("Last heard", (left, 266, 604, 286), 14)
        text(day.recent[0].detail, (left, 290, 604, 328), 15)
    text("Field notes", (left, 321, 604, 348), 21, "serif")
    text(day.fact, (left, 351, 604, 469), 16)

    draw_recent_birds(image, earlier_species(day),
                      empty="No earlier species heard" if day.recent else "No recent detections")
    draw_know_more(image, day.qr_target)
    return image


def save_png(day: BackyardDay, output: Path, screen: str = "backyard") -> None:
    """Render completely before touching the requested output file."""
    from backyard_birds.activity import render_activity
    from backyard_birds.field_guide import render_field_guide

    renderers = {"backyard": render_backyard, "activity": render_activity,
                 "field_guide": render_field_guide}
    if screen not in renderers:
        raise ValueError(f"Unknown screen: {screen}")
    image = renderers[screen](day)
    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(output, format="PNG", optimize=False)
