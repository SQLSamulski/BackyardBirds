from dataclasses import replace
from datetime import UTC, datetime, timedelta

from backyard_birds.birdnet import Detection, Snapshot
from backyard_birds.morning_activity import summarize


def test_morning_analysis_ignores_night_outliers_and_incomplete_day():
    rows, suns = [], {}
    for day in range(1, 16):
        date = datetime(2026, 11, day, 11, 30, tzinfo=UTC)  # 06:30 EST after Nov 1 change.
        suns[date.date().isoformat()] = {"available": True, "date": date.date().isoformat(),
                                       "sunrise": 420, "sunset": 1020}
        for n in range(5):
            rows.append(Detection(len(rows) + 1, date + timedelta(minutes=n),
                                  "Carolina Wren", "Thryothorus ludovicianus", .9))
        rows.append(replace(rows[-1], id=len(rows) + 1,
                            timestamp=date.replace(hour=9), common_name="Barred Owl"))
    snapshot = Snapshot("http://example.invalid", "http://example.invalid",
                        datetime(2026, 11, 15, 20, tzinfo=UTC),
                        datetime(2026, 11, 15, 20, tzinfo=UTC), "20261122", tuple(rows))
    result = summarize(snapshot, suns)
    assert result["qualifying_days"] == 14
    assert result["recommended_start_offset_minutes"] == -45
    assert result["covered_mornings"] == 14
    assert summarize(replace(snapshot, detections=()), {})["qualifying_days"] == 0
    assert summarize(replace(snapshot, detections=tuple(rows[:5])), suns)[
        "recommended_start_offset_minutes"] is None
