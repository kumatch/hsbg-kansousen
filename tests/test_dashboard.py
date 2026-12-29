"""Dashboard tests: filter helpers, KPI parity with the static report, AppTest smoke run,
and the 500-game performance budget."""

import json
import os
import re
import shutil
import time
import uuid
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from conftest import FIXTURES
from streamlit.testing.v1 import AppTest
from typer.testing import CliRunner

from hsbg import cache, metrics, normalize, report
from hsbg.cli import app as cli_app
from hsbg.dashboard.filters import FilterState, date_range, period_text, to_log_filter
from hsbg.seasons import Season

APP = Path(__file__).resolve().parents[1] / "hsbg" / "dashboard" / "app.py"


def test_date_range_presets() -> None:
    today = date(2026, 9, 25)
    assert date_range(FilterState("All time"), today) == (None, None)
    since, until = date_range(FilterState("Today"), today)
    assert since == datetime(2026, 9, 25) and until is not None and until.date() == today
    since, until = date_range(FilterState("Last 7 days"), today)
    assert since == datetime(2026, 9, 19) and until is None
    since, until = date_range(FilterState("Custom", date(2026, 9, 1), date(2026, 9, 10)), today)
    assert since == datetime(2026, 9, 1) and until is not None and until.date() == date(2026, 9, 10)


def test_to_log_filter_carries_heroes_and_incomplete() -> None:
    f = to_log_filter(FilterState("All time", heroes=("BG36_HERO_002",), include_incomplete=True))
    assert f.heroes == {"BG36_HERO_002"} and f.include_incomplete and f.since is None


JST = timezone(timedelta(hours=9))
OLD = Season("S1", "Old", datetime(2026, 1, 1, tzinfo=JST), datetime(2026, 1, 10, 11, tzinfo=JST))


def test_last_days_of_a_finished_season_count_back_from_its_end() -> None:
    today = date(2026, 9, 25)
    assert date_range(FilterState("Last 7 days", season=OLD), today) == (datetime(2026, 1, 4), None)
    running = replace(OLD, end=None)
    since, _ = date_range(FilterState("Last 7 days", season=running), today)
    assert since == datetime(2026, 9, 19)
    # "today" is never moved
    assert date_range(FilterState("Today", season=OLD), today)[0] == datetime(2026, 9, 25)


def test_season_and_dates_are_both_applied(tables) -> None:
    def ids(state: FilterState) -> set[str]:
        return set(metrics.apply_filter(tables, to_log_filter(state)).games["game_id"])

    everything = ids(FilterState())
    new = Season("S2", "New", OLD.end)
    old_ids, new_ids = ids(FilterState(season=OLD)), ids(FilterState(season=new))
    assert old_ids and new_ids and not old_ids & new_ids and old_ids | new_ids == everything
    day = date(2026, 1, 10)
    assert ids(FilterState("Custom", day, day, season=OLD)) == old_ids
    assert ids(FilterState("Custom", date(2026, 1, 2), date(2026, 1, 9), season=OLD)) == set()


def test_season_end_is_exclusive(tables) -> None:
    first = tables.games["started_at"].min().to_pydatetime()
    before = metrics.apply_filter(tables, metrics.LogFilter(season_end=first))
    after = metrics.apply_filter(tables, metrics.LogFilter(season_start=first))
    assert before.games.empty and len(after.games) == 5


def test_period_text() -> None:
    assert period_text(FilterState()) is None
    text = period_text(FilterState("Custom", date(2026, 1, 2), date(2026, 1, 9), season=OLD))
    assert text == "S1: 2026-01-01 00:00 〜 2026-01-10 11:00 / 日付: 2026-01-02 〜 2026-01-09"


def test_app_season_select(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "season").mkdir()
    (tmp_path / "season" / "seasons.md").write_text(
        "| ID | 名前 | 開始 | 終了 |\n|---|---|---|---|\n"
        "| S1 | Old | 2026-01-01 00:00 JST | 2026-01-10 11:00 JST 頃 |\n"
        "| S2 | New | 2026-01-10 11:00 JST 頃 |  |\n"
        "| S3 | Bad | 未定 |  |\n",
        "utf-8",
    )
    monkeypatch.setenv("HSBG_LOGS", str(FIXTURES))
    monkeypatch.setenv("HSBG_KNOWLEDGE", str(tmp_path))
    at = AppTest.from_file(str(APP), default_timeout=60)
    at.run()
    assert not at.exception, [str(e) for e in at.exception]
    select = at.sidebar.selectbox(key="f_season")
    assert select.options == ["すべてのシーズン", "今シーズン（S2 New）", "S1 Old"]
    assert at.metric[0].value == "5"
    assert any("S3" in c.value for c in at.sidebar.caption)

    counts = {}
    for value in ("current", "S1"):
        at.sidebar.selectbox(key="f_season").set_value(value).run()
        assert not at.exception, [str(e) for e in at.exception]
        counts[value] = int(at.metric[0].value)
    assert counts["current"] + counts["S1"] == 5 and all(counts.values())

    # a date range inside the past season, starting from the season's own period
    at.sidebar.selectbox(key="f_preset").set_value("Custom").run()
    assert at.sidebar.date_input(key="f_from_S1").value == date(2026, 1, 1)
    assert at.sidebar.date_input(key="f_to_S1").value == date(2026, 1, 10)
    assert int(at.metric[0].value) == counts["S1"]
    at.sidebar.date_input(key="f_to_S1").set_value(date(2026, 1, 9)).run()
    assert not at.exception and not at.metric  # no games before 1/10


def test_app_tells_how_to_register_a_season(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("HSBG_LOGS", str(FIXTURES))
    monkeypatch.setenv("HSBG_KNOWLEDGE", str(tmp_path))  # no season table
    at = AppTest.from_file(str(APP), default_timeout=60)
    at.run()
    assert not at.exception, [str(e) for e in at.exception]
    assert at.sidebar.selectbox[0].label == "期間"
    assert "登録して" in at.sidebar.code[0].value

    # only a finished season: it can be chosen, and the missing current one is pointed out
    (tmp_path / "season").mkdir()
    (tmp_path / "season" / "seasons.md").write_text(
        "| ID | 名前 | 開始 | 終了 |\n|---|---|---|---|\n| S1 | Old | 2026-01-01 | 2026-01-11 |\n",
        "utf-8",
    )
    at.run()
    assert not at.exception, [str(e) for e in at.exception]
    assert at.sidebar.selectbox(key="f_season").options == ["すべてのシーズン", "S1 Old"]
    assert "切り替えて" in at.sidebar.code[0].value


def _write_season_logs(root: Path) -> None:
    """3 games with set 36, then 3 with set 37 a day later."""
    source = json.loads(sorted(FIXTURES.glob("20260110-122609_*.json"))[0].read_text("utf-8"))
    for i in range(6):
        text = re.sub(r'"BG\d+_', '"BG36_' if i < 3 else '"BG37_', json.dumps(source))
        g = json.loads(text)
        g["game"]["game_id"] = str(uuid.uuid4())
        g["game"]["started_at"] = f"2026-03-0{1 if i < 3 else 2}T1{i}:00:00+09:00"
        (root / f"{i}.json").write_text(json.dumps(g), "utf-8")


@pytest.mark.parametrize(
    ("rows", "title", "request_text"),
    [
        ("", "シーズンで絞るには", "BG37"),
        ("| S1 | 2026-01-01 JST |\n", "新しいシーズンが始まっていませんか", "切り替えて"),
        (
            "| S1 | 2026-01-01 JST |\n| S2 | 2026-03-02 14:30 JST |\n",
            "S2 の開始日時を確かめてください",
            "S2 の開始日時",
        ),
        ("| S1 | 2026-01-01 JST |\n| S2 | 2026-03-02 02:00 JST |\n", None, None),
    ],
)
def test_app_checks_the_season_table_against_the_logs(
    tmp_path: Path, monkeypatch, rows: str, title: str | None, request_text: str | None
) -> None:
    logs = tmp_path / "logs"
    logs.mkdir()
    _write_season_logs(logs)
    (tmp_path / "season").mkdir()
    (tmp_path / "season" / "seasons.md").write_text("| ID | 開始 |\n|---|---|\n" + rows, "utf-8")
    monkeypatch.setenv("HSBG_LOGS", str(logs))
    monkeypatch.setenv("HSBG_KNOWLEDGE", str(tmp_path))
    at = AppTest.from_file(str(APP), default_timeout=60)
    at.run()
    assert not at.exception, [str(e) for e in at.exception]
    assert [e.label for e in at.sidebar.expander] == ([title] if title else [])
    if request_text:
        assert request_text in at.sidebar.code[0].value
        assert "2026-03-02 13:00" in at.sidebar.code[0].value

    result = CliRunner().invoke(cli_app, ["validate", "--dir", str(logs)])
    assert result.exit_code == 0, result.output
    assert ("CHECK" in result.output) == bool(rows and title)
    assert ("hint:" in result.output) == (not rows)


def test_dashboard_kpis_equal_report_kpis(tables) -> None:
    """Same filter -> same numbers in both presentation layers (they share metrics.py)."""
    flt = to_log_filter(FilterState("All time"))
    filtered = metrics.apply_filter(tables, flt)
    html = report.build_report(filtered)
    k = metrics.kpis(filtered)
    assert f'<div class="value">{k["games"]}</div>' in html
    assert f'<div class="value">{k["avg_placement"]}</div>' in html


def test_app_smoke_run() -> None:
    os.environ["HSBG_LOGS"] = str(FIXTURES)
    at = AppTest.from_file(str(APP), default_timeout=60)
    at.run()
    assert not at.exception, [str(e) for e in at.exception]
    assert at.title[0].value == "概要"
    assert at.metric[0].label == "ゲーム数"
    assert at.metric[0].value == "5"  # incomplete excluded by default
    assert at.sidebar.selectbox[0].label == "期間"
    # include incomplete -> 6 games
    at.sidebar.checkbox[0].check().run()
    assert not at.exception
    assert at.metric[0].value == "6"


def _synthesize(root: Path, n: int) -> None:
    logs = [json.loads(p.read_text("utf-8")) for p in sorted(FIXTURES.glob("2026*.json"))]
    logs = [g for g in logs if g["status"] == "complete"]
    out = root / "2026" / "10"
    out.mkdir(parents=True)
    t0 = datetime(2026, 10, 1, 12, 0, 0)
    for i in range(n):
        g = json.loads(json.dumps(logs[i % len(logs)]))
        gid = str(uuid.uuid4())
        started = t0 + timedelta(minutes=30 * i)
        g["game"]["game_id"] = gid
        g["game"]["started_at"] = started.isoformat() + "+09:00"
        g["game"]["ended_at"] = (started + timedelta(minutes=25)).isoformat() + "+09:00"
        (out / f"{started:%Y%m%d-%H%M%S}_{gid}.json").write_text(json.dumps(g), encoding="utf-8")


@pytest.mark.slow
def test_500_games_performance_budget(tmp_path: Path) -> None:
    root = tmp_path / "logs"
    _synthesize(root, 500)
    t = time.perf_counter()
    data = cache.load_tables(root)  # 500 >= threshold -> builds the parquet cache
    first_load = time.perf_counter() - t
    assert len(data.tables.games) == 500
    assert first_load < 5.0, f"first load took {first_load:.1f}s"

    t = time.perf_counter()
    cached = cache.load_tables(root)
    cached_load = time.perf_counter() - t
    assert cached.from_cache and cached_load < 1.0

    t = time.perf_counter()
    f = metrics.apply_filter(cached.tables, to_log_filter(FilterState("Last 30 days")))
    metrics.kpis(f)
    metrics.hero_stats(f)
    metrics.combat_winrate_by_turn(f)
    metrics.health_by_turn(f)
    filter_time = time.perf_counter() - t
    assert filter_time < 1.0, f"filter + metrics took {filter_time:.2f}s"
    shutil.rmtree(root, ignore_errors=True)


def test_normalize_500_games_directly_is_fast() -> None:
    logs = [json.loads(p.read_text("utf-8")) for p in sorted(FIXTURES.glob("2026*.json"))]
    many = [json.loads(json.dumps(logs[i % len(logs)])) for i in range(500)]
    t = time.perf_counter()
    tables = normalize.normalize(many)
    assert len(tables.games) == 500
    assert time.perf_counter() - t < 5.0


_TRIBES_SCRIPT = """
import os
from pathlib import Path
from hsbg.dashboard import data
from hsbg.dashboard.filters import FilterState
from hsbg.dashboard.views import tribes
tribes.render(data.load_context(Path(os.environ["HSBG_LOGS"]), FilterState()))
"""


def test_tribes_page_renders() -> None:
    os.environ["HSBG_LOGS"] = str(FIXTURES)
    at = AppTest.from_string(_TRIBES_SCRIPT, default_timeout=60)
    at.run()
    assert not at.exception, [str(e) for e in at.exception]
    assert at.title[0].value == "種族"
    assert [s.value for s in at.subheader] == [
        "出現した種族と成績",
        "最終盤面の主軸種族と順位",
        "ゲーム内の主軸種族の推移",
        "種族の相性（戦闘）",
    ]
    assert len(at.dataframe) == 5


_GAME_DETAIL_SCRIPT = """
import os
from pathlib import Path
from hsbg.dashboard import data
from hsbg.dashboard.filters import FilterState
from hsbg.dashboard.views import game_detail
game_detail.render(data.load_context(Path(os.environ["HSBG_LOGS"]), FilterState()))
"""


def test_game_detail_select_follows_every_change() -> None:
    # regression: a keyless selectbox with a moving `index` was recreated on every other
    # rerun and silently reverted the user's choice
    os.environ["HSBG_LOGS"] = str(FIXTURES)
    at = AppTest.from_string(_GAME_DETAIL_SCRIPT, default_timeout=60)
    at.run()
    assert not at.exception, [str(e) for e in at.exception]
    assert len(at.selectbox[0].options) >= 3
    seen = []
    for pick in [1, 2, 0, 2, 1]:
        at.selectbox[0].select_index(pick).run()
        assert not at.exception, [str(e) for e in at.exception]
        assert at.selectbox[0].index == pick
        assert at.session_state["selected_game_id"] == at.selectbox[0].value
        seen.append(at.selectbox[0].value)
    assert len(set(seen)) == 3
    # a selection made on the games page (selected_game_id) is honored on the next run
    at.session_state["selected_game_id"] = seen[2]
    at.run()
    assert at.selectbox[0].value == seen[2]


def test_app_warns_about_logs_from_a_newer_plugin(tmp_path: Path) -> None:
    from hsbg import loader

    log = json.loads(sorted(FIXTURES.glob("20260110-122609_*.json"))[0].read_text("utf-8"))
    known = loader.version_tuple(loader.KNOWN_SCHEMA_VERSION)
    log["schema_version"] = f"{known[0]}.{known[1] + 1}.0"
    log["generator"]["plugin_version"] = "9.9.9"
    log["turns"][0]["future_key"] = 1
    (tmp_path / "new.json").write_text(json.dumps(log), "utf-8")
    os.environ["HSBG_LOGS"] = str(tmp_path)
    try:
        at = AppTest.from_file(str(APP), default_timeout=60)
        at.run()
        assert not at.exception, [str(e) for e in at.exception]
        assert at.metric[0].value == "1"
        assert any("新しい記録アプリ（9.9.9" in w.value for w in at.warning)
    finally:
        os.environ["HSBG_LOGS"] = str(FIXTURES)
    at = AppTest.from_file(str(APP), default_timeout=60)
    at.run()
    assert not any("新しい記録アプリ" in w.value for w in at.warning)
