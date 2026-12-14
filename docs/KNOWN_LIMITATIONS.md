# Known Limitations (M8 Final)

This file records honest constraints across M1-M8. M8 resolved the M4.1 blocked/partial idea gaps where supported data could be ingested safely; remaining items are data definitions, source quirks, local-only design choices or pre-existing legacy gaps.

## Residual limitations by canonical ID / group

No canonical idea is blocked or partial in the validated M8 workspace. Residual caveats:

| ID(s) | Status | Residual limitation / honest disclosure |
|---:|---|---|
| #15 | Available | Scoring SD is population standard deviation of completed game-by-game points; requires >=2 games and player filters; zero-minute DNP rows excluded. Source `cv` is never used as scoring variation. |
| #55 | Available | Scoring CV histogram uses population SD / mean scoring across filtered players with >=5 completed game logs; source `cv` is never used. |
| #16, #35 | Available | Share of team points/assists uses exact participation (minutes > 0) and matching TeamGame totals; zero-minute DNP rows excluded; derived games played is never a denominator. Team totals reconciled to log sums for all 160 completed games. |
| #32 | Available | Uses real current-season `ast_pct`/`usage_pct` from active analytics; zero values preserved as real zeros. If active analytics cache is absent, falls back to latest completed season, clearly labeled partial. |
| #51, #52 | Available | Recent window configurable 3-20 (default 5); #51 compares last-window scoring to season average; #52 compares last-window totals-derived TS% to earlier games. Small windows can produce real extreme TS% swings; no smoothing is applied. |
| #56 | Available | Game-by-game scoring line for selected/default focus player; default is highest scoring range among filtered players with >=5 games; displays recent N games (default 10). |
| #57 | Available | Defined as player-level points-per-game change between the two latest completed seasons (2024-25 -> 2025-26), matched by source player id across teams; multiple team rows in one season are combined weighted by games played. This is a transparent scoring-change view, not a proprietary Most Improved vote. |
| #78 | Available | Defined as center three-point attempts and assists per team game by season: source Center rows summed by team per-game averages then averaged across teams; completed seasons only. Source `position_title` determines Center. |
| All historical ideas | Available when history cache present | Only 10 completed seasons 2016-17 through 2025-26 are imported; active 2026-27 excluded. A fresh workspace must run `manage.py sync_history`; without cache, historical ideas block honestly. |
| All game-log ideas (#15, #16, #35, #51, #52, #55, #56) | Available when game-log cache present | Require `manage.py sync_game_logs`; without cache/rows, ideas return `blocked_missing_ingestion` with exact instructions. First full run 161 bounded requests; cached reruns 0. |

## Pre-existing legacy and data limits

1. **Pre-existing R14 gap.** 42 legacy asset rows and 3 document rows point to missing `data/R14/...` files already absent before M1; no recoverable copies exist. All non-R14 legacy paths resolve (`manage.py verify_workspace` confirms only pre-existing R14 gaps).
2. **No authentic team logos/photos/team colors.** The public source exposes no such fields. Studio uses reserved abbreviation marks, recognizable short/full names and approved series palettes. Licensed upload paths remain reserved.
3. **Source CV is unverified.** Source `cv`/`std` are an undocumented consistency coefficient, never used as scoring SD/CV.
4. **Player min-games is source-qualified.** The player-season source exposes a min-5-GP flag, not an arbitrary games count. Derived games played from season totals/per-game averages is labeled derived and never used as an exact share denominator.
5. **Overtime source flag incompleteness.** In snapshot #3, the source `extra_periods` field is 0 on 18 team-game rows (9 overtime games) whose final points exceed the sum of four quarter partials. Studio detects overtime from score/quarter reconciliation, records `regulation_points`/`overtime_points`/`overtime_detected`, and never invents extra-period scores. Quarter and half split ideas (#61-#65) use regulation Q1-Q4 only and disclose exclusion of overtime; final win/loss/margin uses final points.
6. **Historical source multi-team player-season rows.** Some players have two source team-season rows in one season (mid-season transfer/return). M8 combines those rows weighted by games played for player history line series and #57 instead of choosing an arbitrary team row or duplicating seasons.
7. **Tip times are absent.** The normalized source has no tip time; Matchup Center, Sunday workbench and slides show `Time TBC`.
8. **No explicit postponement flag.** Undated/incomplete games appear as Unplaced and never enter a week/ranking.
9. **Verified rivalry/history is conditional.** The 10% M5 ranking component applies only when a verified current-season H2H row exists; otherwise it is removed and weights renormalized, with no invented rivalry.
10. **Three alternate chart treatments, not independent primitives.** rolling form lines -> line series, quadrant -> scatter, historical timeline -> line series. Engine has 20 families, 19 distinct renderer functions, 17 base primitives, 3 alternates. Literal heatmap/shot chart/waterfall/bump chart are not claimed or assigned.

## M8 data/QA limitations

11. **Local-only workflow.** No authentication/collaboration, remote deployment, background job queue, publishing, external scheduling or cloud packaging. Studio is single-user loopback only.
12. **Frozen snapshot policy.** Projects freeze their snapshot bundle; Data Manager live sync affects new projects only. `Refresh validated data (local)` in M7 wizards re-validates local snapshot with 0 external calls; it is not live sync. Explicit live sync remains Data Manager -> `Sync data` or `manage.py sync_data`.
13. **Deterministic copy only.** Captions/headlines/hashtags are deterministic offline templates, not a language model. Public copy should be reviewed before manual publication. Optional provider boundary is mock/offline only; no real AI calls.
14. **M7 repeat suppression/angle recommendations are heuristic.** Recent repeats from discovery activity plus projects/calendar windows; default Sunday recommendations prefer non-quiz primary/complementary when available. If non-quiz player concepts are already used by earlier fixtures, a quiz/reveal pair may be chosen as complementary (e.g., third fixture in M8 QA); answers remain hidden until reveal and validation passes. No unrelated filler.
15. **M7 generation jobs are synchronous behind progress UI.** Cancellation is checkpoint-based and cleans partial drafts; idempotency keys prevent duplicate Drafts. Synthetic edge cases are isolated in tests/browser route simulations, not mixed into public validation projects.
16. **Phone previews are review artifacts.** M5.1 390x488 phone PNGs are downscales of native fixed slides; dense chart micro-labels remain smallest. M6 native phones/square/story reflow; M6/M7/M8 390px previews are outside publishing ZIPs.
17. **M8 browser QA coverage boundaries.** Normal desktop/mobile flows had 0 console errors; the intentional simulated failed-refresh test produced one expected browser console 503 message recorded separately. The launcher default-browser open path uses standard-library `webbrowser.open`; automated launcher tests used `--no-browser`/`STUDIO_NO_BROWSER=1` to avoid opening desktop windows, so actual OS browser window launch was not visually automated. Sunday warning text can appear in both status panel and week panel (cosmetic duplication). Some long project titles visually truncate inside editor title inputs/sidebar at 390px, but no page horizontal overflow occurs (all 12 mobile routes 390 scrollWidth 390).
18. **Data bootstrap in a fresh workspace.** Clean installs start with an empty validated database until Data Manager Sync data (and `sync_history`/`sync_game_logs` for historical/game-log ideas) is run. No data is downloaded automatically by the installer or startup.
19. **Archive/legacy assets are local/gitignored.** Do not delete `data/`, `archive/`, licensed media, DB or exports during cleanup. R14 missing legacy assets remain unrecoverable pre-existing gaps.
20. **No external publishing/deployment/push.** M8 performs no external publishing, cloud packaging, deployment, credential access, paid services, real AI calls or external backend edits. `studio/studio/local_settings.py` and `.env` stay local and are never printed/copied by launchers.
