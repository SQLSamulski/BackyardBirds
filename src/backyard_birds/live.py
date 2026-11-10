"""Normalize a complete rolling snapshot into display data, without discovery claims."""

from collections import defaultdict
from dataclasses import replace
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from backyard_birds.accounts import MISSING_ACCOUNT, SPECIES_FACTS
from backyard_birds.birdnet import Detection, Snapshot, utc_instant
from backyard_birds.fixture import ActivitySpecies, BackyardDay, Bird, CatalogEntry
from backyard_birds.presentation import field_stamp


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
    rows, clock_rows, catalog = [], [], []
    missing_fact = MISSING_ACCOUNT
    for rank, name in enumerate(ordered, 1):
        records = sorted(groups[name], key=lambda r: (r.timestamp, r.id))
        latest = records[-1]
        bird = Bird(latest.common_name, name)
        counts = [0] * 24
        clock_counts = [0] * 24
        for record in records:
            index = int((record.timestamp - start).total_seconds() // 3600)
            counts[index] += 1
            hourly[index] += 1
            clock_counts[record.timestamp.astimezone(zone).hour] += 1
        rows.append(ActivitySpecies(bird, tuple(counts)))
        clock_rows.append(ActivitySpecies(bird, tuple(clock_counts)))
        catalog.append(CatalogEntry(
            bird, f"{rank:02d}", records[0].timestamp.astimezone(zone).date(),
            latest.timestamp.astimezone(zone).date(), len(records),
            SPECIES_FACTS.get(name, missing_fact), "24h window only",
            f"{snapshot.public_url}/ui/detections/{latest.id}"))
    recent = tuple(Bird(r.common_name, r.scientific_name,
                        field_stamp(r.timestamp.astimezone(zone)))
                   for r in sorted(snapshot.detections,
                                   key=lambda r: (r.timestamp, r.id), reverse=True))
    latest_entry = next((e for e in catalog
                         if recent and e.bird.scientific_name == recent[0].scientific_name), None)
    day = BackyardDay(
        art_observations=snapshot.detections,
        date=snapshot.as_of.astimezone(zone).date(), timezone=timezone,
        featured=latest_entry.bird if latest_entry else Bird("No sound events", ""),
        fact=(latest_entry.fact if latest_entry else
              "No detections in this complete 24-hour window."),
        recent=recent, rare=(), hourly=tuple(hourly), species=len(groups),
        qr_target=latest_entry.qr_target if latest_entry else f"{snapshot.public_url}/ui/dashboard",
        as_of=snapshot.as_of, bin_starts=bins, activity_species=tuple(rows),
        activity_qr=f"{snapshot.public_url}/ui/dashboard", catalog=tuple(catalog),
        clock_activity_species=tuple(clock_rows),
        species_ratings=dict(snapshot.species_rarity) if not stale else {},
        species_rarity=(snapshot.species_rarity.get(latest_entry.bird.scientific_name)
                        if latest_entry and not stale else None),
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
        SPECIES_FACTS.get(e["scientific_name"], missing_fact), "Our backyard records",
        f"{snapshot.public_url}/ui/detections/{e['latest_id']}",
        uncommon_here=e.get("historical_uncommon") if not stale else None,
        recorded_days=e.get("recorded_days"))
        for e in decision["catalog"])
    featured = next((e for e in history_catalog
                     if e.bird.scientific_name == day.featured.scientific_name), None)
    recently_recorded = {r.scientific_name for r in snapshot.detections
                         if r.confidence >= selection["policy"]["confidence"]}
    rare = tuple(Bird(e.bird.common_name, e.bird.scientific_name, "Rare")
                 for e in history_catalog if e.uncommon_here is True
                 and e.bird.scientific_name in recently_recorded)
    historical_assessed = decision.get("historical_rarity_assessed", False)
    history_status = ("Rare in our backyard record" if historical_assessed
                      else "More listening needed to assess rarity")
    if not selection["continuous"]:
        history_status = "Earlier records need review"
    if stale:
        history_status = "Earlier field notes · rarity not assessed"
    candidate = selection.get("candidates", {}).get(day.featured.scientific_name, {})
    first_observation = bool(
        not stale and selection["continuous"] and candidate.get("eligible")
        and candidate.get("approved") and candidate.get("confirmed_at")
        and (clock or snapshot.as_of) < utc_instant(candidate["confirmed_at"])
        + timedelta(hours=selection["policy"]["discovery_hours"]))
    return replace(day, featured=featured.bird if featured else day.featured,
                   fact=featured.fact if featured else day.fact,
                   qr_target=featured.qr_target if featured else day.qr_target,
                   guide_feature=featured.bird.scientific_name if featured else None,
                   catalog=history_catalog, catalog_history=True, selection_applied=True,
                   feature_context="Latest bird heard", rare=rare if not stale else (),
                   rarity_assessed=historical_assessed and not stale,
                   history_status=history_status, first_observation=first_observation)
