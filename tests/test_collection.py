"""M2 contracts: timestamped synthetic data and contextual offline screens."""

import json
import socket
import sys
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
import zxingcpp
from PIL import Image, ImageDraw

import backyard_birds.activity as activity
import backyard_birds.components as components
import backyard_birds.field_guide as field_guide
import backyard_birds.renderer as renderer
from backyard_birds.__main__ import main
from backyard_birds.fixture import load_fixture

ROOT = Path(__file__).parents[1]
FIXTURE = ROOT / "fixtures/sample_collection.json"
SCREENS = {"backyard": renderer.render_backyard, "activity": activity.render_activity,
           "field_guide": field_guide.render_field_guide}


def write_fixture(tmp_path, data):
    path = tmp_path / "sample.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def raw_fixture():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def collect_text(monkeypatch):
    labels = {}
    original = components.text_box

    def capture(draw, text, *args, **kwargs):
        result = original(draw, text, *args, **kwargs)
        mask = Image.new("L", (800, 480), 255)
        original(ImageDraw.Draw(mask), text, *args, **kwargs)
        ink = mask.point(lambda p: 255 - p).getbbox()
        box = args[0]
        if ink:
            # Serif italics may overhang their advance width by 1–2 pixels.
            # All layout boxes have larger gutters; vertical overflow is never allowed.
            assert ink[0] >= box[0] - 2 and ink[1] >= box[1], text
            assert ink[2] <= box[2] + 2 and ink[3] <= box[3], text
        labels[text] = result
        return result

    for module in (activity, components, field_guide, renderer):
        monkeypatch.setattr(module, "text_box", capture)
    return labels


def test_fixture_totals_and_catalog_identity():
    day = load_fixture(FIXTURE)
    assert len(day.bin_starts) == 24
    assert day.bin_starts[0] + timedelta(hours=24) == day.as_of
    assert sum(sum(r.hourly) for r in day.activity_species) == sum(day.hourly) == 131
    assert len(day.activity_species) == day.species == 10
    assert tuple(sum(r.hourly[i] for r in day.activity_species) for i in range(24)) == day.hourly
    assert field_guide.featured_entry(day).bird.scientific_name == "Sphyrapicus varius"


@pytest.mark.parametrize("screen", SCREENS)
def test_all_pngs_offline_deterministic_and_contextual(monkeypatch, tmp_path, screen):
    def forbidden(*args, **kwargs):
        pytest.fail("An offline screen attempted a network connection")

    monkeypatch.setattr(socket, "socket", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    output = tmp_path / f"{screen}.png"
    monkeypatch.setattr(sys, "argv", ["backyard_birds", "render", "--screen", screen,
                                    "--fixture", str(FIXTURE), "--output", str(output)])
    main()
    first = output.read_bytes()
    main()
    assert output.read_bytes() == first
    day = load_fixture(FIXTURE)
    target = {"backyard": day.qr_target, "activity": day.activity_qr,
              "field_guide": field_guide.featured_entry(day).qr_target}[screen]
    with Image.open(output) as image:
        assert image.format == "PNG" and image.mode == "1" and image.size == (800, 480)
        decoded = zxingcpp.read_barcode(image.convert("L"))
        assert decoded is not None and decoded.text == target
        # The final dashboard preserves all four sides of the QR's quiet zone.
        code = components.make_qr(target, 124)
        left, top = 708 - code.width // 2, components.QR_TOP
        crop = image.crop((left, top, left + code.width, top + code.height))
        assert crop.tobytes() == code.tobytes()


def test_backyard_matches_current_editorial_preview():
    day = load_fixture(ROOT / "fixtures/sample_day.json")
    with Image.open(ROOT / "docs/previews/backyard.png") as approved:
        assert renderer.render_backyard(day).tobytes() == approved.tobytes()


@pytest.mark.parametrize("screen", SCREENS)
def test_sample_text_fits_and_stays_inside_declared_regions(monkeypatch, screen):
    labels = collect_text(monkeypatch)
    SCREENS[screen](load_fixture(FIXTURE))
    assert all("…" not in line for lines in labels.values() for line in lines)
    qr_label = {"backyard": "Detection Details", "activity": "Go to Dashboard",
                "field_guide": "Learn More"}[screen]
    assert qr_label in labels and "HOUSE STUDY" not in labels
    assert any(text.startswith("SAMPLE") for text in labels)


def test_activity_ranking_and_ties():
    day = load_fixture(FIXTURE)
    ranked = activity.ranked_species(day)
    assert len(ranked) == 6
    assert [sum(r.hourly) for r in ranked] == [34, 28, 21, 15, 10, 8]
    tied = tuple(replace(row, hourly=(1,) * 24) for row in day.activity_species)
    tied_day = replace(day, activity_species=tied)
    assert [r.bird.scientific_name for r in activity.ranked_species(tied_day)] == sorted(
        r.bird.scientific_name for r in tied)[:6]


def test_heatmap_levels_are_distinct_one_bit_marks():
    cells = []
    for count in range(5):
        image = Image.new("1", (13, 27), 1)
        activity.draw_cell(ImageDraw.Draw(image), (0, 0, 12, 26), count)
        cells.append(image.tobytes())
    assert len(set(cells)) == 5
    solid = Image.new("1", (13, 27), 1)
    activity.draw_cell(ImageDraw.Draw(solid), (0, 0, 12, 26), 24)
    assert solid.tobytes() == cells[4]  # Legend explicitly says 4+.


@pytest.mark.parametrize("screen", SCREENS)
def test_empty_collections_render_without_fabricated_history(monkeypatch, tmp_path, screen):
    data = raw_fixture()
    data.update(hourly_detections=[0] * 24, detections_24h=0, species_24h=0,
                activity_species=[], recently_heard=[], rare_finds=[], catalog=[])
    data.pop("guide_feature")
    day = load_fixture(write_fixture(tmp_path, data))
    labels = collect_text(monkeypatch)
    image = SCREENS[screen](day)
    assert zxingcpp.read_barcode(image.convert("L")) is not None
    if screen == "activity":
        assert "No sound events in sample" in labels
    if screen == "field_guide":
        assert "No species records available yet" in labels
        assert not any(label.startswith("Since ") or "first-ever" in label for label in labels)


def test_missing_supplemental_activity_is_explicit(monkeypatch, tmp_path):
    data = raw_fixture()
    data.pop("activity_species")
    labels = collect_text(monkeypatch)
    activity.render_activity(load_fixture(write_fixture(tmp_path, data)))
    assert "Per-species activity not supplied" in labels


@pytest.mark.parametrize("screen", ("activity", "field_guide"))
def test_pathological_names_do_not_spill_into_qr_or_margins(screen):
    day = load_fixture(FIXTURE)
    long_name = "VeryLongUnbrokenSpeciesName" * 20
    rows = tuple(replace(row, bird=replace(row.bird, common_name=long_name))
                 for row in day.activity_species)
    catalog = tuple(replace(
        e, bird=replace(e.bird, common_name=long_name, scientific_name=long_name + e.catalog_id),
        fact="fact " * 200,
    ) for e in day.catalog)
    long_day = replace(day, activity_species=rows, catalog=catalog,
                       guide_feature=catalog[-1].bird.scientific_name)
    image = SCREENS[screen](long_day)
    assert zxingcpp.read_barcode(image.convert("L")) is not None
    assert image.convert("L").crop((790, 0, 800, 480)).getextrema() == (255, 255)


@pytest.mark.parametrize("mutation", [
    lambda d: d.update(as_of="2026-11-07T16:00:00"),
    lambda d: d["bin_starts"].pop(),
    lambda d: d["bin_starts"].__setitem__(0, d["bin_starts"][1]),
    lambda d: d["activity_species"][0]["hourly_detections"].__setitem__(0, -1),
    lambda d: d["activity_species"][0]["hourly_detections"].__setitem__(0, 99),
    lambda d: d["activity_species"].append(d["activity_species"][0]),
    lambda d: d["catalog"][0].update(recorded_since="2027-01-01"),
    lambda d: d["catalog"][0].update(last_recorded="2027-01-01"),
    lambda d: d["catalog"][0].update(sound_events=True),
    lambda d: d["catalog"][1].update(catalog_id="012"),
    lambda d: d.update(guide_feature="Absent species"),
    lambda d: d["catalog"][0].update(qr_target="file:///private.txt"),
])
def test_invalid_collection_fixture_rejected(tmp_path, mutation):
    data = raw_fixture()
    mutation(data)
    with pytest.raises(ValueError):
        load_fixture(write_fixture(tmp_path, data))


@pytest.mark.parametrize("end", [datetime(2026, 11, 1, 18, tzinfo=UTC),
                                  datetime(2026, 3, 8, 17, tzinfo=UTC)])
def test_fixture_hours_keep_utc_instants_across_dst(tmp_path, end):
    data = raw_fixture()
    data.update(date=end.date().isoformat(), as_of=end.isoformat(), catalog=[])
    data.pop("guide_feature")
    data["bin_starts"] = [(end-timedelta(hours=24-i)).isoformat() for i in range(24)]
    day = load_fixture(write_fixture(tmp_path, data))
    assert len(set(day.bin_starts)) == 24
    labels = activity.hour_labels(day)
    if end.month == 11:
        assert labels.count("1:00 AM") == 2
    else:
        assert "2:00 AM" not in labels
    assert activity.render_activity(day).size == (800, 480)


def test_missing_activity_qr_errors_before_overwriting_image(monkeypatch, tmp_path, capsys):
    output = tmp_path / "existing.png"
    output.write_bytes(b"previous image")
    monkeypatch.setattr(sys, "argv", ["backyard_birds", "render", "--screen", "activity",
                                    "--fixture", str(ROOT / "fixtures/sample_day.json"),
                                    "--output", str(output)])
    with pytest.raises(SystemExit) as result:
        main()
    assert result.value.code == 2
    assert "qr_targets.activity" in capsys.readouterr().err
    assert output.read_bytes() == b"previous image"
