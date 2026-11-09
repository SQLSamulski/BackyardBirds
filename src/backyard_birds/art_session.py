"""One offline rotation tick; no provider calls, publishing, waiting or hardware effects."""

import io
import json
from dataclasses import asdict, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from backyard_birds.art_plate import ART_STYLE, PlateCatalog, render_art_plate
from backyard_birds.art_rotation import (
    RotationState,
    commit_rotation,
    eligible_species,
    identity,
    next_species,
)
from backyard_birds.fixture import BackyardDay
from backyard_birds.illustrations import digest, write_json
from backyard_birds.profiles import validate_output
from backyard_birds.spectra import DEFAULT_COLORS, ColorSettings


def read_state(path: Path) -> RotationState:
    if not path.exists():
        return RotationState()
    data = json.loads(path.read_text("utf-8"))
    if data["schema"] != 1:
        raise ValueError("Unsupported rotation state")
    shown_at = datetime.fromisoformat(data["shown_at"]) if data["shown_at"] else None
    if shown_at is not None and shown_at.tzinfo is None:
        raise ValueError("Rotation state requires an aware time")
    return RotationState(data["species"], shown_at, tuple(data["seen"]), data["image_digest"],
                         data.get("render_signature", ""))


def rotation_tick(day: BackyardDay, output: Path, root: Path, state_path: Path, *,
                  now: datetime, minutes: int = 20, busy: bool = False,
                  preview: bool = False, colors: ColorSettings = DEFAULT_COLORS,
                  preview_candidate: Path | None = None) -> dict:
    if now.tzinfo is None or minutes not in (15, 20):
        raise ValueError("Art rotation needs an aware clock and 15/20-minute cadence")
    if preview and not output.name.endswith(".preview.png"):
        raise ValueError("Composition drafts require a separate *.preview.png output")
    if output.resolve() == state_path.resolve():
        raise ValueError("Image and state paths must be different")
    state = read_state(state_path)
    previous_state = state
    colors.validate()
    if state.image_digest and (not output.exists()
                               or digest(output.read_bytes()) != state.image_digest):
        state = RotationState()  # Recover a lost/corrupt derivative from its reviewed master.
    pool = eligible_species(day.art_observations, now, {b.scientific_name for b in day.rare})
    stale = day.stale or day.as_of is None or (
        not day.sample_data and not timedelta(0) <= now.astimezone(UTC)-day.as_of
        <= timedelta(minutes=30))
    catalog = PlateCatalog(root)
    masters = {identity(b.scientific_name): catalog.resolve(b.scientific_name) for b in pool}
    available = {key for key, value in masters.items() if value}
    assets = [(identity(b.scientific_name), masters[identity(b.scientific_name)].source_digest,
               b.latest.astimezone(ZoneInfo(day.timezone)).date().isoformat())
              for b in pool if identity(b.scientific_name) in available]
    signature = digest(json.dumps({"colors": asdict(colors), "style": ART_STYLE,
                                   "assets_and_dates": assets}, sort_keys=True).encode())
    if state.render_signature != signature:
        # A new observation date/master/profile can refresh once at the next due slot.
        state = replace(state, species="")
    if preview and preview_candidate:
        # Deliberate, identity/hash-checked color draft. No implicit OG artwork fallback.
        for bird in pool:
            key = identity(bird.scientific_name)
            if key not in available:
                master = catalog.preview(bird.scientific_name, preview_candidate)
                if master:
                    masters[key] = master
                    available.add(key)
    bird, reason = next_species(pool, RotationState() if preview else state, now,
                                minutes=minutes, stale=stale, busy=busy, available=available)
    result = {"state": reason, "pool_size": len(pool), "available_art": len(available),
              "missing_art": [b.scientific_name for b in pool
                              if identity(b.scientific_name) not in available],
              "preview": preview, "retained_last_good": output.exists(),
              "next_due": ((state.shown_at + timedelta(minutes=minutes)).isoformat()
                           if state.shown_at else None)}
    if bird is None:
        return result
    image = render_art_plate(bird, masters[identity(bird.scientific_name)], day.timezone,
                             sample=day.sample_data, preview=preview, colors=colors)
    validate_output(image, "seeed_e1004")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=False)
    value = buffer.getvalue()
    if not preview and digest(value) == state.image_digest and output.exists():
        if previous_state.render_signature != signature:
            saved = replace(previous_state, render_signature=signature)
            data = asdict(saved) | {"schema": 1, "shown_at": saved.shown_at.isoformat()}
            write_json(state_path, data)
        return result | {"state": "unchanged"}
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = output.with_name(output.name + ".tmp")
    temporary.write_bytes(value)
    temporary.replace(output)
    if not preview:
        updated = commit_rotation(state, bird, now, digest(value), pool)
        updated = replace(updated, render_signature=signature)
        data = asdict(updated) | {"schema": 1, "shown_at": updated.shown_at.isoformat()}
        write_json(state_path, data)
    return result | {"state": "preview_rendered" if preview else "rendered",
                     "species": bird.scientific_name, "retained_last_good": False}
