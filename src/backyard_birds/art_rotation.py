"""Offline E1004 eligibility and fair rare-first scheduling, with UTC slot timing."""

from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta

from backyard_birds.birdnet import Detection
from backyard_birds.illustrations import species_key

# Existing taxonomic aliases used by BirdNET and the editorial accounts.
ALIASES = {"picoides_pubescens": "dryobates_pubescens"}


def identity(name: str) -> str:
    key = species_key(name)
    return ALIASES.get(key, key)


@dataclass(frozen=True)
class ArtSpecies:
    scientific_name: str
    common_name: str
    latest: datetime
    rare: bool


@dataclass(frozen=True)
class RotationState:
    species: str = ""
    shown_at: datetime | None = None
    seen: tuple[str, ...] = ()
    image_digest: str = ""
    render_signature: str = ""


def eligible_species(records: tuple[Detection, ...], now: datetime,
                     rare_names: set[str]) -> tuple[ArtSpecies, ...]:
    if now.tzinfo is None:
        raise ValueError("Rotation needs an aware timestamp")
    end = now.astimezone(UTC)
    start = end - timedelta(hours=24)
    rare = {identity(name) for name in rare_names}
    latest = {}
    for record in records:
        if record.timestamp.tzinfo is None:
            raise ValueError("Detection needs an aware timestamp")
        if start <= record.timestamp.astimezone(UTC) < end:
            key = identity(record.scientific_name)
            previous = latest.get(key)
            if previous is None or (record.timestamp.astimezone(UTC), record.id) > (
                    previous.timestamp.astimezone(UTC), previous.id):
                latest[key] = record
    birds = [ArtSpecies("Dryobates pubescens" if key == "dryobates_pubescens"
                        else r.scientific_name, r.common_name,
                        r.timestamp.astimezone(UTC), key in rare)
             for key, r in latest.items()]
    return tuple(sorted(birds, key=lambda b: (not b.rare, identity(b.scientific_name))))


def next_species(pool: tuple[ArtSpecies, ...], state: RotationState, now: datetime, *,
                 minutes: int = 20, stale: bool = False, busy: bool = False,
                 available: set[str] | None = None) -> tuple[ArtSpecies | None, str]:
    """Select only; commit state after rendering succeeds, never for a missing asset."""
    if minutes not in (15, 20) or now.tzinfo is None:
        raise ValueError("Rotation requires 15 or 20 minutes and an aware clock")
    if stale:
        return None, "stale"
    if busy:
        return None, "busy"
    if not pool:
        return None, "empty"
    if state.shown_at and now.astimezone(UTC) < (
            state.shown_at.astimezone(UTC) + timedelta(minutes=minutes)):
        return None, "not_due"
    candidates = [b for b in pool if available is None or identity(b.scientific_name) in available]
    if not candidates:
        return None, "art_unavailable"
    unseen = [b for b in candidates if identity(b.scientific_name) not in state.seen]
    choices = unseen or candidates
    other = [b for b in choices if identity(b.scientific_name) != state.species]
    if other:
        choices = other
    if len(candidates) == 1 and identity(candidates[0].scientific_name) == state.species:
        return None, "unchanged"
    return choices[0], "ready"


def commit_rotation(state: RotationState, bird: ArtSpecies, now: datetime, image_digest: str,
                    pool: tuple[ArtSpecies, ...]) -> RotationState:
    if now.tzinfo is None:
        raise ValueError("Rotation needs an aware timestamp")
    if image_digest == state.image_digest:
        return state
    keys = {identity(b.scientific_name) for b in pool}
    seen = tuple(key for key in state.seen if key in keys)
    key = identity(bird.scientific_name)
    if key in seen:
        seen = ()  # Completed a fair cycle; rare species leads the next cycle.
    return replace(state, species=key, shown_at=now.astimezone(UTC),
                   seen=(*seen, key), image_digest=image_digest)
