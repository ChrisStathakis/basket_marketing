# M8 Review - Final QA, 90-Idea Audit and Windows Packaging (Phases 14-15)

Status: **M8 complete; awaiting final user review.**
Date: 2026-12-15 (Europe/Athens)
Baseline: M7 at commit `e6f9c95`. M8 is a local commit on top of that baseline; nothing was pushed, published, deployed or sent to any external backend.
Scope: Phase 14 independent metric/90-idea audit, browser/ZIP QA and fixes; Phase 15 Windows `install_studio.bat` / `start_studio.bat`, documentation refresh and this final M1-M8 acceptance review.
Hard stop: **M8 is the final milestone. No new milestone or external action was started.**

## Result in one line

M8 closes the M4.1 data gaps with bounded cached source ingestion, independently re-audits all **90/90 canonical ideas** (60 Wednesday / 30 Sunday) as **available full and rendered at 1080x1350**, verifies **20/20 chart families**, fixes the visual/copy/overtime/transfer defects found, completes full fresh-session browser QA plus **18/18 validation ZIPs / 75 slides** and **12/12 mobile routes**, adds verified Windows install/start launchers with safe backup and readiness checks, and refreshes the full documentation set. The workspace is **ready for final M1-M8 user acceptance**, with no Critical, High or Medium outstanding issues; low-severity boundaries are listed below.

## Final M1-M8 acceptance matrix

| Milestone | Scope delivered | Independent / regression evidence | Status |
|---|---|---|---|
| **M1 - Phases 0-2** | Local workspace/archive/backup, legacy library preservation, read-only data source normalization, snapshot validation and prototype exports | `verify_workspace` passes (archive/DB integrity; only pre-existing R14 legacy gaps); `test_archive` 1, `test_legacy` 7, `test_metrics` 4, `test_quality` 4, `test_sync_fallback` 1, `test_m21_logic` 5; 14/14 acceptance recorded | Complete; preserved |
| **M2.2 - Visual polish** | Approved six-workflow visual system (Wednesday Stat Drop / Sunday Matchup Watch), typography, palettes and phone review | `docs/M2_VISUAL_REVIEW.md` (12/12); M2.2/M3 exports and projects 2-7 preserved | Approved by user; preserved |
| **M3 - Phase 4A MVP** | Six editable snapshot-bound workflows, save/reopen, live preview, PNG/phone/HTML export and deterministic captions | `test_m3.py` 16 passed; projects 2-7 intact; `/legacy/` unchanged | Complete and approved; regression pass |
| **M4 - Phases 4B-6** | 90-idea registry, 20-family chart engine, evidence-based discovery, library search/filters/favorites/duplication, preview/create integration | `docs/M4_REVIEW.md`; historical 90-row registry, chart engine, discovery and project integration; `test_m4.py` 21 passed in M8 | Reviewed; later corrected by M4.1/M8 |
| **M4.1 - Data integrity/mobile** | Source-CV correction, ten completed historical seasons, mobile paired comparisons, quiz answer hiding, chart-family audit | `docs/M4.1_REVIEW.md`; baseline 80 available / 2 partial / 8 blocked / 82 renders / 19 families; all 10 rechecked IDs now resolved (table below) | Historical gaps closed in M8 |
| **M5 - Phases 7-9** | Real Dashboard, Matchup Center (18 weeks), Full Post Creator, Carousel Builder, revisions, locked slides, explicit data update, ordered PNG export | `docs/M5_REVIEW.md`; projects 23-26 and M5.1 projects 72-77 preserved; `test_m5.py` 5 passed; 18 PNGs native+phone | Complete; regression pass |
| **M5.1 - Editorial quality** | Generator-driven stories, clean public copy, quiz hiding/explained reveal, Sunday order/angles, before/after gallery | `docs/M5.1_REVIEW.md`; 6 isolated projects / 25 slides; `test_m51.py` 5 passed | Complete; regression pass |
| **M6 - Phases 10-12** | Copy Studio and validation, Export Center native/square/story ZIPs, export history/retry/re-download, workflow statuses and Athens calendar | `docs/M6_REVIEW.md`; validation projects 94-98, 12 packages / 45 slides; `test_m6.py` 9 passed; re-audited in M8 18-package audit | Complete; regression pass |
| **M7 - Phase 13** | On-demand Generate Wednesday / Generate Sunday, 60/30 concept evaluation, repeat suppression, fixture verification, angle selection, jobs/progress/cancel/retry/idempotency, editable Drafts, M6 integration | `docs/M7_REVIEW.md`; commit `e6f9c95`; validation projects 149-150, 6 packages / 30 slides; `test_m7.py` 14 passed; M8 browser re-verified both flows | Complete; awaiting final review |
| **M8 - Phases 14-15** | Independent metric/90-ID audit and fixes, full browser/export/mobile QA, Windows install/start launchers, documentation refresh, final review | This document and `docs/TEST_REPORT.md`; 102 tests, 90/90 rendered, 20/20 families, 18/18 ZIPs, 12/12 mobile routes, isolated clean-workspace launcher verification | **Complete; awaiting final user acceptance** |

Roadmap result: **8 / 8 milestones delivered**, all local. M1-M7 remain preserved and pass M8 regression (`102 passed`; no migration drift; frontend build passes). Final acceptance is a user decision; no external publishing or deployment is claimed.

## M8 exact state

Snapshot #3: 13 Dec 2026, season 2026-2027; 20 current team-seasons, 361 current player-seasons, 380 games (160 completed / 220 confirmed upcoming), 760 team-game rows. Frozen validation projects remain bound to snapshot #3.

| Check | Verified result |
|---|---:|
| Canonical ideas registered | **90** (60 Wednesday / 30 Sunday) |
| Availability | **90 available full / 0 partial / 0 missing-source / 0 missing-ingestion / 0 implementation gaps** |
| M4.1 blocked/partial IDs rechecked and resolved | **10**: #15, #16, #32, #35, #51, #52, #55, #56, #57, #78 |
| M8 audit renders | **90 / 90** native 1080x1350 PNG + **90** phone 390x488 previews + **90** HTML; 0 overflow, 0 clipped SVG text, 0 banned public-copy terms, 0 render failures |
| M8 audit gallery | `M8_audit_gallery_2026-12-15.png` at **1860 x 12168**; `gallery.html` lists all 90 ideas and 20 families |
| Chart families accessible | **20 / 20** (19 distinct renderer functions, 17 base primitives, 3 alternate treatments: `rolling_lines -> line_series`, `quadrant -> scatter`, `timeline -> line_series`) |
| ORTG-vs-DRTG scatter violations | **0** (registry axes and audit check) |
| Backend tests | **102 passed** (`test_archive` 1, `test_legacy` 7, `test_m21_logic` 5, `test_m3` 16, `test_m4` 21, `test_m5` 5, `test_m51` 5, `test_m6` 9, `test_m7` 14, **`test_m8` 10**, `test_metrics` 4, `test_quality` 4, `test_sync_fallback` 1) |
| Django checks / migrations | `manage.py check` 0 issues; `makemigrations --check --dry-run` no changes; migration `analytics.0002_playergamelog` applied |
| Workspace verification | `manage.py verify_workspace` pass; only pre-existing R14 legacy gaps |
| Frontend | `npm.cmd run typecheck` pass; `npm.cmd run build` pass |
| Browser QA | full fresh Wednesday/Sunday flows, 10 QA scenarios, edge cases; 0 normal console errors (1 expected synthetic 503 logged separately), 0 broken images, 28 screenshots |
| Mobile 390px | **12 / 12** routes with `scrollWidth` 390 and 0 horizontal overflow |
| Validation ZIP audit | **18 / 18** completed ZIPs passed, **75 slides** total (projects 94-97 and 149-150 x native/square/story; project 98 preserved with 0 exports) |
| Player log ingestion | 160/160 completed games; 3,829 raw rows; 3,599 participating rows (230 zero-minute DNP excluded); 311 players with logs; 0 quality issues; first full run 161 bounded requests (max 220), cached rerun 0 requests |
| Active analytics ingestion | 361/361 rows matched; 295 nonzero `ast_pct`; real zero values preserved as zeroes |
| Historical cache | 10 completed seasons 2016-17 through 2025-26; 176 team-seasons; 3,195 player-seasons; active 2026-27 excluded from history |
| Preserved data state | Validation projects 94-98 and 149-150 unchanged; 18 export versions, jobs 18/19, max project ID 150; temporary QA projects 161-164 and their jobs/exports removed |

### Machine-readable audit and QA evidence

- **Audit directory:** `D:\projects\potential_projects\videos\data\exports\m8\M8_2026-12-15_audit\`
  - `matrix.json` and `matrix.csv`: every canonical ID with title, series, metric, chart family, status, availability category, required data, filters, headline/sample/units, M4.1 status, M8 resolution, render checks and absolute local artifact paths.
  - `summary.json`: counts, family accessibility, timings and render errors (`ok: true`).
  - `renders\`: 90 native PNG, 90 `_390.png` previews, 90 HTML files.
  - `gallery.html` and `M8_audit_gallery_2026-12-15.png`.
  - Earlier `M8_2026-12-14_audit*` directories are preserved (not deleted).
- **QA directory:** `D:\projects\potential_projects\videos\data\exports\m8\M8_2026-12-14_qa\`
  - `browser_validation.json`, `zip_audit.json`, `launcher_verification.json`, and `screens\` (28 PNG screenshots).
- **Normal console errors:** `0`; `synthetic_console_errors`: 1 expected `503` from the deliberately simulated local-refresh failure test, recorded separately rather than hidden.

## Phase 14 - independent metric and availability audit

### Metrics, units and denominators independently checked

- **PPP / positional:** across all 20 teams, source PPP equals aggregate points / possessions within `1e-3`; `ppp_diff = ppp - allowed_ppp`; scorer positional PPP sums to team PPP/allowed PPP within `1e-3`; positional shares use the three-position sum denominator and are labeled team-possession based, never individual defensive efficiency. No ORTG-vs-DRTG scatter exists.
- **Shooting:** team eFG%, true shooting %, turnover rate and three-point rate reproduce exactly from completed team-game totals. Player eFG% reconciles for >250 players (max difference ~0.0001); player TS% is within source rounding tolerance (~0.0033 using derived games).
- **Quarter / overtime:** 320 team-game rows audited. 18 team rows (9 games) are overtime games where source `extra_periods` is 0; Studio detects them from final points minus the regulation quarter sum. Every OT game's regulation sums tie, final margin equals OT margin, and `regulation_points`, `overtime_points`, `overtime_detected` are recorded without inventing quarter scores. Quarter/half split ideas #61-#65 use regulation periods only and disclose that overtime is excluded; final win/loss/margin ideas include overtime.
- **Rolling form:** 220 upcoming fixtures never enter performance logs/form. #60 uses the last five completed games and matches independent mean PPP-differential recomputation; form stores up to 12 sorted completed-game rows per team.
- **Player transfers / multi-team seasons:** 32 multi-team player-season groups found. Historical player line series emits one point per season weighted by games; #57 matches players by source player id across teams and weights multiple team rows by games. Independent weighted recomputation matches the top-10 #57 rows.
- **History:** exactly 10 completed seasons; active 2026-27 excluded. #78 modern-center values independently recomputed from source Center rows; latest-two-season labels used for #57/#50/#71/#79.
- **Fixtures / dates / double rounds:** 220 upcoming fixtures unique by date/round/teams; disjoint from the 160 completed games. Calendar weeks are Europe/Athens Monday-Sunday; 18 selectable weeks include double rounds and empty weeks. Synthetic duplicate, already-played and ambiguous fixtures are excluded with reasons. Athens date boundary (UTC 22:30 -> next day Athens) and publication-Sunday mapping (`2026-12-13 -> 2026-12-14..2026-12-20`, `2026-12-20 -> 2026-12-21..2026-12-27`) verified; invalid Monday rejected.
- **Filters / units:** all new game-log ideas expose units, sample, qualification/filter labels and default min-5-GP/min-minutes controls; window is configurable 3-20 for #51/#52/#56; focus player override works; #15's y-axis is game-log population SD, not source `cv * score`; #16/#35 are recomputed from exact game logs and matching team totals.

### M8 bounded data ingestion

- New `PlayerGameLog` model and migration `analytics.0002_playergamelog`; new `analytics/services/player_logs.py` and `manage.py sync_game_logs`.
- One request to active-season `analytics/player-team-season-analytics/` (361 rows, 361 matched) merges real current `ast_pct`/`usage_pct` and related fields into active `PlayerTeamSeason.stats` for new bundles only; zero values stay zero. Raw cache: `data\history\game_logs\6_2026-2027\active_player_analytics.json`.
- One request per completed game to `players/player-game-stats/?game=<api_id>&page_size=1000` (160/160 games), cached under `data\history\game_logs\6_2026-2027\game_<api_id>.json`.
- Upserted 3,829 raw rows; 230 zero-minute DNP rows excluded from participation, leaving 3,599 participating rows across 311 players. Points and assists sums reconcile to matching `TeamGame` rows for every completed game: **0 quality issues**.
- Hard bound `--max-requests 220`; first full run used 161 requests (analytics + 160 games); cached repeat run used **0** external requests; `--delay`, `--limit`, `--refresh`, `--no-db` supported.
- Does not modify `DataSnapshot`, raw snapshots, frozen project bundles, exports or archive.

### M4.1 blocked/partial IDs resolved in M8

| ID | Idea | M4.1 status | M8 status | Resolution and residual definition |
|---:|---|---|---|---|
| **15** | Who Delivers Every Night? | `blocked_missing_ingestion` | `available` (full) | `calc_player_scoring_sd`: population SD of points across exact completed game logs; requires >=2 games and player filters. Source `cv` is never used as scoring variation. |
| **16** | One-Man Army | `blocked_missing_ingestion` | `available` (full) | `calc_player_game_points_share`: sum(player points) / sum(matching TeamGame points) across games with actual minutes; zero-minute DNP excluded; derived games played never used. |
| **32** | Creators or Scorers? | `partial` | `available` (full) | `calc_player_ast_usage_current`: real active-season `ast_pct`/`usage_pct`; zero values are real zeroes. If active analytics cache is absent, falls back to latest completed season and labels the result `partial` with a warning. |
| **35** | Who Runs the Offense? | `blocked_missing_ingestion` | `available` (full) | `calc_player_game_assists_share`: sum(player assists) / sum(matching TeamGame assists) across games with actual minutes; zero-minute DNP excluded; derived games played never used. |
| **51** | Who's Heating Up? | `blocked_missing_ingestion` | `available` (full) | `calc_player_last5_scoring`: mean score over most recent N completed games (3-20, default 5) vs season scoring average; players need >=N games. Small windows are real; no smoothing. |
| **52** | Who's Cooling Down? | `blocked_missing_ingestion` | `available` (full) | `calc_player_last5_ts`: true shooting `PTS / (2*(FGA+0.44*FTA))` from summed totals for recent N vs all earlier games; players need earlier games plus N recent games; real small-sample swings are not smoothed. |
| **55** | Night After Night | `blocked_missing_ingestion` | `available` (full) | `calc_player_scoring_cv`: histogram of per-player scoring CV (population SD / mean game score) for filtered players with >=5 completed logs; source `cv` is never used. This makes the histogram family accessible. |
| **56** | The Roller Coaster | `blocked_missing_ingestion` | `available` (full) | `calc_player_game_scoring`: exact game-by-game scoring line for selected/default focus player over recent N games (default 10); default focus is the highest scoring range among filtered players with >=5 games. |
| **57** | Biggest Improvers | `partial` | `available` (full) | `calc_player_history_improvers`: player-level points-per-game change between two latest completed seasons (2024-25 -> 2025-26), matched by source player id across teams; multiple team rows in a season combined weighted by games. Transparent scoring-change view, not a proprietary award vote. |
| **78** | The Modern Center | `blocked_missing_source` | `available` (full) | `calc_league_center_history`: per completed season, source Center rows' per-game 3PA and assists summed within each team, then averaged across teams; Center comes from source `position_title`; 10 seasons shown. |

Synthetic missing-cache tests in `test_m8.py` confirm that removing game logs, active analytics or historical rows returns the honest missing-ingestion block (or #32's labeled partial fallback) rather than fabricating values. Public validation projects/exports were not modified by these tests.

### Design, copy and data defects fixed in M8

- **Ranked-bar fills:** `.m4-rank-fill` made `display:block`, fixing invisible magnitude bars (#16, #35 and all ranked-bar ideas).
- **Line-series labels:** first/last x labels anchored start/end; adjacent regular final label replaced to avoid clipping/overlap (#51, #52, #78 and other line/timeline charts).
- **Slope margins:** widened to 230px left / 170px right so long player names and values are not clipped (#57).
- **#78 wording:** headline now says "Three-Point Attempts" instead of "Threes".
- **Duplicate surnames:** line legends add team short name when a surname is duplicated (for example Wright (Olimpia Milano)).
- **Quiz/reveal alt text:** "Quiz slide" used for `quiz_reveal` vs "Clue slide" for `clue_reveal`; double period removed from reveal alt.
- **Transfers / multi-team seasons:** historical line series and #57 combine multiple team rows per player-season weighted by games; players match by source player id across teams.
- **Overtime:** source `extra_periods` incompleteness handled by score/quarter reconciliation with explicit regulation/overtime fields and disclosure notes on #61-#65.
- **Local vs live sync distinction:** M7 wizards now label the action **Refresh validated data (local)**, explain that it makes 0 external calls and never changes frozen projects, and link to `Data Manager - Live sync ->` (`/data`). Data Manager explains that **Sync data** is the explicit read-only live fetch affecting new projects only; `m7_generate.data_status` includes `live_sync` metadata.
- **Readiness and local ports:** `/health/` now returns `service: "catch-stats-studio"`, `ready` and `database.pending_migrations`; `STUDIO_PORT` adds the alternate loopback port to `CSRF_TRUSTED_ORIGINS`.
- **Launcher fixes during packaging:** batch delayed expansion for `BOOT_PY`, removed unsupported waitress kwarg, actual server PID recorded in runtime JSON, bounded-health timeout kills the process tree, missing-DB check before creating an empty SQLite file, ASCII console messages.
- **M8 static route:** `/studio-exports/m8/` serves audit and QA artifacts.
- **Tests:** date-dependent M5/M7 expectations made deterministic/current-date aware; M4/M7 expectations updated to 90/90 with synthetic blocked-cache tests preserved.

## Phase 14 - browser QA and 10 scenarios

Fresh browser contexts were used against `http://127.0.0.1:8000` (snapshot #3). Full evidence is in `browser_validation.json` and `screens\`.

### Full workflow QA

- **Wednesday:** dashboard -> Generate Wednesday Content -> local sync status/distinction/Data Manager link -> real local refresh (`refreshed_local`, external calls 0, 5 candidates retained) -> synthetic 503 failure (error shown, candidates retained) -> synthetic offline-fallback and fresh-snapshot warning UI checks -> 5 candidates with distinct subjects -> alternate candidate selected (TJ Shorts / Who Runs the Offense?) -> Draft job #27 completed -> editor Draft, no planned date -> slide 2 locked and regeneration retained it -> Copy Studio 3 headline alternatives, distinct IG/FB, 4 alt texts, validation OK -> manual edit saved and survived reload with hand-edited badge -> revisions ledger 3 saves -> planned 2026-12-16 and visible on calendar -> native (with evidence CSV), square, story exports (4 slides each; 13/12/12 files; exact dimensions 1080x1350 / 1080x1080 / 1080x1920) -> Export Center re-download all 3 SHA-matched.
- **Sunday:** dashboard -> Generate Sunday Preview -> sync distinction/link -> dynamic default publication Sunday **2026-12-20** (window 21-27 Dec, round 19, 10 fixtures) -> empty week **2027-02-14** honest state with no confirm button -> selected double-round publication Sunday **2026-12-13** (window **2026-12-14..2026-12-20**, rounds **17+18**, 20 fixtures, double-round pill, Time TBC) -> selected, reordered and restored 3 fixtures (Paris vs Olympiacos, Olympiacos vs Partizan, ASVEL vs Dubai) -> 3 x 30 angles evaluated, all supported, alternate primary angle changed with previews -> Draft job #28 completed (**9 slides**, including quiz+reveal pair for ASVEL vs Dubai complementary angle after earlier fixtures used player concepts) -> fixture order, dates, rounds, Time TBC, cover question and closing question verified -> Copy Studio 3 alternatives, distinct IG/FB, 9 alts, validation OK -> manual edit saved/reloaded -> planned 2026-12-20 and visible on calendar -> native/square/story exports (9 slides each; 18/17/17 files) SHA re-download matched -> revision restore created a new revision and kept Draft status.
- **Edge cases:** empty week (no fixtures, generation disabled); real blocking-project failure -> job #29 failed -> blocker archived -> same job/idempotency key retried and succeeded (project #164); duplicate idempotency key returned `201 created:true` then `200 created:false` with the same job id; queued cancel returned HTTP 200 `cancelled` with no project; synthetic 503 not counted as normal console error.
- **Legacy routes:** `/legacy/` 200 with original UI; `/ideas/archive` 200; `/publish/` redirects to `/legacy/publish/`.
- **Temp cleanup:** QA projects 161-164, their jobs and exports were removed; validation projects 94-98 and 149-150 were unchanged before/after (`frozen_unchanged: true`).

### 10 QA scenarios

| # | Scenario | Result |
|---:|---|---|
| 1 | Pace / differential (#4) | Idea page, preview iframe/chart and pace/efficiency/differential evidence rendered |
| 2 | Usage / true shooting (#11) | Preview, chart and usage/TS terms rendered |
| 3 | Three-point (#21) | Preview, chart and 3PA/three-point terms rendered |
| 4 | History (#78) | 2016-17..2025-26 history timeline rendered with center 3PA/assists |
| 5 | Positions (#48) | Positional preview rendered with fixture and same-scale team-possession disclosure |
| 6 | Key players (#34) | Preview rendered with points/assists per game evidence |
| 7 | Home / away (#66) | Preview rendered with home/road evidence |
| 8 | Interactive quiz (#84) | Answer hidden before explicit reveal, visible after; project 96 pre-reveal alt/captions/alternatives contain no LDLC/ASVEL/Villeurbanne and reveal alt names the answer (validation OK); Sunday Draft #162 quiz pre-reveal clean and `quiz_hidden: true` |
| 9 | Double round | Publication Sunday 2026-12-13 -> Mon 2026-12-14 to Sun 2026-12-20, rounds 17+18, 20 verified fixtures, Time TBC |
| 10 | Three-game preview | Wrapped Sunday 3-fixture selection produced a 9-slide Draft in fixture order with dates/rounds/Time TBC, specific cover question, closing question and valid quiz/reveal |

## Phase 14 - validation ZIP audit

`zip_audit.json` independently checked all **18** completed validation ZIPs (projects 94, 95, 96, 97, 149, 150 x native/square/story; project 98 remains preserved with 0 exports): **18/18 passed, 75 slides total**.

For every ZIP: CRC test; required files present; contiguous ordered `slides/NN.png`; exact PNG dimensions per format (native 1080x1350, square 1080x1080, story 1080x1920); non-blank slide pixels; metadata format/dimensions/slide count/snapshot #3/public-copy validation; distinct Instagram/Facebook captions with longer Facebook copy; alt line count equals slide count; hashtags, engagement question and source attribution present; native evidence CSV where expected; no local filesystem paths and no frozen data bundle. Project 96 quiz pre-reveal alt/captions contain no answer leak and the reveal alt names the answer.

## Phase 15 - Windows install and start launchers

Files added in the workspace root:

- `D:\projects\potential_projects\videos\install_studio.bat`
- `D:\projects\potential_projects\videos\start_studio.bat`
- Helpers: `D:\projects\potential_projects\videos\tools\install_studio.py`, `D:\projects\potential_projects\videos\tools\start_studio.py`, `D:\projects\potential_projects\videos\tools\serve_studio.py`.

### Verified behavior

- **Isolated clean workspace** (no `.venv`, `node_modules`, `data`, database or built frontend) under a path with spaces: `C:\Users\lirag\AppData\Local\Temp\opencode\M8 Install Test\Catch Stats Studio`.
- **Install:** `install_studio.bat` exit 0 from a different working directory; created isolated Python 3.12.10 `.venv`; installed pinned Python requirements and ran `pip check`; ran `npm ci`, typecheck and build; verified production assets; ran Playwright Chromium install and headless launch check; applied all migrations (including `analytics.0002_playergamelog`); Django check passed; 0 pending migrations.
- **Safe backup / reinstall:** second install created a consistent SQLite backup via SQLite's online backup API and integrity check at `...\data\backups\studio_db_20261215_002127.sqlite3`; a probe project survived reinstall and was present in the backup. No user data, projects, exports or caches were deleted.
- **Start:** `start_studio.bat 8012 --no-browser` from another working directory exit 0; served loopback only at `127.0.0.1:8012`; `/health/` returned `ok:true`, `service:"catch-stats-studio"`, `ready:true`, database OK, `pending_migrations:0`; runtime JSON `server_pid` matched the actual listener PID.
- **Relaunch:** second `start_studio.bat 8012 --no-browser` detected already-running Studio, reused the same listener PID and did not start a duplicate (exit 0).
- **Stop / restart:** stopping the listener and starting again preserved the probe project; backup also contained the probe.
- **Error handling:** port conflict on 8124 (dummy listener) exit 1 with actionable message suggesting a free port; missing `.venv` in a minimal workspace exit 1 with "Run install_studio.bat first"; missing `db.sqlite3` exit 1 with "Database is not initialized ... Run install_studio.bat"; pending-migration detection implemented via Django `MigrationExecutor`. Real workspace already running on port 8000 was detected and reused with exit 0 and no duplicate.
- **Limitation:** automated launcher tests used `--no-browser` / `STUDIO_NO_BROWSER=1` to avoid opening desktop browser windows. The default path calls standard-library `webbrowser.open` with the verified loopback URL; actual OS browser-window opening was not visually automated.

## Outstanding issues by severity

### Critical

- None.

### High

- None.

### Medium

- None.

### Low (documented boundaries; none block local M1-M8 acceptance)

1. **Overtime source flag inference:** source `extra_periods` is 0 on 9 overtime games in snapshot #3. Studio detects overtime from final points minus regulation quarter sum, records regulation/overtime points and excludes overtime from quarter/half splits (#61-#65) with explicit disclosure. Extra-period scores are never invented.
2. **Default-browser open not visually automated:** launcher tests used `--no-browser` / `STUDIO_NO_BROWSER=1`; the default path uses `webbrowser.open` with the verified loopback URL.
3. **Cosmetic duplicate Sunday warning/status text:** snapshot age/validation notice can appear in both the status panel and week panel. It is informational only and does not change generation or validation.
4. **Small-window extremes:** #51/#52 compare recent windows (default 5, configurable 3-20) using real data with no smoothing, so small samples can produce real extreme scoring/TS% swings; qualifications, sample counts and window are displayed for editorial judgment.
5. **Fresh-workspace cache dependency:** a clean install starts with an empty database and no validated snapshot. Users must run Data Manager -> Sync data for the active snapshot, plus `manage.py sync_history` for historical ideas and `manage.py sync_game_logs` for exact player game-log ideas. Without those caches, affected ideas honestly block (`blocked_missing_ingestion`) or #32 shows a labeled partial fallback. The current workspace already has all caches and 90/90 full availability.
6. **Pre-existing R14 legacy gaps:** 42 legacy asset rows and 3 document rows point to `data/R14/...` files that were already missing before M1; no recoverable copies exist. All non-R14 legacy paths resolve; `verify_workspace` reports only these pre-existing gaps.
7. **Local-only / editorial boundaries:** single-user loopback Studio with no authentication/collaboration, publishing, external scheduling, cloud packaging, deployment or external backend changes; deterministic offline copy only (no real AI calls); no authentic team logos/photos/team colors; tip times absent (shown as Time TBC); verified rivalry history conditional; phone previews are review artifacts outside publishing ZIPs. #57/#78 are explicitly defined metrics (scoring-change view and center 3PA/assists per team game), not proprietary awards or invented splits.
8. **Sunday complementary quiz behavior:** if earlier fixtures use the available non-quiz player concepts, a later fixture's complementary player analysis can be the blind quiz/reveal pair. That is deterministic, labeled, answer-hidden pre-reveal and validated; it is a selection-policy outcome rather than a defect.

## Local URLs, paths and sample artifacts

Studio is running with the final local code at **`http://127.0.0.1:8000/`** (`/health/` reports ready, database OK, 0 pending migrations, snapshot #3).

### URLs

- Studio dashboard: `http://127.0.0.1:8000/`
- Generate Wednesday: `http://127.0.0.1:8000/generate/wednesday`
- Generate Sunday: `http://127.0.0.1:8000/generate/sunday`
- Ideas Library: `http://127.0.0.1:8000/ideas` (example quiz: `http://127.0.0.1:8000/ideas/84`; history #78: `http://127.0.0.1:8000/ideas/78`)
- Data Manager (explicit live sync): `http://127.0.0.1:8000/data`
- Projects: `http://127.0.0.1:8000/projects` (M6 validation `/projects/94`..`98`; M7 validation `/projects/149`, `/projects/150`)
- Export Center: `http://127.0.0.1:8000/exports`
- Content Calendar: `http://127.0.0.1:8000/calendar`
- Legacy Studio: `http://127.0.0.1:8000/legacy/`
- Health: `http://127.0.0.1:8000/health/`
- M8 audit gallery: `http://127.0.0.1:8000/studio-exports/m8/M8_2026-12-15_audit/gallery.html`
- M8 QA JSON: `http://127.0.0.1:8000/studio-exports/m8/M8_2026-12-14_qa/browser_validation.json`
- M7 gallery: `http://127.0.0.1:8000/studio-exports/m7/M7_2026-12-14_gallery/gallery.html`
- M6 gallery: `http://127.0.0.1:8000/studio-exports/m6/M6_2026-12-14_gallery/gallery.html`

### Local artifact paths

- M8 audit gallery: `D:\projects\potential_projects\videos\data\exports\m8\M8_2026-12-15_audit\gallery.html`
- M8 audit gallery PNG: `D:\projects\potential_projects\videos\data\exports\m8\M8_2026-12-15_audit\M8_audit_gallery_2026-12-15.png`
- M8 audit matrix: `D:\projects\potential_projects\videos\data\exports\m8\M8_2026-12-15_audit\matrix.json` and `matrix.csv`
- M8 audit summary: `D:\projects\potential_projects\videos\data\exports\m8\M8_2026-12-15_audit\summary.json`
- M8 audit renders: `D:\projects\potential_projects\videos\data\exports\m8\M8_2026-12-15_audit\renders\` (90 native PNG, 90 phone previews, 90 HTML)
- M8 QA evidence: `D:\projects\potential_projects\videos\data\exports\m8\M8_2026-12-14_qa\browser_validation.json`, `zip_audit.json`, `launcher_verification.json`, and `screens\` (28 PNG)
- M7 gallery: `D:\projects\potential_projects\videos\data\exports\m7\M7_2026-12-14_gallery\gallery.html` and `gallery.png`
- M6 gallery: `D:\projects\potential_projects\videos\data\exports\m6\M6_2026-12-14_gallery\gallery.html` and `gallery.png`
- M6/M7 validation ZIP folder: `D:\projects\potential_projects\videos\data\exports\m6\2026-12-14\`
  - M7 Sunday native sample: `D:\projects\potential_projects\videos\data\exports\m6\2026-12-14\m6_150_carousel_native_20261214_230326.zip`
  - M7 Wednesday native sample: `D:\projects\potential_projects\videos\data\exports\m6\2026-12-14\m6_149_carousel_native_20261214_230317.zip`
  - M6 project 94 native sample: `D:\projects\potential_projects\videos\data\exports\m6\2026-12-14\m6_094_carousel_native_20261214_205226.zip`
  - M6 project 95 native sample: `D:\projects\potential_projects\videos\data\exports\m6\2026-12-14\m6_095_carousel_native_20261214_205237.zip`
  - M6 project 96 quiz native sample: `D:\projects\potential_projects\videos\data\exports\m6\2026-12-14\m6_096_carousel_native_20261214_205250.zip`
  - M6 project 97 single native sample: `D:\projects\potential_projects\videos\data\exports\m6\2026-12-14\m6_097_single_native_20261214_205258.zip`
  - All 18 validation ZIPs (native/square/story) remain in this folder and are re-audited by `zip_audit.json`.
- Current snapshot raw cache: `D:\projects\potential_projects\videos\data\snapshots\20261213T185100Z_E2026\`
- Historical cache: `D:\projects\potential_projects\videos\data\history\raw\`
- Game-log / active analytics cache: `D:\projects\potential_projects\videos\data\history\game_logs\6_2026-2027\`
- Local database (gitignored): `D:\projects\potential_projects\videos\studio\db.sqlite3`
- Preserved archive manifest: `D:\projects\potential_projects\videos\archive\2026-12-13\MANIFEST.json`
- Isolated launcher test workspace (outside repo, not committed): `C:\Users\lirag\AppData\Local\Temp\opencode\M8 Install Test\Catch Stats Studio`
- Launchers: `D:\projects\potential_projects\videos\install_studio.bat`, `D:\projects\potential_projects\videos\start_studio.bat`

## Preservation and repository state

- No user projects, legacy library files, databases, snapshots, frozen bundles, licensed assets, exports or archive were deleted or destructively cleaned.
- Temporary browser/QA projects 161-164 and their jobs/exports were removed after verification; validation projects 94-98 and 149-150 remain with 18 export versions (jobs 18/19, max project ID 150).
- Generated media, `studio\db.sqlite3`, snapshots, history/game-log caches, exports, archive, backups (`data\backups\`), runtime files (`data\runtime\`), `.venv`, `node_modules`, built frontend assets, caches and secrets/local settings remain local and gitignored.
- Only source, tests, migration, launcher tools/batch files, docs, registry/fixture/config changes belong in the local M8 commit on top of `e6f9c95`. Nothing is pushed; no external publishing, deployment, paid service, real AI call, credential access or external backend edit was performed.

## Acceptance verdict

**Ready for final M1-M8 local acceptance.** All eight milestones are delivered in the local workspace and pass the M8 audit/QA/test suite; there are no Critical, High or Medium outstanding defects. The Low items above are documented data-definition, local-only, test-boundary or fresh-workspace setup constraints. Final acceptance and any future scope remain with the user; M8 is the hard stop.
