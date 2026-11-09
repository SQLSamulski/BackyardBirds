"""A species register and small daily study, distinct from the Backyard portrait."""

from PIL import Image, ImageDraw

from backyard_birds.accounts import STUDY_NOTES
from backyard_birds.components import draw_know_more, light_divider, new_plate
from backyard_birds.fixture import BackyardDay, CatalogEntry
from backyard_birds.presentation import field_date
from backyard_birds.typography import font, text_box


def featured_entry(day: BackyardDay) -> CatalogEntry | None:
    """Rotate a sourced study daily, independently of today's Backyard feature."""
    if day.catalog_history:
        choices = sorted((e for e in day.catalog if e.bird.scientific_name in STUDY_NOTES
                          and e.bird.scientific_name != day.featured.scientific_name),
                         key=lambda e: e.bird.scientific_name)
        if choices:
            return choices[day.date.toordinal() % len(choices)]
    key = day.guide_feature or day.featured.scientific_name
    return next((e for e in day.catalog if e.bird.scientific_name == key), None)


def register_entries(day: BackyardDay) -> tuple[CatalogEntry, ...]:
    """Show the five latest additions by earliest available date; never label discoveries."""
    return tuple(sorted(day.catalog,
                        key=lambda e: (-e.recorded_since.toordinal(), e.bird.scientific_name))[:5])


def uncommon_species(day: BackyardDay) -> set[str]:
    """Historical recorded frequency, independent of current-window rarity/confirmation."""
    if day.stale:
        return set()
    return {entry.bird.scientific_name for entry in day.catalog if entry.uncommon_here is True}


def draw_star(draw: ImageDraw.ImageDraw, x: int, y: int) -> None:
    """Native 12px ink star, independent of font glyph availability."""
    points = [(0, -6), (2, -2), (6, -2), (3, 1), (4, 6),
              (0, 3), (-4, 6), (-3, 1), (-6, -2), (-2, -2)]
    draw.polygon([(x + dx, y + dy) for dx, dy in points], fill=0)


def render_field_guide(day: BackyardDay) -> Image.Image:
    image = new_plate(day)
    draw = ImageDraw.Draw(image)

    def text(value: str, box: tuple[int, int, int, int], size: int = 18,
             style: str = "sans") -> None:
        text_box(draw, value, box, size, style)

    draw.rounded_rectangle((16, 114, 616, 478), radius=4, outline=0)
    text("Field Guide · Species Register", (28, 122, 604, 161), 30, "serif")
    scope = "Our backyard records" if day.catalog_history or day.sample_data else "Past 24 hours"
    text(f"{scope} · {len(day.catalog)} species · {min(5, len(day.catalog))} latest additions",
         (28, 164, 604, 187), 15)
    text("Species", (46, 194, 386, 215), 16)
    text("First recorded", (398, 194, 500, 215), 14)
    text("Last heard", (512, 194, 604, 215), 14)
    draw.line((28, 217, 604, 217), fill=0)
    entries = register_entries(day)
    uncommon = uncommon_species(day)
    if not entries:
        text("No species records available yet", (28, 256, 604, 302), 24, "serif")
    for i, entry in enumerate(entries):
        y = 220 + i * 43
        if entry.bird.scientific_name in uncommon:
            draw_star(draw, 35, y + 9)
        text(entry.bird.common_name, (46, y, 386, y + 23), 20, "serif")
        text(entry.bird.scientific_name, (46, y + 21, 386, y + 39), 14, "italic")
        text(field_date(entry.recorded_since), (398, y + 4, 500, y + 25), 14)
        text(field_date(entry.last_recorded), (512, y + 4, 604, y + 25), 14)
    draw.line((28, 432, 604, 432), fill=0)
    text("First recorded: earliest available record, not first visit.", (28, 437, 604, 455), 14)
    text("All species included; rarity is assessed separately.", (28, 456, 604, 474), 14)
    legend_bounds = font(12).getbbox("Rare", anchor="lt")
    draw_star(draw, 458, round(456 + (legend_bounds[1] + legend_bounds[3] - 1) / 2))
    text("Rare", (472, 456, 604, 474), 12)

    entry = featured_entry(day)
    draw.rounded_rectangle((632, 114, 784, 478), radius=4, outline=0)
    text("Species study", (644, 122, 774, 149), 21, "serif")
    if entry:
        text(entry.bird.common_name, (644, 154, 774, 202), 18, "serif")
        text(entry.bird.scientific_name, (644, 205, 774, 239), 14, "italic")
        note = STUDY_NOTES.get(entry.bird.scientific_name,
                               "Listen closely. Explore this bird's recorded sounds below.")
        text(note, (644, 242, 774, 313), 14)
    else:
        text("A new page awaits the next recorded bird.", (644, 167, 774, 292), 17, "serif")
    light_divider(draw, 644, 774, 316)
    draw_know_more(image, entry.qr_target if entry else day.qr_target,
                   title="Learn More", frame=False)
    return image
