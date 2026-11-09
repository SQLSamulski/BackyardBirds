"""Local scientific-art catalog: immutable candidates, provenance and explicit promotion."""

import hashlib
import io
import json
import re
import uuid
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from PIL import Image, ImageOps

ART_SIZE = (186, 137)
HERO_ART_SIZE = (386, 340)
INK_STYLES = ("threshold", "floyd-steinberg")
LICENSES = {"Public Domain", "CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0"}
MAX_IMAGE_BYTES = 12 * 1024 * 1024


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def species_key(name: str) -> str:
    parts = name.strip().split()
    if len(parts) != 2 or not all(re.fullmatch(r"[A-Za-z][a-zA-Z-]*", p) for p in parts):
        raise ValueError("Artwork requires a scientific binomial")
    return "_".join(p.lower() for p in parts)


def public_url(value: str) -> str:
    url = urlsplit(value)
    if (url.scheme != "https" or not url.hostname or url.username or url.password
            or url.query or url.fragment):
        raise ValueError("Provenance needs a public HTTPS URL without credentials or tokens")
    return value


def reference_url(value: str) -> str:
    """The licensed source may be BirdNET-Go's local, unauthenticated image proxy."""
    url = urlsplit(value)
    if (url.scheme not in {"https", "http"} or not url.hostname or url.username or url.password
            or url.fragment or set(parse_qs(url.query)) - {"name"}):
        raise ValueError("Reference URL must be HTTP(S) without credentials or secret parameters")
    return value


def decode_image(value: bytes) -> Image.Image:
    if len(value) > MAX_IMAGE_BYTES:
        raise ValueError("Artwork exceeds the 12 MiB image limit")
    with Image.open(io.BytesIO(value)) as image:
        if (image.format not in {"PNG", "JPEG", "WEBP"} or getattr(image, "n_frames", 1) != 1
                or image.width * image.height > 16_000_000):
            raise ValueError("Artwork must be a single raster image under 16 megapixels")
        image.load()
        rgba = ImageOps.exif_transpose(image).convert("RGBA")
    white = Image.new("RGBA", rgba.size, "white")
    white.alpha_composite(rgba)
    return white.convert("RGB")


def derivative(value: bytes, *, photo: bool = False,
               size: tuple[int, int] = ART_SIZE, ink_style: str = "threshold") -> Image.Image:
    if ink_style not in INK_STYLES:
        raise ValueError("Unknown illustration ink style")
    source = decode_image(value)
    fitted_size = size
    if size == HERO_ART_SIZE and not photo:
        # Fit the whole engraved subject, not the blank square around it. Retain every
        # mark darker than the paper-noise cutoff, with an 8px native white margin.
        bounds = source.convert("L").point(lambda p: 255 if p < 245 else 0).getbbox()
        if bounds:
            source = source.crop(bounds)
            fitted_size = (size[0] - 16, size[1] - 16)
    fitted = ImageOps.contain(source, fitted_size, Image.Resampling.LANCZOS).convert("L")
    fitted = ImageOps.autocontrast(fitted)
    if photo or ink_style == "floyd-steinberg":
        # Preserve white paper: near-white resampling noise should not diffuse into stray dots.
        if not photo:
            fitted = fitted.point(lambda p: 255 if p >= 245 else p)
        ink = fitted.convert("1", dither=Image.Dither.FLOYDSTEINBERG)
    else:
        ink = fitted.point(lambda p: 255 if p >= 190 else 0, mode="1")
    plate = Image.new("1", size, 1)
    plate.paste(ink, ((size[0]-ink.width)//2, (size[1]-ink.height)//2))
    return plate


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


class IllustrationCatalog:
    def __init__(self, root: Path):
        self.root = root

    def directory(self, scientific_name: str) -> Path:
        return self.root / species_key(scientific_name)

    def reference(self, scientific_name: str) -> dict:
        directory = self.directory(scientific_name)
        metadata = json.loads((directory / "reference.json").read_text(encoding="utf-8"))
        original = (directory / "reference.original").read_bytes()
        if (metadata["schema"] != 1 or metadata["species_key"] != species_key(scientific_name)
                or metadata["license"] not in LICENSES or digest(original) != metadata["sha256"]):
            raise ValueError("Reference provenance or original hash is invalid")
        reference_url(metadata["source_url"])
        public_url(metadata["license_url"])
        return metadata

    def import_reference(self, scientific_name: str, source: Path, *, source_url: str,
                         license_id: str, credit: str, license_url: str,
                         retrieval: dict | None = None) -> dict:
        if license_id not in LICENSES or not credit.strip():
            raise ValueError("A supported modification license and attribution are required")
        reference_url(source_url)
        public_url(license_url)
        original = source.read_bytes()
        plate = derivative(original, photo=True)
        directory = self.directory(scientific_name)
        if (directory / "reference.json").exists():
            raise ValueError("Reference already exists; keep its original provenance immutable")
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "reference.original").write_bytes(original)
        plate.save(directory / "reference-1bit.png", format="PNG")
        metadata = {"schema": 1, "scientific_name": scientific_name,
                    "species_key": species_key(scientific_name), "source_url": source_url,
                    "license": license_id, "credit": credit, "license_url": license_url,
                    "sha256": digest(original),
                    "derivative_sha256": digest((directory / "reference-1bit.png").read_bytes()),
                    "imported_at": datetime.now(UTC).isoformat()}
        if retrieval:
            metadata["retrieval"] = retrieval
        write_json(directory / "reference.json", metadata)
        return metadata

    def add_candidate(self, scientific_name: str, value: bytes, *, generation: dict) -> str:
        reference = ({"kind": "text_prompt", "scientific_name": scientific_name,
                      "prompt_sha256": digest(generation["prompt"].encode("utf-8"))}
                     if generation.get("input_mode") == "text" else self.reference(scientific_name))
        plate = derivative(value)
        identifier = uuid.uuid4().hex
        directory = self.directory(scientific_name) / "candidates" / identifier
        directory.mkdir(parents=True)
        (directory / "generated.original").write_bytes(value)
        plate.save(directory / "display-1bit.png", format="PNG")
        metadata = {"schema": 1, "id": identifier, "species_key": species_key(scientific_name),
                    "scientific_name": scientific_name, "status": "pending",
                    "source": reference, "generation": generation,
                    "original_sha256": digest(value),
                    "derivative_sha256": digest((directory / "display-1bit.png").read_bytes()),
                    "created_at": datetime.now(UTC).isoformat(), "review": None}
        write_json(directory / "candidate.json", metadata)
        return identifier

    def candidate(self, scientific_name: str, identifier: str) -> tuple[Path, dict]:
        if not re.fullmatch(r"[a-f0-9]{32}", identifier):
            raise ValueError("Invalid artwork candidate ID")
        directory = self.directory(scientific_name) / "candidates" / identifier
        metadata = json.loads((directory / "candidate.json").read_text(encoding="utf-8"))
        if metadata["source"].get("kind") == "text_prompt":
            source_valid = (metadata["source"]["scientific_name"] == scientific_name
                            and metadata["generation"].get("input_mode") == "text"
                            and metadata["source"]["prompt_sha256"] == digest(
                                metadata["generation"]["prompt"].encode("utf-8")))
        else:
            source_valid = metadata["source"]["sha256"] == self.reference(scientific_name)["sha256"]
        if (metadata["schema"] != 1 or metadata["id"] != identifier
                or metadata["species_key"] != species_key(scientific_name)
                or not source_valid
                or metadata["original_sha256"] != digest(
                    (directory / "generated.original").read_bytes())
                or metadata["derivative_sha256"] != digest(
                    (directory / "display-1bit.png").read_bytes())):
            raise ValueError("Candidate provenance or file hash is invalid")
        return directory, metadata

    def review(self, scientific_name: str, identifier: str, *, approve: bool,
               reviewer: str, notes: str, field_marks: bool, license_checked: bool,
               native_preview: bool) -> None:
        directory, metadata = self.candidate(scientific_name, identifier)
        previous_review, previous_status = metadata["review"], metadata["status"]
        if not reviewer.strip() or not notes.strip():
            raise ValueError("Reviewer and review notes are required")
        if approve and not (field_marks and license_checked and native_preview):
            raise ValueError("Approval requires field-mark, license and native-preview review")
        metadata["status"] = "approved" if approve else "rejected"
        metadata["review"] = {"reviewer": reviewer, "notes": notes,
                              "field_marks": field_marks, "license_checked": license_checked,
                              "native_preview": native_preview,
                              "reviewed_at": datetime.now(UTC).isoformat()}
        history = metadata.setdefault("reviews", [])
        if previous_review and not history:
            history.append(previous_review | {"decision": previous_status})
        history.append(metadata["review"] | {"decision": metadata["status"],
                                              "native_size": list(HERO_ART_SIZE)})
        write_json(directory / "candidate.json", metadata)
        if approve:
            write_json(self.directory(scientific_name) / "approved.json", {"id": identifier})

    def selected_sunburst(self, scientific_name: str) -> tuple[Path, dict] | None:
        """Honor the selected cached engraving model before legacy bundled/reference art."""
        try:
            directory = self.directory(scientific_name)
        except ValueError:
            return None
        for pointer in ("approved.json", "generated.json"):
            try:
                selected = json.loads((directory / pointer).read_text("utf-8"))
                path, metadata = self.candidate(scientific_name, selected["id"])
                generation = metadata["generation"]
                permitted = (metadata["status"] == "approved" and metadata["review"]
                             if pointer == "approved.json" else
                             selected.get("display_policy") == "owner-enabled-immediate"
                             and metadata["status"] != "rejected")
                if (permitted and generation.get("model") == "openai/gpt-image-2.6-sunburst"
                        and generation.get("input_mode") == "text"
                        and generation.get("prompt_version", "").endswith("full-body")):
                    return path, metadata
            except (OSError, ValueError, KeyError, TypeError):
                continue
        return None

    def resolve(self, scientific_name: str, *,
                size: tuple[int, int] = ART_SIZE,
                ink_style: str = "threshold") -> tuple[Image.Image, str] | None:
        """Offline lookup: reviewed art, owner-enabled generated art, then licensed reference."""
        selected = self.selected_sunburst(scientific_name)
        if selected:
            path, metadata = selected
            return (derivative((path / "generated.original").read_bytes(), size=size,
                               ink_style=ink_style), "Reviewed illustration"
                    if metadata["status"] == "approved" else "Generated engraving")
        try:
            directory = self.directory(scientific_name)
        except ValueError:
            return None
        try:
            pointer = json.loads((directory / "approved.json").read_text(encoding="utf-8"))
            path, metadata = self.candidate(scientific_name, pointer["id"])
            if metadata["status"] == "approved" and metadata["review"]:
                with Image.open(path / "display-1bit.png") as image:
                    if image.mode == "1" and image.size == ART_SIZE:
                        if size != ART_SIZE or ink_style != "threshold":
                            original = (path / "generated.original").read_bytes()
                            return (derivative(original, size=size, ink_style=ink_style),
                                    "Reviewed illustration")
                        return image.copy(), "Reviewed illustration"
        except (OSError, ValueError, KeyError, TypeError):
            pass
        try:
            pointer = json.loads((directory / "generated.json").read_text(encoding="utf-8"))
            path, metadata = self.candidate(scientific_name, pointer["id"])
            if (pointer["display_policy"] == "owner-enabled-immediate"
                    and metadata["status"] != "rejected"
                    and metadata["generation"].get("input_mode") == "text"
                    and metadata["generation"].get("prompt_version", "").endswith("full-body")):
                return (derivative((path / "generated.original").read_bytes(), size=size,
                                   ink_style=ink_style), "Generated engraving")
        except (OSError, ValueError, KeyError, TypeError):
            pass
        try:
            metadata = self.reference(scientific_name)
            value = (directory / "reference-1bit.png").read_bytes()
            if digest(value) == metadata["derivative_sha256"]:
                with Image.open(io.BytesIO(value)) as image:
                    if image.mode == "1" and image.size == ART_SIZE:
                        if size != ART_SIZE:
                            original = (directory / "reference.original").read_bytes()
                            return (derivative(original, photo=True, size=size),
                                    "Reference photograph")
                        return image.copy(), "Reference photograph"
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return None
