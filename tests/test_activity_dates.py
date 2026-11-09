"""Rolling clock-hour cells show their calendar date instead of suggesting future data."""

from dataclasses import replace
from datetime import datetime
from pathlib import Path

import pytest
import zxingcpp

from backyard_birds.activity import date_band_labels, render_activity
from backyard_birds.fixture import load_fixture


def day_at(stamp):
    return replace(load_fixture(Path(__file__).parents[1] / "fixtures/sample_collection.json"),
                   as_of=datetime.fromisoformat(stamp))


def test_morning_window_labels_later_hours_yesterday_and_cutoff_shared():
    labels = date_band_labels(day_at("2026-11-09T14:33:26+00:00"))  # 9:33 AM EST.
    assert labels[:4] == ("Today",) * 4  # Morning, 6, 7, 8 AM.
    assert labels[4] == "*"  # 9 AM contains portions of both dates.
    assert labels[5:] == ("Yesterday",) * 11  # 10 AM onward, including Night.


def test_exact_hour_cutoff_is_yesterday_not_mixed_or_future():
    labels = date_band_labels(day_at("2026-11-09T14:00:00+00:00"))
    assert labels[:4] == ("Today",) * 4
    assert labels[4:] == ("Yesterday",) * 12


@pytest.mark.parametrize("stamp,index", [("2026-11-09T08:15:00+00:00", 0),
                                        ("2026-11-10T02:15:00+00:00", 15)])
def test_overnight_summary_may_itself_contain_both_dates(stamp, index):
    assert date_band_labels(day_at(stamp))[index] == "*"


def test_dst_gap_can_remove_an_hour_without_labeling_it_today():
    labels = date_band_labels(day_at("2026-03-08T08:00:00+00:00"))  # 4 AM after spring jump.
    assert labels[0] == "*"  # Morning has March 7 and March 8.
    assert labels[1:] == ("Yesterday",) * 15


def test_fall_back_window_has_an_uncovered_clock_hour():
    labels = date_band_labels(day_at("2026-11-01T17:00:00+00:00"))  # Noon after fall-back.
    assert labels[7] == "—"  # Noon absent: window starts at yesterday's 1 PM.
    assert labels[6] == "Today" and labels[8] == "Yesterday"


def test_three_calendar_dates_across_spring_midnight_are_not_mislabeled():
    labels = date_band_labels(day_at("2026-03-09T04:15:00+00:00"))
    assert labels[0] == labels[-1] == "*"  # Morning Sun/Mon; Night Sat/Sun.
    assert labels[1:-1] == ("Yesterday",) * 14


def test_without_timestamps_no_today_claim_is_invented():
    day = replace(day_at("2026-11-09T14:00:00+00:00"), as_of=None)
    assert date_band_labels(day) == ("Sample",) * 16


def test_evening_narrow_yesterday_band_remains_readable(monkeypatch):
    import backyard_birds.activity as activity

    original = activity.text_box
    seen = {}

    def capture(draw, text, *args, **kwargs):
        displayed = original(draw, text, *args, **kwargs)
        assert all("…" not in line for line in displayed)
        seen[text] = displayed
        return displayed

    monkeypatch.setattr(activity, "text_box", capture)
    # 7:33 PM: the lone Night summary is yesterday; it needs the narrow abbreviation.
    image = render_activity(day_at("2026-11-10T00:33:00+00:00"))
    assert "Yest." in seen and "Today" in seen
    assert zxingcpp.read_barcode(image.convert("L"))
