"""Source-specific rarity labels and Activity markers agree with the 24h count."""

from dataclasses import replace
from datetime import UTC, datetime

import httpx
import pytest
from test_activity_pagination import paginated_day
from test_birdnet import api

from backyard_birds.activity import activity_pages, render_activity
from backyard_birds.birdnet import BirdNETClient
from backyard_birds.cache import SnapshotCache
from backyard_birds.live import to_day
from backyard_birds.native_dashboard import render_native_dashboard
from backyard_birds.rarity import rare_species, species_rarity_label


@pytest.mark.parametrize("status", ["very_rare", "rare", "common"])
def test_location_rating_survives_cache_without_changing_backyard_count(tmp_path, status):
    client, _ = api()
    snapshot = replace(client.fetch(), species_rarity={"Colaptes auratus": status})
    cache = SnapshotCache(tmp_path)
    cache.save(snapshot)
    assert cache.load(client.source) == snapshot
    day = to_day(cache.load(client.source))
    assert day.species_rarity == status
    assert not rare_species(day)  # No historical assessment: never manufacture an alert.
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


@pytest.mark.parametrize("native", [False, True])
def test_single_event_rare_species_gets_marker_on_continued_page_only(native):
    day = paginated_day()
    assert len(activity_pages(day)) == 3
    assert rare_species(day) == {day.clock_activity_species[-1].bird.scientific_name}
    render = (lambda d, p: render_native_dashboard(d, "activity", activity_page=p)) if native else (
        lambda d, p: render_activity(d, p))
    # A single event is sufficient once history marks the species rare: no discovery required.
    region = (76, 646, 442, 1166) if native else (26, 224, 184, 410)
    assert render(day, 1).crop(region).tobytes() == render(
        replace(day, rare=()), 1).crop(region).tobytes()
    assert render(day, 3).crop(region).tobytes() != render(
        replace(day, rare=()), 3).crop(region).tobytes()
    assert render(replace(day, stale=True), 3).crop(region).tobytes() == render(
        replace(day, stale=True, rare=()), 3).crop(region).tobytes()
