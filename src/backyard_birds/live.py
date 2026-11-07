"""Normalize a complete rolling snapshot into display data, without discovery claims."""

from collections import defaultdict
from dataclasses import replace
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from backyard_birds.birdnet import Detection, Snapshot, utc_instant
from backyard_birds.fixture import ActivitySpecies, BackyardDay, Bird, CatalogEntry

# Short editorial paraphrase, checked against Cornell's Fish Crow sounds account:
# https://www.allaboutbirds.org/guide/Fish_Crow/sounds (2026-11-07).
# Unknown species remain explicit; no refresh-time AI or invented species accounts.
SPECIES_FACTS = {
    "Corvus ossifragus": "Listen for a short, nasal call, often given as two notes. "
                         "Voice helps distinguish Fish Crows from American Crows.",
}


def to_day(snapshot: Snapshot, timezone: str = "America/New_York", *,
           stale: bool = False, selection: dict | None = None,
           clock: datetime | None = None) -> BackyardDay:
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
    day = BackyardDay(
        date=snapshot.as_of.astimezone(zone).date(), timezone=timezone,
        featured=catalog[0].bird if catalog else Bird("No sound events", ""),
        fact=catalog[0].fact if catalog else "No detections in this complete 24-hour window.",
        recent=recent, rare=(), hourly=tuple(hourly), species=len(groups),
        qr_target=catalog[0].qr_target if catalog else f"{snapshot.public_url}/ui/dashboard",
        as_of=snapshot.as_of, bin_starts=bins, activity_species=tuple(rows),
        activity_qr=f"{snapshot.public_url}/ui/analytics/activity", catalog=tuple(catalog),
        sample_data=False, stale=stale)
    if selection is None or selection["as_of"] != snapshot.as_of.isoformat():
        return day
    if selection["source"] != snapshot.source or selection["timezone"] != timezone:
        raise ValueError("Selection provenance does not match display source/timezone")
    decision = selection["decision"]
    history_catalog = tuple(CatalogEntry(
        Bird(e["common_name"], e["scientific_name"]), e["catalog_id"],
        utc_instant(e["first"]).astimezone(zone).date(),
        utc_instant(e["last"]).astimezone(zone).date(), e["events"],
        SPECIES_FACTS.get(e["scientific_name"], missing_fact), "Retained API history",
        f"{snapshot.public_url}/ui/detections/{e['latest_id']}")
        for e in decision["catalog"])
    featured = next((e for e in history_catalog
                     if e.bird.scientific_name == decision["featured"]), None)
    context = "Cached feature" if stale else decision["reason"]
    if featured and context == "New in this record":
        candidate = selection["candidates"][featured.bird.scientific_name]
        if (not candidate["eligible"] or not candidate["approved"]
                or not selection["continuous"]):
            raise ValueError("Unapproved discovery in cached selection")
        expires = utc_instant(candidate["confirmed_at"]) + timedelta(
            hours=selection["policy"]["discovery_hours"])
        if (clock or snapshot.as_of) >= expires:
            context = "Featured sound"
    uncommon = tuple(Bird(e.bird.common_name, e.bird.scientific_name, "Uncommon here")
                     for e in history_catalog if e.bird.scientific_name in decision["uncommon"])
    history_status = (f"Uncommon: prior {decision['rarity_days']}d record"
                      if decision["rarity_assessed"] else "History: building rarity baseline")
    if not selection["continuous"]:
        history_status = "History changed: baseline required"
    if stale:
        history_status = "Cached history · rarity unassessed"
    return replace(day, featured=featured.bird if featured else day.featured,
                   fact=featured.fact if featured else day.fact,
                   qr_target=featured.qr_target if featured else day.qr_target,
                   guide_feature=featured.bird.scientific_name if featured else None,
                   catalog=history_catalog, catalog_history=True, selection_applied=True,
                   feature_context=context, rare=uncommon if not stale else (),
                   rarity_assessed=decision["rarity_assessed"] and not stale,
                   history_status=history_status)
