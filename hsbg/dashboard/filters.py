"""Sidebar filter state -> metrics.LogFilter. Pure functions (testable without Streamlit)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from .. import metrics
from ..seasons import Season

PRESETS = ("Today", "Last 7 days", "Last 30 days", "All time", "Custom")


@dataclass(frozen=True)
class FilterState:
    preset: str = "All time"
    custom_from: date | None = None
    custom_to: date | None = None
    heroes: tuple[str, ...] = ()
    include_incomplete: bool = False
    season: Season | None = None  # None = every season; combined with the preset


def date_range(
    state: FilterState, today: date | None = None
) -> tuple[datetime | None, datetime | None]:
    """The days chosen by the preset. In a finished season "last N days" counts back from the
    season's last day (from today it would always be empty). "Today" stays today."""
    today = today or date.today()
    last = state.season.last_day if state.season else None
    latest = min(today, last) if last else today
    if state.preset == "Today":
        return datetime.combine(today, time.min), datetime.combine(today, time.max)
    if state.preset == "Last 7 days":
        return datetime.combine(latest - timedelta(days=6), time.min), None
    if state.preset == "Last 30 days":
        return datetime.combine(latest - timedelta(days=29), time.min), None
    if state.preset == "Custom":
        since = datetime.combine(state.custom_from, time.min) if state.custom_from else None
        until = datetime.combine(state.custom_to, time.max) if state.custom_to else None
        return since, until
    return None, None


def to_log_filter(state: FilterState, today: date | None = None) -> metrics.LogFilter:
    since, until = date_range(state, today)
    return metrics.LogFilter(
        since=since,
        until=until,
        heroes=set(state.heroes),
        include_incomplete=state.include_incomplete,
        season_start=state.season.start if state.season else None,
        season_end=state.season.end if state.season else None,
    )


def period_text(state: FilterState, today: date | None = None) -> str | None:
    """The period in effect, for the sidebar. None when nothing limits it."""
    parts = []
    if state.season:
        end = f"{state.season.end:%Y-%m-%d %H:%M}" if state.season.end else ""
        parts.append(f"{state.season.id}: {state.season.start:%Y-%m-%d %H:%M} 〜 {end}".rstrip())
    since, until = date_range(state, today)
    if since or until:
        days = " 〜 ".join(f"{d:%Y-%m-%d}" if d else "" for d in (since, until))
        parts.append(f"日付: {days}".rstrip())
    return " / ".join(parts) or None
