"""Explicit sync or offline rendering; importing the package never connects."""

import argparse
import os
import sqlite3
from pathlib import Path
from zoneinfo import ZoneInfoNotFoundError

from backyard_birds.birdnet import BirdNETClient
from backyard_birds.cache import SnapshotCache
from backyard_birds.config import SCREEN_NAMES
from backyard_birds.fixture import load_fixture
from backyard_birds.live import to_day
from backyard_birds.renderer import save_png
from backyard_birds.sync import is_stale, sync


def main() -> None:
    parser = argparse.ArgumentParser(description="Brittany's Backyard Birds renderer")
    commands = parser.add_subparsers(dest="command")
    render = commands.add_parser("render", help="offline render from a fixture or local cache")
    render.add_argument("--screen", choices=SCREEN_NAMES, default="backyard")
    source = render.add_mutually_exclusive_group(required=True)
    source.add_argument("--fixture", type=Path)
    source.add_argument("--data-dir", type=Path, help="read an existing cache without networking")
    render.add_argument("--output", type=Path, required=True)
    acquire = commands.add_parser("sync", help="read BirdNET-Go and render all three local PNGs")
    acquire.add_argument("--data-dir", type=Path,
                         default=Path(os.getenv("BACKYARD_BIRDS_DATA_DIR", "./data")))
    acquire.add_argument("--output-dir", type=Path, required=True)
    acquire.add_argument("--public-url", default=os.getenv("BIRDNET_PUBLIC_LAN_URL"))
    acquire.add_argument("--timeout", type=float,
                         default=os.getenv("BIRDNET_TIMEOUT_SECONDS", "10"))
    for command in (render, acquire):
        command.add_argument("--base-url", default=os.getenv("BIRDNET_BASE_URL"))
        command.add_argument("--timezone", default=os.getenv("TIMEZONE", "America/New_York"))
    args = parser.parse_args()
    if args.command is None:
        parser.print_help()
        return
    try:
        if args.command == "sync":
            if not args.base_url:
                raise ValueError("sync requires --base-url or BIRDNET_BASE_URL")
            fresh = sync(BirdNETClient(args.base_url, args.public_url, timezone=args.timezone,
                                      timeout=args.timeout),
                         SnapshotCache(args.data_dir), args.output_dir)
            print(f"Rendered three 800x480 mode-1 PNGs ({'fresh' if fresh else 'STALE CACHE'})")
        else:
            if args.fixture:
                day = load_fixture(args.fixture)
            else:
                if not args.base_url:
                    raise ValueError("cached render requires --base-url or BIRDNET_BASE_URL")
                snapshot = SnapshotCache(args.data_dir).load(args.base_url)
                if snapshot is None:
                    raise ValueError("No cached snapshot for this source; run sync first")
                day = to_day(snapshot, args.timezone, stale=is_stale(snapshot))
            save_png(day, args.output, args.screen)
            print(f"Rendered 800x480 mode-1 PNG: {args.output}")
    except (OSError, ValueError, sqlite3.Error, KeyError, TypeError, ZoneInfoNotFoundError) as exc:
        if args.command == "render" and args.fixture:
            parser.exit(2, f"Render failed: {exc}\n")
        # Do not echo upstream bodies, URLs containing credentials, or local private records.
        parser.exit(2, "Bird guide failed: check configuration, source availability, "
                    "or local cache.\n")


if __name__ == "__main__":
    main()
