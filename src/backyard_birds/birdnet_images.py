"""Retrieve the existing BirdNET-Go species image and its attribution, never via MQTT writes."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx

from backyard_birds.birdnet import base_url
from backyard_birds.illustrations import MAX_IMAGE_BYTES, IllustrationCatalog, species_key

LICENSE_ALIASES = {
    ("CC0 1.0 Universal", "https://creativecommons.org/publicdomain/zero/1.0/"): "CC0-1.0",
    ("CC0", "https://creativecommons.org/publicdomain/zero/1.0/"): "CC0-1.0",
    ("CC BY 4.0", "https://creativecommons.org/licenses/by/4.0/"): "CC-BY-4.0",
    ("CC BY-SA 4.0", "https://creativecommons.org/licenses/by-sa/4.0/"): "CC-BY-SA-4.0",
    ("Public Domain", "https://creativecommons.org/publicdomain/mark/1.0/"): "Public Domain",
}


class BirdNETImages:
    def __init__(self, origin: str, *, client: httpx.Client | None = None):
        self.origin, self.client = base_url(origin), client

    def fetch(self, catalog: IllustrationCatalog, scientific_name: str) -> dict:
        species_key(scientific_name)
        if (catalog.directory(scientific_name) / "reference.json").exists():
            return catalog.reference(scientific_name)
        if self.client is not None:
            return self._fetch(self.client, catalog, scientific_name)
        with httpx.Client(trust_env=False, follow_redirects=False) as client:
            return self._fetch(client, catalog, scientific_name)

    def _read(self, client: httpx.Client, path: str, name: str, *, image: bool) -> bytes:
        try:
            with client.stream("GET", self.origin+path, params={"name": name},
                               timeout=15) as response:
                if response.status_code in {404, 503}:
                    raise ValueError("BirdNET-Go image is unavailable; keep the existing fallback")
                if response.status_code != 200:
                    raise ValueError(f"BirdNET-Go image returned HTTP {response.status_code}")
                expected = "image/" if image else "application/json"
                if not response.headers.get("content-type", "").startswith(expected):
                    raise ValueError("Unexpected BirdNET-Go image response type")
                chunks, size = [], 0
                limit = MAX_IMAGE_BYTES if image else 64 * 1024
                for chunk in response.iter_bytes():
                    size += len(chunk)
                    if size > limit:
                        raise ValueError("BirdNET-Go image response exceeded its size limit")
                    chunks.append(chunk)
                return b"".join(chunks)
        except httpx.HTTPError as exc:
            raise ValueError("BirdNET-Go image request failed") from exc

    def _fetch(self, client: httpx.Client, catalog: IllustrationCatalog, name: str) -> dict:
        info = json.loads(self._read(client, "/api/v2/media/species-image/info", name, image=False))
        license_id = LICENSE_ALIASES.get((info.get("licenseName"), info.get("licenseURL")))
        if not license_id or not isinstance(info.get("authorName"), str) or not info["authorName"]:
            raise ValueError("BirdNET-Go image needs recognized rights and attribution")
        value = self._read(client, "/api/v2/media/species-image", name, image=True)
        catalog.root.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(prefix=".reference-", dir=catalog.root) as temporary:
            path = Path(temporary) / "birdnet.original"
            path.write_bytes(value)
            image_url = str(httpx.URL(self.origin+"/api/v2/media/species-image",
                                     params={"name": name}))
            return catalog.import_reference(
                name, path, source_url=image_url, license_id=license_id,
                credit=info["authorName"], license_url=info["licenseURL"],
                retrieval={"system": "BirdNET-Go", "provider": info.get("sourceProvider"),
                           "author_url": info.get("authorURL", ""),
                           "identity_source": "BirdNET-Go scientific name; not photo recognition"})
