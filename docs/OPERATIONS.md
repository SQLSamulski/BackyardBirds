# Operability, security and deployment principles

This app is family-impacting always-on infrastructure. It should be predictable, introspectable and easy to roll back.

- Do not alter BirdNET-Go container settings, Unraid array, HA automations, or existing MQTT/HA discovery.
- Historical data comes from BirdNET-Go read-only API; MQTT optional, not required for working screens.
- Keep last-known-good render and a clear `updated at` timestamp.
- Implement timeouts, bounded retries, idempotent polling and image generation quotas.
- Store local state in an explicit persistent volume under Unraid `appdata`; backups must include approved illustrations, metadata and history.
- Never expose MQTT broker, BirdNET-Go, Home Assistant or the companion service directly to the internet as part of this build.
- Phone QR should use a stable hostname/IP reachable on home Wi-Fi, not localhost or the TRMNL cloud endpoint.
- Key error events and transitions should be logged; avoid notification spam. Consider a minimal /health endpoint and metrics once live.
- E-ink refresh cadence should respect hardware/plan limits and avoid uploads of unchanged content where possible.
- TRMNL privacy: only publish intended, non-sensitive display summary + art; don't send phone numbers/credentials.
- Document release tags and rollback before production deployment.

Initial development: no docker daemon, no LAN or API calls required. Build and approve offline outputs first.
