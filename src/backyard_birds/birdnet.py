"""Read-only adapter for BirdNET-Go's date-versioned v2 detection contract."""

import json
import math
import time
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

import httpx


class BirdNETError(ValueError):
    """An incomplete, unavailable, or incompatible source must not replace good data."""


def compatible_version(value: object) -> bool:
    """Accept date releases from our v2 baseline; validate response schemas separately."""
    if not isinstance(value, str) or len(value) != 8 or not value.isascii() or not value.isdigit():
        return False
    try:
        release = date(int(value[:4]), int(value[4:6]), int(value[6:]))
    except ValueError:
        return False
    return release >= date(2026, 10, 31)


def base_url(value: str) -> str:
    try:
        url = urlsplit(value)
        _ = url.port  # Validate malformed/non-numeric/out-of-range ports before HTTPX.
    except ValueError as exc:
        raise BirdNETError("Invalid BirdNET origin") from exc
    if (url.scheme not in {"http", "https"} or not url.hostname or url.username
            or url.password or url.query or url.fragment or url.path not in {"", "/"}):
        raise BirdNETError("BirdNET URL must be an HTTP(S) origin without credentials")
    return value.rstrip("/")


def utc_instant(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError
        return parsed.astimezone(UTC)
    except (ValueError, TypeError) as exc:
        raise BirdNETError("BirdNET timestamps must contain a UTC offset") from exc


@dataclass(frozen=True)
class Detection:
    id: int
    timestamp: datetime
    common_name: str
    scientific_name: str
    confidence: float


@dataclass(frozen=True)
class Snapshot:
    source: str
    public_url: str
    as_of: datetime
    fetched_at: datetime
    version: str
    detections: tuple[Detection, ...]
    species_rarity: dict[str, str] = field(default_factory=dict)


def normalize(item: dict) -> Detection | None:
    """Whitelist display fields; never retain clip names, audio, or source credentials."""
    try:
        identifier = item["id"]
        common, scientific = item["commonName"], item["scientificName"]
        confidence = item["confidence"]
        verified = item.get("verified", "unverified")
        if (type(identifier) is not int or identifier < 1
                or not all(isinstance(s, str) and 0 < len(s.strip()) <= 200
                           for s in (common, scientific))
                or type(confidence) not in (int, float) or not math.isfinite(confidence)
                or not 0 <= confidence <= 1
                or verified not in {"unverified", "correct", "false_positive"}):
            raise ValueError
        timestamp = utc_instant(item["timestamp"])
        if verified == "false_positive":
            return None
        return Detection(identifier, timestamp, common.strip(), scientific.strip(), confidence)
    except (KeyError, TypeError, ValueError) as exc:
        raise BirdNETError("Invalid BirdNET detection contract") from exc


class BirdNETClient:
    """GET only, bounded retries/pages/response sizes; caller owns transport lifetime."""

    def __init__(self, source: str, public_url: str | None = None, *,
                 timezone: str = "America/New_York", timeout: float = 10,
                 retries: int = 2, page_size: int = 250, max_pages: int = 100,
                 client: httpx.Client | None = None):
        self.source = base_url(source)
        self.public_url = base_url(public_url or source)
        self.zone = ZoneInfo(timezone)
        if not (0 < timeout <= 30 and 0 <= retries <= 3
                and 1 <= page_size <= 1000 and 1 <= max_pages <= 100):
            raise BirdNETError("Invalid API request bounds")
        self.timeout, self.retries = timeout, retries
        self.page_size, self.max_pages = page_size, max_pages
        self.client = client

    def _get(self, client: httpx.Client, path: str, deadline: float,
             params: dict | None = None) -> dict | list:
        for attempt in range(self.retries + 1):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise BirdNETError("BirdNET sync exceeded its 60-second budget")
            try:
                with client.stream("GET", self.source + path, params=params,
                                   timeout=min(self.timeout, remaining)) as response:
                    if response.status_code == 429 or response.status_code >= 500:
                        raise httpx.TransportError("temporarily unavailable")
                    if response.status_code != 200:
                        raise BirdNETError(f"BirdNET GET returned HTTP {response.status_code}")
                    if "application/json" not in response.headers.get("content-type", ""):
                        raise BirdNETError("BirdNET did not return JSON")
                    chunks, size = [], 0
                    for chunk in response.iter_bytes():
                        size += len(chunk)
                        if size > 4 * 1024 * 1024 or time.monotonic() > deadline:
                            raise BirdNETError("BirdNET response exceeded sync bounds")
                        chunks.append(chunk)
                    result = json.loads(b"".join(chunks))
                    if not isinstance(result, (dict, list)):
                        raise ValueError
                    return result
            except httpx.TransportError as exc:
                if attempt == self.retries:
                    raise BirdNETError("BirdNET is unavailable after bounded retries") from exc
                time.sleep(min(0.25 * 2 ** attempt, max(0, deadline - time.monotonic())))
            except BirdNETError:
                raise
            except (ValueError, UnicodeError) as exc:
                raise BirdNETError("BirdNET returned invalid JSON") from exc
        raise AssertionError("unreachable")

    def fetch(self) -> Snapshot:
        if self.client is not None:
            return self._fetch(self.client)
        with httpx.Client(trust_env=False, follow_redirects=False) as client:
            return self._fetch(client)

    def fetch_history(self) -> Snapshot:
        """Enumerate all retained records, with the same bounded/validated page contract."""
        if self.client is not None:
            return self._fetch(self.client, full_history=True)
        with httpx.Client(trust_env=False, follow_redirects=False) as client:
            return self._fetch(client, full_history=True)

    def fetch_species_rarity(self, scientific_name: str, as_of: datetime, *,
                            client: httpx.Client | None = None,
                            deadline: float | None = None) -> dict[str, str]:
        """Optional current local-date geomodel rating; never infer rarity from an error."""
        def read(client):
            result = self._get(client, "/api/v2/species", deadline or time.monotonic() + 10,
                               {"scientific_name": scientific_name})
            if not isinstance(result, dict):
                return {}
            rarity = result.get("rarity")
            if (result.get("scientific_name") != scientific_name
                    or not isinstance(rarity, dict)
                    or rarity.get("location_based") is not True
                    or rarity.get("date") != as_of.astimezone(self.zone).date().isoformat()
                    or not isinstance(rarity.get("status"), str)
                    or rarity.get("status") not in {
                        "very_common", "common", "uncommon", "rare", "very_rare"}):
                return {}
            return {scientific_name: rarity["status"]}
        try:
            if client is not None:
                return read(client)
            if self.client is not None:
                return read(self.client)
            with httpx.Client(trust_env=False, follow_redirects=False) as client:
                return read(client)
        except BirdNETError:
            return {}

    def _fetch(self, client: httpx.Client, *, full_history: bool = False) -> Snapshot:
        deadline = time.monotonic() + 60
        health = self._get(client, "/api/v2/health", deadline)
        if (not isinstance(health, dict) or not compatible_version(health.get("version"))
                or health.get("database_status") != "connected"):
            raise BirdNETError("Requires BirdNET-Go date release 20261031 or newer "
                               "with a connected database and compatible v2 API")
        as_of = utc_instant(health.get("timestamp"))
        start = as_of - timedelta(hours=24)
        params = {"start_date": start.astimezone(self.zone).date().isoformat(),
                  "end_date": as_of.astimezone(self.zone).date().isoformat(),
                  "numResults": self.page_size, "sortBy": "date_asc"}
        if full_history:
            params = {"numResults": self.page_size, "sortBy": "date_asc"}
        detections, seen, expected = [], set(), None
        for page in range(self.max_pages):
            offset = page * self.page_size
            result = self._get(client, "/api/v2/detections", deadline,
                               params | {"offset": offset})
            if not isinstance(result, dict):
                raise BirdNETError("BirdNET detection page must be an object")
            rows, total = result.get("data"), result.get("total")
            if (not isinstance(rows, list) or type(total) is not int or total < 0
                    or result.get("offset") != offset or result.get("limit") != self.page_size
                    or (expected is not None and total != expected)
                    or total > self.page_size * self.max_pages
                    or len(rows) != min(self.page_size, max(0, total - offset))):
                raise BirdNETError("Incomplete or changing BirdNET pagination; retry next sync")
            expected = total
            for row in rows:
                if not isinstance(row, dict):
                    raise BirdNETError("Invalid detection row")
                record = normalize(row)
                identifier = row["id"]
                if identifier in seen:
                    raise BirdNETError("Duplicate detection across BirdNET pages")
                seen.add(identifier)
                if record is not None and record.timestamp < as_of and (
                        full_history or record.timestamp >= start):
                    detections.append(record)
            if offset + len(rows) >= total:
                break
        else:
            raise BirdNETError("BirdNET page budget exhausted")
        ordered = tuple(sorted(detections, key=lambda d: (d.timestamp, d.id)))
        # Each species is queried once per snapshot, including register species on history
        # imports. One shared time budget prevents optional ratings delaying collection.
        rating = {}
        rarity_deadline = time.monotonic() + 20
        recent_names = {r.scientific_name for r in ordered if r.timestamp >= start}
        names = sorted(recent_names) + sorted({r.scientific_name for r in ordered} - recent_names)
        for name in names:
            if time.monotonic() >= rarity_deadline:
                break
            rating.update(self.fetch_species_rarity(name, as_of, client=client,
                                                   deadline=rarity_deadline))
        return Snapshot(self.source, self.public_url, as_of, datetime.now(UTC), health["version"],
                        ordered, rating)
