"""Pure HA data-export contract; never calls BirdNET-Go, HA or MQTT."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from backyard_birds.birdnet import Detection, Snapshot
from backyard_birds.fixture import ActivitySpecies, BackyardDay, Bird
from backyard_birds.ha_export import summary


def sample():
    end = datetime(2026, 11, 14, 19, 0, tzinfo=UTC)
    events = (
        Detection(42, end - timedelta(minutes=3), "Northern Flicker",
                  "Colaptes auratus", 0.94),
        Detection(43, end - timedelta(minutes=2), "Carolina Wren",
                  "Thryothorus ludovicianus", 0.91),
        Detection(44, end - timedelta(minutes=1), "Northern Flicker",
                  "Colaptes auratus", 0.97),
    )
    snapshot = Snapshot("http://birdnet.local", "http://birdnet.local",
                        end, end, "20261031", events)
    bins = tuple(end - timedelta(hours=24 - i) for i in range(24))
    day = BackyardDay(
        end.astimezone(UTC).date(), "America/New_York",
        Bird("Northern Flicker", "Colaptes auratus"),
        "An ant-loving woodpecker.", (), (), (0,) * 23 + (3,), 2,
        "http://birdnet.local/ui/detections/44", as_of=end,
        bin_starts=bins, sample_data=False,
        activity_species=(
            ActivitySpecies(Bird("Northern Flicker", "Colaptes auratus"),
                            (0,) * 23 + (2,)),
            ActivitySpecies(Bird("Carolina Wren", "Thryothorus ludovicianus"),
                            (0,) * 23 + (1,)),
        ),
    )
    return day, snapshot


def test_latest_and_distinct_recent():
    day, snap = sample()
    value = summary(day, snap)
    assert value["schema"] == 1
    assert value["featured"]["url"].endswith("/44")
    assert [r["common_name"] for r in value["recent"]] == [
        "Northern Flicker", "Carolina Wren"]
    assert value["sound_events_24h"] == 3
    assert sum(value["activity"]["hourly"]) == 3
    assert value["activity"]["species"][0]["total"] == 2
    assert len(value["activity"]["bin_starts"]) == 24


def test_empty_and_stale():
    day, snap = sample()
    day = replace(day, featured=Bird("No sound events", ""), qr_target=snap.public_url,
                  activity_species=(), species=0, hourly=(0,) * 24, stale=True,
                  rarity_assessed=True, species_rarity="rare")
    value = summary(day, replace(snap, detections=()))
    assert value["recent"] == []
    assert value["featured"]["timestamp"] is None
    assert value["featured"]["rarity"] is None
    assert not value["rarity_assessed"]


def test_unaligned_and_incomplete_snapshots_rejected():
    day, snap = sample()
    with pytest.raises(ValueError, match="time-aligned"):
        summary(replace(day, as_of=day.as_of - timedelta(minutes=1)), snap)
    with pytest.raises(ValueError, match="24 activity"):
        summary(replace(day, bin_starts=()), snap)
