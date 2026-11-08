"""The offline Backyard plate, laid out directly at 800 × 480."""

from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw

from backyard_birds.artwork import draw_placeholder
from backyard_birds.components import draw_know_more, new_plate
from backyard_birds.fixture import BackyardDay
from backyard_birds.presentation import field_stamp
from backyard_birds.typography import text_box


def activity_bars(counts: tuple[int, ...]) -> list[tuple[int, int, int, int] | None]:
    """Zero bins stay blank; nonzero bars share a labelled maximum scale."""
    peak = max(counts, default=0)
    return [
        (38 + i * 23, 428 - max(1, round(n / peak * 48)), 53 + i * 23, 428)
        if n else None for i, n in enumerate(counts)
    ]


def render_backyard(day: BackyardDay) -> Image.Image:
    image = new_plate(day)
    draw = ImageDraw.Draw(image)

    def text(value: str, box: tuple[int, int, int, int], size: int = 18,
             style: str = "sans") -> None:
        text_box(draw, value, box, size, style)

    draw.rounded_rectangle((16, 114, 514, 316), radius=4, outline=0)
    draw.line((222, 128, 222, 302), fill=0)
    draw_placeholder(draw, (26, 153))
    text("Illustration pending", (28, 291, 214, 311), 14)
    text(day.feature_context, (238, 122, 502, 143), 16)
    text(day.featured.common_name, (238, 147, 502, 185), 31, "serif")
    text(day.featured.scientific_name, (238, 188, 502, 215), 22, "italic")
    text(day.fact, (238, 222, 502, 310), 18)

    draw.rounded_rectangle((530, 114, 784, 240 if day.sample_data else 316),
                           radius=4, outline=0)
    text("Recently heard", (542, 120, 774, 150), 25, "serif")
    draw.line((542, 149, 772, 149), fill=0)
    if not day.recent:
        text("No recent detections", (542, 164, 772, 214), 18)
    limit = 2 if day.rarity_assessed and not day.sample_data else 3
    for i, bird in enumerate(day.recent[:limit]):
        if day.sample_data:
            y = 157 + i * 26
            text(bird.common_name, (542, y, 704, y + 24), 17)
            text(bird.detail, (712, y + 1, 774, y + 22), 14)
        else:
            y = 153 + i * 48
            text(bird.common_name, (542, y, 774, y + 25), 19, "serif")
            text(bird.detail, (542, y + 26, 774, y + 44), 14)

    if day.sample_data:
        draw.rounded_rectangle((530, 252, 784, 316), radius=4, outline=0)
        text("Rare in this yard", (542, 257, 704, 282), 21, "serif")
        if day.rare:
            bird = day.rare[0]
            text(bird.detail, (712, 260, 774, 281), 14)
            text(bird.common_name, (542, 286, 774, 310), 18)
        else:
            text("No rare finds in sample", (542, 286, 774, 310), 18)
    else:
        if day.rarity_assessed:
            draw.line((542, 253, 772, 253), fill=0)
            text("Uncommon here", (542, 256, 774, 276), 14)
            text(day.rare[0].common_name if day.rare else "No uncommon finds",
                 (542, 278, 774, 314), 18, "serif")
        else:
            text("Rarity not assessed", (542, 297, 774, 315), 14)

    draw.rounded_rectangle((16, 328, 616, 478), radius=4, outline=0)
    text("24-hour activity", (28, 338, 234, 371), 25, "serif")
    order = "Earlier → Later · hourly intervals" if day.bin_starts else "Sample hourly observations"
    text(order, (266, 345, 604, 368), 16, "italic")
    for bar in activity_bars(day.hourly):
        if bar:
            draw.rectangle(bar, fill=0)
    draw.line((36, 429, 590, 429), fill=0)
    caption = (day.history_status if day.selection_applied
               else f"Peak {max(day.hourly)} sound events/hour")
    text(caption, (28, 436, 604, 456), 14)
    status = "Updated: sample date only · QR: example URL"
    if day.as_of:
        local = day.as_of.astimezone(ZoneInfo(day.timezone))
        status = f"SAMPLE · {field_stamp(local)}"
        if not day.sample_data:
            state = "Last available" if day.stale else "Updated"
            status = f"{state} · {field_stamp(local)}"
    text(status, (28, 459, 604, 477), 14)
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
