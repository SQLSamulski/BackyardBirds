# Species notes and reader-facing Field Guide

The species register includes all species in the available BirdNET-Go record, including
model-classified events that have not received human verification. It is not a rare-find list or
a list of confirmed first-ever identifications. **First recorded** is the earliest available
record for that species; **Last heard** is its latest record. Deleted/absent older records prevent
a lifetime-first conclusion. The five most recent additions by earliest available date are shown.

A small star beside a register entry means **Rare**, assessed across the complete
retained backyard record, independently of detections today. Count local dates with at least
one record meeting the configured confidence floor (currently 0.85). A species is marked rare
when its qualifying dates are at most 10% of all qualifying recorded dates. At least one
qualifying species record, 14 qualifying active dates, 30 days of qualifying history and
continuous source history are required. These reuse existing confidence/frequency/evidence
settings. The header counts historically rare species with at least one qualifying detection
in the past 24 hours, labeled **rare / 24h**. It does not require a repeated burst today.
The existing reviewed-discovery/confirmation rules remain separate.

One qualifying historical record can therefore receive a frequency star without claiming
independently confirmed identity, a distinct bird, first-ever presence or conservation rarity.
The denominator describes retained observations, not assumed detector uptime. Missing/stale
assessments and old caches without historical flags show no stars until a valid fresh history
assessment. The footer explains the symbol. Explicitly synthetic fixtures can illustrate it.

The wide register replaces the duplicate large bird portrait, and a compact **Species study**
rotates daily among species with sourced notes, independently of the Backyard's bird when possible.
The selection sorts recorded species that have `STUDY_NOTES`, excludes Backyard's latest
species where possible, and uses the local date's ordinal modulo that eligible list's length.
It is deterministic for a given date/catalog/latest bird, rather than random or rarity-based;
changes to that eligible list may change the study within a day. If no eligible alternative
exists, it falls back to `guide_feature` or the Backyard species. With no matching record,
it shows the empty study state.

The study and its `Learn More` QR now share one full-height panel. The QR opens that study
bird's detection; the empty state keeps the dashboard fallback. Register rows have more
space between the italic scientific name and the following common name.
The Backyard retains the large illustration and current
activity; Activity retains the hourly chart. The register never infers rarity from its date order.

Screen clocks use AM/PM, including hourly axes, range captions, recent detections and update labels.
Timezone abbreviations preserve the distinction across daylight saving changes. Stored/API UTC
instants are unchanged. Sparse axis ticks allow full minute and AM/PM labels at readable sizes.

The old missing-account sentence referred to our incomplete local editorial catalog, not missing
BirdNET-Go data. Nine species now have brief sourced notes (with both API names for Downy
Woodpecker supported). Unknown species read: “Field notes for this species are being prepared.”
The fallback then says “Scan the QR code to explore its calls,” without referring to an older
Know More label that is no longer on the screen.
No refresh-time AI text or new scientific claims are fabricated.

The notes are original short paraphrases, checked against these primary accounts on November
7–8, 2026; no photographs or recordings were copied:

| Species | Sources |
| --- | --- |
| Blue Jay | [Cornell life history](https://www.allaboutbirds.org/guide/Blue_Jay/lifehistory), checked November 9 — storing acorns and mimicking hawks |
| Green-winged Teal | [Cornell life history](https://www.allaboutbirds.org/guide/green-winged_teal/lifehistory) — dabbling in shallow water; seeds and aquatic animals |
| American Crow | [Cornell life history](https://www.allaboutbirds.org/guide/american_crow/lifehistory) — year-round family groups |
| Fish Crow | [Cornell sounds](https://www.allaboutbirds.org/guide/Fish_Crow/sounds) — nasal, sometimes doubled calls |
| Northern Flicker | [Cornell life history](https://www.allaboutbirds.org/guide/Northern_Flicker/lifehistory) — ants and ground foraging |
| Carolina Wren | [Cornell identification](https://www.allaboutbirds.org/guide/Carolina_Wren/id) — often heard before seen |
| Red-bellied Woodpecker | [Birds of North America account hosted by USDA](https://www.srs.fs.usda.gov/pubs/ja/ja_shackelford001.pdf) — tongue adapted to crevices |
| Eastern Towhee | [Missouri Department of Conservation](https://mdc.mo.gov/discover-nature/field-guide/eastern-towhee) — backward, two-footed scratching |
| Downy Woodpecker | [Cornell overview](https://www.allaboutbirds.org/guide/Downy_Woodpecker) — slender-branch/stem foraging |
| White-throated Sparrow | [Cornell identification](https://www.allaboutbirds.org/guide/White-throated_Sparrow/id) — throat and facial markings |
| Yellow-bellied Sapsucker | [Cornell identification](https://www.allaboutbirds.org/guide/yellow-bellied_sapsucker/id), [overview](https://www.allaboutbirds.org/guide/Yellow-bellied_Sapsucker) — sap wells and other animal visitors |

The sample Backyard pixel reference is intentionally refreshed for the owner's requested language
changes. Other published sample previews are regenerated to reflect the new layout and AM/PM
times. Tests cover midnight/noon, all screen clocks, DST, empty registers, study QR context,
bounded typography, full species names and deterministic output. Live-data screenshots remain
private deliverables rather than committed production data.
