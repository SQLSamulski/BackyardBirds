"""Reader-facing dates and twelve-hour times, independent of machine timestamps."""

from datetime import date, datetime


def clock_time(value: datetime, *, minutes: bool = True) -> str:
    hour = value.hour % 12 or 12
    suffix = "AM" if value.hour < 12 else "PM"
    return f"{hour}:{value.minute:02d} {suffix}" if minutes else f"{hour} {suffix}"


def field_date(value: date, *, year: bool = True) -> str:
    return f"{value:%b} {value.day}" + (f", {value.year}" if year else "")


def field_stamp(value: datetime) -> str:
    return f"{field_date(value, year=False)}, {clock_time(value)} {value:%Z}"
