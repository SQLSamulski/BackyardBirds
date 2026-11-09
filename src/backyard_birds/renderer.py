"""A spacious Backyard portrait of the latest recorded species."""

from pathlib import Path

from PIL import Image, ImageDraw

from backyard_birds.artwork import bundled_illustration, draw_placeholder
from backyard_birds.components import draw_know_more, new_plate
from backyard_birds.fixture import BackyardDay
from backyard_birds.illustrations import HERO_ART_SIZE, IllustrationCatalog
from backyard_birds.presentation import recent_time
from backyard_birds.recent import earlier_species
from backyard_birds.typography import text_box


def render_backyard(day: BackyardDay) -> Image.Image:
    image = new_plate(day)
    draw = ImageDraw.Draw(image)

    def text(value: str, box: tuple[int, int, int, int], size: int = 18,
             style: str = "sans") -> None:
        text_box(draw, value, box, size, style)

    draw.rounded_rectangle((16, 114, 616, 478), radius=4, outline=0)
    text("Latest bird heard", (440, 124, 604, 151), 20, "serif")
    text(day.featured.common_name, (440, 157, 604, 221), 29, "serif")
    text(day.featured.scientific_name, (440, 226, 604, 261), 18, "italic")
    artwork = (IllustrationCatalog(day.artwork_dir).resolve(
        day.featured.scientific_name, size=HERO_ART_SIZE) if day.artwork_dir else None)
    if not artwork or artwork[1] != "Reviewed illustration":
        artwork = bundled_illustration(day.featured.scientific_name) or artwork
    if artwork:
        image.paste(artwork[0], (28, 126))
    else:
        draw_placeholder(draw, (120, 237))
        text("Illustration pending", (28, 449, 414, 470), 14)
    draw.line((426, 128, 426, 461), fill=0)
    if day.recent:
        text("Last heard", (440, 266, 604, 286), 14)
        text(day.recent[0].detail, (440, 290, 604, 328), 15)
    text("Field notes", (440, 333, 604, 360), 21, "serif")
    text(day.fact, (440, 365, 604, 469), 18)

    draw.rounded_rectangle((632, 114, 784, 316), radius=4, outline=0)
    text("Recently heard", (644, 122, 774, 151), 22, "serif")
    recent = earlier_species(day)
    if not recent:
        text("No earlier species heard" if day.recent else "No recent detections",
             (644, 166, 774, 236), 17)
    for i, bird in enumerate(recent):
        y = 160 + i * 74
        text(bird.common_name, (644, y, 774, y + 40), 16)
        text(recent_time(bird.detail), (644, y + 41, 774, y + 75), 14)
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
