"""The season table of the knowledge folder (hsbg/seasons.py)."""

from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from hsbg import config, seasons

JST = timezone(timedelta(hours=9))
HEAD = "| ID | 名前 | 開始 | 開始パッチ | 終了 |\n|---|---|---|---|---|\n"


def test_parse_time_forms() -> None:
    at = datetime(2026, 12, 2, 2, 0, tzinfo=JST)
    assert seasons.parse_time("2026-12-02 02:00 JST 頃（37.2 の適用。推定）") == at
    assert seasons.parse_time("**2026-12-02 02:00 JST**") == at
    assert seasons.parse_time("2026-12-01T17:00Z") == at
    assert seasons.parse_time("2026-12-01 09:00 -08:00") == at
    assert seasons.parse_time("2026-12-01 09:00 PST") == at
    assert seasons.parse_time("2026-12-02") == datetime(2026, 12, 2).astimezone()
    assert seasons.parse_time("未定") is None
    with pytest.raises(ValueError):
        seasons.parse_time("2026-12-02 02:00 XYZ")


def test_parse_sorts_and_closes_a_season_where_the_next_one_starts() -> None:
    found, warnings = seasons.parse(
        "# 年表\n\n" + HEAD + "| S2 | Two（`X_*`） | 2026-05-01 02:00 JST | 2.0 |  |\n"
        "| S1 | One | 2026-01-01 02:00 JST | 1.0 |  |\n\nメモ\n"
    )
    assert not warnings
    assert [(s.id, s.name) for s in found] == [("S1", "One"), ("S2", "Two")]
    assert found[0].end == found[1].start and found[1].end is None
    assert found[0].last_day == date(2026, 5, 1)
    assert seasons.current(found, datetime(2026, 4, 30, tzinfo=UTC)) == found[0]
    assert seasons.current(found, found[1].start) == found[1]
    assert seasons.current(found, datetime(2025, 1, 1, tzinfo=UTC)) is None


def test_bad_rows_become_warnings() -> None:
    found, warnings = seasons.parse(
        HEAD + "| S1 | ok | 2026-01-01 JST | | 2026-02-01 JST |\n"
        "| S1 | again | 2026-03-01 JST | |  |\n"
        "| S2 | no start | 未定 | |  |\n"
        "| S3 | bad date | 2026-13-01 | |  |\n"
        "| S4 | reversed | 2026-05-01 | | 2026-04-01 |\n"
        "| S5 | bad end | 2026-05-01 | | 未定 |\n"
        "| S6 |\n"
    )
    assert [s.name for s in found] == ["ok"]
    assert len(warnings) == 6


def test_load_without_a_table(tmp_path: Path) -> None:
    assert seasons.load(None) == ([], [])
    assert seasons.load(tmp_path) == ([], [])
    # the skeleton of `hsbg init` has the table without rows
    assert seasons.load(config.TEMPLATE_DIR / "knowledge") == ([], [])
