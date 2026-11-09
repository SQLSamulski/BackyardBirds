"""Conservative, source-local history and selection; never infers lifetime yard novelty."""

import json
import math
import sqlite3
from bisect import bisect_left
from collections import defaultdict
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from backyard_birds.birdnet import Detection, Snapshot, base_url, utc_instant


@dataclass(frozen=True)
class SelectionPolicy:
    confidence: float = 0.85
    confirmations: int = 3
    uncommon_confidence: float = 0.75
    uncommon_confirmations: int = 2
    separation_seconds: int = 60
    confirmation_minutes: int = 30
    discovery_hours: int = 24
    hold_minutes: int = 60
    rarity_days: int = 30
    minimum_active_days: int = 14
    uncommon_fraction: float = 0.10
    maximum_gap_hours: int = 24

    def __post_init__(self) -> None:
        if (not math.isfinite(self.confidence) or not 0 <= self.confidence <= 1
                or not math.isfinite(self.uncommon_confidence)
                or not 0 <= self.uncommon_confidence <= 1
                or not math.isfinite(self.uncommon_fraction)
                or not 0 <= self.uncommon_fraction <= 1):
            raise ValueError("Confidence and uncommon fraction must be between zero and one")
        integers = (self.confirmations, self.uncommon_confirmations,
                    self.separation_seconds, self.confirmation_minutes,
                    self.discovery_hours, self.hold_minutes, self.rarity_days,
                    self.minimum_active_days, self.maximum_gap_hours)
        if (any(type(n) is not int or n < 1 for n in integers)
                or not 2 <= self.confirmations <= 20
                or not 2 <= self.uncommon_confirmations <= 20
                or self.minimum_active_days > self.rarity_days
                or (max(self.confirmations, self.uncommon_confirmations) - 1)
                * self.separation_seconds
                > self.confirmation_minutes * 60):
            raise ValueError("Invalid selection confirmation/history bounds")


def confirmation(records: list[Detection], policy: SelectionPolicy) -> datetime | None:
    """Distinct IDs alone do not confirm overlapping clips; require elapsed separation."""
    eligible = sorted((r for r in records if r.confidence >= policy.confidence),
                      key=lambda r: (r.timestamp, r.id))
    times = [r.timestamp for r in eligible]
    for index, first in enumerate(eligible):
        cursor = index
        for _ in range(policy.confirmations - 1):
            target = times[cursor] + timedelta(seconds=policy.separation_seconds)
            cursor = bisect_left(times, target)
            if cursor >= len(times):
                break
        else:
            if times[cursor] - first.timestamp <= timedelta(minutes=policy.confirmation_minutes):
                return times[cursor]
    return None


def signature(record: Detection) -> list:
    return [record.id, record.timestamp.isoformat(), record.scientific_name]


def evaluate(history: Snapshot, previous: dict | None, policy: SelectionPolicy,
             timezone: str, *, reset_baseline: bool = False) -> dict:
    """Pure state transition. Input must be a complete retained-history enumeration."""
    zone = ZoneInfo(timezone)
    records = sorted(history.detections, key=lambda r: (r.timestamp, r.id))
    by_id = {r.id: r for r in records}
    if len(by_id) != len(records) or any(r.timestamp >= history.as_of for r in records):
        raise ValueError("History has duplicate IDs or records beyond its clock")
    if previous and previous["source"] != history.source:
        raise ValueError("Selection state belongs to a different source")
    previous = json.loads(json.dumps(previous)) if previous else None
    now = history.as_of
    if previous and now < utc_instant(previous["as_of"]):
        raise ValueError("History clock moved backwards; preserve previous state")
    known = previous["known"] if previous else {}
    groups: dict[str, list[Detection]] = defaultdict(list)
    for record in records:
        groups[record.scientific_name].append(record)
    baseline = previous["baseline"] if previous and not reset_baseline else now.isoformat()
    continuous = previous["continuous"] if previous else True
    candidates = previous["candidates"] if previous and not reset_baseline else {}
    if previous and not reset_baseline:
        for anchor in previous["anchors"]:
            if anchor[0] not in by_id or signature(by_id[anchor[0]]) != anchor:
                continuous = False
        if now - utc_instant(previous["as_of"]) > timedelta(hours=policy.maximum_gap_hours):
            continuous = False
        # Uncommon-only tuning does not change discovery confirmation or known IDs.
        # Older snapshots lack these fields and can keep their existing baseline.
        uncommon_fields = {"uncommon_confidence", "uncommon_confirmations"}
        old_policy = {k: v for k, v in previous["policy"].items() if k not in uncommon_fields}
        new_policy = {k: v for k, v in asdict(policy).items() if k not in uncommon_fields}
        if previous["timezone"] != timezone or old_policy != new_policy:
            # Changing evidence thresholds requires a fresh baseline, never retroactive novelty.
            continuous = False
    if reset_baseline:
        continuous = True
    # Field Guide frequency covers the complete retained record, independently of
    # today's confirmation/feature eligibility. One qualifying record is sufficient
    # to describe recorded frequency, not to claim a confirmed individual/discovery.
    qualified_records = [r for r in records if r.confidence >= policy.confidence]
    recorded_dates = {r.timestamp.astimezone(zone).date() for r in qualified_records}
    historical_assessed = bool(
        continuous and qualified_records
        and qualified_records[0].timestamp <= now - timedelta(days=policy.rarity_days)
        and len(recorded_dates) >= policy.minimum_active_days)
    next_id = max(known.values(), default=0) + 1
    entries = []
    start = now - timedelta(hours=24)
    recent_groups = {name: [r for r in rows if r.timestamp >= start]
                     for name, rows in groups.items()}
    for name in sorted(groups):
        rows = groups[name]
        first, last = rows[0], rows[-1]
        if name not in known:
            known[name], next_id = next_id, next_id + 1
            if (previous and not reset_baseline and continuous
                    and first.timestamp >= utc_instant(previous["as_of"])
                    and first.timestamp >= utc_instant(baseline)):
                candidates[name] = {"first_id": first.id, "confirmed_at": None,
                                    "approved": False, "eligible": False}
        entry = {"scientific_name": name, "common_name": last.common_name,
                 "catalog_id": f"{known[name]:03d}", "first": first.timestamp.isoformat(),
                 "last": last.timestamp.isoformat(), "events": len(rows), "latest_id": last.id}
        species_recorded_dates = {r.timestamp.astimezone(zone).date() for r in rows
                                  if r.confidence >= policy.confidence}
        entry["historical_uncommon"] = (
            bool(species_recorded_dates)
            and len(species_recorded_dates) / len(recorded_dates) <= policy.uncommon_fraction
            if historical_assessed else None)
        entry["recorded_days"] = len(species_recorded_dates)
        entries.append(entry)
        if name in candidates:
            candidate = candidates[name]
            if candidate["first_id"] != first.id:
                candidate["approved"] = False
                candidate["confirmed_at"] = None
                candidate["first_id"] = first.id
            # Retained evidence can age out of the activity window before the fixed
            # confirmation-based expiry. Recheck history so aging is not a retraction.
            proved = confirmation(rows, policy)
            if proved is not None and candidate["confirmed_at"] is None:
                candidate["confirmed_at"] = proved.isoformat()
            candidate["eligible"] = bool(
                continuous and recent_groups[name] and proved and candidate["confirmed_at"]
                and first.timestamp >= utc_instant(baseline)
                and now < utc_instant(candidate["confirmed_at"])
                + timedelta(hours=policy.discovery_hours))
    for name in candidates.keys() - groups.keys():
        candidates[name]["eligible"] = False

    # Denominator: local dates with qualifying sound activity, not assumed recording uptime.
    rare_start = start - timedelta(days=policy.rarity_days)
    uncommon_policy = replace(policy, confidence=policy.uncommon_confidence,
                              confirmations=policy.uncommon_confirmations)
    past = [r for r in records if rare_start <= r.timestamp < start
            and r.confidence >= policy.uncommon_confidence]
    active_dates = {r.timestamp.astimezone(zone).date() for r in past}
    species_dates: dict[str, set] = defaultdict(set)
    species_counts: dict[str, int] = defaultdict(int)
    for record in past:
        species_dates[record.scientific_name].add(record.timestamp.astimezone(zone).date())
        species_counts[record.scientific_name] += 1
    assessed = bool(continuous and records and records[0].timestamp <= rare_start
                    and len(active_dates) >= policy.minimum_active_days)
    uncommon = []
    if assessed:
        for name, rows in recent_groups.items():
            days = species_dates[name]
            if (confirmation(rows, uncommon_policy) is not None
                    and len(days) / len(active_dates) <= policy.uncommon_fraction):
                uncommon.append(name)
    uncommon.sort(key=lambda n: (species_counts[n], n))
    discoveries = sorted((name for name, c in candidates.items()
                          if c["eligible"] and c["approved"]),
                         key=lambda name: (candidates[name]["confirmed_at"], name), reverse=True)
    current = sorted((name for name, rows in recent_groups.items() if rows),
                     key=lambda name: (-len(recent_groups[name]), name))
    # Prefer confirmation-qualified features; fallback remains explicitly model-classified.
    qualified = [name for name in current if confirmation(recent_groups[name], policy)]
    choices = discoveries or uncommon or qualified or current
    reason = ("New in this record" if discoveries else "Uncommon here" if uncommon
              else "Featured sound")
    featured = choices[0] if choices else None
    until = now + timedelta(minutes=policy.hold_minutes)
    if previous and not reset_baseline:
        old = previous["decision"]
        if (old["reason"] == reason and old["featured"] in choices
                and now < utc_instant(old["hold_until"])):
            featured, until = old["featured"], utc_instant(old["hold_until"])
    if discoveries and featured:
        until = min(until, utc_instant(candidates[featured]["confirmed_at"])
                    + timedelta(hours=policy.discovery_hours))
    decision = {"featured": featured, "reason": reason, "hold_until": until.isoformat(),
                "uncommon": uncommon, "rarity_assessed": assessed, "catalog": entries,
                "history_start": records[0].timestamp.isoformat() if records else None,
                "active_dates": len(active_dates), "rarity_days": policy.rarity_days}
    decision["historical_rarity_assessed"] = historical_assessed
    decision["historical_active_dates"] = len(recorded_dates)
    return {"schema": 1, "source": history.source, "as_of": now.isoformat(),
            "baseline": baseline, "continuous": continuous, "timezone": timezone,
            "policy": asdict(policy), "known": known, "candidates": candidates,
            "anchors": [signature(r) for r in (records[:1] + records[-1:])],
            "decision": decision}


class SelectionStore:
    """Small aggregate state and permanent source-local IDs; no production audio or raw dumps."""

    def __init__(self, directory: Path):
        self.path = directory / "selection.sqlite3"

    def load(self, source: str) -> dict | None:
        if not self.path.exists():
            return None
        with sqlite3.connect(self.path.resolve().as_uri() + "?mode=ro", uri=True) as connection:
            row = connection.execute("SELECT state FROM selection WHERE source=?",
                                     (base_url(source),)).fetchone()
        if row is None:
            return None
        state = json.loads(row[0])
        try:
            if (state["schema"] != 1 or state["source"] != base_url(source)
                    or type(state["continuous"]) is not bool
                    or not isinstance(state["known"], dict)
                    or not isinstance(state["candidates"], dict)
                    or not isinstance(state["anchors"], list)
                    or not isinstance(state["decision"]["catalog"], list)
                    or any(type(n) is not int or n < 1 for n in state["known"].values())
                    or len(set(state["known"].values())) != len(state["known"])):
                raise ValueError
            SelectionPolicy(**state["policy"])
            ZoneInfo(state["timezone"])
            for field in ("as_of", "baseline"):
                utc_instant(state[field])
            utc_instant(state["decision"]["hold_until"])
            for candidate in state["candidates"].values():
                if (not isinstance(candidate, dict) or type(candidate["first_id"]) is not int
                        or type(candidate["approved"]) is not bool
                        or type(candidate["eligible"]) is not bool):
                    raise ValueError
                if candidate["confirmed_at"]:
                    utc_instant(candidate["confirmed_at"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError("Incompatible selection state") from exc
        return state

    def save(self, state: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path) as connection:
            connection.execute("CREATE TABLE IF NOT EXISTS selection "
                               "(source TEXT PRIMARY KEY, state TEXT NOT NULL)")
            connection.execute("INSERT OR REPLACE INTO selection VALUES (?,?)",
                               (state["source"], json.dumps(state)))

    def advance(self, history: Snapshot, policy: SelectionPolicy, timezone: str, *,
                reset_baseline: bool = False) -> dict:
        state = evaluate(history, self.load(history.source), policy, timezone,
                         reset_baseline=reset_baseline)
        self.save(state)
        return state

    def approve(self, source: str, scientific_name: str, *, now: datetime | None = None) -> None:
        state = self.load(source)
        clock = now or datetime.now(UTC)
        if (state is None or not state["continuous"]
                or not timedelta(0) <= clock - utc_instant(state["as_of"]) <= timedelta(hours=1)):
            raise ValueError("Approval requires fresh, continuous history")
        candidate = state["candidates"].get(scientific_name)
        if (not candidate or not candidate["eligible"] or not candidate["confirmed_at"]
                or clock >= utc_instant(candidate["confirmed_at"])
                + timedelta(hours=state["policy"]["discovery_hours"])):
            raise ValueError("No confirmed, unexpired discovery candidate for this species")
        candidate["approved"] = True
        self.save(state)
