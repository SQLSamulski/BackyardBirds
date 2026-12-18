"""Isolated browser observation plates; no collector, generation or Terminus writes."""

import argparse
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

from PIL import Image, ImageChops, ImageDraw, ImageOps

from backyard_birds.accounts import SPECIES_FACTS
from backyard_birds.art_plate import PlateCatalog
from backyard_birds.birdnet import base_url
from backyard_birds.qr import make_qr
from backyard_birds.typography import font, lines

SIZES = {"landscape": (1280, 800), "portrait": (800, 1280)}
INK = "#332d25"
MUTED = "#746b60"


@dataclass(frozen=True)
class Observation:
    id: int
    common_name: str
    scientific_name: str
    timestamp: datetime
    confidence: float

    @classmethod
    def parse(cls, value: dict):
        identifier = value["id"]
        stamp = datetime.fromisoformat(value["timestamp"])
        names = [value["commonName"], value["scientificName"]]
        confidence = value["confidence"]
        if (type(identifier) is not int or identifier < 1 or stamp.utcoffset() is None
                or not all(isinstance(n, str) and 0 < len(n.strip()) <= 200 for n in names)
                or type(confidence) not in (int, float) or not 0 <= confidence <= 1
                or value.get("verified") == "false_positive"):
            raise ValueError("Invalid observation")
        return cls(identifier, *names, stamp, confidence)


def write_text(draw, value, box, size, style="serif", color=INK):
    """Fit deterministic serif text within a bounded region."""
    left, top, right, bottom = box
    for point in range(size, 19, -1):
        face = font(point, style)
        wrapped = lines(value, face, right - left)
        if (len(wrapped) * (point + 5) <= bottom - top
                and all(face.getlength(line) <= right - left for line in wrapped)):
            break
    else:
        raise ValueError("Text exceeds the browser plate's readable bounds")
    for index, line in enumerate(wrapped):
        draw.text((left, top + index * (point + 5)), line, font=face, fill=color, anchor="lt")
    return top + len(wrapped) * (point + 5)


def render_observation(event: Observation, art: Image.Image | None, orientation: str, *,
                       birdnet_origin: str = "http://birdnet.local"):
    if orientation not in SIZES:
        raise ValueError("orientation must be landscape or portrait")
    canvas = Image.new("RGB", SIZES[orientation], "white")
    draw = ImageDraw.Draw(canvas)
    landscape = orientation == "landscape"
    art_box = (38, 38, 708, 754) if landscape else (8, 8, 792, 1050)
    if art is not None:
        master = art.convert("RGB")
        # Trim only surrounding white paper; preserve the complete bird and botanicals.
        difference = ImageChops.difference(master, Image.new("RGB", master.size, "white"))
        bounds = difference.convert("L").point(lambda p: 255 if p > 18 else 0).getbbox()
        if bounds:
            x0, y0, x1, y1 = bounds
            master = master.crop((max(0, x0 - 16), max(0, y0 - 16),
                                  min(master.width, x1 + 16), min(master.height, y1 + 16)))
        fitted = ImageOps.contain(master, (art_box[2] - art_box[0], art_box[3] - art_box[1]))
        canvas.paste(fitted, (art_box[0] + (art_box[2] - art_box[0] - fitted.width) // 2,
                              art_box[1] + (art_box[3] - art_box[1] - fitted.height) // 2))
    local = event.timestamp.astimezone(ZoneInfo("America/New_York"))
    when = local.strftime("%b %d, %Y · %I:%M %p %Z").replace(" 0", " ")
    note = SPECIES_FACTS.get(event.scientific_name,
                             "An acoustic observation from our backyard record.")
    left, right = (758, 1230) if landscape else (32, 768)
    if landscape:
        top = 90
        draw.text((left, top), "HEARD IN THE BACKYARD", font=font(21, "serif"),
                  fill=MUTED, anchor="lt")
        write_text(draw, event.common_name, (left, top + 42, right, top + 181), 57, "bold")
        write_text(draw, event.scientific_name, (left, top + 185, right, top + 231),
                   29, "italic", MUTED)
        draw.text((left, top + 244), when, font=font(23, "serif"), fill=MUTED, anchor="lt")
        rule = top + 290
        draw.line((left, rule, right, rule), fill="#c1b5a4", width=1)
        draw.text((left, rule + 25), "Field notes", font=font(30, "italic"),
                  fill=INK, anchor="lt")
        write_text(draw, note, (left, rule + 70, right, 625), 29)
    else:
        caption_right = 600
        write_text(draw, event.common_name, (left, 1060, caption_right, 1096), 30, "bold")
        write_text(draw, event.scientific_name,
                   (left, 1098, caption_right, 1126), 22, "italic", MUTED)
        draw.text((left, 1131), "Heard " + when, font=font(19, "serif"),
                  fill=MUTED, anchor="lt")
        write_text(draw, note, (left, 1161, caption_right, 1260), 20)
        code = make_qr(f"{base_url(birdnet_origin)}/ui/detections/{event.id}", available=148)
        canvas.paste(code.convert("RGB"), (620, 1060))
        draw.text((636, 1215), "BirdNET-Go", font=font(19, "serif"),
                  fill=MUTED, anchor="lt")
        return canvas, None
    button = (left, 666, right, 738)
    draw.rounded_rectangle(button, radius=5, fill="#f6f3ed", outline="#9e8d76", width=1)
    center = (button[1] + button[3]) // 2
    draw.polygon(((left + 27, center - 13), (left + 27, center + 13),
                  (left + 48, center)), fill=INK)
    draw.text((left + 67, center - 13), "Listen to this recording",
              font=font(27 if landscape else 24, "serif"), fill=INK, anchor="lt")
    if landscape:
        draw.text((left, 760), f"Acoustic observation · BirdNET {event.confidence:.0%}",
                  font=font(19, "serif"), fill=MUTED, anchor="lt")
    return canvas, button


def wrapper(*, preview: bool = True) -> str:
    """One small local wrapper; query chooses an explicitly prepared orientation."""
    page = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Backyard observation · Preview</title><style>
*{box-sizing:border-box}html,body{margin:0;width:100%;height:100%;overflow:hidden;background:white}
body{display:flex;align-items:center;justify-content:center}.stage{position:relative}
.landscape{width:min(100vw,160vh);aspect-ratio:8/5}.portrait{width:min(100vw,62.5vh);aspect-ratio:5/8}
.portrait.clockwise,.portrait.counterclockwise{width:min(100vh,62.5vw);flex-shrink:0}
.clockwise{transform:rotate(90deg)}.counterclockwise{transform:rotate(-90deg)}
img{display:block;width:100%;height:100%}button{position:absolute;background:transparent;
border:0;border-radius:5px;touch-action:manipulation}button:active{background:#a6916b33}
button:focus-visible{outline:3px solid #8b7355}#status{position:absolute;left:0;right:0;bottom:0;
text-align:center;font:16px Georgia,serif;background:#ffffffec;color:#746b60}
#preview{position:fixed;top:0;left:0;right:0;text-align:center;font:13px Georgia,serif;
color:#776b5a;background:#ffffffed;z-index:2}#error{font:24px Georgia,serif;padding:30px}
</style><div id="preview">LAYOUT PREVIEW · Cached color study awaiting artwork review</div>
<div class="stage" id="stage" hidden><img id="plate" alt="Bird observation field guide plate">
<button id="listen" type="button" aria-label="Play this bird observation recording"></button>
<div id="status" role="status" aria-live="polite"></div></div><div id="error"></div>
<audio id="audio" preload="none"></audio><script>
var p=new URLSearchParams(location.search),o=p.get('orientation')||'landscape',
rotation=p.get('rotation')||'none',
id=p.get('observation');
var stage=document.getElementById('stage'),playbackStatus=document.getElementById('status'),
audio=document.getElementById('audio'),listen=document.getElementById('listen');
if(!/^[1-9][0-9]*$/.test(id)||['landscape','portrait'].indexOf(o)<0){
document.getElementById('error').textContent=
'Choose a prepared observation and landscape or portrait.';
}else{stage.className='stage '+o+(o==='portrait'&&
['clockwise','counterclockwise'].indexOf(rotation)>=0?' '+rotation:'');
stage.hidden=false;var portrait=o==='portrait';
document.getElementById('plate').src=id+'-'+o+'.jpg?v='+encodeURIComponent(p.get('v')||'1');
listen.hidden=portrait;
if(!portrait){audio.src=id+'.wav';audio.volume=.35;
listen.style.cssText='left:59.21875%;top:83.25%;width:36.875%;height:9%';}
listen.onclick=function(){if(p.get('speaker')==='music_room'){
listen.disabled=true;playbackStatus.textContent='Sending recording to Music Room Dot…';
fetch('/api/observations/'+id+'/listen',{method:'POST'}).then(function(r){
if(!r.ok)throw Error('request');playbackStatus.textContent='Sent to Music Room Dot';
}).catch(function(){playbackStatus.textContent='Could not play on the Dot. Tap to retry.';})
.then(function(){setTimeout(function(){listen.disabled=false;},2000);});return;}
if(!audio.paused){audio.pause();
playbackStatus.textContent='Recording paused';
listen.setAttribute('aria-label','Play this bird observation recording');return;}
playbackStatus.textContent='Loading recording…';audio.play().then(function(){
playbackStatus.textContent='Playing backyard recording';
listen.setAttribute('aria-label','Pause recording');
}).catch(function(){playbackStatus.textContent='Recording unavailable. Tap to retry.';});};
audio.onended=function(){playbackStatus.textContent='';
listen.setAttribute('aria-label','Play this bird observation recording');};
audio.onerror=function(){playbackStatus.textContent='Recording unavailable';};
document.getElementById('plate').onerror=function(){document.getElementById('error').textContent=
'This observation has not been prepared.';stage.hidden=true;};}
</script></html>"""
    if not preview:
        page = page.replace("Backyard observation · Preview", "Backyard observation")
        page = re.sub(r'<div id="preview">.*?</div>', '', page)
    return page


def export_preview(event: Observation, art: Image.Image | None, output: Path, *,
                   birdnet_origin: str = "http://birdnet.local", preview: bool = True):
    output.mkdir(parents=True, exist_ok=True)
    for orientation in SIZES:
        image, _ = render_observation(event, art, orientation, birdnet_origin=birdnet_origin)
        image.save(output / f"{event.id}-{orientation}.jpg", quality=90, optimize=True)
    (output / "index.html").write_text(wrapper(preview=preview), "utf-8")


def preview_server(root: Path, host: str, port: int):
    """Read-only independent service for prepared observation bundles; no live worker."""
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            request = urlsplit(self.path)
            route = re.fullmatch(r"/display/observation/([1-9][0-9]*)", request.path)
            query = parse_qs(request.query)
            if route:
                orientation = query.get("orientation", ["landscape"])
                if (len(orientation) != 1 or orientation[0] not in SIZES
                        or not (root / f"{route[1]}-{orientation[0]}.jpg").is_file()):
                    self.send_error(404)
                    return
                self.send_response(302)
                self.send_header("Location", f"/index.html?observation={route[1]}"
                                 f"&orientation={orientation[0]}")
                self.end_headers()
                return
            allowed = re.fullmatch(r"/(index\.html|[1-9][0-9]*-(?:landscape|portrait)\.jpg|"
                                   r"[1-9][0-9]*\.wav)", request.path)
            if not allowed:
                self.send_error(404)
                return
            path = root / allowed[1]
            if path.is_symlink() or not path.is_file() or path.stat().st_size > 8_000_000:
                self.send_error(404)
                return
            data = path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", {".jpg": "image/jpeg", ".html":
                             "text/html; charset=utf-8", ".wav": "audio/wav"}[path.suffix])
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *_args):
            pass

    return ThreadingHTTPServer((host, port), Handler)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    render = commands.add_parser("render")
    render.add_argument("--observation", type=Path, required=True)
    render.add_argument("--preview-candidate", type=Path, required=True)
    render.add_argument("--output", type=Path, required=True)
    render.add_argument("--birdnet-origin", default="http://birdnet.local")
    serve = commands.add_parser("serve")
    serve.add_argument("--root", type=Path, required=True)
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8097)
    args = parser.parse_args()
    if args.command == "serve":
        with preview_server(args.root, args.host, args.port) as server:
            server.serve_forever()
        return
    event = Observation.parse(json.loads(args.observation.read_text("utf-8")))
    master = PlateCatalog.preview(event.scientific_name, args.preview_candidate)
    if master is None:
        raise ValueError("Candidate identity, hash or color quality check failed")
    export_preview(event, master.image, args.output, birdnet_origin=args.birdnet_origin)
    manifest = {"observation_id": event.id, "orientations": SIZES,
                "artwork_status": "unapproved-preview", "artwork_sha256": master.source_digest,
                "source_sha256": hashlib.sha256(args.observation.read_bytes()).hexdigest()}
    (args.output / "preview-manifest.json").write_text(json.dumps(manifest, indent=2), "utf-8")
    print("Prepared landscape and portrait browser previews; no delivery or generation.")


if __name__ == "__main__":
    main()
