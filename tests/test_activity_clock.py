"""Observation-hour chart: accurate clock grouping, full totals and readable labels."""

from dataclasses import replace
from pathlib import Path

import pytest
import zxingcpp

from backyard_birds.activity import (
    OBSERVATION_HOURS,
    clock_rows,
    observation_counts,
    render_activity,
)
from backyard_birds.fixture import load_fixture
from backyard_birds.live import to_day


def test_refresh_minutes_do_not_shift_clock_hour_counts():
    from test_birdnet import api, row

    day = to_day(api([row(1, "2026-11-07T06:59:59-05:00"),
                      row(2, "2026-11-07T07:00:00-05:00"),
                      row(3, "2026-11-07T01:30:00-05:00")],
                     as_of="2026-11-07T10:37:42-05:00")[0].fetch())
    clock = clock_rows(day)[0]
    assert clock.hourly[6] == clock.hourly[7] == clock.hourly[1] == 1
    assert sum(observation_counts(clock)) == sum(day.hourly) == 3
    assert observation_counts(clock)[0] == 1
    assert observation_counts(clock)[-1] == 0
    assert len(observation_counts(clock)) == 16
    assert day.activity_qr.endswith("/ui/dashboard")
    assert zxingcpp.read_barcode(render_activity(day).convert("L")).text == day.activity_qr


@pytest.mark.parametrize("end, stamps, expected", [
    ("2026-11-01T18:00:00Z", ["2026-11-01T01:30:00-04:00",
                              "2026-11-01T01:30:00-05:00"], {1: 2}),
    ("2026-03-08T17:00:00Z", ["2026-03-08T01:30:00-05:00",
                              "2026-03-08T03:30:00-04:00"], {1: 1, 2: 0, 3: 1}),
])
def test_clock_counts_across_dst_keep_every_event(end, stamps, expected):
    from test_birdnet import api, row

    day = to_day(api([row(i, stamp) for i, stamp in enumerate(stamps, 1)], as_of=end)[0].fetch())
    clock = clock_rows(day)[0]
    assert all(clock.hourly[h] == count for h, count in expected.items())
    assert sum(observation_counts(clock)) == sum(day.hourly) == 2
    assert observation_counts(clock)[0] == 2
    assert observation_counts(clock)[-1] == 0


def test_empty_clock_rows_and_fixture_totals():
    from test_birdnet import api

    empty = to_day(api([])[0].fetch())
    assert clock_rows(empty) == ()
    assert zxingcpp.read_barcode(render_activity(empty).convert("L"))
    day = load_fixture(Path(__file__).parents[1] / "fixtures/sample_collection.json")
    assert all(sum(observation_counts(r)) == sum(r.hourly) for r in clock_rows(day))
    assert len(OBSERVATION_HOURS) == 14


def test_activity_names_and_axis_use_same_native_size(monkeypatch):
    import backyard_birds.activity as activity

    original = activity.text_box
    sizes = {}

    def capture(draw, text, box, size=18, style="sans", **kwargs):
        sizes[text] = size
        return original(draw, text, box, size, style, **kwargs)

    monkeypatch.setattr(activity, "text_box", capture)
    day = load_fixture(Path(__file__).parents[1] / "fixtures/sample_collection.json")
    render_activity(replace(day, sample_data=True))
    assert sizes["Morning"] == sizes["Night"] == sizes["12"] == 12
    assert all(sizes[r.bird.common_name] == 12 for r in clock_rows(day))


def test_summary_columns_partition_all_24_hours_and_dividers_align():
    from backyard_birds.fixture import ActivitySpecies, Bird

    row = ActivitySpecies(Bird("Test", "Test bird"), (1,) * 24)
    assert observation_counts(row) == (6,) + (1,) * 14 + (4,)
    day = load_fixture(Path(__file__).parents[1] / "fixtures/sample_collection.json")
    image = render_activity(day)
    assert all(image.getpixel((187, y)) == image.getpixel((222, y)) == 0
               for y in range(191, 422))
