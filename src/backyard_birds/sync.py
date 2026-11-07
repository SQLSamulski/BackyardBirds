"""Explicit acquisition and local delivery; no scheduling or device publishing."""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from backyard_birds.birdnet import BirdNETClient, BirdNETError, Snapshot
from backyard_birds.cache import SnapshotCache
from backyard_birds.config import SCREEN_NAMES
from backyard_birds.live import to_day
from backyard_birds.renderer import save_png


def is_stale(snapshot: Snapshot, now: datetime | None = None) -> bool:
    age = (now or datetime.now(UTC)) - snapshot.as_of
    return age > timedelta(hours=1) or age < -timedelta(minutes=5)


def render_snapshot(snapshot: Snapshot, directory: Path, *,
                    timezone: str = "America/New_York", stale: bool = False) -> None:
    day = to_day(snapshot, timezone, stale=stale or is_stale(snapshot))
    directory.mkdir(parents=True, exist_ok=True)
    # Complete every plate before replacing any last-known-good image.
    with TemporaryDirectory(prefix=".birdnet-", dir=directory) as temporary:
        stage = Path(temporary)
        for screen in SCREEN_NAMES:
            save_png(day, stage / f"{screen}.png", screen)
        status = {"state": "stale" if day.stale else "fresh",
                  "as_of": snapshot.as_of.isoformat(),
                  "fetched_at": snapshot.fetched_at.isoformat(),
                  "version": snapshot.version, "sound_events": sum(day.hourly),
                  "species": day.species}
        (stage / "status.json").write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
        for name in [*(f"{screen}.png" for screen in SCREEN_NAMES), "status.json"]:
            (stage / name).replace(directory / name)


def sync(client: BirdNETClient, cache: SnapshotCache, directory: Path) -> bool:
    """Return fresh=False after source failure; never substitute synthetic data."""
    try:
        snapshot = client.fetch()
    except BirdNETError:
        snapshot = cache.load(client.source)
        if snapshot is None:
            raise BirdNETError("BirdNET unavailable; no cache; existing images kept") from None
        render_snapshot(snapshot, directory, timezone=client.zone.key, stale=True)
        return False
    cache.save(snapshot)
    render_snapshot(snapshot, directory, timezone=client.zone.key)
    return not is_stale(snapshot)
