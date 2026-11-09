# Deployment postponed until M7

Do not deploy the initial scaffold. Later add a tested Dockerfile, non-secret compose example, health check, pinned base image, persistent appdata mounts and rollback procedure.

## Planned multi-display operation

**There is no Docker UI implemented today.** M7 must provide a single LAN-restricted BackyardBirds admin page for managing one, two or three independently configured displays (TRMNL OG, Seeed E1003 and Seeed E1004). It should show per-device profile/transport, enabled status, playlist, refresh cadence, preview, last success/error and guarded manual test refresh. The same container reads BirdNET-Go **once** and isolates device failures. One spare OG must be sufficient to run the complete gift.

Begin with a declarative, persisted device registry in Unraid appdata; add the small authenticated/LAN-restricted settings UI before M7 acceptance. No fixed public port or default credentials are authorized yet. Secrets are referenced through environment variables or protected files, never stored in the Git repo or echoed into the admin panel. Unavailable Seeed devices should be disabled without breaking OG output.

See [M5.5/M6/M7 multi-display plan](../docs/MULTI_DISPLAY.md) and [roadmap](../docs/ROADMAP.md).

Avoid directly editing the existing BirdNET-Go or Home Assistant containers. Do not embed secrets in images, compose examples, or build args.
