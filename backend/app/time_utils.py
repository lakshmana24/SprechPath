"""UTC ISO-8601 serialization and timezone-aware streak/activity calculations."""

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def ensure_utc(dt: datetime) -> datetime:
    """Attach UTC tzinfo to naive datetimes or convert aware ones to UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def to_utc_iso(dt: datetime | None) -> str | None:
    """Serialize a datetime as ISO 8601 UTC ending with 'Z'."""
    if dt is None:
        return None
    utc_dt = ensure_utc(dt)
    return utc_dt.isoformat().replace("+00:00", "Z")


def safe_zoneinfo(tz_name: str | None) -> ZoneInfo | timezone:
    """Resolve an IANA timezone name, falling back to fixed offsets/UTC if unavailable."""
    clean = (tz_name or "UTC").strip() or "UTC"
    if clean.upper() == "UTC":
        return timezone.utc
    try:
        return ZoneInfo(clean)
    except ZoneInfoNotFoundError:
        # Windows environments without tzdata fall back cleanly to common fixed offsets.
        fallback_offsets = {
            "Asia/Kolkata": timezone(timedelta(hours=5, minutes=30)),
            "Asia/Calcutta": timezone(timedelta(hours=5, minutes=30)),
            "America/Los_Angeles": timezone(timedelta(hours=-8)),
            "America/New_York": timezone(timedelta(hours=-5)),
            "Europe/Berlin": timezone(timedelta(hours=1)),
            "Europe/London": timezone.utc,
        }
        return fallback_offsets.get(clean, timezone.utc)


def local_date(dt: datetime, tz_name: str | None) -> date:
    """Convert a stored UTC datetime into the user's local calendar date."""
    return ensure_utc(dt).astimezone(safe_zoneinfo(tz_name)).date()


def compute_timezone_streak(
    timestamps: list[datetime],
    *,
    tz_name: str | None = "UTC",
    now: datetime | None = None,
) -> dict[str, object]:
    """Compute streak, active days in last 7, and 7-day weekly rhythm in the user's timezone."""
    tz = safe_zoneinfo(tz_name)
    ref_now = ensure_utc(now) if now is not None else datetime.now(timezone.utc)
    today = ref_now.astimezone(tz).date()

    local_dates = sorted({ensure_utc(ts).astimezone(tz).date() for ts in timestamps})
    week_days = [today - timedelta(days=offset) for offset in range(6, -1, -1)]
    date_set = set(local_dates)
    weekly_rhythm = [
        {"date": d.isoformat(), "active": d in date_set} for d in week_days
    ]
    active_last_7 = sum(1 for item in weekly_rhythm if item["active"])

    streak = 0
    cursor = (
        today
        if today in date_set
        else (today - timedelta(days=1) if (today - timedelta(days=1)) in date_set else None)
    )
    while cursor is not None and cursor in date_set:
        streak += 1
        cursor -= timedelta(days=1)

    return {
        "active_days_last_7": active_last_7,
        "current_streak_days": streak,
        "last_practice_date": local_dates[-1].isoformat() if local_dates else None,
        "weekly_rhythm": weekly_rhythm,
        "timezone": (tz_name or "UTC").strip() or "UTC",
    }


def compute_duration_seconds(
    started_at: datetime | None,
    finished_at: datetime | None,
) -> int | None:
    """Compute non-negative server-side duration in whole seconds."""
    if started_at is None or finished_at is None:
        return None
    secs = (ensure_utc(finished_at) - ensure_utc(started_at)).total_seconds()
    return max(0, int(round(secs)))
