"""Normalize a complete rolling snapshot into display data, without discovery claims."""

from collections import defaultdict
from datetime import timedelta
from zoneinfo import ZoneInfo

from backyard_birds.birdnet import Detection, Snapshot
from backyard_birds.fixture import ActivitySpecies, BackyardDay, Bird, CatalogEntry

# Short editorial paraphrase, checked against Cornell's Fish Crow sounds account:
# https://www.allaboutbirds.org/guide/Fish_Crow/sounds (2026-11-07).
# Unknown species remain explicit; no refresh-time AI or invented species accounts.
SPECIES_FACTS = {
    "Corvus ossifragus": "Listen for a short, nasal call, often given as two notes. "
                         "Voice helps distinguish Fish Crows from American Crows.",
}


def to_day(snapshot: Snapshot, timezone: str = "America/New_York", *,
           stale: bool = False) -> BackyardDay:
    zone = ZoneInfo(timezone)
    start = snapshot.as_of - timedelta(hours=24)
    bins = tuple(start + timedelta(hours=i) for i in range(24))
    groups: dict[str, list[Detection]] = defaultdict(list)
    for record in snapshot.detections:
        if not start <= record.timestamp < snapshot.as_of:
            raise ValueError("Cached detection lies outside snapshot's 24-hour window")
        groups[record.scientific_name].append(record)
    ordered = sorted(groups, key=lambda name: (-len(groups[name]), name))
    hourly = [0] * 24
    rows, catalog = [], []
    missing_fact = "A reviewed species account has not been cached yet."
    for rank, name in enumerate(ordered, 1):
        records = sorted(groups[name], key=lambda r: (r.timestamp, r.id))
        latest = records[-1]
        bird = Bird(latest.common_name, name)
        counts = [0] * 24
        for record in records:
            index = int((record.timestamp - start).total_seconds() // 3600)
            counts[index] += 1
            hourly[index] += 1
        rows.append(ActivitySpecies(bird, tuple(counts)))
        catalog.append(CatalogEntry(
            bird, f"{rank:02d}", records[0].timestamp.astimezone(zone).date(),
            latest.timestamp.astimezone(zone).date(), len(records),
            SPECIES_FACTS.get(name, missing_fact), "24h window only",
            f"{snapshot.public_url}/ui/detections/{latest.id}"))
    recent = tuple(Bird(r.common_name, r.scientific_name,
                        r.timestamp.astimezone(zone).strftime("%m-%d %H:%M %Z"))
                   for r in sorted(snapshot.detections,
                                   key=lambda r: (r.timestamp, r.id), reverse=True)[:3])
    return BackyardDay(
        date=snapshot.as_of.astimezone(zone).date(), timezone=timezone,
        featured=catalog[0].bird if catalog else Bird("No sound events", ""),
        fact=catalog[0].fact if catalog else "No detections in this complete 24-hour window.",
        recent=recent, rare=(), hourly=tuple(hourly), species=len(groups),
        qr_target=catalog[0].qr_target if catalog else f"{snapshot.public_url}/ui/dashboard",
        as_of=snapshot.as_of, bin_starts=bins, activity_species=tuple(rows),
        activity_qr=f"{snapshot.public_url}/ui/analytics/activity", catalog=tuple(catalog),
        sample_data=False, stale=stale)
