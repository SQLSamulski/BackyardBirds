"""Explicit read-only historical dawn analysis; saves aggregates, never API bodies."""

import argparse
import json
import math
from collections import defaultdict
from datetime import timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

from backyard_birds.birdnet import BirdNETClient
from backyard_birds.refresh_schedule import sun_day


def summarize(snapshot, suns: dict, timezone: str = "America/New_York") -> dict:
    """Three >=70% events in 20 minutes, on mornings with >=5 events, 04:00-noon.

    Exclude non-bird labels and owls/nightjars from the diurnal chorus estimate;
    they remain in normal display data. Omit the current incomplete local day.
    """
    zone = ZoneInfo(timezone)
    groups = defaultdict(list)
    for event in snapshot.detections:
        stamp = event.timestamp.astimezone(zone)
        if (event.confidence < .7 or event.common_name in {"Siren", "Common True Katydid"}
                or any(word in event.common_name.lower() for word in
                       ("owl", "nightjar", "nighthawk"))
                or not 4 <= stamp.hour < 12
                or stamp.date() == snapshot.as_of.astimezone(zone).date()):
            continue
        groups[stamp.date()].append(stamp)
    rows = []
    for day, stamps in sorted(groups.items()):
        stamps.sort()
        onset = next((t for i, t in enumerate(stamps[:-2])
                      if stamps[i + 2] - t <= timedelta(minutes=20)), None)
        if len(stamps) < 5 or onset is None:
            continue
        sun = sun_day(suns[day.isoformat()], day)
        minute = onset.hour * 60 + onset.minute
        rows.append({"month": day.strftime("%Y-%m"), "minute": minute,
                     "offset": minute - sun["sunrise"]})

    def percentile(values, fraction):
        return sorted(values)[math.ceil(len(values) * fraction) - 1]

    months = []
    for month in sorted({r["month"] for r in rows}):
        selected = [r for r in rows if r["month"] == month]
        months.append({"month": month, "days": len(selected),
                       "onset_p10_minute": percentile([r["minute"] for r in selected], .1),
                       "onset_median_minute": percentile([r["minute"] for r in selected], .5),
                       "offset_p10_minutes": percentile([r["offset"] for r in selected], .1)})
    offsets = [r["offset"] for r in rows]
    p10 = percentile(offsets, .1) if offsets else None
    start = min(-30, 15 * math.floor((p10 - 15) / 15)) if offsets else None
    # Sparse data is reported as insufficient; never automatically train a live schedule.
    return {"as_of": snapshot.as_of.isoformat(), "timezone": timezone,
            "retained_events": len(snapshot.detections), "qualifying_days": len(rows),
            "onset_p10_offset_minutes": p10, "months": months,
            "recommended_start_offset_minutes": start if len(rows) >= 14 else None,
            "covered_mornings": sum(v >= start for v in offsets) if offsets else 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True)
    parser.add_argument("--timezone", default="America/New_York")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = BirdNETClient(args.base_url, timezone=args.timezone, page_size=1000)
    snapshot = source.fetch_history()
    zone = ZoneInfo(args.timezone)
    dates = sorted({r.timestamp.astimezone(zone).date() for r in snapshot.detections})
    suns = {}
    with httpx.Client(trust_env=False, timeout=10, follow_redirects=False) as client:
        for day in dates:
            response = client.get(source.source + "/api/v2/analytics/sun",
                                  params={"date": day.isoformat()})
            response.raise_for_status()
            suns[day.isoformat()] = sun_day(response.json(), day)
    report = summarize(snapshot, suns, args.timezone)
    report["first_date"] = dates[0].isoformat() if dates else None
    report["last_date"] = dates[-1].isoformat() if dates else None
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
