# Companion scheduled refresh

The optional `refresh_schedule` configuration controls the physical OG's device wake
interval through the existing Terminus device API. Collection still polls every 60
seconds. A new detection prioritizes Latest Bird Heard on the server, but cannot wake a
sleeping device; the device retrieves it on its next check-in. This feature does not
change BirdNET-Go, MQTT, firmware, battery calibration, sleep hours or artwork jobs.

## Historical basis, November 29, 2026

The read-only retained history contains approximately 18,800 events from August 2 through
November 29, about four months rather than a full six. Analysis used complete local days,
confidence >= 70%, and diurnal birds between 04:00 and noon. Siren, katydid, owls and
nightjars were excluded only from this estimate, not from the actual displays. A morning
needed at least five qualifying events; onset meant the first three events within 20
minutes. An isolated overnight detection therefore does not trigger a long fast window.
This is a sound-activity estimate, not a claim about confirmed birds or continuous recorder uptime.

| Month | Qualifying mornings | Early onset (10th percentile) | Median onset |
| --- | ---: | --- | --- |
| August | 21 | 05:37 EDT | 06:38 EDT |
| September | 27 | 06:19 EDT | 07:06 EDT |
| October | 30 | 06:50 EDT | 07:05 EDT |
| November | 27 | 06:08 local | 06:20 local |

Across 105 mornings the 10th-percentile onset was 27 minutes before that day's sunrise.
Adding 15 minutes of margin and rounding earlier to a quarter hour yields **45 minutes
before sunrise**. This start covered 104 of the 105 measured onsets. November crosses
the daylight-saving boundary; sunrise-relative comparisons use the date's actual local
time. Missing/sparse mornings and dates outside the retained history are not invented.
There is no spring or early-summer evidence yet; reconsider the offset as history grows.

## Settings and operation

Copy `refresh_schedule` from `config/terminus.example.json` into the installed config
and set its `enabled` to `true`, then restart the existing service:

* Sunrise minus 45 minutes through sunrise plus 120 minutes: 90-second device checks.
* After that through sunset: 300 seconds.
* Sunset through the next morning window: 3,600 seconds.

Dates and sun minutes come from BirdNET's read-only `/api/v2/analytics/sun?date=YYYY-MM-DD`
on the private LAN, cached for today/tomorrow in `state/refresh-sun.json`. The configured
timezone must match the station's local timezone. No coordinates or detections are sent
to an outside sunrise service. Missing, invalid, polar or unavailable sun times use the
explicit 300-second fallback; they never silently guess seasonal times.

The last interval before each transition is capped to reach a check-in before the
boundary, allowing a collector poll plus 30 seconds of margin. A short bridging interval
(minimum 60 seconds) can appear in Terminus near a transition. Updating the server cannot
interrupt a sleep already underway, so the first activation still waits for a device
check-in. No overnight observation forces the device out of the battery-saving schedule.
Activity/Field Guide rotation and new-observation priority continue; page holds adapt to
the current device interval. Busy streams may replace intermediate observations before
the next device wake; this remains a latest-bird display, not a replay of every sound.

Only an app-bound device with its app-owned playlist can be changed. The previous fixed
interval is persisted before the first change. Stable intervals do not issue repeated
PATCHes. Setting the schedule's `enabled` false and restarting restores the old interval
if it is still app-managed. Explicit disconnect/restore also restores that interval.
An external manual rate change is respected and reported as `manual_override`, not
overwritten. An ambiguous/unconfirmed PATCH may need operator inspection; it is not
blindly retried. Pausing the worker leaves its last device interval in place. Keep the
worker running for seasonal transitions; if the host is down, the last supplied interval
remains until the device can contact it again.

Current phase/rate are included in `state/health.json` and the admin page. The installed
deployment is `/mnt/user/appdata/backyard-birds-m7-test`, project `backyard-birds-m7-test`,
service `backyard-birds`; admin is loopback port 18080. Preserve its existing data,
credentials and shared generation budget ledger. A typical November day needs roughly
220 checks rather than 960 at a fixed 90 seconds; this is an estimate of wake count,
not a promised battery lifetime.

## Reproduce the read-only analysis

```sh
python -m backyard_birds.morning_activity --base-url http://192.168.1.249:8180 --output output/morning-summary.json
```

This command validates the existing paginated history, excludes false-positive reviews,
reads historical solar dates, and writes only aggregate monthly results. It does not
change or automatically retrain the live schedule. Run `ruff check .` and `pytest -q`
for offline schedule tests, including DST, boundaries, fallback, ownership and restoration.

Protocol references: [Terminus device API](https://github.com/usetrmnl/terminus/blob/main/doc/api.adoc#devices)
and [BirdNET-Go v20261122 API](https://github.com/tphakala/birdnet-go/blob/20261122/internal/api/v2/README.md).
