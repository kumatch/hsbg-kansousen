---
name: hsbg-knowledge
description: Keep the player's knowledge folder (facts about Hearthstone Battlegrounds itself — rules, the current season, every patch) up to date with the player — record a patch or hotfix, switch to a new season (freeze the old season's state, then rewrite the current one), note an announced but not yet released change, fix a wrong fact, refresh the minion pool snapshot. Use when the player brings patch notes ("パッチが来た", "これを knowledge に記録して"), says a new season started, pastes an announcement, or says a recorded fact is wrong.
---

# HSBG knowledge

This skill is part of hsbg (copied into the workspace by `hsbg init` / `hsbg skills update`; edits
here are overwritten). The knowledge folder itself belongs to the player.

Run `hsbg config` from the workspace: `knowledge_dir` is the folder this skill calls `<knowledge>`.
If none is set, offer `hsbg init --knowledge .`. Read `<knowledge>\CLAUDE.md` (the player's rules
for writing it: boundaries, sources, notation) and `<knowledge>\README.md` first, and follow them
over this skill where they differ. If a file this skill names is missing (a folder made by an older
hsbg), `hsbg init .` adds it without touching the others.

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
  archive file. The analysis finds a game's season here.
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

## Record a patch or hotfix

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

1. **Record the start patch** as in "Record a patch" steps 1–2, with `種類: シーズン開始`,
   `区切り: シーズン開始` and the new season id. Do not touch `season/current.md` yet.
2. **Freeze the old season.** Copy `season/current.md` as it is to
   `season/archive/<old season id>.md`, then add at its top: that it is frozen, the period
   (`開始` from its header, `終了` = the new patch's `適用日時`), the last patch it reflects and the
   date it was frozen. Change nothing else in the copy. `CHANGELOG.md`:
   `season: <old season id> を凍結（season/archive/<id>.md）`.
3. **Rewrite `season/current.md` for the new season** from the new notes, starting from an empty
   page, not by editing the old text. Bring over a section from the old season only when the new
   notes or the card data show it still holds, with a new `確認:`; mechanics the notes remove are not
   carried over (they stay in the archive). Say in the header what is not known yet (`要確認`).
4. **Season table.** In `season/seasons.md`, fill the old row's `終了` and archive link, and add the
   new row (id, name, start time and patch, main mechanics).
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
