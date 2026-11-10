"""Synthetic display data, independent of acquisition and integrations."""

import json
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from backyard_birds.birdnet import Detection, normalize
from backyard_birds.config import DEFAULT_INK_STYLE


@dataclass(frozen=True)
class Bird:
    common_name: str
    scientific_name: str
    detail: str = ""
    first_detail: str = ""
    event_count: int = 1


@dataclass(frozen=True)
class ActivitySpecies:
    bird: Bird
    hourly: tuple[int, ...]


@dataclass(frozen=True)
class CatalogEntry:
    bird: Bird
    catalog_id: str
    recorded_since: date
    last_recorded: date
    events: int
    fact: str
    context: str
    qr_target: str
    uncommon_here: bool | None = None
    recorded_days: int | None = None


@dataclass(frozen=True)
class BackyardDay:
    date: date
    timezone: str
    featured: Bird
    fact: str
    recent: tuple[Bird, ...]
    rare: tuple[Bird, ...]
    hourly: tuple[int, ...]
    species: int
    qr_target: str
    as_of: datetime | None = None
    bin_starts: tuple[datetime, ...] = ()
    activity_species: tuple[ActivitySpecies, ...] = ()
    activity_qr: str | None = None
    catalog: tuple[CatalogEntry, ...] = ()
    guide_feature: str | None = None
    sample_data: bool = True
    stale: bool = False
    selection_applied: bool = False
    rarity_assessed: bool = False
    feature_context: str = "Latest bird heard"
    catalog_history: bool = False
    history_status: str = ""
    artwork_dir: Path | None = None
    artwork_ink_style: str = DEFAULT_INK_STYLE
    clock_activity_species: tuple[ActivitySpecies, ...] | None = None
    first_observation: bool = False
    historical_replay: bool = False
    art_observations: tuple[Detection, ...] = ()
    species_rarity: str | None = None
    species_ratings: dict[str, str] = field(default_factory=dict)


def valid_url(target: str) -> str:
    url = urlsplit(target)
    if url.scheme not in ("http", "https") or not url.hostname or url.username or url.password:
        raise ValueError("QR target must be an unauthenticated HTTP(S) URL")
    return target


def counts(values: list) -> tuple[int, ...]:
    result = tuple(values)
    if len(result) != 24 or any(type(n) is not int or n < 0 for n in result):
        raise ValueError("hourly_detections must contain 24 nonnegative integers")
    return result


def required_text(value: str, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be nonempty text")
    return value


def read_bird(item: dict, detail: str = "") -> Bird:
    if not isinstance(detail, str):
        raise ValueError("bird date/time labels must be text")
    return Bird(required_text(item["common_name"], "common_name"),
                required_text(item["scientific_name"], "scientific_name"), detail)


def instant(value: str) -> datetime:
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("sample instants must include a UTC offset")
    return parsed.astimezone(UTC)


def collection_fields(data: dict, day: BackyardDay) -> BackyardDay:
    """Validate optional M2 display inputs, without acquiring or aggregating events."""
    as_of = instant(data["as_of"]) if "as_of" in data else None
    starts = tuple(instant(t) for t in data.get("bin_starts", []))
    if as_of is not None or starts:
        if as_of is None or len(starts) != 24:
            raise ValueError("as_of and 24 bin_starts must be supplied together")
        expected = tuple(as_of - timedelta(hours=24 - i) for i in range(24))
        if starts != expected:
            raise ValueError("bin_starts must be consecutive UTC hours ending at as_of")
        if as_of.astimezone(ZoneInfo(day.timezone)).date() != day.date:
            raise ValueError("sample date must match as_of in the display timezone")

    activity = tuple(ActivitySpecies(read_bird(b), counts(b["hourly_detections"]))
                     for b in data.get("activity_species", []))
    identities = [row.bird.scientific_name for row in activity]
    if len(set(identities)) != len(identities):
        raise ValueError("activity species must have unique scientific names")
    if "activity_species" in data:
        totals = tuple(sum(row.hourly[i] for row in activity) for i in range(24))
        if totals != day.hourly or sum(sum(row.hourly) > 0 for row in activity) != day.species:
            raise ValueError("per-species activity must match hourly totals and species_24h")

    catalog = []
    for b in data.get("catalog", []):
        first = date.fromisoformat(b["recorded_since"])
        last = date.fromisoformat(b["last_recorded"])
        events = b["sound_events"]
        if first > last or last > day.date:
            raise ValueError("catalog dates must be ordered and not later than the sample date")
        if type(events) is not int or events < 0:
            raise ValueError("catalog sound_events must be a nonnegative integer")
        uncommon = b.get("uncommon_here")
        if uncommon is not None and type(uncommon) is not bool:
            raise ValueError("catalog uncommon_here must be boolean or null")
        catalog.append(CatalogEntry(
            read_bird(b), required_text(b["catalog_id"], "catalog_id"), first, last, events,
            required_text(b["fact"], "fact"), required_text(b["context"], "context"),
            valid_url(b["qr_target"]), uncommon_here=uncommon,
        ))
    if (len({e.bird.scientific_name for e in catalog}) != len(catalog)
            or len({e.catalog_id for e in catalog}) != len(catalog)):
        raise ValueError("catalog scientific names and IDs must be unique")
    feature = data.get("guide_feature")
    if feature is not None and feature not in {e.bird.scientific_name for e in catalog}:
        raise ValueError("guide_feature must identify an entry in the supplied catalog")
    activity_qr = data.get("qr_targets", {}).get("activity")
    observations = tuple(normalize(item) for item in data.get("art_observations", []))
    if any(record is None for record in observations):
        raise ValueError("Synthetic art observations must not contain false positives")
    if observations and as_of is None:
        raise ValueError("Art observations require an explicit sample as_of")
    return replace(day, as_of=as_of, bin_starts=starts, activity_species=activity,
                   activity_qr=valid_url(activity_qr) if activity_qr is not None else None,
                   catalog=tuple(catalog), guide_feature=feature, art_observations=observations)


def load_fixture(path: Path) -> BackyardDay:
    """Reject incomplete or misleading input before producing a screen."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["fixture_only"] is not True:
            raise ValueError("Offline rendering accepts synthetic fixtures only")
        hourly = counts(data["hourly_detections"])
        if data["detections_24h"] != sum(hourly):
            raise ValueError("detections_24h must match the 24 bins")
        species = data["species_24h"]
        if type(species) is not int or species < 0:
            raise ValueError("species_24h must be a nonnegative integer")
        target = valid_url(data["qr_target"])
        ZoneInfo(data["timezone"])

        fact = required_text(data["featured"]["fact"], "featured fact")
        day = BackyardDay(
            date.fromisoformat(data["date"]), data["timezone"], read_bird(data["featured"]), fact,
            tuple(read_bird(b, b["local_time"]) for b in data["recently_heard"]),
            tuple(read_bird(b, b["local_date"]) for b in data["rare_finds"]),
            hourly, species, target,
        )
        return collection_fields(data, day)
    except (KeyError, TypeError, AttributeError) as exc:
        raise ValueError("Invalid or incomplete sample fixture") from exc
