# Feather detail and 1-bit illustration conversion

Both **threshold** and **floyd-steinberg** are supported. Floyd–Steinberg is now the dashboard
default, including render, sync and explicit illustration preview. Threshold remains an explicit
comparison option using the existing 190 cutoff. Floyd–Steinberg resizes the original grayscale master
first, clears near-white paper noise (>=245), then performs error diffusion. It does not dither
already-reduced 1-bit thumbnails. Text, header art, chart cells and QR pixels remain unchanged.
An already-binary bundled plate cannot recover grayscale detail. The accepted Sunburst Sparrow
ships with its full original, so both conversion profiles work offline as well as in the cache.

```bash
python -m backyard_birds render --data-dir data --base-url http://birdnet-host:8180 --screen backyard --ink-style threshold --output output/threshold.png
python -m backyard_birds render --data-dir data --base-url http://birdnet-host:8180 --screen backyard --ink-style floyd-steinberg --output output/diffusion.png
```

`sync` and explicit candidate `illustrate preview` accept the same `--ink-style` option. The
status file records the chosen profile, including stale-cache rendering. Switching conversion
does not regenerate artwork, alter approval/pointers, or spend funds. Native plates remain
386×340 within 800×480 mode-1 screens, fitted without cropping.

The hero engraving fit trims the surrounding white paper before proportional scaling, retaining
all marks below the same 245 paper cutoff and an 8px native white margin. This uses more of the
386×340 slot without clipping the bird's body, bill, feet or tail, or changing the cached master.
It applies only to hero engravings, not reference photographs or legacy small catalog derivatives.

Prompt version 3 adds fine directional feather-barb lines, open hatching and restrained stippling,
preserving white gaps and identifying field marks. It still requires the complete animal and
modest margins. The model produces an antialiased master rather than pre-dithering the image;
the deterministic renderer performs the final native conversion.

## Owner-authorized Sunburst comparison

On November 8, 2026, the owner authorized one **$0.25 allocation**, retaining the **$1 shared total**,
for a text-only GPT Image 2.6 Sunburst trial at 1024×1024/high. The result reported **$0.05398**.
The shared ledger conservatively retains $0.95 in reservations, including previous jobs/failures.
The owner subsequently selected this full-body result for normal display. Its original,
native threshold derivative and generation/review provenance are bundled; the live catalog
points to the same accepted candidate. Older Seedream Sparrow candidates and their stale
display pointer were removed locally. The spend ledger is retained unchanged.

The narrow trial adapter only allows that model, fixed size/quality, text input, one image and one
attempt. It checks live input/output capabilities and token-rate ceilings before submission,
pins the provider, reserves the full allocation and rejects missing/excessive reported costs.
There is no paid retry or provider fallback. This is an authorized **spending allocation**, not
a flat image quote or provider-enforced hard billing limit. Actual token cost is recorded after
the response. Do not infer an image price from the previous flat-priced Seedream jobs.

`config/premium_trial.example.json` is disabled until its authorization flag is explicitly set
after budget approval. Run with `illustrate generate`, passing the existing shared
`--budget-ledger` and locally configured key. Do not create another ledger or job ID to bypass
an exhausted budget. Premium trials cannot run in the automatic cache-miss refresh path.
Candidate source is the scientific name/prompt; no BirdNET photo is retrieved/transmitted.
New trial candidates remain unapproved and do not create generated/approved display pointers.

## Selected production illustration model

New text engravings use Sunburst with the same full-body prompt and 1024×1024/high settings.
`config/illustration_text_job.example.json` now selects Sunburst with `pricing_mode: token_budget`
and a distinct `token_generation_authorized: false` flag. A future explicitly authorized job
may use this mode in `sync --generate-missing-art`; cached artwork is reused before any provider
call. Each species/model/prompt/size signature has one attempt, no fallback and no paid retry.
This mode retains the trial's capability/rate checks and shared-ledger reservations. The
original one-off `token_trial` remains excluded from automatic sync.

Choosing Sunburst does not authorize additional spending. The owner later approved one $0.25
Teal attempt for an October 28 historical replay and raised the shared cap to $1.25. The
original ledger was retained, with the cap change recorded in its authorization audit table.
That single 1024×1024/high attempt reported $0.05402. Conservative reservations now total
$1.20, leaving $0.05; another $0.25 job requires new approval. Example authorization flags
remain disabled. The Teal remains a generated/unreviewed candidate in the separate replay
catalog, not an approved or bundled live asset. Its prompt uses the standing-waterbird pose
(both webbed feet visible) instead of a perching branch; metadata records the pose and prompt.

On November 9 the owner superseded that cap with a **$5 shared studio authorization** for
automatic missing-species Sunburst engravings, retaining **$0.25 per attempt and no retries**.
The existing ledger and prior reservations remain; its authorization table records the cap
increase. The Carolina Wren job reported **$0.05398** and reserves $0.25, bringing conservative
reservations to **$1.45 of $5**. The locally enabled job is ignored, and checked-in examples
remain disabled. Live previews must run the cache-first missing-art workflow, not plain sync
that silently substitutes text-only output. A second Wren lookup reuses its generated cache
without a paid call. The already-paid Teal was reused in the canonical cache too. These entries
remain generated/unreviewed, separately from approved bundled artwork. The workspace helper
also checks freshness and artwork preparation status before treating a preview as successful.
During the next live refresh, Blue Jay became the latest species. Its missing engraving was
automatically created once (reported $0.053965), bringing reservations to **$1.70 of $5**.
Both Wren and Blue Jay originals, derivatives and generated-display pointers are in the same
canonical cache; subsequent refreshes reuse them. They remain unreviewed in metadata.

All PR handoffs now fetch current BirdNET data and freshly render all three pages. If the
source is unavailable, report the failure instead of presenting stale results as the review.

Sources checked for this integration:
[OpenAI Sunburst model](https://developers.openai.com/api/docs/models/gpt-image-2.6-sunburst),
[OpenAI image generation](https://developers.openai.com/api/docs/guides/image-generation),
[OpenRouter Images API](https://openrouter.ai/docs/guides/overview/multimodal/image-generation).

Validation covers distinct native conversions, clean paper margins, invalid/empty input,
unchanged text/QR pixels, fixed premium parameters, missing authorization, rate increases,
single paid-attempt enforcement, actual billing and rejection of automatic premium refresh.
