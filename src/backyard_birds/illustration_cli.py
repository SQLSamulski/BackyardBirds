"""Explicit local reference import, opt-in job generation and human review commands."""

import argparse
import json
import os
from dataclasses import replace
from pathlib import Path

from backyard_birds.birdnet_images import BirdNETImages
from backyard_birds.config import DEFAULT_INK_STYLE
from backyard_birds.fixture import load_fixture
from backyard_birds.illustration_jobs import OpenRouterStudio
from backyard_birds.illustrations import INK_STYLES, IllustrationCatalog
from backyard_birds.renderer import save_png


def add_commands(commands: argparse._SubParsersAction) -> None:
    studio = commands.add_parser("illustrate", help="local scientific illustration studio")
    operations = studio.add_subparsers(dest="art_command", required=True)
    reference = operations.add_parser("reference", help="import a licensed reference photograph")
    reference.add_argument("--image", type=Path, required=True)
    reference.add_argument("--source-url", required=True)
    reference.add_argument("--license", required=True)
    reference.add_argument("--credit", required=True)
    reference.add_argument("--license-url", required=True)
    birdnet = operations.add_parser("birdnet-reference", help="cache BirdNET-Go's species image")
    birdnet.add_argument("--base-url", default=os.getenv("BIRDNET_BASE_URL"), required=False)
    generation = operations.add_parser("generate", help="run one bounded, opt-in OpenRouter job")
    generation.add_argument("--job", type=Path, required=True)
    generation.add_argument("--api-key-file", type=Path)
    generation.add_argument("--budget-ledger", type=Path,
                            help="reuse a job's spend ledger when changing reference catalogs")
    generation.add_argument("--enable-generation", action="store_true",
                            default=os.getenv("ILLUSTRATION_GENERATION_ENABLED", "false") == "true")
    review = operations.add_parser("review", help="record an artwork review and optional promotion")
    review.add_argument("--candidate", required=True)
    review.add_argument("--decision", choices=("approve", "reject"), required=True)
    review.add_argument("--reviewer", required=True)
    review.add_argument("--notes", required=True)
    review.add_argument("--confirm-field-marks", action="store_true")
    review.add_argument("--confirm-license", action="store_true")
    review.add_argument("--confirm-native-preview", action="store_true")
    preview = operations.add_parser("preview", help="render a clearly marked unapproved candidate")
    preview.add_argument("--candidate", required=True)
    preview.add_argument("--fixture", type=Path, required=True)
    preview.add_argument("--output", type=Path, required=True)
    preview.add_argument("--ink-style", choices=INK_STYLES, default=DEFAULT_INK_STYLE)
    status = operations.add_parser("status", help="inspect local asset and candidate state")
    for command in (reference, birdnet, review, preview, status):
        command.add_argument("--scientific-name", required=True)
    for command in (reference, birdnet, generation, review, preview, status):
        command.add_argument("--data-dir", type=Path,
                             default=Path(os.getenv("BACKYARD_BIRDS_DATA_DIR", "./data")))


def run(args: argparse.Namespace) -> None:
    catalog = IllustrationCatalog(args.data_dir / "illustrations")
    if args.art_command == "birdnet-reference":
        if not args.base_url:
            raise ValueError("BirdNET-Go origin is required")
        BirdNETImages(args.base_url).fetch(catalog, args.scientific_name)
        print("BirdNET-Go reference and attribution cached for this scientific name.")
    elif args.art_command == "reference":
        catalog.import_reference(args.scientific_name, args.image, source_url=args.source_url,
                                 license_id=args.license, credit=args.credit,
                                 license_url=args.license_url)
        print("Licensed reference cached; monochrome fallback ready.")
    elif args.art_command == "generate":
        key = args.api_key_file.read_text(encoding="utf-8").strip() if args.api_key_file else None
        job = json.loads(args.job.read_text(encoding="utf-8"))
        identifier = OpenRouterStudio(catalog, ledger_path=args.budget_ledger).generate(
            job, enabled=args.enable_generation, key=key)
        print(f"Candidate saved for human review: {identifier}")
    elif args.art_command == "review":
        catalog.review(args.scientific_name, args.candidate, approve=args.decision == "approve",
                       reviewer=args.reviewer, notes=args.notes,
                       field_marks=args.confirm_field_marks, license_checked=args.confirm_license,
                       native_preview=args.confirm_native_preview)
        print("Artwork review saved locally.")
    elif args.art_command == "preview":
        # Pending art is shown only in an explicit review artifact, never installed for refresh.
        from PIL import Image

        from backyard_birds.illustrations import HERO_ART_SIZE, derivative

        path, _ = catalog.candidate(args.scientific_name, args.candidate)
        day = load_fixture(args.fixture)
        if day.featured.scientific_name != args.scientific_name:
            raise ValueError("Review fixture must feature the candidate's scientific name")
        save_png(replace(day, artwork_dir=None, artwork_ink_style=args.ink_style), args.output)
        with Image.open(args.output) as source:
            image = source.copy()
        # The owner requested no embedded review label. Status remains in the catalog
        # and command output; this explicit preview still cannot activate pending art.
        from PIL import ImageDraw

        ImageDraw.Draw(image).rectangle((27, 125, 415, 473), fill=1)
        image.paste(derivative((path / "generated.original").read_bytes(), size=HERO_ART_SIZE,
                               ink_style=args.ink_style),
                    (28, 126))
        image.save(args.output, format="PNG")
        print("Unapproved review artifact saved; no approved asset was changed.")
    else:
        directory = catalog.directory(args.scientific_name)
        candidates = []
        for path in sorted((directory / "candidates").glob("*/candidate.json")):
            _, metadata = catalog.candidate(args.scientific_name, path.parent.name)
            candidates.append({"id": metadata["id"], "status": metadata["status"],
                               "model": metadata["generation"].get("model")})
        print(json.dumps({"scientific_name": args.scientific_name,
                          "reference_available": (directory / "reference.json").exists(),
                          "candidates": candidates}, indent=2))
