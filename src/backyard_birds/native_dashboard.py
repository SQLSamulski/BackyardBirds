"""E1003 layouts drawn at native resolution from semantic data and original masters."""

from math import cos, pi, sin
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont, ImageOps

from backyard_birds.activity import activity_pages, date_band_labels, observation_counts
from backyard_birds.artwork import HOUSE_ILLUSTRATION
from backyard_birds.botanicals import draw_botanical
from backyard_birds.field_guide import featured_entry, register_entries
from backyard_birds.fixture import BackyardDay
from backyard_birds.markers import draw_rarity_star
from backyard_birds.native_art import dashboard_master, fit_master
from backyard_birds.presentation import clock_time, field_date
from backyard_birds.profiles import grayscale
from backyard_birds.qr import make_qr
from backyard_birds.rarity import (
    marker_status,
    notable_count,
    notable_species,
    rating_label,
    species_rarity_label,
)
from backyard_birds.recent import (
    earlier_species,
    last_heard_label,
    observation_label,
    recent_species,
)
from backyard_birds.typography import FONTS, lines


class NativePage:
    def __init__(self, size: tuple[int, int]):
        self.image = Image.new("RGB", size, "white")
        self.draw = ImageDraw.Draw(self.image)

    def text(self, value: str, box: tuple[int, int, int, int], size: int = 36,
             style: str = "sans", minimum: int = 26, *, center: bool = False,
             rarity: str | None = None) -> tuple[str, ...]:
        files = {"sans": "LiberationSans-Regular.ttf", "serif": "CrimsonText-Regular.ttf",
                 "bold": "CrimsonText-Bold.ttf", "italic": "CrimsonText-Italic.ttf"}
        x, y, right, bottom = box
        if rarity:
            right -= 36  # 24px star plus a 12px gap after the final line.
        for px in range(size, minimum - 1, -1):
            face = ImageFont.truetype(str(FONTS / files[style]), px,
                                      layout_engine=ImageFont.Layout.BASIC)
            wrapped = lines(value, face, right - x)
            step = px + 8
            capacity = (bottom - y) // step
            if len(wrapped) <= capacity and all(face.getlength(s) <= right-x for s in wrapped):
                break
        if capacity < 1:
            raise ValueError("Native text box has no room")
        clipped = len(wrapped) > capacity
        wrapped = wrapped[:capacity]
        if rarity and len(wrapped) == 1:
            ink_bounds = face.getbbox(wrapped[0], anchor="lt")
            y += max(0, 25-(ink_bounds[3]-ink_bounds[1]))
        for index, line in enumerate(wrapped):
            if face.getlength(line) > right-x or (clipped and index == len(wrapped)-1):
                while line and face.getlength(line + "…") > right-x:
                    line = line[:-1]
                wrapped[index] = line + "…"
            left = round((x+right-face.getlength(wrapped[index]))/2) if center else x
            self.draw.text((left, y + index*step), wrapped[index], font=face,
                           fill="black", anchor="lt")
        if rarity and wrapped:
            bounds = self.draw.textbbox((x, y+(len(wrapped)-1)*step), wrapped[-1],
                                       font=face, anchor="lt")
            ink = face.getmask(wrapped[-1]).getbbox()
            draw_rarity_star(self.draw, bounds[0]+ink[2]+12, bounds[3]-1, 24,
                             filled=rarity == "very_rare")
        return tuple(wrapped)

    def frame(self, box: tuple[int, int, int, int]) -> None:
        self.draw.rounded_rectangle(box, radius=8, outline="black", width=2)

    def rule(self, box: tuple[int, int, int, int]) -> None:
        self.draw.line(box, fill="black", width=2)

    def star(self, x: int, y: int, radius: int = 12) -> None:
        points = []
        for i in range(10):
            angle = -pi/2 + i*pi/5
            distance = radius if i % 2 == 0 else radius*.45
            points.append((round(x+cos(angle)*distance), round(y+sin(angle)*distance)))
        self.draw.polygon(points, fill="black")

    def hour_icon(self, x: int, y: int, hour: int) -> None:
        if 6 <= hour < 18:
            self.draw.ellipse((x-5, y-5, x+5, y+5), outline="black", width=2)
            for i in range(8):
                angle = i*pi/4
                self.rule((round(x+cos(angle)*9), round(y+sin(angle)*9),
                           round(x+cos(angle)*12), round(y+sin(angle)*12)))
        else:
            self.draw.ellipse((x-7, y-10, x+7, y+10), fill="black")
            self.draw.ellipse((x-1, y-12, x+12, y+7), fill="white")

    def qr(self, target: str, title: str, top: int = 970) -> None:
        self.text(title, (1490, top, 1800, top+65), 42, "serif")
        qr = make_qr(target, available=300).convert("RGB")
        self.image.paste(qr, (1640-qr.width//2, top+90))


def header(page: NativePage, day: BackyardDay) -> None:
    page.text("Our Backyard Birds", (44, 28, 940, 144), 100, "bold")
    page.text("A living field guide to the birds around our home.",
              (48, 151, 940, 205), 40, "italic")
    stamp = field_date(day.date)
    if day.as_of:
        local = day.as_of.astimezone(ZoneInfo(day.timezone))
        stamp += f" · {clock_time(local)} {local:%Z}"
    prefix = ("SAMPLE" if day.sample_data else "REPLAY" if day.historical_replay
              else "STALE · Last available" if day.stale else "Updated")
    page.text(f"{prefix} · {stamp}", (48, 210, 940, 252), 28)
    try:
        with Image.open(HOUSE_ILLUSTRATION) as original:
            house = ImageOps.contain(original.convert("RGB"), (460, 220),
                                     Image.Resampling.LANCZOS)
        page.image.paste(house, (952, 20))
    except OSError:
        pass
    for i, (value, label) in enumerate(((sum(day.hourly), "sounds / 24h"),
                                       (day.species, "species / 24h"),
                                       (notable_count(day), "rare / 24h"))):
        left = 1450 + i*126
        if i:
            page.rule((left-12, 32, left-12, 230))
        page.text(str(value), (left, 38, left+114, 140), 80, "bold", 40)
        page.text(label, (left, 153, left+114, 238), 29, "serif")
    page.rule((44, 264, 1828, 264))


def recent_panel(page: NativePage, day: BackyardDay, backyard: bool) -> None:
    page.frame((1456, 290, 1828, 918))
    page.text("Recently heard", (1480, 316, 1804, 378), 46, "serif")
    birds = earlier_species(day) if backyard else recent_species(day.recent)
    y = 402
    name_font = ImageFont.truetype(str(FONTS / "LiberationSans-Regular.ttf"), 30,
                                   layout_engine=ImageFont.Layout.BASIC)
    time_font = ImageFont.truetype(str(FONTS / "LiberationSans-Regular.ttf"), 26,
                                   layout_engine=ImageFont.Layout.BASIC)
    for index, bird in enumerate(birds[:5]):
        marked = bird.scientific_name in notable_species(day)
        name_width = 288 if marked else 324
        name_height = min(2, max(1, len(lines(bird.common_name, name_font, name_width))))*38
        label = observation_label(bird)
        category = rating_label(day, bird.scientific_name)
        if category:
            label = f"{category} · {label}"
        time_height = min(2, max(1, len(lines(label, time_font, 324))))*34
        time_y = y+name_height
        bottom = time_y+time_height
        if bottom > 900:
            break
        if index:
            page.rule((1480, y-12, 1804, y-12))
        page.text(bird.common_name, (1480, y, 1804, time_y), 30,
                  rarity=marker_status(day, bird.scientific_name))
        page.text(label, (1480, time_y, 1804, bottom), 26)
        y = bottom+24
    if not birds:
        page.text("No earlier species heard" if backyard else "No recent detections",
                  (1480, 420, 1804, 570), 32)
    page.frame((1456, 942, 1828, 1360))
    page.qr(day.qr_target if backyard else day.activity_qr or day.qr_target,
            "Learn & Listen" if backyard else "Go to Dashboard")


def backyard(page: NativePage, day: BackyardDay) -> None:
    page.frame((44, 290, 1416, 1360))
    master = dashboard_master(day.featured.scientific_name, day.artwork_dir)
    left = 930 if master else 90
    if master:
        page.image.paste(fit_master(master, (830, 990)), (64, 330))
        if day.first_observation and not day.stale:
            page.draw.rectangle((58, 324, 900, 1326), outline="black", width=2)
            page.draw.rectangle((62, 328, 896, 1322), outline="black", width=2)
        page.rule((910, 328, 910, 1320))
    heading = ("First Observation" if day.first_observation and not day.stale
               else "Latest bird heard")
    page.text(heading,
              (left, 328, 1380, 398), 46, "serif")
    page.text(day.featured.common_name, (left, 430, 1380, 630), 74, "serif", 40,
              rarity=marker_status(day, day.featured.scientific_name))
    page.text(day.featured.scientific_name, (left, 658, 1380, 774), 42, "italic", 28)
    page.text(species_rarity_label(day), (left, 774, 1380, 832), 28)
    page.text("Recorded" if day.first_observation and not day.stale else "Last heard",
              (left, 842, 1380, 900), 34)
    if day.recent:
        page.text(last_heard_label(recent_species(day.recent, limit=1)[0]),
                  (left, 910, 1380, 1010), 30)
    page.text("Field notes", (left, 1020, 1380, 1082), 46, "serif")
    page.text(day.fact, (left, 1110, 1380, 1330), 36)
    recent_panel(page, day, True)


def activity(page: NativePage, day: BackyardDay, number: int = 1) -> None:
    pages = activity_pages(day)
    if not 1 <= number <= len(pages):
        raise ValueError("Activity page is outside the current species list")
    rows = pages[number-1]
    page.frame((44, 290, 1416, 1360))
    page.text("Bird Activity" if number == 1 else "Bird Activity · continued",
              (80, 324, 940, 430), 78, "serif")
    page.text("Past 24 hours · * spans dates", (80, 440, 920, 490), 30)
    columns = [(570, 90, "Morning")] + [
        (670+i*43, 38, str(h if h <= 12 else h-12)) for i, h in enumerate(range(6, 20))
    ] + [(1282, 90, "Night")]
    labels = date_band_labels(day)
    band_face = ImageFont.truetype(str(FONTS / "LiberationSans-Regular.ttf"), 26,
                                   layout_engine=ImageFont.Layout.BASIC)
    start = 0
    while start < len(columns):
        stop = start + 1
        while stop < len(columns) and labels[stop] == labels[start]:
            stop += 1
        left = columns[start][0]
        right = columns[stop-1][0] + columns[stop-1][1]
        label = labels[start]
        if label == "Yesterday" and band_face.getlength(label) > right-left:
            label = "Yest."
        width = band_face.getlength(label)
        page.text(label, (round(left+(right-left-width)/2), 514, right, 548), 26)
        for x in range(left, right+1, 6):
            page.draw.rectangle((x, 550, min(x+1, right), 551), fill="black")
        start = stop
    for index, (x, width, label) in enumerate(columns):
        hour = 0 if index == 0 else 20 if index == 15 else index+5
        page.hour_icon(x+width//2, 564, hour)
        page.text(label, (x+width//2-10 if width < 40 else x, 590, x+width, 630),
                  28, minimum=20)
    page.text("Species", (80, 574, 440, 620), 28)
    page.text("Sum", (464, 574, 550, 620), 28, center=True)
    page.rule((456, 510, 456, 1190))
    page.rule((558, 510, 558, 1190))
    if not rows:
        page.text("No sound events in this 24-hour window" if not sum(day.hourly)
                  else "Per-species activity not supplied", (80, 680, 1380, 780), 42, "serif")
    for i, row in enumerate(rows):
        y = 650+i*86
        page.text(row.bird.common_name, (80, y+8, 440, y+82), 28, minimum=28,
                  rarity=marker_status(day, row.bird.scientific_name))
        page.text(str(sum(row.hourly)), (464, y+8, 550, y+64), 28, center=True)
        for (x, width, _), count in zip(columns, observation_counts(row), strict=True):
            shade = (255, 204, 136, 68, 0)[min(count, 4)]
            page.draw.rectangle((x, y, x+width, y+62), fill=(shade,)*3,
                                outline="black", width=2)
    if len(pages) > 1:
        total = sum(len(part) for part in pages)
        page.text(f"Page {number}/{len(pages)} · Species {(number-1)*6+1}–"
                  f"{(number-1)*6+len(rows)} of {total}", (80, 1210, 1380, 1256), 28)
    page.text("Sounds/hour", (80, 1270, 290, 1316), 28)
    legend_face = ImageFont.truetype(str(FONTS / "LiberationSans-Regular.ttf"), 28,
                                     layout_engine=ImageFont.Layout.BASIC)
    for index, (label, shade) in enumerate(zip(("0", "1", "2", "3", "4+"),
                                               (255, 204, 136, 68, 0), strict=True)):
        x = 310+index*76
        page.draw.rectangle((x, 1268, x+64, 1304), fill=(shade,)*3, outline="black", width=2)
        page.draw.text((x+32, 1286), label, font=legend_face, anchor="mm",
                       fill="black" if shade >= 136 else "white")
    page.text("Morning: midnight–6 AM · Night: 8 PM–midnight",
              (80, 1320, 1380, 1356), 26)
    recent_panel(page, day, False)
    draw_botanical(page.image, day, (980, 310, 1372, 490))


def field_guide(page: NativePage, day: BackyardDay) -> None:
    page.frame((44, 290, 1416, 1360))
    page.text("Field Guide · Species Register", (80, 324, 1040, 430), 72, "serif")
    scope = "Our backyard records" if day.catalog_history or day.sample_data else "Past 24 hours"
    page.text(scope, (80, 444, 1040, 484), 30)
    page.text("Earliest available dates, not first visits", (80, 488, 1040, 526), 26)
    draw_botanical(page.image, day, (1080, 310, 1380, 520))
    page.text("Species", (92, 542, 880, 600), 32)
    page.text("First recorded", (920, 542, 1140, 600), 30)
    page.text("Last heard", (1170, 542, 1380, 600), 30)
    page.rule((80, 608, 1380, 608))
    entries = register_entries(day)
    if not entries:
        page.text("No species records available yet", (92, 680, 1380, 780), 42, "serif")
    for i, entry in enumerate(entries):
        y = 644+i*120
        page.text(entry.bird.common_name, (126, y, 884, y+60), 48, "serif",
                  rarity=marker_status(day, entry.bird.scientific_name))
        page.text(entry.bird.scientific_name, (118, y+64, 884, y+108), 32, "italic")
        page.text(field_date(entry.recorded_since), (920, y+16, 1140, y+70), 30)
        page.text(field_date(entry.last_recorded), (1170, y+16, 1380, y+70), 30)
    page.text("Rare", (92, 1290, 300, 1340), 30, rarity="rare")
    page.text("Very rare", (372, 1290, 750, 1340), 30, rarity="very_rare")
    page.frame((1456, 290, 1828, 1360))
    page.text("Species study", (1480, 324, 1804, 390), 46, "serif")
    entry = featured_entry(day)
    if entry:
        page.text(entry.bird.common_name, (1480, 424, 1804, 580), 48, "serif")
        page.text(entry.bird.scientific_name, (1480, 616, 1804, 724), 32, "italic")
        page.text(entry.fact, (1480, 760, 1804, 940), 30)
    else:
        page.text("A new page awaits the next recorded bird.", (1480, 430, 1804, 620), 36)
    page.rule((1480, 950, 1804, 950))
    page.qr(entry.qr_target if entry else day.qr_target, "Learn More")


def render_native_dashboard(day: BackyardDay, screen: str, *,
                            activity_page: int = 1) -> Image.Image:
    if screen != "activity" and activity_page != 1:
        raise ValueError("Page selection is only supported for Activity")
    page = NativePage((1872, 1404))
    header(page, day)
    if screen == "activity":
        activity(page, day, activity_page)
    else:
        {"backyard": backyard, "field_guide": field_guide}[screen](page, day)
    return grayscale(page.image)
