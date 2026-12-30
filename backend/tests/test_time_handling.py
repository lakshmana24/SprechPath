"""Tests for M35 UTC serialization, timezone streaks (incl. 23:30 boundary), and duration."""

from datetime import datetime, timedelta, timezone

from app.time_utils import (
    compute_duration_seconds,
    compute_timezone_streak,
    local_date,
    to_utc_iso,
)


def test_to_utc_iso_always_returns_z_suffix() -> None:
    naive = datetime(2026, 12, 30, 18, 0, 0)
    assert to_utc_iso(naive) == "2026-12-30T18:00:00Z"

    ist = timezone(timedelta(hours=5, minutes=30))
    aware = datetime(2026, 12, 30, 23, 30, 0, tzinfo=ist)
    assert to_utc_iso(aware) == "2026-12-30T18:00:00Z"
    assert to_utc_iso(None) is None


def test_day_boundary_asia_kolkata_23_30_local() -> None:
    # 2026-12-30 18:00 UTC == 2026-12-30 23:30 IST (Asia/Kolkata).
    # In UTC it is Dec 30; 45 minutes later (18:45 UTC) it is Dec 31 00:15 IST!
    t1 = datetime(2026, 12, 30, 18, 0, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 12, 30, 18, 45, 0, tzinfo=timezone.utc)

    assert local_date(t1, "Asia/Kolkata").isoformat() == "2026-12-30"
    assert local_date(t2, "Asia/Kolkata").isoformat() == "2026-12-31"
    # In UTC both fall on Dec 30.
    assert local_date(t2, "UTC").isoformat() == "2026-12-30"

    streak = compute_timezone_streak(
        [t1, t2], tz_name="Asia/Kolkata", now=t2
    )
    assert streak["current_streak_days"] == 2
    assert streak["active_days_last_7"] == 2
    assert streak["last_practice_date"] == "2026-12-31"
    assert len(streak["weekly_rhythm"]) == 7


def test_day_boundary_america_los_angeles_23_30_local() -> None:
    # 2026-12-31 07:30 UTC == 2026-12-30 23:30 PST (America/Los_Angeles).
    t_prev = datetime(2026, 12, 30, 7, 30, 0, tzinfo=timezone.utc)  # Dec 29 23:30 PST
    t_curr = datetime(2026, 12, 31, 7, 30, 0, tzinfo=timezone.utc)  # Dec 30 23:30 PST

    assert local_date(t_prev, "America/Los_Angeles").isoformat() == "2026-12-29"
    assert local_date(t_curr, "America/Los_Angeles").isoformat() == "2026-12-30"

    streak = compute_timezone_streak(
        [t_prev, t_curr], tz_name="America/Los_Angeles", now=t_curr
    )
    assert streak["current_streak_days"] == 2
    assert streak["active_days_last_7"] == 2
    assert streak["last_practice_date"] == "2026-12-30"


def test_server_duration_calculation() -> None:
    start = datetime(2026, 12, 30, 10, 0, 0, tzinfo=timezone.utc)
    end = datetime(2026, 12, 30, 10, 27, 15, tzinfo=timezone.utc)
    assert compute_duration_seconds(start, end) == 1635
    assert compute_duration_seconds(end, start) == 0
    assert compute_duration_seconds(start, None) is None
