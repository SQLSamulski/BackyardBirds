"""Explicit acquisition and local delivery; no scheduling or device publishing."""

import hashlib
import json
import sqlite3
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from backyard_birds.activity import activity_screens
from backyard_birds.birdnet import BirdNETClient, BirdNETError, Snapshot
from backyard_birds.cache import SnapshotCache
from backyard_birds.config import DEFAULT_INK_STYLE
from backyard_birds.ha_export import export_json
from backyard_birds.live import to_day
from backyard_birds.renderer import save_png
from backyard_birds.selection import SelectionPolicy, SelectionStore


def is_stale(snapshot: Snapshot, now: datetime | None = None) -> bool:
    age = (now or datetime.now(UTC)) - snapshot.as_of
    return age > timedelta(hours=1) or age < -timedelta(minutes=5)


def render_snapshot(snapshot: Snapshot, directory: Path, *,
                    timezone: str = "America/New_York", stale: bool = False,
                    selection: dict | None = None, artwork_dir: Path | None = None,
                    prepare_artwork: Callable[[str], str] | None = None,
                    ink_style: str = DEFAULT_INK_STYLE) -> None:
    day = to_day(snapshot, timezone, stale=stale or is_stale(snapshot), selection=selection,
                 clock=datetime.now(UTC))
    day = replace(day, artwork_dir=artwork_dir, artwork_ink_style=ink_style)
    artwork_state = "local"
    if prepare_artwork is not None and not day.stale and day.featured.scientific_name:
        try:
            artwork_state = prepare_artwork(day.featured.scientific_name)
        except (OSError, ValueError, KeyError, TypeError, sqlite3.Error):
            # A bounded failed generation must not block fresh observations or trigger a retry.
            artwork_state = "unavailable"
    directory.mkdir(parents=True, exist_ok=True)
    # Complete every plate before replacing any last-known-good image.
    with TemporaryDirectory(prefix=".birdnet-", dir=directory) as temporary:
        stage = Path(temporary)
        screens = ("backyard", *activity_screens(day), "field_guide")
        for screen in screens:
            page = int(screen.removeprefix("activity_")) if screen.startswith("activity_") else 1
            save_png(day, stage / f"{screen}.png",
                     "activity" if screen.startswith("activity") else screen, activity_page=page)
        status = {"state": "stale" if day.stale else "fresh",
                  "as_of": snapshot.as_of.isoformat(),
                  "fetched_at": snapshot.fetched_at.isoformat(),
                  "version": snapshot.version, "sound_events": sum(day.hourly),
                  "species": day.species,
                  "selection": "cached" if day.stale and day.selection_applied else
                  "available" if day.selection_applied else "unavailable",
                  "history_continuous": selection["continuous"] if selection else None,
                  "rarity_assessed": day.rarity_assessed, "artwork": artwork_state,
                  "ink_style": ink_style,
                  "latest_observation": ({"id": latest.id,
                                           "timestamp": latest.timestamp.isoformat()}
                                          if (latest := max(snapshot.detections,
                                              key=lambda row: (row.timestamp, row.id),
                                              default=None)) else None),
                  "playlist": list(screens),
                  "activity_pages": len(screens)-2,
                  "images": {screen: hashlib.sha256(
                      (stage / f"{screen}.png").read_bytes()).hexdigest()
                      for screen in screens}}
        export_json(day, snapshot, stage / "ha-summary.json")
        (stage / "status.json").write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")
        for name in [*(f"{screen}.png" for screen in screens), "ha-summary.json", "status.json"]:
            (stage / name).replace(directory / name)


def sync(client: BirdNETClient, cache: SnapshotCache, directory: Path, *,
         policy: SelectionPolicy | None = None, reset_baseline: bool = False,
         prepare_artwork: Callable[[str], str] | None = None,
         ink_style: str = DEFAULT_INK_STYLE) -> bool:
    """Return fresh=False after source failure; never substitute synthetic data."""
    store = SelectionStore(cache.path.parent)
    selection = None
    try:
        if policy is not None:
            try:
                history = client.fetch_history()
            except BirdNETError:
                # A bounded history enumeration can fail while rolling data is still available.
                snapshot = client.fetch()
            else:
                snapshot = replace(history, detections=tuple(
                    r for r in history.detections
                    if r.timestamp >= history.as_of - timedelta(hours=24)))
                if not is_stale(snapshot):
                    selection = store.advance(history, policy, client.zone.key,
                                              reset_baseline=reset_baseline)
        else:
            snapshot = client.fetch()
    except BirdNETError:
        snapshot = cache.load(client.source)
        if snapshot is None:
            raise BirdNETError("BirdNET unavailable; no cache; existing images kept") from None
        selection = store.load(client.source) if policy else None
        render_snapshot(snapshot, directory, timezone=client.zone.key, stale=True,
                        selection=selection, artwork_dir=cache.path.parent / "illustrations",
                        ink_style=ink_style)
        return False
    if is_stale(snapshot):
        newer = cache.load(client.source)
        if newer and newer.as_of > snapshot.as_of:
            selection = store.load(client.source) if policy else None
            render_snapshot(newer, directory, timezone=client.zone.key, stale=True,
                            selection=selection, artwork_dir=cache.path.parent / "illustrations",
                            ink_style=ink_style)
            return False
    cache.save(snapshot)
    render_snapshot(snapshot, directory, timezone=client.zone.key, selection=selection,
                    artwork_dir=cache.path.parent / "illustrations",
                    prepare_artwork=prepare_artwork, ink_style=ink_style)
    return not is_stale(snapshot)
