"""Offline per-species activity plate with a truly monochrome heatmap."""

from dataclasses import replace
from datetime import UTC, timedelta
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw

from backyard_birds.components import draw_know_more, draw_recent_birds, light_divider, new_plate
from backyard_birds.field_guide import draw_star
from backyard_birds.fixture import ActivitySpecies, BackyardDay
from backyard_birds.presentation import clock_time, field_stamp
from backyard_birds.rarity import rare_species
from backyard_birds.recent import recent_species
from backyard_birds.typography import font, text_box

OBSERVATION_HOURS = tuple(range(6, 20))


def observation_counts(row: ActivitySpecies) -> tuple[int, ...]:
    """Morning, fourteen individual hours, then Night; retain every sound event."""
    return (sum(row.hourly[:6]),) + tuple(row.hourly[h] for h in OBSERVATION_HOURS) + (
        sum(row.hourly[20:]),)


def chart_columns() -> tuple[tuple[int, int, str, int], ...]:
    """Left, width, label, icon-hour for sixteen columns within the native grid."""
    return ((226, 52, "Morning", 0),) + tuple(
        (281 + i * 19, 16, hour_number(hour), hour)
        for i, hour in enumerate(OBSERVATION_HOURS)) + ((550, 34, "Night", 20),)


def date_band_labels(day: BackyardDay) -> tuple[str, ...]:
    """Calendar context for each column's actual rolling-window coverage.

    A partial cutoff hour may contain both dates. Summary columns can also span dates.
    Partition in UTC minutes so local midnight and DST folds/gaps remain accurate.
    """
    if day.as_of is None:
        return ("Sample" if day.sample_data else "Unknown",) * 16
    zone = ZoneInfo(day.timezone)
    end = day.as_of.astimezone(UTC)
    today = end.astimezone(zone).date()
    by_hour = [set() for _ in range(24)]
    cursor = end - timedelta(hours=24)
    while cursor < end:
        local = cursor.astimezone(zone)
        by_hour[local.hour].add(local.date())
        cursor = min(end, (cursor + timedelta(minutes=1)).replace(second=0, microsecond=0))
    coverage = [set().union(*by_hour[:6])]
    coverage.extend(by_hour[h] for h in OBSERVATION_HOURS)
    coverage.append(set().union(*by_hour[20:]))
    labels = []
    for dates in coverage:
        if dates == {today}:
            labels.append("Today")
        elif dates == {today - timedelta(days=1)}:
            labels.append("Yesterday")
        elif not dates:
            labels.append("—")  # A DST gap may remove a clock hour from this window.
        else:
            labels.append("*")
    return tuple(labels)


def draw_date_bands(draw: ImageDraw.ImageDraw, day: BackyardDay) -> None:
    """Center a date label above each contiguous group, without shrinking hour text."""
    columns, labels = chart_columns(), date_band_labels(day)
    start = 0
    while start < len(columns):
        stop = start + 1
        while stop < len(columns) and labels[stop] == labels[start]:
            stop += 1
        left, right = columns[start][0], columns[stop - 1][0] + columns[stop - 1][1]
        label = labels[start]
        width = font(12).getlength(label)
        if width > right - left and label == "Yesterday":
            label = "Yest."
            width = font(12).getlength(label)
        # A lone narrow hour still fits the star/dash marker at native size.
        text_box(draw, label, (round(left + (right - left - width) / 2), 178, right, 192), 12)
        light_divider(draw, left, right, 191)
        start = stop


def ranked_species(day: BackyardDay, limit: int | None = 6) -> tuple[ActivitySpecies, ...]:
    """Rank supplied totals with a stable scientific-name tie break; no novelty rules."""
    ordered = sorted((r for r in day.activity_species if sum(r.hourly)),
                     key=lambda r: (-sum(r.hourly), r.bird.scientific_name))
    return tuple(ordered[:limit])


def hour_labels(day: BackyardDay) -> tuple[str, ...]:
    """Original rolling-bin labels, retained for inspecting normalized UTC intervals."""
    if day.bin_starts:
        zone = ZoneInfo(day.timezone)
        return tuple(clock_time(t.astimezone(zone)) for t in day.bin_starts)
    return tuple("Earlier" if i == 0 else "Later" if i == 18 else "" for i in range(24))


def clock_rows(day: BackyardDay, limit: int | None = 6) -> tuple[ActivitySpecies, ...]:
    """Keep rolling-window totals, grouping actual detections by local clock hour.

    Live data supplies exact clock counts, independent of refresh minutes. Synthetic
    fixtures supply hourly intervals; fold those by local start hour for offline previews.
    DST's repeated hour is combined, and its missing hour remains empty.
    """
    if day.clock_activity_species is not None:
        return ranked_species(replace(day, activity_species=day.clock_activity_species), limit)
    zone = ZoneInfo(day.timezone)
    rows = []
    for row in ranked_species(day, limit):
        counts = [0] * 24
        for i, count in enumerate(row.hourly):
            hour = day.bin_starts[i].astimezone(zone).hour if day.bin_starts else i
            counts[hour] += count
        rows.append(ActivitySpecies(row.bird, tuple(counts)))
    return tuple(rows)


def activity_pages(day: BackyardDay) -> tuple[tuple[ActivitySpecies, ...], ...]:
    """Every observed species once, six per page; empty data still has a first page."""
    rows = clock_rows(day, limit=None)
    return tuple(rows[start:start+6] for start in range(0, len(rows), 6)) or ((),)


def activity_screens(day: BackyardDay) -> tuple[str, ...]:
    return tuple("activity" if i == 0 else f"activity_{i+1}"
                 for i in range(len(activity_pages(day))))


def hour_number(hour: int) -> str:
    return str(hour if hour <= 12 else hour - 12)


def draw_hour_icon(draw: ImageDraw.ImageDraw, center: int, top: int, hour: int) -> None:
    """Small deterministic day/night guide, not a calculated sunrise/sunset claim."""
    if 6 <= hour < 18:
        draw.ellipse((center - 2, top + 2, center + 2, top + 6), outline=0)
        for x1, y1, x2, y2 in [(-4, 4, -3, 4), (3, 4, 4, 4), (0, 0, 0, 1),
                                (0, 7, 0, 8), (-3, 1, -3, 1), (3, 1, 3, 1),
                                (-3, 7, -3, 7), (3, 7, 3, 7)]:
            draw.line((center + x1, top + y1, center + x2, top + y2), fill=0)
    else:
        draw.ellipse((center - 3, top, center + 3, top + 8), fill=0)
        draw.ellipse((center, top - 1, center + 5, top + 6), fill=1)


def draw_cell(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], count: int) -> None:
    """Absolute event-count levels: blank, one/two/three dots, solid."""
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
        for cy in (y + 6, (y + bottom) // 2, bottom - 6):
            draw.rectangle((middle - 1, cy - 1, middle + 1, cy + 1), fill=0)
    elif count >= 4:
        draw.rectangle((x + 2, y + 2, right - 2, bottom - 2), fill=0)


def render_activity(day: BackyardDay, page: int = 1) -> Image.Image:
    if day.activity_qr is None:
        raise ValueError("Activity needs qr_targets.activity; use sample_collection.json")
    pages = activity_pages(day)
    if not 1 <= page <= len(pages):
        raise ValueError("Activity page is outside the current species list")
    rows = pages[page-1]
    image = new_plate(day)
    draw = ImageDraw.Draw(image)

    def text(value: str, box: tuple[int, int, int, int], size: int = 18,
             style: str = "sans") -> None:
        text_box(draw, value, box, size, style)

    draw.rounded_rectangle((16, 114, 616, 478), radius=4, outline=0)
    text("Bird Activity" if page == 1 else "Bird Activity · continued",
         (28, 123, 604, 161), 31, "serif")
    if day.bin_starts and day.as_of:
        zone = ZoneInfo(day.timezone)
        start, end = day.bin_starts[0].astimezone(zone), day.as_of.astimezone(zone)
        caption = f"Past 24 hours · {field_stamp(start)} → {field_stamp(end)}"
        if "*" in date_band_labels(day):
            caption += " · * spans dates"
    else:
        caption = "Sample hourly observations · clock times unavailable"
    text(caption, (28, 164, 604, 187), 14)
    text("Species", (28, 206, 180, 222), 12)
    text("Sum", (193, 206, 221, 222), 12)
    draw.line((187, 191, 187, 430), fill=0)
    draw.line((222, 191, 222, 430), fill=0)
    draw_date_bands(draw, day)
    for x, width, label, hour in chart_columns():
        draw_hour_icon(draw, x + width // 2, 193, hour)
        left = x + (width - int(font(12).getlength(label))) // 2
        text(label, (left, 206, x + width, 222), 12)
    if not rows:
        message = (("No sound events in sample" if day.sample_data else "No sound events in 24h")
                   if not sum(day.hourly)
                   else "Per-species activity not supplied")
        text(message, (28, 256, 604, 302), 22, "serif")
    for row_index, row in enumerate(rows):
        y = 226 + row_index * 35
        rare = row.bird.scientific_name in rare_species(day)
        name = text_box(draw, row.bird.common_name,
                        (28, y + 3, 166 if rare else 182, y + 34), 12)
        if rare and name:
            # Align with the letters' cap height rather than the line box/descenders.
            bounds = font(12).getbbox("H", anchor="lt")
            draw_star(draw, round(28 + font(12).getlength(name[-1]) + 9),
                      y + 3 + round((bounds[1]+bounds[3]-1)/2) + (len(name)-1)*14)
        total = str(sum(row.hourly))
        total_left = max(189, round(204.5 - font(12).getlength(total) / 2))
        text(total, (total_left, y + 3, 221, y + 27), 12)
        for (x, width, _, _), count in zip(chart_columns(), observation_counts(row), strict=True):
            draw_cell(draw, (x, y, x + width, y + 26), count)

    text("Sounds/hr", (28, 438, 114, 459), 14)
    for i, label in enumerate(("0", "1", "2", "3", "4+")):
        x = 120 + i * 59
        draw_cell(draw, (x, 436, x + 12, 458), i)
        text(label, (x + 18, 439, x + 52, 459), 14)
    text("Morning: midnight–6 AM", (426, 437, 604, 454), 12)
    text("Night: 8 PM–midnight", (426, 456, 604, 473), 12)
    total = sum(len(part) for part in pages)
    summary = (f"Page {page}/{len(pages)} · Species {(page-1)*6+1}–{(page-1)*6+len(rows)}"
               f" of {total}" if len(pages) > 1 else f"Showing {len(rows)} of {total} species")
    text(summary, (28, 460, 408, 477), 12)

    draw_recent_birds(image, recent_species(day.recent), day=day)
    draw_know_more(image, day.activity_qr, title="Go to Dashboard")
    return image
