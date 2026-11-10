"""Explicit Terminus inspection, foreground OG integration and reversible detachment."""

import json
from pathlib import Path

from backyard_birds.illustrations import write_json
from backyard_birds.terminus import TerminusClient
from backyard_birds.terminus_service import load_config, load_state, run, run_lock


def add_terminus_commands(commands) -> None:
    for name, help_text in (("terminus-check", "inspect local Terminus OG metadata only"),
                            ("terminus-run", "run OG collector/rotation; dry-run default"),
                            ("terminus-restore", "restore prior device playlist; dry-run default")):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--config", type=Path, required=True)
        if name != "terminus-check":
            command.add_argument("--state-dir", type=Path, required=True)
            command.add_argument("--execute", action="store_true")
        if name == "terminus-run":
            command.add_argument("--data-dir", type=Path, required=True)
            command.add_argument("--render-dir", type=Path, required=True)
            command.add_argument("--once", action="store_true", help="execute just one poll/tick")
            command.add_argument("--reconnect", action="store_true",
                                 help="explicitly resume after terminus-restore")


def run_terminus(args) -> None:
    config = load_config(args.config)
    if args.command == "terminus-run":
        run(config, args.data_dir, args.render_dir, args.state_dir, execute=args.execute,
            once=args.once, reconnect=args.reconnect)
        return
    if args.command == "terminus-restore" and not args.execute:
        resources = load_state(args.state_dir).get("resources", {})
        print(json.dumps({"state": "dry_run", "previous_playlist_id": resources.get(
            "previous_playlist_id"), "device_id": resources.get("device_id")}))
        return
    client = TerminusClient(config["terminus_url"], config["credentials_file"])
    try:
        if args.command == "terminus-check":
            device = client.device(config.get("device_id"))
            print(json.dumps({"state": "read_only", "device": {key: device.get(key) for key in
                ("id", "model_id", "label", "width", "height", "refresh_rate",
                 "firmware_version", "synced_at")}}, indent=2))
        else:
            with run_lock(args.state_dir):
                state = load_state(args.state_dir)
                resources = state["resources"]
                if config.get("device_id") not in {None, resources["device_id"]}:
                    raise ValueError("Restore configuration targets another device")
                client.restore(resources)
                write_json(args.state_dir / "terminus.json", state)
                print(json.dumps({"state": "restored", "delivery_suspended": True}))
    finally:
        client.close()
