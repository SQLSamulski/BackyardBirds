"""Review/provenance gates and safe last-good behavior of an offline rotation tick."""

import io
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from PIL import Image

from backyard_birds.art_plate import ART_STYLE, PlateCatalog, art_prompt
from backyard_birds.art_session import rotation_tick
from backyard_birds.birdnet import Detection
from backyard_birds.fixture import load_fixture
from backyard_birds.profiles import validate_output

NAME = "Zonotrichia albicollis"
NOW = datetime(2026, 11, 7, 16, tzinfo=UTC)


def synthetic_master():
    # Synthetic gradient tests image conversion, never species accuracy.
    ramp = Image.linear_gradient("L").resize((1024, 1024))
    image = Image.merge("RGB", (ramp, Image.new("L", ramp.size, 80),
                                Image.new("L", ramp.size, 40)))
    value = io.BytesIO()
    image.save(value, format="PNG")
    return value.getvalue()


def install(catalog, master=None, **changes):
    values = dict(account="Synthetic test account, not scientific content.",
                  account_source="https://example.org/synthetic-account", credit="Synthetic test",
                  reviewer="Test reviewer", notes="Test only", field_marks=True,
                  license_checked=True, native_preview=True, color_review=True,
                  botanical_review=True)
    catalog.install(NAME, master or synthetic_master(), **(values | changes))


@pytest.fixture
def day():
    return replace(load_fixture(Path("fixtures/sample_collection.json")),
                   art_observations=(Detection(1, NOW-timedelta(minutes=1),
                                               "White-throated Sparrow", NAME, .95),))


def test_independent_review_and_hash_gate(tmp_path):
    catalog = PlateCatalog(tmp_path)
    assert catalog.resolve(NAME) is None  # Bundled OG approval is not portrait approval.
    with pytest.raises(ValueError):
        install(catalog, native_preview=False)
    install(catalog)
    assert catalog.resolve(NAME).credit == "Synthetic test"
    (catalog.directory(NAME) / "master.original").write_bytes(b"tampered")
    assert catalog.resolve(NAME) is None


def test_profile_review_identity_and_pending_rejected(tmp_path):
    catalog = PlateCatalog(tmp_path)
    install(catalog)
    path = catalog.directory(NAME) / "manifest.json"
    metadata = json.loads(path.read_text("utf-8"))
    for key, value in (("status", "pending"), ("profile", "trmnl_og"),
                       ("species_key", "anas_crecca")):
        path.write_text(json.dumps(metadata | {key: value}), encoding="utf-8")
        assert catalog.resolve(NAME) is None
    assert catalog.resolve("Colaptes auratus") is None


def test_render_tick_and_unchanged_bytes(day, tmp_path):
    root = tmp_path / "plates"
    install(PlateCatalog(root))
    output, state = tmp_path / "art.png", tmp_path / "state.json"
    result = rotation_tick(day, output, root, state, now=NOW)
    assert result["state"] == "rendered"
    with Image.open(output) as image:
        validate_output(image, "seeed_e1004")
    before = output.read_bytes(), state.read_bytes()
    assert rotation_tick(day, output, root, state, now=NOW+timedelta(minutes=20))[
        "state"] == "unchanged"
    assert (output.read_bytes(), state.read_bytes()) == before


@pytest.mark.parametrize("reason", ("empty", "stale", "busy", "art_unavailable"))
def test_failed_tick_retains_last_good(day, tmp_path, reason):
    output, state = tmp_path / "art.png", tmp_path / "state.json"
    output.write_bytes(b"last-good")
    modified = replace(day, art_observations=()) if reason == "empty" else day
    if reason == "stale":
        modified = replace(modified, stale=True)
    result = rotation_tick(modified, output, tmp_path / "plates", state, now=NOW,
                           busy=reason == "busy")
    assert result["state"] == reason
    assert output.read_bytes() == b"last-good" and not state.exists()


def test_preview_never_approves_or_advances_rotation(day, tmp_path):
    from backyard_birds.illustrations import IllustrationCatalog

    studio = IllustrationCatalog(tmp_path / "studio")
    identifier = studio.add_candidate(NAME, synthetic_master(), generation={
        "input_mode": "text", "prompt": art_prompt(NAME), "prompt_version": ART_STYLE})
    path, _ = studio.candidate(NAME, identifier)
    output, state = tmp_path / "art.preview.png", tmp_path / "state.json"
    result = rotation_tick(day, output, tmp_path / "plates", state, now=NOW, preview=True,
                           preview_candidate=path / "candidate.json")
    assert result["state"] == "preview_rendered" and output.exists()
    assert not state.exists() and not (tmp_path / "plates").exists()
    with pytest.raises(ValueError):
        rotation_tick(day, tmp_path / "art.png", tmp_path, state, now=NOW, preview=True)
    assert PlateCatalog.preview("Colaptes auratus", path / "candidate.json") is None
    assert rotation_tick(day, tmp_path / "empty.preview.png", tmp_path / "empty", state,
                         now=NOW, preview=True)["state"] == "art_unavailable"


def test_prompt_does_not_copy_plate_and_requires_whole_bird():
    prompt = art_prompt(NAME)
    for term in (NAME, "complete bird", "blank", "never copy", "scientifically accurate"):
        assert term in prompt


def test_missing_image_recovers_without_changing_review(day, tmp_path):
    root = tmp_path / "plates"
    install(PlateCatalog(root))
    output, state = tmp_path / "art.png", tmp_path / "state.json"
    rotation_tick(day, output, root, state, now=NOW)
    output.unlink()
    assert rotation_tick(day, output, root, state, now=NOW)["state"] == "rendered"


def test_reject_monochrome_and_missing_botanical_review(tmp_path):
    catalog = PlateCatalog(tmp_path)
    value = io.BytesIO()
    Image.linear_gradient("L").resize((1024, 1024)).save(value, format="PNG")
    with pytest.raises(ValueError, match="hand-colored"):
        install(catalog, master=value.getvalue())
    with pytest.raises(ValueError, match="review"):
        install(catalog, botanical_review=False)


def test_collectible_plate_has_only_names_and_date(monkeypatch):
    from backyard_birds.art_plate import PlateMaster, compose_art_plate
    from backyard_birds.art_rotation import ArtSpecies
    from backyard_birds.native_dashboard import NativePage

    values = []
    monkeypatch.setattr(NativePage, "text", lambda self, value, *args: values.append(value))
    bird = ArtSpecies(NAME, "White-throated Sparrow", NOW, True)
    master = PlateMaster(Image.new("RGB", (1024, 1536), "white"), "DO NOT PRINT ACCOUNT", "Test")
    compose_art_plate(bird, master, "America/New_York")
    assert values == ["White-throated Sparrow", NAME, "Observed Nov 7, 2026"]


def test_single_species_updates_dated_inscription_on_a_new_day(day, tmp_path):
    root = tmp_path / "plates"
    install(PlateCatalog(root))
    output, state = tmp_path / "art.png", tmp_path / "state.json"
    assert rotation_tick(day, output, root, state, now=NOW)["state"] == "rendered"
    original = output.read_bytes()
    tomorrow = NOW+timedelta(days=1)
    observation = replace(day.art_observations[0], timestamp=tomorrow-timedelta(minutes=1))
    later_day = replace(day, date=tomorrow.date(), as_of=tomorrow,
                        art_observations=(observation,))
    assert rotation_tick(later_day, output, root, state, now=tomorrow)["state"] == "rendered"
    assert output.read_bytes() != original
