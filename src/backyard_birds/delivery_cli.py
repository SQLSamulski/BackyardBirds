"""Explicit delivery commands, separate from read-only acquisition and rendering."""

import json
from pathlib import Path

from backyard_birds.publisher import load_config, publish


def add_delivery_commands(commands) -> None:
    command = commands.add_parser("publish-og", help="validate OG delivery; dry-run by default")
    command.add_argument("--config", type=Path, required=True,
                         help="ignored local JSON containing private image webhook URLs")
    command.add_argument("--render-dir", type=Path, required=True)
    command.add_argument("--state-dir", type=Path, required=True)
    command.add_argument("--execute", action="store_true", help="actually upload to TRMNL")


def run_delivery(args) -> None:
    report = publish(load_config(args.config), args.render_dir, args.state_dir,
                     execute=args.execute)
    print(json.dumps(report, indent=2))
    if report["state"] == "failed":
        raise SystemExit(1)
