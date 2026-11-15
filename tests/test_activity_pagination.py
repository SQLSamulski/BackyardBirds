"""Every species, including a single rare event, reaches a readable Activity page."""

import hashlib
import json
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
import zxingcpp
from PIL import Image

from backyard_birds.activity import activity_pages, render_activity
from backyard_birds.fixture import ActivitySpecies, Bird, load_fixture
from backyard_birds.native_dashboard import render_native_dashboard
from backyard_birds.renderer import save_png


def paginated_day(count=13):
    day = load_fixture(Path("fixtures/sample_collection.json"))
    rows = tuple(ActivitySpecies(Bird(f"Bird {i+1}", f"Species species{chr(97+i)}"),
                                 tuple(count-i if h == 9 else 0 for h in range(24)))
                 for i in range(count))
    return replace(day, species=count, clock_activity_species=rows,
                   rare=(rows[-1].bird,) if rows else ())


@pytest.mark.parametrize("count,lengths", [(0, [0]), (1, [1]), (6, [6]), (7, [6, 1]),
                                        (12, [6, 6]), (13, [6, 6, 1])])
def test_every_observed_species_once_in_stable_rank_order(count, lengths):
    day = paginated_day(count)
    pages = activity_pages(day)
    assert [len(page) for page in pages] == lengths
    flattened = tuple(row for page in pages for row in page)
    assert flattened == day.clock_activity_species
    if count:
        assert flattened[-1].bird == day.rare[0]
        assert flattened[-1].hourly[9] == 1


@pytest.mark.parametrize("profile", ["trmnl_og", "seeed_e1003"])
def test_continuations_are_native_readable_and_keep_contextual_qr(tmp_path, profile):
    day = paginated_day()
    first = tmp_path / "first.png"
    last = tmp_path / "last.png"
    save_png(day, first, "activity", profile=profile)
    save_png(day, last, "activity", profile=profile, activity_page=3)
    with Image.open(first) as initial, Image.open(last) as continuation:
        assert initial.size == continuation.size
        assert initial.mode == continuation.mode == ("1" if profile == "trmnl_og" else "L")
        assert initial.tobytes() != continuation.tobytes()
        assert zxingcpp.read_barcode(continuation).text == day.activity_qr


@pytest.mark.parametrize("page", [0, -1, 4])
def test_invalid_page_does_not_overwrite_previous_image(tmp_path, page):
    output = tmp_path / "last-good.png"
    output.write_bytes(b"previous good image")
    with pytest.raises(ValueError, match="outside"):
        save_png(paginated_day(), output, "activity", activity_page=page)
    assert output.read_bytes() == b"previous good image"


def test_continued_heading_and_number_are_shown_on_both_profiles(monkeypatch):
    import backyard_birds.activity as activity
    from backyard_birds.native_dashboard import NativePage

    og_text, native_text = [], []
    original_og, original_native = activity.text_box, NativePage.text

    def og(draw, value, *args, **kwargs):
        og_text.append(value)
        return original_og(draw, value, *args, **kwargs)

    def native(self, value, *args, **kwargs):
        native_text.append(value)
        return original_native(self, value, *args, **kwargs)

    monkeypatch.setattr(activity, "text_box", og)
    monkeypatch.setattr(NativePage, "text", native)
    render_activity(paginated_day(), page=3)
    render_native_dashboard(paginated_day(), "activity", activity_page=3)
    for text in (og_text, native_text):
        assert "Bird Activity · continued" in text
        assert "Page 3/3 · Species 13–13 of 13" in text
        assert "Bird 13" in text and "Bird 1" not in text


def test_sync_lists_all_current_pages_and_omits_expired_continuations(tmp_path):
    from test_birdnet import api, row

    from backyard_birds.sync import render_snapshot

    records = [
        row(index, commonName=f"Bird {index}", scientificName=f"Species species{suffix}")
        for index, suffix in enumerate("abcdefghijklm", start=1)
    ]
    render_snapshot(api(records)[0].fetch(), tmp_path)
    status = json.loads((tmp_path / "status.json").read_text())
    assert status["activity_pages"] == 3
    assert status["playlist"] == ["backyard", "activity", "activity_2", "activity_3", "field_guide"]
    for screen, sha in status["images"].items():
        assert hashlib.sha256((tmp_path / f"{screen}.png").read_bytes()).hexdigest() == sha
    render_snapshot(api(records[:1])[0].fetch(), tmp_path)
    status = json.loads((tmp_path / "status.json").read_text())
    assert status["activity_pages"] == 1
    assert "activity_2" not in status["playlist"] and "activity_3" not in status["images"]


def test_render_cli_accepts_explicit_continuation(tmp_path, monkeypatch, capsys):
    from backyard_birds.__main__ import main

    output = tmp_path / "continued.png"
    monkeypatch.setattr("backyard_birds.__main__.load_fixture", lambda path: paginated_day())
    monkeypatch.setattr("sys.argv", ["birds", "render", "--fixture", "unused.json",
                                   "--screen", "activity", "--activity-page", "2",
                                   "--output", str(output)])
    main()
    assert output.exists()
    assert "Rendered trmnl_og" in capsys.readouterr().out


def test_profile_suite_lists_continuations_in_each_dashboard_playlist(tmp_path):
    from backyard_birds.profile_cli import render_suite

    day = replace(paginated_day(), as_of=datetime(2026, 11, 7, 20, tzinfo=UTC))
    report = render_suite(day, tmp_path / "review", tmp_path / "no-plates")
    extras = report["additional_activity_images"]
    assert len(extras) == 4  # Two continued pages on each dashboard profile, none on E1004.
    assert [(item["profile"], item["page"]) for item in extras] == [
        ("trmnl_og", 2), ("trmnl_og", 3), ("seeed_e1003", 2), ("seeed_e1003", 3)]
    for profile, playlist in report["playlists"].items():
        assert playlist == [f"{profile}-backyard.png", f"{profile}-activity.png",
                            f"{profile}-activity_2.png", f"{profile}-activity_3.png",
                            f"{profile}-field_guide.png"]
