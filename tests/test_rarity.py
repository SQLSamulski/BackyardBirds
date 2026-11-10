"""Source-specific rarity labels and Activity markers agree with the 24h count."""

from dataclasses import replace
from datetime import UTC, datetime

import httpx
import pytest
from test_activity_pagination import paginated_day
from test_birdnet import api, row

from backyard_birds.activity import activity_pages, render_activity
from backyard_birds.birdnet import BirdNETClient
from backyard_birds.cache import SnapshotCache
from backyard_birds.live import to_day
from backyard_birds.native_dashboard import render_native_dashboard
from backyard_birds.rarity import notable_count, rare_species, species_rarity_label


@pytest.mark.parametrize("status", ["very_rare", "rare", "uncommon", "common", "very_common"])
def test_location_rating_survives_cache_without_changing_backyard_count(tmp_path, status):
    client, _ = api()
    snapshot = replace(client.fetch(), species_rarity={"Colaptes auratus": status})
    cache = SnapshotCache(tmp_path)
    cache.save(snapshot)
    assert cache.load(client.source) == snapshot
    day = to_day(cache.load(client.source))
    assert day.species_rarity == status
    assert bool(rare_species(day)) == (status in {"uncommon", "rare", "very_rare"})
    assert species_rarity_label(day).endswith(status.replace("_", " ").capitalize())
    assert species_rarity_label(replace(day, stale=True)) == "BirdNET rarity: unavailable"


@pytest.mark.parametrize("change,expected", [
    ({}, {"Hydroprogne caspia": "very_rare"}),
    ({"date": "2026-11-08"}, {}),
    ({"location_based": False}, {}),
    ({"status": "unknown"}, {}),
    ({"status": "invented"}, {}),
])
def test_optional_species_endpoint_checks_date_location_and_status(change, expected):
    def handler(request):
        assert request.method == "GET" and request.url.path == "/api/v2/species"
        assert request.url.params["scientific_name"] == "Hydroprogne caspia"
        return httpx.Response(200, json={"scientific_name": "Hydroprogne caspia", "rarity": {
            "status": "very_rare", "location_based": True, "date": "2026-11-10", **change}})
    client = BirdNETClient("http://birdnet.invalid", client=httpx.Client(
        transport=httpx.MockTransport(handler)))
    assert client.fetch_species_rarity("Hydroprogne caspia", datetime(2026, 11, 10, 6,
                                                                  tzinfo=UTC)) == expected


def test_optional_species_failure_does_not_block_observations():
    client = BirdNETClient("http://birdnet.invalid", retries=0, client=httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(503))))
    assert client.fetch_species_rarity("Hydroprogne caspia", datetime.now(UTC)) == {}


def test_collector_rates_each_species_once_and_not_just_latest(monkeypatch):
    client, _ = api([row(1), row(2), row(3, scientificName="Buteo lineatus",
                                           commonName="Red-shouldered Hawk")])
    calls = []

    def rating(name, as_of, **kwargs):
        calls.append(name)
        return {name: "rare" if name == "Buteo lineatus" else "common"}

    monkeypatch.setattr(client, "fetch_species_rarity", rating)
    snapshot = client.fetch()
    assert sorted(calls) == ["Buteo lineatus", "Colaptes auratus"]
    day = to_day(snapshot)
    assert notable_count(day) == "1"
    assert rare_species(day) == {"Buteo lineatus"}


def test_notable_partial_coverage_is_never_a_complete_zero_or_yard_fallback():
    day = paginated_day()
    name = day.clock_activity_species[-1].bird.scientific_name
    assert notable_count(day) == "—"  # Historical rare entries cannot supply local ratings.
    assert notable_count(replace(day, species_ratings={name: "rare"})) == "1+"
    ratings = {row.bird.scientific_name: "common" for row in day.clock_activity_species}
    assert notable_count(replace(day, species_ratings=ratings)) == "0"
    ratings[name] = "uncommon"
    assert notable_count(replace(day, species_ratings=ratings)) == "1"
    assert notable_count(replace(day, species_ratings=ratings, stale=True)) == "—"


@pytest.mark.parametrize("native", [False, True])
def test_single_event_rare_species_gets_marker_on_continued_page_only(native):
    day = paginated_day()
    name = day.clock_activity_species[-1].bird.scientific_name
    day = replace(day, species_ratings={name: 'rare'})
    assert len(activity_pages(day)) == 3
    assert rare_species(day) == {day.clock_activity_species[-1].bird.scientific_name}
    render = (lambda d, p: render_native_dashboard(d, "activity", activity_page=p)) if native else (
        lambda d, p: render_activity(d, p))
    # A single event is sufficient once history marks the species rare: no discovery required.
    region = (76, 646, 442, 1166) if native else (26, 224, 184, 410)
    assert render(day, 1).crop(region).tobytes() == render(
        replace(day, species_ratings={}), 1).crop(region).tobytes()
    assert render(day, 3).crop(region).tobytes() != render(
        replace(day, species_ratings={}), 3).crop(region).tobytes()
    assert render(replace(day, stale=True), 3).crop(region).tobytes() == render(
        replace(day, stale=True, species_ratings={}), 3).crop(region).tobytes()
