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


# ---------------------------------------------------------------- check against the logs
#
# Card ids carry the number of the set they came with (`BG36_...`), and a new season brings cards of
# a higher one. So a rise in the newest number seen per game shows about when a season started. Only
# the rise is used: which number belongs to which season is not written down anywhere in hsbg. It is
# a hint about the table, never a reason to move games to another season.


@dataclass(frozen=True)
class SetChange:
    number: int  # the new, higher card set number
    before: datetime  # start of the last game without it
    first: datetime  # start of the first game with it


@dataclass(frozen=True)
class Mismatch:
    """`missing`: a new set appeared in the newest season of the table (a new season not registered
    yet?). `early` / `late`: `season` starts before / after the change it seems to belong to, and
    `games` games lie between the two."""

    kind: str
    season: Season
    change: SetChange
    games: int = 0


def set_changes(games: list[tuple[datetime, int]]) -> list[SetChange]:
    """Where the newest card set number rises, from (start, number) of each complete game. A rise
    counts once two games in a row have it."""
    ordered = sorted((t if t.tzinfo else t.astimezone(), n) for t, n in games)
    changes: list[SetChange] = []
    if not ordered:
        return changes
    top = ordered[0][1]
    for (before, _), (first, number), (_, following) in zip(
        ordered, ordered[1:], ordered[2:], strict=False
    ):
        if min(number, following) > top:
            top = min(number, following)
            changes.append(SetChange(top, before, first))
    return changes


def check(seasons: list[Season], games: list[tuple[datetime, int]]) -> list[Mismatch]:
    """Where the season table and the card sets in the logs disagree."""
    if not seasons or not games:
        return []
    times = sorted(t if t.tzinfo else t.astimezone() for t, _ in games)
    changes = set_changes(games)

    def fits(season: Season, change: SetChange) -> bool:
        return change.before < season.start <= change.first

    # season starts the logs say nothing against: at a change, or before the first game
    settled = {s.id for s in seasons if s.start <= times[0] or any(fits(s, c) for c in changes)}
    found: list[Mismatch] = []
    for change in changes:
        if any(fits(s, change) for s in seasons):
            continue
        earlier = [s for s in seasons if s.start <= change.before]
        later = [s for s in seasons if s.start > change.first]
        options = []
        if earlier and earlier[-1].id not in settled:
            between = sum(earlier[-1].start <= t <= change.before for t in times)
            options.append(Mismatch("early", earlier[-1], change, between))
        if later and later[0].id not in settled:
            between = sum(change.first <= t < later[0].start for t in times)
            options.append(Mismatch("late", later[0], change, between))
        if options:
            best = min(options, key=lambda m: m.games)
            settled.add(best.season.id)
            found.append(best)
        elif earlier and not later:
            found.append(Mismatch("missing", earlier[-1], change))
    return found
