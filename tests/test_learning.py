from dataclasses import replace
from datetime import UTC, datetime

import pytest
import zxingcpp
from PIL import Image

from backyard_birds.birdnet import Detection, Snapshot
from backyard_birds.components import draw_know_more
from backyard_birds.learning import CORNELL_SPECIES, backyard_qr_title, learn_target
from backyard_birds.live import to_day
from backyard_birds.renderer import render_backyard


@pytest.mark.parametrize("name", CORNELL_SPECIES)
def test_all_curated_sound_links_fit_and_decode_at_native_og_size(name):
    target = learn_target(name, "fallback")
    page = Image.new("1", (800, 480), 1)
    draw_know_more(page, target, title=backyard_qr_title(target))
    assert zxingcpp.read_barcode(page).text == target


@pytest.mark.parametrize("name", ["Dryobates pubescens", "Picoides pubescens"])
def test_scientific_alias_resolves_without_guessing_common_names(name):
    assert learn_target(name, "fallback") == (
        "https://www.allaboutbirds.org/guide/Downy_Woodpecker/sounds")
    assert learn_target("Unmapped species", "fallback") == "fallback"
    assert backyard_qr_title("fallback") == "Detection Details"


def test_live_backyard_learns_latest_species_other_screens_keep_birdnet_context():
    now = datetime(2026, 11, 9, 20, tzinfo=UTC)
    origin = "http://birdnet.example.invalid"
    detection = Detection(9, now.replace(minute=59, hour=19), "Wrong common-name label",
                          "Zonotrichia albicollis", .95)
    day = to_day(Snapshot(origin, origin, now, now, "test", (detection,)))
    assert day.qr_target == "https://www.allaboutbirds.org/guide/White-throated_Sparrow/sounds"
    assert day.activity_qr == origin + "/ui/dashboard"
    assert day.catalog[0].qr_target == origin + "/ui/detections/9"
    assert zxingcpp.read_barcode(render_backyard(day)).text == day.qr_target
    empty = to_day(Snapshot(origin, origin, now, now, "test", ()))
    assert empty.qr_target == origin + "/ui/dashboard"
    unknown = replace(detection, scientific_name="Unmapped species")
    fallback = to_day(Snapshot(origin, origin, now, now, "test", (unknown,)))
    assert fallback.qr_target == origin + "/ui/detections/9"
