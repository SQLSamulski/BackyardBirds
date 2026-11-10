"""A spacious Backyard portrait of the latest recorded species."""

from pathlib import Path

from PIL import Image, ImageDraw

from backyard_birds.artwork import bundled_illustration
from backyard_birds.components import draw_know_more, draw_recent_birds, new_plate
from backyard_birds.fixture import BackyardDay
from backyard_birds.illustrations import HERO_ART_SIZE, INK_STYLES, IllustrationCatalog
from backyard_birds.rarity import notable_species, species_rarity_label
from backyard_birds.recent import earlier_species, last_heard_label, recent_species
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
    selected = (IllustrationCatalog(day.artwork_dir).selected_sunburst(
        day.featured.scientific_name) if day.artwork_dir else None)
    if selected is None and (not artwork or artwork[1] != "Reviewed illustration"):
        artwork = bundled_illustration(day.featured.scientific_name,
                                       ink_style=day.artwork_ink_style) or artwork
    if artwork:
        image.paste(artwork[0], (28, 126))
        if day.first_observation and not day.stale:
            # Both fine rules sit outside the complete animal's 386×340 plate.
            draw.rectangle((24, 122, 418, 470), outline=0)
            draw.rectangle((26, 124, 416, 468), outline=0)
        draw.line((426, 128, 426, 461), fill=0)
    left = 440 if artwork else 28
    first_observation = day.first_observation and not day.stale
    text("First Observation" if first_observation else "Latest bird heard",
         (left, 124, 604, 151), 20, "serif")
    text(day.featured.common_name, (left, 157, 604, 221), 29 if artwork else 34, "serif")
    if day.featured.scientific_name in notable_species(day):
        from backyard_birds.field_guide import draw_star
        draw_star(draw, 610, 166)
    text(day.featured.scientific_name, (left, 226, 604, 261), 18, "italic")
    text(species_rarity_label(day), (left, 264, 604, 295), 12)
    if day.recent:
        text("Recorded" if first_observation else "Last heard", (left, 299, 604, 319), 14)
        latest_run = recent_species(day.recent, limit=1)[0]
        text(last_heard_label(latest_run), (left, 319, 604, 361), 12)
    text("Field notes", (left, 365, 604, 392), 21, "serif")
    text(day.fact, (left, 396, 604, 469), 16)

    draw_recent_birds(image, earlier_species(day), day=day,
                      empty="No earlier species heard" if day.recent else "No recent detections")
    draw_know_more(image, day.qr_target, title="Learn & Listen")
    return image


def save_png(day: BackyardDay, output: Path, screen: str = "backyard", *,
             profile: str = "trmnl_og", activity_page: int = 1) -> None:
    """Render completely before touching the requested output file."""
    from backyard_birds.activity import render_activity
    from backyard_birds.field_guide import render_field_guide
    from backyard_birds.native_dashboard import render_native_dashboard
    from backyard_birds.profiles import PROFILES, validate_output

    renderers = {"backyard": render_backyard, "activity": render_activity,
                 "field_guide": render_field_guide}
    if profile not in PROFILES or screen not in PROFILES[profile].screens or screen == "art_plate":
        raise ValueError("Unsupported dashboard profile/screen combination")
    if screen != "activity" and activity_page != 1:
        raise ValueError("Page selection is only supported for Activity")
    if profile == "trmnl_og":
        image = (render_activity(day, activity_page) if screen == "activity"
                 else renderers[screen](day))
    else:
        image = render_native_dashboard(day, screen, activity_page=activity_page)
    validate_output(image, profile)
    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(output, format="PNG", optimize=False)
