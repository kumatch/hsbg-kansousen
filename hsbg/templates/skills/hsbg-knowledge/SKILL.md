---
name: hsbg-knowledge
description: Keep the player's knowledge folder (facts about Hearthstone Battlegrounds itself — rules, the current season, every patch) up to date with the player — register the current season's start in the season table, record a patch or hotfix, switch to a new season (freeze the old season's state, then rewrite the current one), note an announced but not yet released change, fix a wrong fact, refresh the minion pool snapshot, bring a folder made by an older hsbg up to date. Use when the player brings patch notes ("パッチが来た", "これを knowledge に記録して"), asks to register a season ("今のシーズンを登録して"), says a new season started, pastes an announcement, says a recorded fact is wrong, or asks to bring the knowledge folder up to date after updating hsbg ("knowledge を新しい形に合わせて").
---

# HSBG knowledge

This skill is part of hsbg (copied into the workspace by `hsbg init` / `hsbg skills update`; edits
here are overwritten). The knowledge folder itself belongs to the player.

Run `hsbg config` from the workspace: `knowledge_dir` is the folder this skill calls `<knowledge>`.
If none is set, offer `hsbg init --knowledge .`. Read `<knowledge>\CLAUDE.md` (the player's rules
for writing it: boundaries, sources, notation) and `<knowledge>\README.md` first, and follow them
over this skill where they differ. If a file this skill names is missing (a folder made by an older
hsbg), `hsbg init .` adds it without touching the others; a folder without the season table or the
patch fields below is brought up to date first ("Bring a folder from an older hsbg up to date").

## What the analyses rely on

The analysis skill (`hsbg-analysis`) only reads this folder, and it relies on these. Keep them in
every change:

- `patches/YYYY-MM-DD_<version>.md` — one file per patch / hotfix. The analysis compares the game's
  start time with the file's `適用日時` to know which patch a game was played under. Its header also
  has `シーズン` (the season id from `season/seasons.md`) and `区切り`, how strongly the patch
  separates the games before and after it:
  - `シーズン開始` — a new season: new or removed mechanics, a new pool, rating reset. Games on the
    two sides are not compared.
  - `調整` — balance or mechanics changed inside a season (numbers, tiers, minions added / removed /
    returned, a system added or changed). Analyses split the period and re-check what it touched.
  - `バグ修正のみ` — only fixes that are not meant to change how the game plays. No split needed.
  Use the notes' own words to choose; when in doubt between `調整` and `バグ修正のみ`, choose `調整`.
- `season/current.md` — the season **now**. Header: `最終更新` (the newest patch it reflects),
  `シーズン`, `開始日 / 開始パッチ`.
- `season/seasons.md` — the season table: id, name, start (time and patch), end, main mechanics,
  archive file. The analysis finds a game's season here, and the dashboard's season filter reads the
  columns `ID`, `名前`, `開始` and `終了`: keep these headers and write times as
  `YYYY-MM-DD HH:MM JST` (notes such as `頃（推定）` may follow).
- `season/archive/<season id>.md` — the frozen state of a finished season (a copy of its last
  `current.md`). Never edited afterwards except to fix an error (a `fix:` line).
- `season/pool/` — minion pool snapshots made by `tools/pool.py` (never edited by hand).
- `確認: <build> / <patch>` on card and mechanic facts, `要再確認（<version>）` on facts a later patch
  may have changed.
- `CHANGELOG.md` — one line per change, appended at the end (format and kinds at its top). Analyses
  find what changed since they last read the folder from it, so write it even when the folder is
  in git. Never rewrite earlier lines.
- Files are never moved or renamed (analyses refer to them by path).

Nothing from the player's own games goes in (results, "this card is strong", advice): that belongs to
the analyses. Every fact has a source; a fact without one is marked `要確認`.

## Sources

Official patch notes first (the URL the player gave, or the official news page / forum thread for
that patch; fetching an official page for the patch at hand is fine, ask before searching the web for
anything else), then what the player pasted or saw in the game (`ユーザー提供 YYYY-MM-DD`), then HDT's
card data (`CardDefs`, through `tools/pool.py`), then other web pages (URL and date). When the card
data and the notes disagree, the notes win and the difference is written down. Do not write current
season facts from your own training knowledge: recent seasons are usually beyond it.

## Register a season (only its period)

The smallest useful entry: one row in `season/seasons.md`, without recording a patch or writing
`season/current.md`. It makes the dashboard's season filter work and lets analyses keep seasons
apart. Do it when the player asks ("今のシーズンを登録して"), also for a past season.

1. If the folder or `season/seasons.md` is missing, create it (`hsbg init --knowledge .` without a
   knowledge folder, else `hsbg init .`; both keep existing files). If the current season already has
   a row, show it and stop. If the latest row is an older season and `season/current.md` describes
   it, this is "Switch to a new season" instead.
2. Find the season's id (the official number), name and start (the season-start patch and when it
   went live) from an official source: the page the player gives, or Blizzard's own patch notes on
   the web. Never from memory. If you cannot find it, ask the player for the start date.
   `hsbg validate` lists where a higher card set number (`BG37_...`) first appears in the player's
   games: a new season usually starts between the last game without it and the first with it. Use
   it to check the date you found, not instead of a source. Convert the
   time to the player's time zone; a date without a time is enough (write `YYYY-MM-DD 00:00 JST` with
   `頃（時刻は要確認）`).
3. Show the player the row and the source, and write it after they agree: `終了` empty for the running
   season (for a past one, the start of the season after it), `主な仕組み` only if the source says it,
   `記録` empty until there is a `current.md` or an archive for it.
4. `CHANGELOG.md`: `season: <id> を年表に登録（<source>）（season/seasons.md）`.
5. Run `hsbg validate` again. A `CHECK` line means the table and the logs disagree: look at the start
   once more. A set can also grow in the middle of a season; when the source confirms the table,
   keep it and say so.
6. Tell the player that the season can now be chosen in the dashboard, and that pasting the patch
   notes later ("これを knowledge に記録して") adds the season's mechanics.

## Bring a folder from an older hsbg up to date

Folders made before hsbg 0.8.0 have no season table, and their patch files have no `シーズン` /
`区切り`. The analyses still work (a patch without `区切り` counts as `調整`), but then every
bug-fix-only patch splits the period, and a season switch has no row for the old season. (A folder
without `season/current.md` has nothing to bring up to date: use "Register a season".) This step
describes only the season the folder already holds, so it needs no new notes and can be done at any
time. Do it when the player asks ("knowledge を新しい形に合わせて"), and also at the start of
"Record a patch" or "Switch to a new season" when `season/seasons.md` has no row for the season in
`season/current.md` or a patch file lacks `区切り`: say that you are doing this first, then go on.

1. If `season/seasons.md` or `season/archive/` is missing, run `hsbg init .` from the workspace (it
   only adds missing files).
2. **Season table.** Add the row for the season `season/current.md` describes: its id (the official
   season number, e.g. `S14`; ask the player when the folder does not say), name, start time and
   patch (from the header of `current.md`, or the patch file with `種類: シーズン開始`), an empty
   `終了`, the main mechanics from `current.md`, and `current.md` as its record. Write the id into the
   `シーズン` line of `current.md`. Do not add rows for earlier seasons from memory; write a note
   below the table that the folder has no record of them.
3. **Patch files.** For each file in `patches/` (not `_template.md`), choose `シーズン` and `区切り`
   from the file's own contents (its change rows and sources), not from memory: the season-start
   patch → `シーズン開始`; numbers, tiers, minions in or out, or a mechanic changed → `調整`; only
   fixes → `バグ修正のみ`; when in doubt, `調整`. A file from before the season's start whose season
   the folder does not show gets `シーズン: 要確認`. Show the player the list (file, `区切り`, a
   one-line reason) and write after they agree. Add the two lines after `種類`, and change nothing
   else in those files. Add the same two lines to `patches/_template.md` (`hsbg init .` keeps the
   folder's old template), so that new patch files get them.
4. Add the `区切り` column to the table in `patches/README.md`. The explanations in the folder's own
   `README.md`, `CLAUDE.md` and `patches/README.md` belong to the player: offer to add the rules
   from "What the analyses rely on", and edit them only if the player agrees.
5. `CHANGELOG.md`, one line:
   `season: 年表に <id> の行を作り、既存のパッチ <n> 件に「シーズン」と「区切り」を付けた（<counts>）（<files>）`.

## Record a patch or hotfix

First, if `season/seasons.md` has no row for the current season or a patch file lacks `区切り`, do
"Bring a folder from an older hsbg up to date" and say so.

1. Read the notes. Find the time it went live in the player's time zone, to the minute if the notes
   or the player can tell; otherwise the date plus `要確認`. If the notes start a new season (a new
   season name or number, a rating reset), follow "Switch to a new season" instead.
2. Create `patches/<date>_<version>.md` from `patches/_template.md`: `適用日時`, `種類`, `シーズン`,
   `区切り`, sources, then the changes, one row per item, using the notes' own categories (buff /
   nerf / changed / added / removed / returned) and no judgement of your own. Names: client name +
   English name + CardID.
3. Card data: ask the player to start HDT once so it fetches new card data, check that the files in
   the CardDefs folder (`hsbg config` → carddefs_dir) are newer than the patch, then
   `python tools\pool.py snapshot` (from `<knowledge>`) and `python tools\pool.py diff --refs`.
   Compare the diff with the notes and write matches and differences in the patch file's card data
   section. If the card data is older than the patch, say so, skip the snapshot and leave a note to
   do it later.
4. Mark the hand-written facts the diff or the notes touch (`--refs` lists them: `season/current.md`,
   `basics/`) `要再確認（<version>）`; when you re-check one, update its `確認:` and remove the mark.
   Never rewrite earlier `patches/` files for a later patch.
5. Update `season/current.md` (systems, bans, the pool snapshot link) and its `最終更新`. Update the
   table in `patches/README.md`.
6. Add the `CHANGELOG.md` line: `patch: <version> を記録（<files>）`.
7. Report: the files changed, what could not be checked yet, and the facts marked for re-check.

## Switch to a new season

Do this when the season-start patch goes live, not before: the old season can still get hotfixes
until then, and its end time is the new patch's `適用日時`. Steps, in this order:

0. **Bring the folder up to date** if it is not yet (the check at the top of "Record a patch"),
   while `season/current.md` still describes the old season: the old season needs its row in the
   season table before it can be closed.
1. **Record the start patch** as in "Record a patch" steps 1–2, with `種類: シーズン開始`,
   `区切り: シーズン開始` and the new season id. Do not touch `season/current.md` yet.
2. **Freeze the old season** (skip it when there is no `season/current.md`, i.e. the old season was
   only registered in the table). Copy `season/current.md` as it is to
   `season/archive/<old season id>.md`, then add at its top: that it is frozen, the period
   (`開始` from its header, `終了` = the new patch's `適用日時`), the last patch it reflects and the
   date it was frozen. Change nothing else in the copy. `CHANGELOG.md`:
   `season: <old season id> を凍結（season/archive/<id>.md）`.
3. **Rewrite `season/current.md` for the new season** from the new notes, starting from an empty
   page, not by editing the old text. Bring over a section from the old season only when the new
   notes or the card data show it still holds, with a new `確認:`; mechanics the notes remove are not
   carried over (they stay in the archive). Say in the header what is not known yet (`要確認`).
4. **Season table.** In `season/seasons.md`, fill the old row's `終了` and archive link, and add the
   new row (id, name, start time and patch, main mechanics). Then run `hsbg validate`; for a
   `CHECK` line see "Register a season" step 5.
5. **Other files.** `basics/`: mark the assumptions and glossary entries the new season may change
   `要再確認（<version>）`, and note `<season id> まで` on terms for mechanics that left. The pool
   snapshot as in "Record a patch" step 3 (it is the new season's first snapshot). Update the table
   in `patches/README.md`.
6. `CHANGELOG.md`: `patch: <version>（シーズン開始 <new season id>）を記録（<files>）`.
7. **Tell the player what else the new season touches** (do not change these yourself):
   - the rating reset: the MMR range in `profile.md` may need a new value (`hsbg-setup`);
   - lenses whose tables or questions rely on a mechanic or minion type that left (`hsbg lens list`,
     each `lens.md`; changes go through `hsbg-lens`);
   - the next trend analysis starts from the new season's games and treats the old season's
     findings as needing re-check.

Mechanics and minion types come back in later seasons. When the new notes bring back one that an
archived season describes, read that archive as background, but write the new season's facts only
from the new sources.

## An announcement before release

Official announcements (a new season, a big patch) often come days before it goes live. Do not put
them in `season/current.md` (it is "now") or `patches/`. Write them to `season/upcoming.md`
(create it), with the source, the announced date and a first line saying it is not live yet, and
add a `docs:` line to `CHANGELOG.md`. When the patch goes live, record it from the final notes (they
often differ from the announcement), then delete `season/upcoming.md` and say so in the patch's
`CHANGELOG.md` line.

## Fix a wrong fact

Correct it where it is wrong (in `patches/`, `season/archive/` or elsewhere), then add a separate
`CHANGELOG.md` line `fix: <what was wrong, what it is now>（<files>）`, never folded into another
change: analyses read `fix:` lines to revisit their earlier conclusions.

## Rules

- Write in the language and notation the folder already uses (`<knowledge>\CLAUDE.md`). Times carry
  the time zone.
- List the files you changed at the end. If the workspace is a git repository (the player's
  choice), suggest one commit per `CHANGELOG.md` line with the same message, and commit only when the
  player asks. Do not bring up git otherwise.
