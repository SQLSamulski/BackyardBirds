"""Explicit sync or offline rendering; importing the package never connects."""

import argparse
import json
import os
import sqlite3
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfoNotFoundError

from backyard_birds.art_session import rotation_tick
from backyard_birds.birdnet import BirdNETClient
from backyard_birds.cache import SnapshotCache
from backyard_birds.config import DEFAULT_INK_STYLE, SCREEN_NAMES
from backyard_birds.delivery_cli import add_delivery_commands, run_delivery
from backyard_birds.fixture import load_fixture
from backyard_birds.illustration_cli import add_commands
from backyard_birds.illustration_cli import run as run_illustration
from backyard_birds.illustration_jobs import StudioError
from backyard_birds.illustrations import INK_STYLES, IllustrationCatalog
from backyard_birds.live import to_day
from backyard_birds.missing_art import ensure_engraving
from backyard_birds.profile_cli import add_profile_commands, run_profile_command
from backyard_birds.profiles import PROFILES
from backyard_birds.renderer import save_png
from backyard_birds.selection import SelectionPolicy, SelectionStore
from backyard_birds.sync import is_stale, sync
from backyard_birds.terminus_cli import add_terminus_commands, run_terminus


def main() -> None:
    parser = argparse.ArgumentParser(description="Brittany's Backyard Birds renderer")
    commands = parser.add_subparsers(dest="command")
    add_commands(commands)
    add_profile_commands(commands)
    add_delivery_commands(commands)
    add_terminus_commands(commands)
    render = commands.add_parser("render", help="offline render from a fixture or local cache")
    render.add_argument("--screen", choices=(*SCREEN_NAMES, "art_plate"), default="backyard")
    render.add_argument("--activity-page", type=int, default=1,
                        help="one-based Bird Activity page; six species per page")
    render.add_argument("--profile", choices=PROFILES, default="trmnl_og")
    render.add_argument("--plate-catalog", type=Path, default=Path("data/portrait-art"))
    render.add_argument("--rotation-state", type=Path)
    render.add_argument("--rotation-minutes", type=int, choices=(15, 20), default=20)
    render.add_argument("--at", type=datetime.fromisoformat, help="aware offline simulation clock")
    render.add_argument("--device-busy", action="store_true", help="simulate a busy E1004")
    render.add_argument("--art-preview", action="store_true",
                        help="local composition draft; never approves art or advances rotation")
    render.add_argument("--color-settings", type=Path, help="per-display Spectra settings JSON")
    render.add_argument("--preview-candidate", type=Path,
                        help="explicit checked portrait candidate.json; no OG fallback")
    source = render.add_mutually_exclusive_group(required=True)
    source.add_argument("--fixture", type=Path)
    source.add_argument("--data-dir", type=Path, help="read an existing cache without networking")
    render.add_argument("--output", type=Path, required=True)
    render.add_argument("--artwork-dir", type=Path, help="approved/reference illustration catalog")
    acquire = commands.add_parser("sync", help="read BirdNET-Go and render all three local PNGs")
    acquire.add_argument("--data-dir", type=Path,
                         default=Path(os.getenv("BACKYARD_BIRDS_DATA_DIR", "./data")))
    acquire.add_argument("--output-dir", type=Path, required=True)
    acquire.add_argument("--public-url", default=os.getenv("BIRDNET_PUBLIC_LAN_URL"))
    acquire.add_argument("--timeout", type=float,
                         default=os.getenv("BIRDNET_TIMEOUT_SECONDS", "10"))
    acquire.add_argument("--page-size", type=int, default=1000,
                         help="1–1000 records/page; at most 100 pages")
    acquire.add_argument("--selection-policy", type=Path,
                         help="JSON object overriding conservative selection defaults")
    acquire.add_argument("--reset-selection-baseline", action="store_true",
                         help="seed a fresh baseline while preserving known-species IDs")
    acquire.add_argument("--generate-missing-art", action="store_true",
                         help="opt in to bounded text-only generation and immediate cached display")
    acquire.add_argument("--illustration-job", type=Path, help="model and explicit budget template")
    acquire.add_argument("--api-key-file", type=Path)
    acquire.add_argument("--budget-ledger", type=Path)
    for screen_command in (render, acquire):
        screen_command.add_argument("--ink-style", choices=INK_STYLES, default=DEFAULT_INK_STYLE,
                                    help="illustration conversion only; text/QR remain crisp")
    approve = commands.add_parser("approve-discovery", help="approve a confirmed local candidate")
    approve.add_argument("scientific_name")
    status = commands.add_parser("selection-status", help="inspect local discovery candidates")
    for command in (approve, status):
        command.add_argument("--data-dir", type=Path,
                             default=Path(os.getenv("BACKYARD_BIRDS_DATA_DIR", "./data")))
    for command in (render, acquire, approve, status):
        command.add_argument("--base-url", default=os.getenv("BIRDNET_BASE_URL"))
        command.add_argument("--timezone", default=os.getenv("TIMEZONE", "America/New_York"))
    args = parser.parse_args()
    if args.command is None:
        parser.print_help()
        return
    try:
        if args.command in {"terminus-check", "terminus-run", "terminus-restore"}:
            run_terminus(args)
        elif args.command == "publish-og":
            run_delivery(args)
        elif args.command in {"plate-prompt", "plate-import", "render-suite", "spectra-study",
                              "export-seeed"}:
            run_profile_command(args)
        elif args.command == "illustrate":
            run_illustration(args)
        elif args.command in {"approve-discovery", "selection-status"}:
            if not args.base_url:
                raise ValueError("A BirdNET source origin is required")
            store = SelectionStore(args.data_dir)
            if args.command == "approve-discovery":
                store.approve(args.base_url, args.scientific_name)
                print("Local discovery approved; run sync to refresh the screens.")
            else:
                state = store.load(args.base_url)
                print(json.dumps({"as_of": state["as_of"], "continuous": state["continuous"],
                                  "candidates": state["candidates"]} if state else
                                 {"state": "No historical baseline"}, indent=2))
        elif args.command == "sync":
            if not args.base_url:
                raise ValueError("sync requires --base-url or BIRDNET_BASE_URL")
            settings = (json.loads(args.selection_policy.read_text(encoding="utf-8"))
                        if args.selection_policy else {})
            policy = SelectionPolicy(**settings)
            prepare_artwork = None
            if args.generate_missing_art:
                if args.illustration_job is None:
                    raise ValueError("Missing-art generation requires an illustration job template")
                job = json.loads(args.illustration_job.read_text(encoding="utf-8"))
                key = (args.api_key_file.read_text(encoding="utf-8").strip()
                       if args.api_key_file else None)
                catalog = IllustrationCatalog(args.data_dir / "illustrations")

                def prepare_artwork(name: str) -> str:
                    return ensure_engraving(name, catalog, job, key=key,
                                            ledger_path=args.budget_ledger)

            fresh = sync(BirdNETClient(args.base_url, args.public_url, timezone=args.timezone,
                                      timeout=args.timeout, page_size=args.page_size),
                         SnapshotCache(args.data_dir), args.output_dir, policy=policy,
                         reset_baseline=args.reset_selection_baseline,
                         prepare_artwork=prepare_artwork, ink_style=args.ink_style)
            print("Rendered OG dashboards and all Activity pages "
                  f"({'fresh' if fresh else 'STALE CACHE'})")
        else:
            if args.fixture:
                day = load_fixture(args.fixture)
            else:
                if not args.base_url:
                    raise ValueError("cached render requires --base-url or BIRDNET_BASE_URL")
                snapshot = SnapshotCache(args.data_dir).load(args.base_url)
                if snapshot is None:
                    raise ValueError("No cached snapshot for this source; run sync first")
                selection = SelectionStore(args.data_dir).load(args.base_url)
                day = to_day(snapshot, args.timezone, stale=is_stale(snapshot), selection=selection,
                             clock=datetime.now(UTC))
            artwork_dir = args.artwork_dir or (
                args.data_dir / "illustrations" if args.data_dir else None)
            day = replace(day, artwork_dir=artwork_dir, artwork_ink_style=args.ink_style)
            if args.screen not in PROFILES[args.profile].screens:
                raise ValueError("Unsupported profile/screen combination")
            if args.profile == "seeed_e1004":
                if args.activity_page != 1:
                    raise ValueError("Page selection is only supported for Activity")
                from backyard_birds.spectra import ColorSettings

                if args.art_preview and args.rotation_state:
                    raise ValueError("Preview must use a separate output without rotation state")
                result = rotation_tick(
                    day, args.output, args.plate_catalog,
                    args.rotation_state or args.output.with_suffix(".rotation.json"),
                    now=args.at or (day.as_of if day.sample_data else None) or datetime.now(UTC),
                    minutes=args.rotation_minutes, busy=args.device_busy, preview=args.art_preview,
                    colors=ColorSettings(**json.loads(args.color_settings.read_text("utf-8")))
                    if args.color_settings else ColorSettings(),
                    preview_candidate=args.preview_candidate)
                print(json.dumps(result))
            else:
                save_png(day, args.output, args.screen, profile=args.profile,
                         activity_page=args.activity_page)
                print(f"Rendered {args.profile} PNG: {args.output}")
    except (OSError, ValueError, sqlite3.Error, KeyError, TypeError, ZoneInfoNotFoundError) as exc:
        if args.command == "render" and args.fixture:
            parser.exit(2, f"Render failed: {exc}\n")
        if args.command == "approve-discovery":
            parser.exit(2, f"Discovery approval failed: {exc}\n")
        if args.command == "illustrate":
            if isinstance(exc, StudioError):
                parser.exit(2, f"Illustration job stopped: {exc}\n")
            parser.exit(2, "Illustration job failed: check local inputs, licensing, budget, "
                        "provider configuration or review requirements.\n")
        # Do not echo upstream bodies, URLs containing credentials, or local private records.
        parser.exit(2, "Bird guide failed: check configuration, source availability, "
                    "or local cache.\n")


if __name__ == "__main__":
    main()
