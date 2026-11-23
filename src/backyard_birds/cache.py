"""Transactional local snapshots, isolated by source; never opens BirdNET's database."""

import json
import sqlite3
from dataclasses import asdict
from pathlib import Path

from backyard_birds.birdnet import Snapshot, base_url, compatible_version, normalize, utc_instant


class SnapshotCache:
    def __init__(self, directory: Path):
        self.path = directory / "birdnet-cache.sqlite3"

    def save(self, snapshot: Snapshot) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        records = [{"id": r.id, "timestamp": r.timestamp.isoformat(),
                    "commonName": r.common_name, "scientificName": r.scientific_name,
                    "confidence": r.confidence} for r in snapshot.detections]
        metadata = asdict(snapshot)
        del metadata["detections"]
        metadata["as_of"] = snapshot.as_of.isoformat()
        metadata["fetched_at"] = snapshot.fetched_at.isoformat()
        # One replace in a transaction: partial pages and deleted/false-positive rows cannot linger.
        with sqlite3.connect(self.path) as connection:
            connection.execute("""CREATE TABLE IF NOT EXISTS snapshots (
                source TEXT PRIMARY KEY, schema_version INTEGER NOT NULL,
                metadata TEXT NOT NULL, records TEXT NOT NULL)""")
            connection.execute("INSERT OR REPLACE INTO snapshots VALUES (?, 1, ?, ?)",
                               (snapshot.source, json.dumps(metadata), json.dumps(records)))

    def load(self, source: str) -> Snapshot | None:
        if not self.path.exists():
            return None
        # Read-only mode: an offline render cannot silently create or modify the cache.
        with sqlite3.connect(self.path.resolve().as_uri() + "?mode=ro", uri=True) as connection:
            row = connection.execute(
                "SELECT schema_version, metadata, records FROM snapshots WHERE source = ?",
                (base_url(source),)).fetchone()
        if row is None:
            return None
        if row[0] != 1:
            raise ValueError("Unsupported BirdNET cache schema")
        metadata, records = json.loads(row[1]), json.loads(row[2])
        parsed = tuple(normalize(item) for item in records)
        if (metadata["source"] != base_url(source) or not compatible_version(metadata["version"])
                or any(item is None for item in parsed)
                or len({item.id for item in parsed}) != len(parsed)):
            raise ValueError("Invalid cached snapshot")
        return Snapshot(source=base_url(metadata["source"]),
                        public_url=base_url(metadata["public_url"]),
                        as_of=utc_instant(metadata["as_of"]),
                        fetched_at=utc_instant(metadata["fetched_at"]),
                        version=metadata["version"], detections=parsed,
                        species_rarity={name: status for name, status in
                            metadata.get("species_rarity", {}).items()
                            if isinstance(name, str) and 0 < len(name) <= 200
                            and status in {"very_common", "common", "uncommon", "rare",
                                           "very_rare"}})
