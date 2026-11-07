"""Offline field-guide command line entry point."""

import argparse
from pathlib import Path

from backyard_birds.config import SCREEN_NAMES
from backyard_birds.fixture import load_fixture
from backyard_birds.renderer import save_png


def main() -> None:
    parser = argparse.ArgumentParser(description="Brittany's Backyard Birds offline renderer")
    commands = parser.add_subparsers(dest="command")
    render = commands.add_parser("render", help="render a synthetic field-guide plate")
    render.add_argument("--screen", choices=SCREEN_NAMES, default="backyard")
    render.add_argument("--fixture", type=Path, required=True)
    render.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command is None:
        parser.print_help()
        return
    try:
        save_png(load_fixture(args.fixture), args.output, args.screen)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Render failed: {exc}\n")
    print(f"Rendered 800x480 mode-1 sample PNG: {args.output}")


if __name__ == "__main__":
    main()
