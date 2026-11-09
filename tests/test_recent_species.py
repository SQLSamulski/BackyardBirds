"""Readable bounded history without repeating the Backyard portrait species."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
import zxingcpp
from PIL import Image

from backyard_birds.birdnet import Detection, Snapshot
from backyard_birds.components import draw_know_more
from backyard_birds.fixture import Bird, load_fixture
from backyard_birds.live import to_day
from backyard_birds.recent import earlier_species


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
    assert [b.common_name for b in recent] == ["American Crow", "Northern Flicker"]
    assert recent[0].detail == "Nov 8, 5:15 PM EST"
    assert day.featured.common_name == "White-throated Sparrow"
    assert day.recent[0].detail == "Nov 8, 5:22 PM EST"
    assert day.qr_target.endswith("/ui/detections/1") and sum(day.hourly) == 11


@pytest.mark.parametrize("count,expected", [(0, 0), (1, 0), (6, 0)])
def test_empty_or_featured_only_history_has_no_duplicate_portrait(count, expected):
    day = load_fixture(Path(__file__).parents[1] / "fixtures/sample_day.json")
    day = replace(day, recent=(day.featured,) * count)
    assert len(earlier_species(day)) == expected


def test_one_other_species_remains_a_single_entry():
    day = load_fixture(Path(__file__).parents[1] / "fixtures/sample_day.json")
    other = Bird("American Crow", "Corvus brachyrhynchos", "5:15 PM")
    day = replace(day, recent=(day.featured, other, other))
    assert earlier_species(day) == (other,)


def test_know_more_ink_is_centered_over_qr_without_affecting_decode():
    image = Image.new("1", (800, 480), 1)
    target = "https://example.invalid/bird"
    draw_know_more(image, target)
    title = image.convert("L").crop((644, 331, 774, 352))
    bounds = title.point(lambda p: 255-p).getbbox()
    assert abs(644 + (bounds[0]+bounds[2])/2 - 708) <= 1
    assert zxingcpp.read_barcode(image.convert("L")).text == target
