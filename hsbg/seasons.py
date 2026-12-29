"""The season table of the player's knowledge folder (`season/seasons.md`): which period belongs to
which Battlegrounds season. hsbg ships no season dates of its own; without the table there is simply
nothing to choose.

The file is a Markdown table edited by hand (or by the hsbg-knowledge skill), so times carry notes
such as `2026-12-02 02:00 JST 頃（推定）`. Rows that cannot be read become warnings.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

SEASONS_FILE = Path("season") / "seasons.md"

_TIME_RE = re.compile(
    r"(\d{4})-(\d{1,2})-(\d{1,2})"
    r"(?:[T ]+(\d{1,2}):(\d{2})(?::\d{2})?)?"
    r"\s*(Z\b|[+-]\d{2}:?\d{2}|[A-Z]{3,4}(?![A-Za-z]))?"
)
_ZONE_HOURS = {
    "Z": 0,
    "UTC": 0,
    "GMT": 0,
    "CET": 1,
    "CEST": 2,
    "JST": 9,
    "KST": 9,
    "EST": -5,
    "EDT": -4,
    "CST": -6,
    "CDT": -5,
    "MST": -7,
    "MDT": -6,
    "PST": -8,
    "PDT": -7,
}


@dataclass(frozen=True)
class Season:
    id: str
    name: str
    start: datetime  # tz-aware, inclusive
    end: datetime | None = None  # tz-aware, exclusive; None = still running

    @property
    def last_day(self) -> date | None:
        """The last calendar day with games of a season that has an end."""
        return None if self.end is None else (self.end - timedelta(microseconds=1)).date()

    @property
    def label(self) -> str:
        return f"{self.id} {self.name}".strip()


def parse_time(text: str) -> datetime | None:
    """The first date (and time) in a table cell. Without a time: 00:00. Without a zone: this
    computer's. None when there is no date; ValueError for an impossible date or unknown zone."""
    m = _TIME_RE.search(text)
    if m is None:
        return None
    year, month, day, hour, minute, zone = m.groups()
    value = datetime(int(year), int(month), int(day), int(hour or 0), int(minute or 0))
    if zone is None:
        return value.astimezone()
    if zone[0] in "+-":
        offset = timedelta(hours=int(zone[1:3]), minutes=int(zone[-2:]))
        return value.replace(tzinfo=timezone(-offset if zone[0] == "-" else offset))
    if zone not in _ZONE_HOURS:
        raise ValueError(f"unknown time zone '{zone}'")
    return value.replace(tzinfo=timezone(timedelta(hours=_ZONE_HOURS[zone])))


def _cells(line: str) -> list[str]:
    return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def parse(text: str) -> tuple[list[Season], list[str]]:
    """(seasons by start time, warnings) from the text of seasons.md. Columns are found by their
    header (ID, 名前, 開始, 終了); other columns and tables are ignored."""
    seasons: dict[str, Season] = {}
    warnings: list[str] = []
    header: list[str] | None = None
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            header = None
            continue
        cells = _cells(line)
        if header is None:
            header = cells
            continue
        if not {"ID", "開始"} <= set(header) or all(re.fullmatch(r":?-+:?", c) for c in cells):
            continue
        row = dict(zip(header, cells, strict=False))
        season_id = row["ID"].strip("`* ")
        if not season_id:
            continue
        try:
            start = parse_time(row.get("開始", ""))
            end = parse_time(row.get("終了", ""))
        except ValueError as e:
            warnings.append(f"{season_id}: {e}")
            continue
        if start is None:
            warnings.append(f"{season_id}: 開始の日時を読めません")
        elif end is None and row.get("終了"):
            warnings.append(f"{season_id}: 終了の日時を読めません")
        elif end is not None and end <= start:
            warnings.append(f"{season_id}: 終了が開始より前です")
        elif season_id in seasons:
            warnings.append(f"{season_id}: 同じ ID の行が 2 つあります（最初の行を使います）")
        else:
            name = re.split(r"[（(]", row.get("名前", ""), maxsplit=1)[0].strip()
            seasons[season_id] = Season(season_id, name, start, end)
    ordered = sorted(seasons.values(), key=lambda s: s.start)
    # a season also ends where the next one starts (its 終了 may not be filled in yet)
    for i, following in enumerate(ordered[1:]):
        end = ordered[i].end
        if end is None or end > following.start:
            ordered[i] = replace(ordered[i], end=following.start)
    return ordered, warnings


def load(knowledge_dir: Path | None) -> tuple[list[Season], list[str]]:
    if knowledge_dir is None:
        return [], []
    path = knowledge_dir / SEASONS_FILE
    if not path.is_file():
        return [], []
    try:
        found, warnings = parse(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError) as e:
        return [], [f"{path}: {e}"]
    return found, [f"{path.name}: {w}" for w in warnings]


def current(seasons: list[Season], now: datetime | None = None) -> Season | None:
    now = now or datetime.now().astimezone()
    for s in seasons:
        if s.start <= now and (s.end is None or now < s.end):
            return s
    return None
