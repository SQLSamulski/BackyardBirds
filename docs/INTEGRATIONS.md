# Integration inventory (provided by project owner)

All credentials and live access must be configured locally. Do not attempt to connect from Codex cloud to the private network.

| System | Known configuration | Intended use |
| --- | --- | --- |
| BirdNET-Go | `http://192.168.1.249:8180` | Read-only detection history, species, image references, and details/recordings |
| BirdNET-Go version | `20261031`, build `2026-10-31T07:34:52Z` | Verify API behavior against this deployed build |
| Existing MQTT broker | `192.168.1.197:1883` | Already connected to BirdNET-Go and Home Assistant |
| MQTT topic | `birdnet` | Optional live event wakeups later |
| HA discovery | Enabled, retained messages enabled | Keep existing sensors and source-specific isolation untouched |
| TRMNL | Seeed/TRMNL OG 7.5-inch 800x480 monochrome | E-ink presentation |
| Unraid | Existing BirdNET-Go container and Home Assistant VM | Future companion container; separate appdata |
| OpenRouter | User has an account; API key to be provided locally | One-time image transformations after license check/approval |

### BirdNET-Go API integration validation

Before implementing live integrations, inspect the installed API documentation or actual read-only responses. Do not invent endpoint names or assume sample response schemas are still valid. Confirm time semantics, pagination, image attribution, and exact detection deep-link URLs.

Never send credentials or arbitrary home audio to OpenRouter. Never modify BirdNET-Go configuration or request database access for initial integration.

### MQTT distinction

Retained current/last-detection messages cannot faithfully recreate historical analytics. API is the authoritative historical source; MQTT may later reduce latency or nudge polling. No second MQTT broker or HA automation is needed for the initial product.
