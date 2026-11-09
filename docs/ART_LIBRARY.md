# Offline bird-art library prewarming

The owner authorized a **$30 shared studio cap** on November 9, 2026 for the engraving and
E1004 color libraries, retaining **$0.25 allocated per attempt**, one attempt per job and the
existing spend ledger. This is an allocation against token billing, not a provider-enforced
flat image price. No automatic paid retries, provider fallbacks or home-photo/audio uploads.

The available register has 51 classifier labels. **Siren** is a non-bird sound label and
**Common True Katydid** is an insect; both are excluded from bird-art generation. The 49
remaining bird labels are not independently confirmed observations. Priming their illustrations
does not verify classification, geography, sex, age or that the depicted individual visited.
No BirdNET-Go records, MQTT or Home Assistant configuration are changed.

## Plan and bounded execution

```powershell
python -m backyard_birds.art_library plan --data-dir data --base-url http://birdnet-host:8180 --engraving-root data/illustrations --color-root data/portrait-studio --manifest data/library.json
python -m backyard_birds.art_library run --manifest data/library.json --engraving-root data/illustrations --color-root data/portrait-studio --ledger data/illustrations/spend.sqlite3 --total-usd 30
```

Plan reads the existing local register without networking, removes duplicate names, excludes
the two known non-bird labels and reuses identity/hash/style-checked Sunburst candidates. It
never rewrites an existing manifest. The second command is a dry run; actual generation also
requires `--execute --api-key-file <ignored-local-key-file>`. The declared cap must match the
separately authorized existing ledger. It cannot create a new ledger or silently raise one.

Both roles use **GPT Image 2.6 Sunburst**, text only, high quality: 1024×1024 full-body engraving
masters for OG/E1003 and separate 1024×1536 botanical watercolor/copperplate originals for
E1004. Output thumbnails are not used as masters. Terrestrial birds and waterbirds stand in
appropriate habitat; Chimney Swift clings to vertical bark instead of perching horizontally.
Color composition follows the existing original Audubon-inspired prompt, without copying a plate.

At most two paid calls are in flight. Every job persists intent before submitting; its stable
budget ID prevents a second paid attempt. A controlled failure stops new submissions while
the other in-flight call completes. Run locks prevent concurrent use of the same manifest.
After a crash, inspect active processes, the journal and billing before removing a stale lock.
Resume skips completed/failed/ambiguous requests, and recovers a saved result by its original
budget ID and verified file hashes without another paid call. Missing ambiguous results require
manual inspection, not a new job ID to bypass the reservation.

The journal retries transient **local filesystem** permission errors up to six times; those
retries do not repeat provider requests. During the initial run, a OneDrive rename lock stopped
the journal. Saved results were recovered without paid retries and the journal was moved to
an owner-writable local directory outside OneDrive. Use a persistent, unsynced local volume for
the active journal and eventual Unraid appdata. Keep source files, both catalogs, journal and
the original ledger together in backup; do not commit credentials or production data dumps.

## Display versus approval

Prewarming itself only caches candidates. An explicit `--enable-generated-display` on an
executing run can install the complete engraving set under the existing owner-enabled policy.
This does **not** mark it scientifically reviewed. Selected, valid Sunburst cache pointers take
priority over older Seedream cache/bundled art, fixing the legacy Flicker fallback. Rejected
images are never selected; an approved Sunburst pointer wins over an unreviewed candidate.

E1004 candidates remain separate from both the OG catalog and the reviewed `PlateCatalog`.
No color candidate is activated or falsely approved by batch execution. Its anatomy, field
marks, botanical context, composition and native six-color result still need review. A full
cache removes provider calls from ordinary rendering; approval can happen offline. A later
species absent from this initial register is a new cache miss, still subject to the remaining
explicit authorization and configured generation policy.

## Initial allocation and review

The plan reuses six Sunburst engraving masters and the existing unapproved Sparrow color
candidate. It schedules **43 new engravings + 48 new color candidates = 91 attempts**.
At $0.25 reserved each, those jobs plus the previous **$2.45** in reservations total
**$25.20**, within the approved $30 cap. The Flicker's older artwork is preserved as history
while its new Sunburst candidate joins the selected engraving library. Report actual provider
charges separately from conservative reservations. No balance is automatically refunded after
an ambiguous call. No approval or success is inferred merely from a budget reservation.

The completed initial run reused seven variants and generated 91 new images: **49 engraving
masters + 49 separate color candidates**. Provider-reported charges for the new attempts were
**$4.38484**; conservative shared reservations remain **$25.20 of $30**. All 98 originals passed
identity/hash/size validation, and all 49 engraving lookups succeeded offline with provider
generation disabled. Automated color eligibility checks passed; these are not scientific
approval. Color candidates remain inactive. The private backup includes both catalogs,
the completed journal and a consistent copy of the original spend ledger, without credentials.

The initial E1004 set depicts **autumn/fall**. The owner deferred the other seasonal variants:
do not bulk-prime four seasons. A planned background job will generate a missing species/season
variant only after that bird is observed in that season, then cache/reuse it. See the
[seasonal E1004 runtime task](ROADMAP.md#planned-task-observation-triggered-seasonal-e1004-art-m7-runtime-generation).
No additional seasonal images are generated by this documentation update.

The private manifest records per-job status, candidate IDs and provider-reported charges.
Review contact sheets are derived from freshly loaded original masters; native derivatives
and the seven-screen PR review are rendered again from a fresh BirdNET snapshot. Color review
previews are explicitly unapproved outside the plate. Actual hardware/phone acceptance remains
M6A/M6B; no device publishing is part of this task.
