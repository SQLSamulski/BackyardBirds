"""Display-safe Home Assistant summary derived from existing BirdNET-Go records.

This is a read-only export, not a second detection or classification pipeline.
"""

import json
from datetime import UTC
from pathlib import Path

from backyard_birds.birdnet import Snapshot
from backyard_birds.fixture import BackyardDay

MAX_RECENT = 8
MAX_ACTIVITY = 12
MAX_RARE = 5
MAX_EXPORT_BYTES = 64 * 1024


def summary(day: BackyardDay, snapshot: Snapshot) -> dict:
    """Return bounded semantic data for HA; exclude raw audio and credentials."""
    if day.as_of is None or day.as_of != snapshot.as_of:
        raise ValueError("HA export requires a time-aligned snapshot")
    if len(day.hourly) != 24 or len(day.bin_starts) != 24:
        raise ValueError("HA export requires exactly 24 activity bins")
    ordered = sorted(snapshot.detections, key=lambda r: (r.timestamp, r.id), reverse=True)
    recent = []
    seen = set()
    for event in ordered:
        if event.scientific_name in seen:
            continue
        seen.add(event.scientific_name)
        recent.append({
            "common_name": event.common_name,
            "scientific_name": event.scientific_name,
            "timestamp": event.timestamp.astimezone(UTC).isoformat(),
            "confidence": round(event.confidence, 3),
            "url": f"{snapshot.public_url}/ui/detections/{event.id}",
        })
        if len(recent) >= MAX_RECENT:
            break
    rows = sorted(day.activity_species,
                  key=lambda r: (-sum(r.hourly), r.bird.scientific_name))
    current = ordered[0] if ordered else None
    result = {
        "schema": 1,
        "as_of": snapshot.as_of.astimezone(UTC).isoformat(),
        "fetched_at": snapshot.fetched_at.astimezone(UTC).isoformat(),
        "timezone": day.timezone,
        "stale": day.stale,
        "sample": day.sample_data,
        "sound_events_24h": sum(day.hourly),
        "species_24h": day.species,
        "featured": {
            "common_name": day.featured.common_name,
            "scientific_name": day.featured.scientific_name,
            "fact": day.fact,
            "timestamp": current.timestamp.astimezone(UTC).isoformat() if current else None,
            "url": day.qr_target,
            "first_observation": day.first_observation,
            "rarity": day.species_rarity if not day.stale else None,
        },
        "recent": recent,
        "activity": {
            "hourly": list(day.hourly),
            "bin_starts": [d.astimezone(UTC).isoformat() for d in day.bin_starts],
            "species": [
                {"common_name": r.bird.common_name,
                 "scientific_name": r.bird.scientific_name,
                 "total": sum(r.hourly), "hourly": list(r.hourly)}
                for r in rows[:MAX_ACTIVITY]
            ],
            "other_species_count": max(0, len(rows) - MAX_ACTIVITY),
        },
        "rare": [{"common_name": bird.common_name, "scientific_name": bird.scientific_name}
                 for bird in day.rare[:MAX_RARE]],
        "rarity_assessed": day.rarity_assessed and not day.stale,
        "history_status": day.history_status,
        "dashboard_url": day.activity_qr or f"{snapshot.public_url}/ui/dashboard",
    }
    if len(json.dumps(result, separators=(",", ":")).encode()) > MAX_EXPORT_BYTES:
        raise ValueError("HA summary exceeds maximum response size")
    return result


def export_json(day: BackyardDay, snapshot: Snapshot, destination: Path) -> None:
    """Write to the caller's staging path; publication is separately atomic."""
    destination.write_text(json.dumps(summary(day, snapshot), indent=2) + "\n",
                           encoding="utf-8")
