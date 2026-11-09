"""Separate reviewed portrait-art variants and deterministic E1004 captions."""

import json
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw

from backyard_birds.art_rotation import ArtSpecies, identity
from backyard_birds.illustrations import (
    IllustrationCatalog,
    decode_image,
    digest,
    public_url,
    write_json,
)
from backyard_birds.native_art import fit_master
from backyard_birds.native_dashboard import NativePage
from backyard_birds.presentation import field_date
from backyard_birds.spectra import DEFAULT_COLORS, ColorSettings, quantize
from backyard_birds.typography import font

ART_STYLE = "audubon-botanical-watercolor-v2"


def art_prompt(name: str) -> str:
    # Validate binomial before interpolating it into a provider job.
    identity(name)
    specific = (
        "White-striped morph: warm chestnut and umber patterned wings, gray breast, neat "
        "WHITE throat, black-and-white crown, small golden-yellow lores between dark gray bill "
        "and eye. No pink bill, white-crowned-sparrow head or invented plumage. Integrate a "
        "sweeping Cornus florida dogwood branch with anatomically credible opposite leaves, "
        "late-autumn muted wine-red/purple and olive foliage, a few red fruit clusters and "
        "slender gray-brown branchlets. Coastal Virginia in November: NO spring blossoms. "
        if name == "Zonotrichia albicollis" else
        "Choose botanically accurate native vegetation appropriate to this species' habitat "
        "and season; vary the pose and plant structure for the species. "
    )
    return (
        f"Create an original scientifically accurate natural-history plate of {name}. "
        "Art direction: a richly hand-colored copperplate engraving from an excellent 1830s "
        "ornithological folio, grounded in John James Audubon's Birds of America Havell tradition. "
        "Extract its compositional principles; never copy, trace or reproduce an actual plate. "
        "The complete bird and botanically illustrated foliage must be ONE integrated, "
        "individually designed composition, with elegant asymmetric sweeping branches, "
        "considered negative space and a natural three-quarter pose looking toward the foliage. "
        "Not an isolated side-profile bird pasted on a bare twig. Transparent layered watercolor "
        "washes of substantial, natural COLOR across the bird AND environment: chestnuts, sienna, "
        "umber, sage/olive greens, seasonal reds and golden yellows. Fine copperplate feather "
        "hatching, delicate etched botanical veins and subtle shading; not heavy black outlines, "
        "photorealism, modern digital painting, clip art or excessive stippling. "
        + specific +
        "Show the complete bird, bill, both feet and tail tips, and all important foliage with "
        "generous safe margins. Accuracy of anatomy and field marks takes priority over drama. "
        "Pure WHITE untouched paper background, no cream/ivory tint, landscape, paper grain, "
        "speckles, staining or fake aging. Portrait composition for a 1200 x 1600 art display: "
        "art carries 85 percent of attention, with a little quiet white space at the bottom "
        "left entirely blank for a small inscription typeset later. No text, labels, numbering, "
        "signature, divider, badge, border, interface, digital dithering or halftone. "
        "One whole bird only; no assumed family/sex/age claims about the acoustic observation."
    )


@dataclass(frozen=True)
class PlateMaster:
    image: Image.Image
    account: str
    credit: str
    source_digest: str = ""


def master_quality(image: Image.Image) -> dict:
    """A measurable color guard, not a substitute for bird/botanical human review."""
    sample = image.convert("RGB").resize((128, 128), Image.Resampling.LANCZOS)
    colors = sample.getcolors(128*128)
    foreground = sum(count for count, rgb in colors if min(rgb) < 240)
    colored = sum(count for count, rgb in colors if min(rgb) < 240 and max(rgb)-min(rgb) >= 30)
    return {"colored_foreground_fraction": colored/max(1, foreground),
            "foreground_fraction": foreground/(128*128)}


class PlateCatalog:
    """No implicit promotion from OG candidates; review each portrait variant separately."""

    def __init__(self, root: Path):
        self.root = root

    def directory(self, name: str) -> Path:
        return self.root / identity(name) / "art_plate" / ART_STYLE

    @staticmethod
    def preview(name: str, metadata_path: Path) -> PlateMaster | None:
        """Explicit draft input with checked identity/hash/style; never borrow an OG engraving."""
        try:
            metadata = json.loads(metadata_path.read_text("utf-8"))
            if metadata["scientific_name"] != name or metadata["status"] == "rejected":
                return None
            catalog = IllustrationCatalog(metadata_path.parents[3])
            directory, checked = catalog.candidate(name, metadata_path.parent.name)
            if checked["generation"].get("prompt_version") != ART_STYLE:
                return None
            image = decode_image((directory / "generated.original").read_bytes())
            if master_quality(image)["colored_foreground_fraction"] < .12:
                return None
            return PlateMaster(image, "", "Unapproved original color candidate",
                               checked["original_sha256"])
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            return None

    def install(self, name: str, master: bytes, *, account: str, account_source: str,
                credit: str, reviewer: str, notes: str, field_marks: bool,
                license_checked: bool, native_preview: bool, color_review: bool,
                botanical_review: bool) -> None:
        if not all((account.strip(), credit.strip(), reviewer.strip(), notes.strip())) or not all(
                flag is True for flag in (field_marks, license_checked, native_preview,
                                         color_review, botanical_review)):
            raise ValueError("A sourced account and full independent portrait review are required")
        public_url(account_source)
        image = decode_image(master)
        quality = master_quality(image)
        if quality["colored_foreground_fraction"] < .12:
            raise ValueError("E1004 master needs substantial hand-colored bird and botanical art")
        fit_master(image, (1104, 1160))  # Reject display-thumbnail inputs.
        directory = self.directory(name)
        if (directory / "manifest.json").exists():
            raise ValueError("Portrait master already exists; preserve its review history")
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "master.original").write_bytes(master)
        write_json(directory / "manifest.json", {
            "schema": 1, "species_key": identity(name), "style": ART_STYLE,
            "profile": "seeed_e1004", "status": "approved", "sha256": digest(master),
            "account": account, "account_source": account_source, "credit": credit,
            "quality": quality,
            "review": {"reviewer": reviewer, "notes": notes, "field_marks": field_marks,
                       "license_checked": license_checked, "native_preview": native_preview,
                       "color_review": color_review, "botanical_review": botanical_review},
        })

    def resolve(self, name: str) -> PlateMaster | None:
        try:
            directory = self.directory(name)
            metadata = json.loads((directory / "manifest.json").read_text("utf-8"))
            master = (directory / "master.original").read_bytes()
            if (metadata["schema"] != 1 or metadata["species_key"] != identity(name)
                    or metadata["style"] != ART_STYLE or metadata["profile"] != "seeed_e1004"
                    or metadata["status"] != "approved" or digest(master) != metadata["sha256"]
                    or not all(metadata["review"][flag] is True for flag in
                               ("field_marks", "license_checked", "native_preview",
                                "color_review", "botanical_review"))
                    or not all(metadata["review"][field].strip()
                               for field in ("reviewer", "notes"))
                    or not all(metadata[field].strip() for field in ("account", "credit"))):
                return None
            public_url(metadata["account_source"])
            image = decode_image(master)
            if master_quality(image)["colored_foreground_fraction"] < .12:
                return None
            return PlateMaster(image, metadata["account"], metadata["credit"], metadata["sha256"])
        except (OSError, KeyError, ValueError, TypeError, AttributeError):
            return None


def compose_art_plate(bird: ArtSpecies, master: PlateMaster, timezone: str, *,
                      size: tuple[int, int] = (1200, 1600)) -> Image.Image:
    if size not in {(1200, 1600), (1404, 1872)}:
        raise ValueError("Unsupported portrait study dimensions")
    scale = size[0]/1200
    page = NativePage(size)
    art_size = (round(1080*scale), round(1290*scale))
    page.image.paste(fit_master(master.image, art_size), (round(60*scale), round(30*scale)))

    def inscription(value: str, y: int, px: int, style: str) -> None:
        px = round(px*scale)
        while px > 26 and font(px, style).getlength(value) > 900*scale:
            px -= 1
        width = font(px, style).getlength(value)
        page.text(value, (round((size[0]-width)/2), round(y*scale),
                          round(1120*scale), round(y*scale)+px+10), px, style, 26)

    inscription(bird.common_name, 1360, 48, "serif")
    inscription(bird.scientific_name, 1438, 34, "italic")
    local = bird.latest.astimezone(ZoneInfo(timezone))
    inscription(f"Observed {field_date(local.date())}", 1508, 26, "serif")
    return page.image


def render_art_plate(bird: ArtSpecies, master: PlateMaster, timezone: str, *,
                     sample: bool = False, preview: bool = False,
                     colors: ColorSettings = DEFAULT_COLORS) -> Image.Image:
    # Review/sample status stays outside the collectible plate in manifest/CLI/preview UI.
    source = compose_art_plate(bird, master, timezone)
    mask = Image.new("L", source.size, 0)
    ImageDraw.Draw(mask).rectangle((0, 1340, 1200, 1600), fill=255)
    return quantize(source, colors, protect=mask)
