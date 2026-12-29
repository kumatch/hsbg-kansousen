"""Streamlit entry point. Run via `hsbg serve` (or `streamlit run hsbg/dashboard/app.py`)."""

from __future__ import annotations

import os
from datetime import date, datetime
from pathlib import Path

import streamlit as st

from hsbg import cards, config, loader, metrics, seasons
from hsbg.dashboard import data
from hsbg.dashboard.filters import PRESETS, FilterState, period_text
from hsbg.dashboard.views import (
    game_detail,
    games,
    heroes,
    my_lenses,
    opponents,
    overview,
    trends,
    tribes,
)

PRESET_LABELS = {
    "Today": "今日",
    "Last 7 days": "直近 7 日",
    "Last 30 days": "直近 30 日",
    "All time": "全期間",
    "Custom": "日付の範囲を指定",
}
# values of the season select besides season ids ("current" moves on when a new season starts)
ALL_SEASONS, CURRENT_SEASON = "all", "current"
# requests for Claude Code (the hsbg-knowledge skill); hsbg itself has no season dates
REGISTER_SEASON = "今の BG のシーズンを knowledge の年表（season/seasons.md）に登録して"
SWITCH_SEASON = "BG の新しいシーズンが始まった。knowledge を切り替えて"


def _seen(change: seasons.SetChange) -> str:
    return (
        f"新しいカードセット（BG{change.number}）が最初に出たのは {change.first:%Y-%m-%d %H:%M} の"
        f"ゲーム、その前のゲームは {change.before:%Y-%m-%d %H:%M}"
    )


def _season_check(mismatch: seasons.Mismatch) -> None:
    """A quiet note: the logs suggest the season table is behind or off. Games are not moved."""
    season, seen = mismatch.season, _seen(mismatch.change)
    if mismatch.kind == "missing":
        title = "新しいシーズンが始まっていませんか"
        text = f"{seen}ですが、年表には {season.id} より後のシーズンがありません。"
        request = f"{SWITCH_SEASON}。{seen}"
    else:
        title = f"{season.id} の開始日時を確かめてください"
        text = (
            f"{seen}ですが、年表の {season.id} の開始は {season.start:%Y-%m-%d %H:%M} です。"
            f"間の {mismatch.games} ゲームが違うシーズンに入っているかもしれません。"
        )
        request = (
            f"knowledge の年表（season/seasons.md）の {season.id} の開始日時を確かめて、"
            f"違っていれば直して。{seen}"
        )
    with st.expander(title):
        st.caption(text + "ワークスペースの Claude Code に、次のように頼めます。")
        st.code(request, language=None, wrap_lines=True)


def _root() -> Path:
    return Path(os.environ.get("HSBG_LOGS") or loader.default_log_dir())


def _season_select(
    table: list[seasons.Season], card_sets: list[tuple[datetime, int]]
) -> seasons.Season | None:
    now = datetime.now().astimezone()
    started = [s for s in reversed(table) if s.start <= now]
    if not started:
        with st.expander("シーズンで絞るには"):
            st.caption(
                "知識庫の年表にシーズンの開始日時を登録すると、ここで選べるようになります。"
                "ワークスペースで Claude Code を開いて、次のように頼んでください。"
            )
            changes = seasons.set_changes(card_sets)
            hint = f"。{_seen(changes[-1])}" if changes else ""
            st.code(REGISTER_SEASON + hint, language=None, wrap_lines=True)
        return None
    choices: dict[str, seasons.Season | None] = {ALL_SEASONS: None}
    labels = {ALL_SEASONS: "すべてのシーズン"}
    current = seasons.current(table, now)
    if current:
        choices[CURRENT_SEASON] = current
        labels[CURRENT_SEASON] = f"今シーズン（{current.label}）"
    for s in started:
        if s != current:
            choices[s.id] = s
            labels[s.id] = s.label
    if st.session_state.get("f_season") not in choices:  # the table was edited meanwhile
        st.session_state.pop("f_season", None)
    picked = st.selectbox(
        "シーズン",
        list(choices),
        format_func=lambda k: labels.get(k, k),
        key="f_season",
        help="知識庫の年表（season/seasons.md）から読みます。新しいシーズンが始まったら、"
        f"ワークスペースの Claude Code に「{SWITCH_SEASON}」と頼んでください。",
    )
    mismatches = seasons.check(table, card_sets)
    for m in mismatches:
        _season_check(m)
    if current is None and not any(m.kind == "missing" for m in mismatches):
        with st.expander("今のシーズンが年表にありません"):
            st.caption("ワークスペースで Claude Code を開いて、次のように頼んでください。")
            st.code(SWITCH_SEASON, language=None, wrap_lines=True)
    return choices[picked]


def _sidebar(
    hero_options: dict[str, str],
    season_table: list[seasons.Season],
    card_sets: list[tuple[datetime, int]],
) -> FilterState:
    with st.sidebar:
        st.markdown("### フィルタ")
        season = _season_select(season_table, card_sets)
        preset = st.selectbox(
            "期間",
            PRESETS,
            index=PRESETS.index("All time"),
            format_func=lambda p: PRESET_LABELS.get(p, p),
            key="f_preset",
            help="シーズンを選んでいるときは、その中をさらに絞ります。"
            "終わったシーズンの「直近 N 日」は、シーズン最後の N 日です。",
        )
        custom_from = custom_to = None
        if preset == "Custom":
            today = date.today()
            first, last = today.replace(day=1), today
            if season:
                first, last = season.start.date(), min(season.last_day or today, today)
            # one pair of inputs per season, so that each starts from the season's own period
            suffix = f"_{season.id}" if season else ""
            c1, c2 = st.columns(2)
            custom_from = c1.date_input("開始日", value=first, key=f"f_from{suffix}")
            custom_to = c2.date_input("終了日", value=last, key=f"f_to{suffix}")
            if custom_from and custom_to and custom_from > custom_to:
                st.warning("開始日が終了日より後です。")
        heroes = st.multiselect(
            "ヒーロー",
            options=list(hero_options),
            format_func=lambda k: hero_options[k],
            placeholder="すべて",
            key="f_heroes",
        )
        include_incomplete = st.checkbox("未完了のゲームを含める", value=False, key="f_incomplete")
        st.divider()
        if st.button("ログを再読み込み", width="stretch"):
            data.refresh()
            data.load_game.clear()
            st.rerun()
        # st.caption(f"フォルダ: {root}")
    return FilterState(preset, custom_from, custom_to, tuple(heroes), include_incomplete, season)


def main() -> None:
    st.set_page_config(page_title="HSBG ダッシュボード", page_icon="🃏", layout="wide")
    root = _root()

    # first pass with an empty filter just to know the hero list, then the real one
    base = data.load_context(root, FilterState())
    all_games = base.tables.games
    hero_options = (
        all_games.dropna(subset=["hero_base_card_id"])
        .groupby("hero_base_card_id")["hero_name"]
        .first()
        .sort_values()
        .to_dict()
    )
    season_table, season_warnings = seasons.load(config.load().knowledge_dir)
    state = _sidebar(hero_options, season_table, metrics.card_sets(base.tables))
    ctx = data.load_context(root, state)
    st.session_state["ctx"] = ctx

    with st.sidebar:
        period = period_text(state)
        if period:
            st.caption(period)
        st.caption(
            f"{len(ctx.filtered.games)} / {len(ctx.tables.games)} ゲームを表示"
            + ("（parquet キャッシュ）" if ctx.from_cache else "")
        )
        if ctx.warnings:
            with st.expander(f"読めなかったログ: {len(ctx.warnings)} 件"):
                for w in ctx.warnings:
                    st.caption(w)
        if season_warnings:
            with st.expander(f"読めなかったシーズンの行: {len(season_warnings)} 件"):
                for w in season_warnings:
                    st.caption(w)
        names = cards.default()
        if not names.available:
            st.caption("カード名: 英語（HDT の CardDefs が見つかりません）")

    pages = {
        "overview": st.Page(
            lambda: overview.render(ctx), title="概要", url_path="overview", default=True
        ),
        "heroes": st.Page(lambda: heroes.render(ctx), title="ヒーロー", url_path="heroes"),
        "tribes": st.Page(lambda: tribes.render(ctx), title="種族", url_path="tribes"),
        "trends": st.Page(lambda: trends.render(ctx), title="プレイ傾向", url_path="trends"),
        "lenses": st.Page(
            lambda: my_lenses.render(ctx, config.load().lenses_dir),
            title="マイ分析",
            url_path="lenses",
        ),
        "opponents": st.Page(lambda: opponents.render(ctx), title="対戦相手", url_path="opponents"),
        "games": st.Page(lambda: games.render(ctx), title="ゲーム一覧", url_path="games"),
        "detail": st.Page(lambda: game_detail.render(ctx), title="ゲーム詳細", url_path="game"),
    }
    st.session_state["pages"] = pages
    nav = st.navigation(list(pages.values()))
    newer = _newer_than_hsbg(ctx.tables.games)
    if newer:
        st.warning(newer)
    nav.run()


def _newer_than_hsbg(games) -> str | None:  # noqa: ANN001 (pd.DataFrame)
    """Logs written by a newer recorder than this hsbg knows (loader.is_newer_than_known)."""
    if games.empty or "schema_version" not in games:
        return None
    newer = games[games["schema_version"].map(loader.is_newer_than_known)]
    if newer.empty:
        return None
    top = max(newer.itertuples(), key=lambda r: loader.version_tuple(r.schema_version))
    return (
        f"{len(newer)} 件のログは、この hsbg より新しい記録アプリ（{top.plugin_version or '?'}、"
        f"schema {top.schema_version}）で書かれています。読み込みはしますが、この hsbg の知らない"
        f"新しい項目（schema {loader.KNOWN_SCHEMA_VERSION} より後）は表示・分析に使われません。"
        "`uv tool upgrade hsbg` で更新し、"
        "ワークスペースで `hsbg skills update` を実行してください。"
    )


main()
