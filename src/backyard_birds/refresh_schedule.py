"""Optional solar device-wake schedule, separate from collection and page rotation."""

import math
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

from backyard_birds.illustrations import write_json
from backyard_birds.terminus import TerminusError

DEFAULTS = {"timezone": "America/New_York", "start_offset_minutes": -45,
            "end_offset_minutes": 120, "chorus_seconds": 90,
            "day_seconds": 300, "night_seconds": 3600, "fallback_seconds": 300}


def validate_schedule(value: object) -> dict:
    if not isinstance(value, dict) or type(value.get("enabled")) is not bool:
        raise ValueError("refresh_schedule requires an explicit enabled boolean")
    if set(value) - {"enabled", *DEFAULTS}:
        raise ValueError("Unknown refresh_schedule setting")
    result = DEFAULTS | value
    ZoneInfo(result["timezone"])
    for key in ("chorus_seconds", "day_seconds", "night_seconds", "fallback_seconds"):
        if type(result[key]) is not int or not 60 <= result[key] <= 3600:
            raise ValueError(f"Invalid refresh_schedule {key}")
    if not result["chorus_seconds"] <= result["day_seconds"] <= result["night_seconds"]:
        raise ValueError("Refresh intervals must increase from chorus to day to night")
    for key in ("start_offset_minutes", "end_offset_minutes"):
        if type(result[key]) is not int or not -120 <= result[key] <= 240:
            raise ValueError(f"Invalid refresh_schedule {key}")
    if not result["start_offset_minutes"] < result["end_offset_minutes"]:
        raise ValueError("Chorus window must have a positive duration")
    return result


def sun_day(value: object, day: date) -> dict:
    """The analytics endpoint reports minute-of-day in station-local time."""
    if (not isinstance(value, dict) or value.get("available") is not True
            or value.get("date") != day.isoformat()
            or any(type(value.get(k)) is not int for k in ("sunrise", "sunset"))
            or not 0 <= value["sunrise"] < value["sunset"] < 1440):
        raise ValueError("Unavailable or invalid BirdNET sun times")
    return {k: value[k] for k in ("date", "sunrise", "sunset", "available")}


def solar_days(origin: str, directory: Path, now: datetime, zone: ZoneInfo) -> dict:
    """Cache two dated solar days; no location leaves the private BirdNET origin."""
    path = directory / "refresh-sun.json"
    try:
        import json

        cached = json.loads(path.read_text("utf-8"))
        if cached.get("source") != origin:
            cached = {}
    except (OSError, ValueError, AttributeError):
        cached = {}
    days = {}
    with httpx.Client(trust_env=False, timeout=5, follow_redirects=False) as client:
        for offset in (0, 1):
            day = now.astimezone(zone).date() + timedelta(days=offset)
            key = day.isoformat()
            try:
                days[key] = sun_day(cached.get(key), day)
            except ValueError:
                response = client.get(origin + "/api/v2/analytics/sun", params={"date": key})
                response.raise_for_status()
                if len(response.content) > 16000:
                    raise ValueError("Sun response too large") from None
                days[key] = sun_day(response.json(), day)
    write_json(path, {"source": origin, **days})
    return days


def wake_plan(settings: dict, now: datetime, days: dict, poll_seconds: int) -> dict:
    """Cap the last long sleep before a boundary so dawn is never slept through.

    Calculate elapsed time in UTC, including across the DST-change night. Server
    updates cannot interrupt an existing device sleep; this cap protects future sleeps.
    """
    if now.tzinfo is None:
        raise ValueError("Wake schedule needs an aware clock")
    zone = ZoneInfo(settings["timezone"])
    local = now.astimezone(zone)
    transitions = []
    windows = []
    for offset in (0, 1):
        day = local.date() + timedelta(days=offset)
        sun = sun_day(days[day.isoformat()], day)
        midnight = datetime.combine(day, datetime.min.time(), zone)
        rise = midnight + timedelta(minutes=sun["sunrise"])
        start = rise + timedelta(minutes=settings["start_offset_minutes"])
        end = rise + timedelta(minutes=settings["end_offset_minutes"])
        dusk = midnight + timedelta(minutes=sun["sunset"])
        if not midnight <= start < end < dusk:
            raise ValueError("Solar times do not support the configured chorus window")
        windows.append((start.astimezone(UTC), end.astimezone(UTC), dusk.astimezone(UTC)))
        transitions.extend(windows[-1])
    instant = now.astimezone(UTC)
    start, end, dusk = windows[0]
    phase = "chorus" if start <= instant < end else "day" if end <= instant < dusk else "night"
    seconds = settings[phase + "_seconds"]
    boundary = min(t for t in transitions if t > instant)
    # Leave a collector poll plus 30 seconds for a final pre-boundary check-in.
    bridge = max(60, math.floor((boundary - instant).total_seconds()) - poll_seconds - 30)
    return {"phase": phase, "seconds": min(seconds, bridge),
            "normal_seconds": seconds, "next_boundary": boundary.isoformat(),
            "chorus_start": start.astimezone(zone).isoformat(),
            "chorus_end": end.astimezone(zone).isoformat()}


def apply_schedule(config: dict, state: dict, directory: Path, client, now: datetime) -> dict:
    """Change only the owned device's refresh rate; persist rollback before PATCH."""
    settings = config.get("refresh_schedule", {"enabled": False})
    resources = state.get("resources", {})
    if not settings["enabled"] and "previous_refresh_rate" not in resources:
        return {}
    if not resources.get("bound") or resources.get("restored"):
        return {"state": "waiting_for_device_binding"}
    device = client.device(resources["device_id"])
    if (resources.get("server") != client.origin
            or device["playlist_id"] != resources["playlist_id"]):
        raise TerminusError("Device ownership changed; wake schedule retained without mutation")
    if ("managed_refresh_rate" in resources
            and device["refresh_rate"] != resources["managed_refresh_rate"]):
        return {"state": "manual_override", "seconds": device["refresh_rate"]}
    if settings["enabled"]:
        try:
            days = solar_days(config["birdnet_url"], directory, now,
                              ZoneInfo(settings["timezone"]))
            plan = wake_plan(settings, now, days, config["poll_seconds"])
        except (httpx.HTTPError, OSError, ValueError, KeyError, TypeError):
            plan = {"phase": "fallback", "seconds": settings["fallback_seconds"]}
        target = plan["seconds"]
        resources.setdefault("previous_refresh_rate", device["refresh_rate"])
    else:
        target = resources["previous_refresh_rate"]
        plan = {"phase": "restored", "seconds": target}
    if target != device["refresh_rate"]:
        # Record the intended value before the request, allowing an ambiguous result
        # to be checked on the next poll without a blind mutation retry.
        resources["managed_refresh_rate"] = target
        write_json(directory / "terminus.json", state)
        client.request("PATCH", f"/api/devices/{device['id']}",
                       {"device": {"refresh_rate": target}})
        if client.device(device["id"])["refresh_rate"] != target:
            raise TerminusError("Terminus did not confirm scheduled refresh rate")
    resources["managed_refresh_rate"] = target
    if not settings["enabled"]:
        resources.pop("previous_refresh_rate", None)
        resources.pop("managed_refresh_rate", None)
    write_json(directory / "terminus.json", state)
    return {"state": "scheduled" if settings["enabled"] else "restored", **plan}
