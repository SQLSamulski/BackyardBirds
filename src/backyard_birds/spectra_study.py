"""Reproducible offline color lab: native files, calibration and an HTML review artifact."""

import hashlib
import html
import json
from dataclasses import asdict, replace
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageOps

from backyard_birds.art_plate import PlateMaster, compose_art_plate, master_quality
from backyard_birds.art_rotation import ArtSpecies
from backyard_birds.native_dashboard import NativePage
from backyard_birds.profiles import grayscale
from backyard_birds.spectra import (
    CODES,
    METHODS,
    PALETTE,
    ColorSettings,
    coverage,
    packed_pixels,
    quantize,
    write_bmp4,
)


def calibration_plate() -> Image.Image:
    page = NativePage((1200, 1600))
    page.text("Spectra 6 calibration", (60, 40, 1140, 140), 60, "serif")
    for i, color in enumerate(PALETTE):
        x = 60+i*180
        page.draw.rectangle((x, 180, x+160, 330), fill=color, outline="black", width=2)
        page.text(f"0x{CODES[i]:X}", (x, 350, x+160, 400), 30)
    colors = ((132, 78, 39), (110, 120, 55), (128, 128, 128), (210, 100, 20))
    for row, color in enumerate(colors):
        y = 460+row*160
        for x in range(1080):
            t = x/1079
            value = tuple(round(255*(1-t)+channel*t) for channel in color)
            page.draw.line((60+x, y, 60+x, y+100), fill=value)
    for i in range(16):
        x = 60+i*67
        page.draw.rectangle((x, 1120, x+66, 1200), fill=(i*17,)*3)
    for x in range(60, 1140, 6):
        page.draw.line((x, 1250, x+80, 1330), fill="black", width=1)
    page.draw.rectangle((60, 1380, 560, 1450), fill="white", outline="black")
    page.draw.rectangle((620, 1380, 1140, 1450), fill=(250, 247, 238), outline="black")
    page.text("Fine serif: feather, leaf & seed", (60, 1500, 1140, 1550), 28, "serif")
    return page.image


def landscape_study(master: Image.Image, bird: ArtSpecies,
                     crop: tuple[int, int, int, int] | None) -> Image.Image:
    page = NativePage((800, 480))
    # This is an art-only review adaptation, never a replacement OG dashboard.
    # The optional crop is explicit and reviewed for the complete animal; no automatic zoom.
    if crop:
        x, y, right, bottom = crop
        if not (0 <= x < right <= master.width and 0 <= y < bottom <= master.height):
            raise ValueError("OG art crop lies outside master")
        master = master.crop(crop)
    art = ImageOps.contain(master.convert("RGB"), (510, 440), Image.Resampling.LANCZOS)
    page.image.paste(art, (20+(510-art.width)//2, 20+(440-art.height)//2))
    page.text(bird.common_name, (554, 100, 780, 230), 36, "serif", 22)
    page.text(bird.scientific_name, (554, 250, 780, 330), 24, "italic", 18)
    page.text("Natural-history study", (554, 364, 780, 410), 20, "serif", 18)
    return page.image.convert("L").convert("1", dither=Image.Dither.FLOYDSTEINBERG)


def write_review_html(output: Path, settings: ColorSettings, report: dict) -> None:
    options = "".join(f'<option value="{method}">{method}</option>' for method in METHODS)
    controls = "".join(f'<label>{name}<input id="{name}" type="number" '
                       f'step="{1 if name in {"white_point", "neutral_chroma"} else .05}" '
                       f'value="{getattr(settings, name)}"></label>'
                       for name in ("gamma", "brightness", "contrast", "saturation", "strength",
                                    "white_point", "neutral_chroma"))
    page = """<!doctype html><meta charset="utf-8"><title>Spectra 6 Preview</title>
<style>body{font:16px Georgia;margin:24px;background:#fff;color:#222}
.grid{display:grid;grid-template-columns:repeat(3,minmax(260px,1fr));gap:18px}
img{width:100%;border:1px solid #ddd}label{display:inline-block;margin:8px}input{width:65px}
pre{white-space:pre-wrap}h2{font-size:18px}table{border-collapse:collapse}
td{padding:5px 15px}</style>
<h1>Spectra 6 Preview</h1><p>Unapproved artwork candidate. These PNGs show actual quantized
pixels, not an RGB filter. Browser swatches are not calibrated to the physical panel.</p>
<div class="grid"><div><h2>RGB master plate</h2><img src="master-rgb.png"></div>
<div><h2>Floyd–Steinberg</h2><img src="floyd-steinberg.png"></div>
<div><h2>Jarvis</h2><img src="jarvis.png"></div><div><h2>Bayer 8×8</h2><img src="bayer8.png"></div>
<div><h2>Selected output</h2><img id="selected" src="floyd-steinberg.png"></div>
<div><h2>Calibration</h2><img src="calibration-preview.png"></div></div>
<p>Method <select id="method">OPTIONS</select></p>CONTROLS<p id="changed"></p>
<p>Adjustments produce a server-side regeneration command; they do not apply a misleading
CSS filter to the displayed output. Run it locally, then reload this review file.</p>
<pre id="command"></pre><h2>Palette coverage</h2><pre>HISTOGRAM</pre>
<p>Full export settings, source hashes, raw pixel codes and BMP memory sizes are in report.json.
Hardware delivery and physical calibration remain M6B; this is an offline review artifact.</p>
<script>const method=document.querySelector('#method');method.value='SELECTED_METHOD';
const input=REVIEW_INPUTS;
function ps(v){return "'"+v.replaceAll("'","''")+"'";}
function update(changed=false){document.querySelector('#selected').src=method.value+'.png';
let s='python -m backyard_birds spectra-study --master master.original --scientific-name '
+ps(input.scientific_name)+' --common-name '+ps(input.common_name)+' --observed '+input.observed
+' --output-dir converted --method '+method.value;
const names=['gamma','brightness','contrast','saturation','strength',
'white_point','neutral_chroma'];
for(const n of names)
s+=' --'+n.replaceAll('_','-')+' '+document.querySelector('#'+n).value;
if(SEEED_COMPATIBLE)s+=' --seeed-compatible';
if(input.og_crop)s+=' --og-crop '+input.og_crop.join(' ');
document.querySelector('#command').textContent=s;
document.querySelector('#changed').textContent=changed?
'Images still use report.json settings. Run the command and reload to see adjusted pixels.':'';}
document.querySelectorAll('input,select').forEach(e=>e.addEventListener('change',()=>update(true)));
update();</script>
"""
    histogram = json.dumps({name: value["coverage"] for name, value in report["variants"].items()},
                           indent=2)
    page = page.replace("OPTIONS", options).replace("CONTROLS", controls).replace(
        "HISTOGRAM", html.escape(histogram)).replace("SELECTED_METHOD", settings.method).replace(
        "SEEED_COMPATIBLE", "true" if settings.seeed_compatible else "false")
    inputs = {name: report.get(name, "") for name in
              ("scientific_name", "common_name", "observed", "og_crop")}
    page = page.replace("REVIEW_INPUTS", json.dumps(inputs).replace("<", "\\u003c"))
    (output / "review.html").write_text(page, encoding="utf-8")


def color_study(master_path: Path, scientific: str, common: str, observed: date,
                output: Path, settings: ColorSettings, *,
                og_crop: tuple[int, int, int, int] | None = None) -> dict:
    from backyard_birds.illustrations import decode_image

    settings.validate()
    original = master_path.read_bytes()
    source = decode_image(original)
    bird = ArtSpecies(scientific, common,
                      datetime(observed.year, observed.month, observed.day, 12,
                               tzinfo=ZoneInfo("America/New_York")), False)
    master = PlateMaster(source, "", "Unapproved original-color review candidate")
    composed = compose_art_plate(bird, master, "America/New_York")
    output.mkdir(parents=True, exist_ok=True)
    (output / "master.original").write_bytes(original)
    composed.save(output / "master-rgb.png")
    protected = Image.new("L", composed.size)
    ImageDraw.Draw(protected).rectangle((0, 1340, 1200, 1600), fill=255)
    report = {"status": "pending-human-review",
              "scientific_name": scientific, "common_name": common,
              "observed": observed.isoformat(), "og_crop": og_crop,
              "source_sha256": hashlib.sha256(original).hexdigest(),
              "master_quality": master_quality(source),
              "settings": asdict(settings), "variants": {}, "physical_calibrated": False,
              "panel_bytes": 1200*1600//2, "hardware_delivery_verified": False}
    report["memory"] = {"packed_payload_bytes": 960_000, "psram_bytes": 8*1024*1024,
                        "reference_rgb_index_sprite_bytes": 5_760_000+1_920_000+960_000,
                        "reference_error_buffer_bytes": 11_520_000,
                        "reference_full_rgb_path_fits_psram": False,
                        "requires_streaming_or_verified_receiver": True}
    for method in METHODS:
        print(f"Converting {method}...", flush=True)
        configured = replace(settings, method=method)
        image = quantize(composed, configured, protect=protected)
        image.save(output / f"{method}.png")
        write_bmp4(image, output / f"{method}.bmp")
        (output / f"{method}.e6").write_bytes(packed_pixels(image))
        with Image.open(output / f"{method}.bmp") as decoded:
            if decoded.convert("RGB").tobytes() != image.convert("RGB").tobytes():
                raise ValueError("Native BMP round-trip changed pixel colors")
        report["variants"][method] = {"coverage": coverage(image),
                                       "bmp_bytes": (output / f"{method}.bmp").stat().st_size}
    selected = output / f"{settings.method}.png"
    (output / "selected.png").write_bytes(selected.read_bytes())
    (output / "selected.bmp").write_bytes((output / f"{settings.method}.bmp").read_bytes())
    gray = compose_art_plate(bird, master, "America/New_York", size=(1404, 1872))
    grayscale(gray).save(output / "e1003-portrait-study.png")
    landscape_study(source, bird, og_crop).save(output / "og-landscape-study.png")
    calibration = calibration_plate()
    calibration.save(output / "calibration-rgb.png")
    quantize(calibration, replace(settings, method="floyd-steinberg")).save(
        output / "calibration-preview.png")
    write_review_html(output, settings, report)
    (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report
