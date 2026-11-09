"""Explicit resumable library prewarming using the existing bounded Sunburst studio."""

import hashlib
import json
import sqlite3
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import contextmanager
from pathlib import Path

from backyard_birds.art_plate import ART_STYLE
from backyard_birds.illustration_jobs import TEXT_PROMPT_VERSION, OpenRouterStudio, money
from backyard_birds.illustrations import IllustrationCatalog, species_key, write_json
from backyard_birds.premium_trial import MODEL

EXCLUDED = {"Siren": "Non-bird sound label", "Pterophylla camellifolia": "Katydid, not a bird"}
WATER = {"Anas crecca", "Branta canadensis", "Hydroprogne caspia"}
GROUND = {"Meleagris gallopavo", "Numenius phaeopus", "Nycticorax nycticorax"}


def _save(manifest: Path, report: dict) -> None:
    # Windows sync/AV software may briefly hold a just-replaced journal. Local filesystem
    # retries never resubmit a provider request or release its conservative spend reservation.
    for attempt in range(6):
        try:
            write_json(manifest, report)
            return
        except PermissionError:
            if attempt == 5:
                raise
            time.sleep(.2 * (attempt+1))


def recover_completed(report: dict, catalogs: dict[str, IllustrationCatalog]) -> None:
    """Recover a saved provider result after a journal crash without another paid attempt."""
    for job in report["jobs"]:
        if job["state"] not in {"pending", "submitted", "failed"}:
            continue
        catalog = catalogs[job["kind"]]
        for file in (catalog.directory(job["scientific_name"]) / "candidates").glob(
                "*/candidate.json"):
            try:
                _, metadata = catalog.candidate(job["scientific_name"], file.parent.name)
                if (metadata["generation"].get("budget_id") == job["budget_id"]
                        and metadata["generation"].get("model") == MODEL
                        and metadata["status"] != "rejected"):
                    job.update(candidate=metadata["id"], state="generated",
                               reported_usd=metadata["generation"]["reported_usd"])
                    job.pop("error", None)
                    break
            except (OSError, ValueError, KeyError, TypeError):
                continue


def pose_for(name: str) -> str:
    return ("standing-waterbird" if name in WATER else "standing-ground-bird" if name in GROUND
            else "clinging-trunk" if name == "Chaetura pelagica" else "perched")


def cached_candidate(catalog: IllustrationCatalog, name: str, kind: str) -> str | None:
    for file in sorted((catalog.directory(name) / "candidates").glob("*/candidate.json"),
                       reverse=True):
        try:
            _, metadata = catalog.candidate(name, file.parent.name)
            generation = metadata["generation"]
            version = generation.get("prompt_version", "")
            matches = version == ART_STYLE if kind == "color" else version.endswith("full-body")
            if metadata["status"] != "rejected" and generation["model"] == MODEL and matches:
                return metadata["id"]
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return None


def plan_library(entries: list[dict], engraving: IllustrationCatalog,
                 color: IllustrationCatalog) -> dict:
    """A plan never generates or changes active pointers; names only, no recordings/photos."""
    jobs, excluded = [], {}
    unique = {entry["scientific_name"]: entry for entry in entries}
    for entry in sorted(unique.values(), key=lambda e: e["scientific_name"]):
        name = entry["scientific_name"]
        if name in EXCLUDED:
            excluded[name] = EXCLUDED[name]
            continue
        species_key(name)
        for kind, catalog in (("engraving", engraving), ("color", color)):
            candidate = cached_candidate(catalog, name, kind)
            version = ART_STYLE if kind == "color" else TEXT_PROMPT_VERSION
            signature = hashlib.sha256(f"{kind}|{name}|{version}|{pose_for(name)}".encode())
            jobs.append({"scientific_name": name, "common_name": entry["common_name"],
                         "kind": kind, "pose": pose_for(name), "candidate": candidate,
                         "state": "cached" if candidate else "pending",
                         "budget_id": "library-" + signature.hexdigest()[:32]})
    return {"schema": 1, "model": MODEL, "per_attempt_usd": "0.25", "max_attempts": 1,
            "excluded": excluded, "jobs": jobs}


def _generate(job: dict, catalog: IllustrationCatalog, ledger: Path, total: str, key: str) -> str:
    portrait = job["kind"] == "color"
    settings = {"scientific_name": job["scientific_name"], "model": MODEL, "input_mode": "text",
                "pricing_mode": "token_budget", "token_generation_authorized": True,
                "quality": "high", "size": "1024x1536" if portrait else "1024x1024",
                "pose": job["pose"], "budget_id": job["budget_id"], "total_usd": total,
                "per_attempt_usd": "0.25", "max_attempts": 1}
    if portrait:
        settings.update(art_direction=ART_STYLE, portrait_generation_authorized=True)
    return OpenRouterStudio(catalog, ledger_path=ledger).generate(settings, enabled=True, key=key)


def _run_library(manifest: Path, engraving: IllustrationCatalog, color: IllustrationCatalog,
                ledger: Path, *, total_usd: str, key: str, execute: bool = False,
                progress=print) -> dict:
    """At most two paid attempts in flight. Persist intent first; never replay ambiguous jobs."""
    report = json.loads(manifest.read_text("utf-8"))
    if (report.get("model") != MODEL or report.get("per_attempt_usd") != "0.25"
            or report.get("max_attempts") != 1):
        raise ValueError("Library manifest has unsupported model or attempt limits")
    if not execute:
        return report
    for job in report["jobs"]:
        if job["kind"] not in {"engraving", "color"} or job["state"] not in {
                "pending", "cached", "generated", "failed", "submitted"}:
            raise ValueError("Invalid library job kind/state")
        species_key(job["scientific_name"])
    catalogs = {"engraving": engraving, "color": color}
    recover_completed(report, catalogs)
    pending_count = sum(job["state"] == "pending" for job in report["jobs"])
    if pending_count:
        if not ledger.is_file():
            raise ValueError("Reuse the existing shared ledger; do not create a new batch ledger")
        with sqlite3.connect(ledger) as connection:
            cap = connection.execute("SELECT cap FROM studio_budget WHERE id=1").fetchone()
            reserved = connection.execute(
                "SELECT COALESCE(SUM(reserved),0) FROM budgets").fetchone()
        if cap is None or cap[0] != money(total_usd):
            raise ValueError("The batch cap must match the separately authorized shared ledger")
        if reserved[0] + pending_count*250_000 > cap[0]:
            raise ValueError("Remaining shared reservations cannot cover this plan")
    pending = iter(job for job in report["jobs"] if job["state"] == "pending")
    stopped = False
    with ThreadPoolExecutor(max_workers=2) as pool:
        active = {}
        while True:
            while not stopped and len(active) < 2:
                job = next(pending, None)
                if job is None:
                    break
                job["state"] = "submitted"
                _save(manifest, report)
                active[pool.submit(_generate, job, catalogs[job["kind"]], ledger,
                                   total_usd, key)] = job
            if not active:
                break
            done, _ = wait(active, return_when=FIRST_COMPLETED)
            for future in done:
                job = active.pop(future)
                try:
                    job["candidate"] = future.result()
                    job["state"] = "generated"
                    _, metadata = catalogs[job["kind"]].candidate(
                        job["scientific_name"], job["candidate"])
                    job["reported_usd"] = metadata["generation"]["reported_usd"]
                except (OSError, ValueError, KeyError, TypeError):
                    job["state"] = "failed"
                    job["error"] = "Generation stopped; inspect billing/provider before resuming"
                    stopped = True
                _save(manifest, report)
                complete = sum(j["state"] in {"cached", "generated"} for j in report["jobs"])
                progress(f"{complete}/{len(report['jobs'])}: {job['kind']} "
                         f"{job['scientific_name']} — {job['state']}", flush=True)
    report["complete"] = all(j["state"] in {"cached", "generated"} for j in report["jobs"])
    _save(manifest, report)
    return report


@contextmanager
def _lock(manifest: Path):
    path = manifest.with_suffix(".lock")
    with path.open("x", encoding="utf-8") as stream:
        stream.write("Library running; inspect process and billing before removing this lock.\n")
    try:
        yield
    finally:
        path.unlink()


def run_library(manifest: Path, engraving: IllustrationCatalog, color: IllustrationCatalog,
                ledger: Path, *, total_usd: str, key: str, execute: bool = False,
                progress=print) -> dict:
    if not execute:
        return _run_library(manifest, engraving, color, ledger, total_usd=total_usd,
                            key=key, progress=progress)
    with _lock(manifest):
        return _run_library(manifest, engraving, color, ledger, total_usd=total_usd,
                            key=key, execute=True, progress=progress)


def enable_generated_engravings(report: dict, catalog: IllustrationCatalog) -> int:
    """Explicit owner-enabled display only; color art and scientific approval are untouched."""
    entries = [job for job in report["jobs"] if job["kind"] == "engraving"]
    if any(job["state"] not in {"cached", "generated"} for job in entries):
        raise ValueError("Complete the engraving library before enabling its generated display")
    validated = []
    for job in entries:
        _, metadata = catalog.candidate(job["scientific_name"], job["candidate"])
        generation = metadata["generation"]
        if (metadata["status"] == "rejected" or generation.get("model") != MODEL
                or generation.get("input_mode") != "text"
                or not generation.get("prompt_version", "").endswith("full-body")):
            raise ValueError("Only validated, non-rejected Sunburst engravings may be displayed")
        validated.append((job, metadata))
    count = 0
    for job, metadata in validated:
        if metadata["status"] != "approved":
            _save(catalog.directory(job["scientific_name"]) / "generated.json",
                  {"id": job["candidate"], "display_policy": "owner-enabled-immediate"})
            count += 1
    return count


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Offline library plan / explicit Sunburst prewarm")
    commands = parser.add_subparsers(dest="command", required=True)
    plan = commands.add_parser("plan", help="read the existing species register without networking")
    plan.add_argument("--data-dir", type=Path, required=True)
    plan.add_argument("--base-url", required=True)
    run = commands.add_parser("run", help="dry-run by default; resume without paid retries")
    run.add_argument("--ledger", type=Path, required=True)
    run.add_argument("--total-usd", required=True)
    run.add_argument("--api-key-file", type=Path)
    run.add_argument("--execute", action="store_true")
    run.add_argument("--enable-generated-display", action="store_true")
    for command in (plan, run):
        command.add_argument("--manifest", type=Path, required=True)
        command.add_argument("--engraving-root", type=Path, required=True)
        command.add_argument("--color-root", type=Path, required=True)
    args = parser.parse_args()
    engraving = IllustrationCatalog(args.engraving_root)
    color = IllustrationCatalog(args.color_root)
    try:
        if args.command == "plan":
            from backyard_birds.selection import SelectionStore

            if args.manifest.exists():
                raise ValueError("Resume the existing manifest; do not overwrite its journal")
            state = SelectionStore(args.data_dir).load(args.base_url)
            if state is None:
                raise ValueError("Import history first")
            report = plan_library(state["decision"]["catalog"], engraving, color)
            _save(args.manifest, report)
        else:
            if args.execute and args.api_key_file is None:
                raise ValueError("Actual generation requires a local API key file")
            report = run_library(
                args.manifest, engraving, color, args.ledger, total_usd=args.total_usd,
                key=args.api_key_file.read_text().strip() if args.execute else "",
                execute=args.execute)
            if args.execute and args.enable_generated_display:
                enable_generated_engravings(report, engraving)
        print(json.dumps({"jobs": len(report["jobs"]), "complete": report.get("complete", False),
                          "states": {state: sum(j["state"] == state for j in report["jobs"])
                                     for state in {j["state"] for j in report["jobs"]}}}))
        if args.command == "run" and args.execute and not report.get("complete"):
            raise SystemExit(1)
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error):
        parser.exit(2, "Library stopped: inspect the private manifest, local files, "
                    "provider/billing status and existing shared authorization.\n")


if __name__ == "__main__":
    main()
