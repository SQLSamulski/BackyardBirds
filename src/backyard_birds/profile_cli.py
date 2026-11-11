"""Offline profile review artifacts and explicit portrait-master registration."""

import hashlib
import json
from datetime import date
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

from backyard_birds.activity import activity_pages
from backyard_birds.art_plate import PlateCatalog, art_prompt
from backyard_birds.art_session import rotation_tick
from backyard_birds.fixture import BackyardDay
from backyard_birds.profiles import PROFILES
from backyard_birds.renderer import save_png
from backyard_birds.typography import font


def add_profile_commands(commands) -> None:
    export = commands.add_parser("export-seeed", help="validate local BMP handoff; dry-run default")
    export.add_argument("--input", type=Path, required=True)
    export.add_argument("--profile", choices=("seeed_e1003", "seeed_e1004"), required=True)
    export.add_argument("--output-dir", type=Path, required=True)
    export.add_argument("--execute", action="store_true", help="write local handoff files only")
    prompt = commands.add_parser("plate-prompt",
                                 help="prepare an original portrait prompt; no API call")
    prompt.add_argument("scientific_name")
    prompt.add_argument("--output", type=Path, required=True)
    install = commands.add_parser("plate-import",
                                  help="register a separately reviewed portrait master")
    install.add_argument("scientific_name")
    install.add_argument("--master", type=Path, required=True)
    install.add_argument("--review-json", type=Path, required=True)
    install.add_argument("--plate-catalog", type=Path, required=True)
    suite = commands.add_parser("render-suite",
                                help="offline native profile matrix and contact sheet")
    suite.add_argument("--fixture", type=Path, required=True)
    suite.add_argument("--output-dir", type=Path, required=True)
    suite.add_argument("--artwork-dir", type=Path)
    suite.add_argument("--plate-catalog", type=Path, default=Path("data/portrait-art"))
    suite.add_argument("--art-preview", action="store_true")
    suite.add_argument("--preview-candidate", type=Path)
    study = commands.add_parser("spectra-study",
                                help="offline color, BMP and calibration comparisons")
    study.add_argument("--master", type=Path, required=True)
    study.add_argument("--scientific-name", required=True)
    study.add_argument("--common-name", required=True)
    study.add_argument("--observed", type=date.fromisoformat, required=True)
    study.add_argument("--output-dir", type=Path, required=True)
    from backyard_birds.spectra import METHODS

    study.add_argument("--method", choices=METHODS, default="floyd-steinberg")
    for name in ("gamma", "brightness", "contrast", "saturation", "strength"):
        study.add_argument(f"--{name}", type=float, default=1.0)
    study.add_argument("--white-point", type=int, default=245)
    study.add_argument("--neutral-chroma", type=int, default=36)
    study.add_argument("--seeed-compatible", action="store_true")
    study.add_argument("--og-crop", type=int, nargs=4)


def run_profile_command(args) -> None:
    from dataclasses import replace

    from backyard_birds.fixture import load_fixture

    if args.command == "export-seeed":
        from backyard_birds.seeed_export import export_seeed

        print(json.dumps(export_seeed(args.input, args.profile, args.output_dir,
                                     execute=args.execute), indent=2))
    elif args.command == "plate-prompt":
        value = {"scientific_name": args.scientific_name, "profile": "seeed_e1004",
                 "generation_enabled": False, "prompt": art_prompt(args.scientific_name)}
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(value, indent=2), encoding="utf-8")
    elif args.command == "plate-import":
        review = json.loads(args.review_json.read_text("utf-8"))
        PlateCatalog(args.plate_catalog).install(args.scientific_name, args.master.read_bytes(),
                                                 **review)
        print("Reviewed portrait master installed; no display publishing performed.")
    elif args.command == "spectra-study":
        from backyard_birds.spectra import ColorSettings
        from backyard_birds.spectra_study import color_study

        settings = ColorSettings(**{name: getattr(args, name) for name in
                                  ("method", "gamma", "brightness", "contrast", "saturation",
                                   "strength", "white_point", "neutral_chroma",
                                   "seeed_compatible")})
        color_study(args.master, args.scientific_name, args.common_name, args.observed,
                    args.output_dir, settings,
                    og_crop=tuple(args.og_crop) if args.og_crop else None)
        print("Native color variants and review.html prepared; no artwork activated or published.")
    else:
        day = replace(load_fixture(args.fixture), artwork_dir=args.artwork_dir)
        print(json.dumps(render_suite(day, args.output_dir, args.plate_catalog,
                                      preview=args.art_preview,
                                      preview_candidate=args.preview_candidate), indent=2))


def render_suite(day: BackyardDay, output: Path, catalog: Path, *, preview: bool = False,
                  preview_candidate: Path | None = None) -> dict:
    if day.as_of is None:
        raise ValueError("Profile suite needs an explicit fixture as_of")
    output.mkdir(parents=True, exist_ok=True)
    report = {"sample": day.sample_data, "as_of": day.as_of.isoformat(), "images": [],
              "additional_activity_images": [], "playlists": {}}
    contact = Image.new("RGB", (1200, 4*510), "#eeeeee")
    draw = ImageDraw.Draw(contact)
    index = 0
    for profile in PROFILES.values():
        for screen in profile.screens:
            suffix = ".preview.png" if screen == "art_plate" and preview else ".png"
            path = output / f"{profile.name}-{screen}{suffix}"
            if screen == "art_plate":
                status = rotation_tick(day, path, catalog, path.with_suffix(".rotation.json"),
                                       now=day.as_of, preview=preview,
                                       preview_candidate=preview_candidate)
                if status["state"] not in {"rendered", "preview_rendered", "unchanged"}:
                    report["art_status"] = status
                    continue
            else:
                save_png(day, path, screen, profile=profile.name)
            with Image.open(path) as image:
                thumb = ImageOps.contain(image.convert("RGB"), (560, 450))
                x, y = (index % 2)*600+20, (index // 2)*510+48
                contact.paste(thumb, (x+(560-thumb.width)//2, y))
                draw.text((x, y-32), f"{profile.name} · {screen}", fill="black",
                          font=font(20, "serif"))
                report["images"].append({"file": path.name, "size": image.size, "mode": image.mode,
                                         "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
            index += 1
        if profile.name != "seeed_e1004":
            total_pages = len(activity_pages(day))
            playlist = [f"{profile.name}-backyard.png", f"{profile.name}-activity.png"]
            for number in range(2, total_pages+1):
                path = output / f"{profile.name}-activity_{number}.png"
                save_png(day, path, "activity", profile=profile.name, activity_page=number)
                with Image.open(path) as image:
                    report["additional_activity_images"].append({
                        "file": path.name, "size": image.size, "mode": image.mode,
                        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                        "profile": profile.name, "page": number, "pages": total_pages})
                playlist.append(path.name)
            playlist.append(f"{profile.name}-field_guide.png")
            report["playlists"][profile.name] = playlist
    contact.crop((0, 0, 1200, ((index+1)//2)*510)).save(output / "contact-sheet.png")
    report["expected_layouts"] = 7
    report["complete"] = index == 7
    (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
