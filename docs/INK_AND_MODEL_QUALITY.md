# Feather detail and 1-bit illustration conversion

Both **threshold** and **floyd-steinberg** are supported. Threshold remains the default and retains
the existing 190 cutoff and preview pixels. Floyd–Steinberg resizes the original grayscale master
first, clears near-white paper noise (>=245), then performs error diffusion. It does not dither
already-reduced 1-bit thumbnails. Text, header art, chart cells and QR pixels remain unchanged.
An already-binary bundled plate cannot recover grayscale detail; a full runtime original can.

```bash
python -m backyard_birds render --data-dir data --base-url http://birdnet-host:8180 --screen backyard --ink-style threshold --output output/threshold.png
python -m backyard_birds render --data-dir data --base-url http://birdnet-host:8180 --screen backyard --ink-style floyd-steinberg --output output/diffusion.png
```

`sync` and explicit candidate `illustrate preview` accept the same `--ink-style` option. The
status file records the chosen profile, including stale-cache rendering. Switching conversion
does not regenerate artwork, alter approval/pointers, or spend funds. Native plates remain
386×340 within 800×480 mode-1 screens, fitted without cropping.

Prompt version 3 adds fine directional feather-barb lines, open hatching and restrained stippling,
preserving white gaps and identifying field marks. It still requires the complete animal and
modest margins. The model produces an antialiased master rather than pre-dithering the image;
the deterministic renderer performs the final native conversion.

## Owner-authorized Sunburst comparison

On November 8, 2026, the owner authorized one **$0.25 allocation**, retaining the **$1 shared total**,
for a text-only GPT Image 2.6 Sunburst trial at 1024×1024/high. The result reported **$0.05398**.
The shared ledger conservatively retains $0.95 in reservations, including previous jobs/failures.
The full-body result and two native/page previews remain local for owner review; the preferred
artwork and automatic refresh model were not replaced.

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
Trial candidates remain unapproved and do not create generated/approved display pointers.

Sources checked for this integration:
[OpenAI Sunburst model](https://developers.openai.com/api/docs/models/gpt-image-2.6-sunburst),
[OpenAI image generation](https://developers.openai.com/api/docs/guides/image-generation),
[OpenRouter Images API](https://openrouter.ai/docs/guides/overview/multimodal/image-generation).

Validation covers distinct native conversions, clean paper margins, invalid/empty input,
unchanged text/QR pixels, fixed premium parameters, missing authorization, rate increases,
single paid-attempt enforcement, actual billing and rejection of automatic premium refresh.
