"""Readable bounded history without repeating the Backyard portrait species."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
import zxingcpp
from PIL import Image

from backyard_birds.birdnet import Detection, Snapshot
from backyard_birds.components import QR_TOP, draw_know_more, draw_recent_birds
from backyard_birds.fixture import Bird, load_fixture
from backyard_birds.live import to_day
from backyard_birds.recent import earlier_species, observation_label, recent_species


def test_full_event_history_is_searched_beyond_five_repeated_detections():
    now = datetime(2026, 11, 8, 22, 23, tzinfo=UTC)
    names = [("White-throated Sparrow", "Zonotrichia albicollis")] * 7 + [
        ("American Crow", "Corvus brachyrhynchos"),
        ("American Crow", "Corvus brachyrhynchos"),
        ("Northern Flicker", "Colaptes auratus"),
        ("Carolina Wren", "Thryothorus ludovicianus")]
    rows = tuple(Detection(i+1, now-timedelta(minutes=i+1), *name, 0.95)
                 for i, name in enumerate(names))
    origin = "http://birdnet.example.invalid"
    day = to_day(Snapshot(origin, origin, now, now, "20261031", rows))
    recent = earlier_species(day)
    assert [b.common_name for b in recent] == ["American Crow", "Northern Flicker", "Carolina Wren"]
    assert recent[0].detail == "Nov 8, 5:15 PM EST"
    assert day.featured.common_name == "White-throated Sparrow"
    assert day.recent[0].detail == "Nov 8, 5:22 PM EST"
    assert day.qr_target == "https://www.allaboutbirds.org/guide/White-throated_Sparrow/sounds"
    assert sum(day.hourly) == 11


@pytest.mark.parametrize("count,expected", [(0, 0), (1, 0), (6, 0)])
def test_empty_or_featured_only_history_has_no_duplicate_portrait(count, expected):
    day = load_fixture(Path(__file__).parents[1] / "fixtures/sample_day.json")
    day = replace(day, recent=(day.featured,) * count)
    assert len(earlier_species(day)) == expected


def test_one_other_species_remains_a_single_entry():
    day = load_fixture(Path(__file__).parents[1] / "fixtures/sample_day.json")
    other = Bird("American Crow", "Corvus brachyrhynchos", "5:15 PM")
    day = replace(day, recent=(day.featured, other, other))
    assert len(earlier_species(day)) == 1
    assert earlier_species(day)[0].scientific_name == other.scientific_name
    assert earlier_species(day)[0].event_count == 2


def test_detection_details_is_centered_and_separated_from_the_qr():
    image = Image.new("1", (800, 480), 1)
    target = "https://example.invalid/bird"
    draw_know_more(image, target)
    title = image.convert("L").crop((638, 326, 778, 350))
    bounds = title.point(lambda p: 255-p).getbbox()
    assert abs(638 + (bounds[0]+bounds[2])/2 - 708) <= 1
    assert QR_TOP - (326 + bounds[3]) >= 10
    assert image.convert("L").crop((638, 347, 778, QR_TOP)).getextrema() == (255, 255)
    assert zxingcpp.read_barcode(image.convert("L")).text == target


def test_three_compact_recent_groups_match_the_main_heading(monkeypatch):
    import backyard_birds.components as components

    rows = (Bird("Red-bellied Woodpecker", "Melanerpes carolinus", "4:23 PM"),
            Bird("American Crow", "Corvus brachyrhynchos", "3:26 PM"),
            Bird("Carolina Wren", "Thryothorus ludovicianus", "2:05 PM"))
    calls = {}
    original = components.text_box

    def capture(draw, value, box, size=18, style="sans"):
        result = original(draw, value, box, size, style)
        assert " ".join(result) == value
        calls[value] = (box, size, result)
        return result

    monkeypatch.setattr(components, "text_box", capture)
    image = Image.new("1", (800, 480), 1)
    draw_recent_birds(image, rows)
    assert calls["Recently heard"][1] == 20
    for bird in rows:
        name_box, _, name_lines = calls[bird.common_name]
        time_box = calls[bird.detail][0]
        assert 0 < time_box[1] - name_box[1] <= 37
        assert time_box[3] <= 316 and len(name_lines) <= 2


def test_consecutive_runs_have_spans_and_counts_without_merging_other_birds():
    def crow(time):
        return Bird("American Crow", "Corvus brachyrhynchos", time)
    wren = Bird("Carolina Wren", "Thryothorus ludovicianus", "5:20 PM")
    grouped = recent_species((crow("5:24 PM"), crow("5:23 PM"), crow("5:21 PM"),
                              wren, crow("5:19 PM")))
    assert [b.common_name for b in grouped] == ["American Crow", "Carolina Wren"]
    assert grouped[0].event_count == 3
    assert observation_label(grouped[0]) == "5:21–5:24 PM ×3"
    assert observation_label(grouped[1]) == "5:20 PM"


@pytest.mark.parametrize("start,end,expected", [
    ("5:22 PM", "5:22 PM", "5:22 PM ×2"),
    ("11:59 AM", "12:01 PM", "11:59 AM–12:01 PM ×2"),
    ("11:59 PM", "12:01 AM", "11:59 PM–12:01 AM ×2"),
])
def test_run_times_preserve_noon_midnight_and_same_minute(start, end, expected):
    assert observation_label(Bird("Crow", "Corvus brachyrhynchos", end, start, 2)) == expected


def test_smaller_sidebar_fits_five_complete_groups_and_stops_before_qr(monkeypatch):
    import backyard_birds.components as components

    rows = tuple(Bird(name, f"Species bird{i}", "5:22 PM") for i, name in enumerate(
        ("Red-bellied Woodpecker", "American Crow", "Fish Crow", "Eastern Bluebird",
         "Carolina Wren", "Sixth bird")))
    calls = {}
    original = components.text_box

    def capture(draw, value, box, size=18, style="sans"):
        calls[value] = (box, size)
        return original(draw, value, box, size, style)

    monkeypatch.setattr(components, "text_box", capture)
    draw_recent_birds(Image.new("1", (800, 480), 1), rows)
    assert all(calls[b.common_name][1] == 12 for b in rows[:5])
    assert "Sixth bird" not in calls
    assert all(box[3] <= 312 for value, (box, _) in calls.items() if value != "Recently heard")
