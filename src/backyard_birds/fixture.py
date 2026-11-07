"""Synthetic display data, independent of acquisition and integrations."""

import json
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class Bird:
    common_name: str
    scientific_name: str
    detail: str = ""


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


def load_fixture(path: Path) -> BackyardDay:
    """Reject incomplete or misleading input before producing a screen."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["fixture_only"] is not True:
            raise ValueError("M1 accepts synthetic fixtures only")
        hourly = tuple(data["hourly_detections"])
        if len(hourly) != 24 or any(type(n) is not int or n < 0 for n in hourly):
            raise ValueError("hourly_detections must contain 24 nonnegative integers")
        if data["detections_24h"] != sum(hourly):
            raise ValueError("detections_24h must match the 24 bins")
        species = data["species_24h"]
        if type(species) is not int or species < 0:
            raise ValueError("species_24h must be a nonnegative integer")
        target = data["qr_target"]
        url = urlsplit(target)
        if url.scheme not in ("http", "https") or not url.hostname or url.username or url.password:
            raise ValueError("qr_target must be an unauthenticated HTTP(S) URL")
        ZoneInfo(data["timezone"])

        def bird(item: dict, detail: str = "") -> Bird:
            names = (item["common_name"], item["scientific_name"])
            if any(not isinstance(n, str) or not n.strip() for n in names):
                raise ValueError("bird names must be nonempty strings")
            if not isinstance(detail, str):
                raise ValueError("bird date/time labels must be text")
            return Bird(*names, detail)

        fact = data["featured"]["fact"]
        if not isinstance(fact, str) or not fact.strip():
            raise ValueError("featured fact must be nonempty text")
        return BackyardDay(
            date.fromisoformat(data["date"]), data["timezone"], bird(data["featured"]), fact,
            tuple(bird(b, b["local_time"]) for b in data["recently_heard"]),
            tuple(bird(b, b["local_date"]) for b in data["rare_finds"]),
            hourly, species, target,
        )
    except (KeyError, TypeError) as exc:
        raise ValueError("Invalid or incomplete sample fixture") from exc
