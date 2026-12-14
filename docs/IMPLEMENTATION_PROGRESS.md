# Catch & Stats Studio — Implementation Progress

Last updated: 2026-12-14 (Europe/Athens)
Current milestone: **M4.1 — M4 data-integrity and mobile review pass — complete, awaiting review**
Current phase: **Exact share/CV integrity, bounded historical seasons, real historical calculations, mobile paired comparisons and reveal handling**
Next action: **User review of M4.1. Do not begin M5, carousel automation, calendar automation or publishing.**

## Completion summary

| Scope | Status | Acceptance |
|---|---|---:|
| M1 — Phases 0–2 | Complete | 14 / 14 |
| M2.2 — final visual polish | Approved by user | 12 / 12 |
| M3 — Phase 4A functional MVP | Complete and approved | 6 / 6 workflows + cross-cutting checks |
| M4 — Phases 4B–6 | Reviewed; gaps addressed in M4.1 | 90-row registry, chart engine, discovery, project integration |
| M4.1 — data integrity/mobile | Complete, awaiting review | 80 available, 2 partial, 8 blocked, 0 absent calculators, 82/82 renders |
| Full roadmap M1–M8 | 4 / 8 milestones | M5 not started |

## M4.1 exact state

| Check | Count |
|---|---:|
| Registered canonical ideas | **90** (60 Wednesday / 30 Sunday) |
| Available | **80** |
| Partial | **2** (#32, #57) |
| Blocked: missing source | **1** (#78) |
| Blocked: missing ingestion | **7** (#15, #16, #35, #51, #52, #55, #56) |
| Blocked: absent calculator | **0** |
| Computable | **82** |
| Rendered 1080x1350 | **82 / 82** |
| Layout/footer overflow | **0** |
| Families with an accessible design | **19 / 20** |
| Base primitives / distinct renderers / alternates | **17 / 19 / 3** |
| Automated tests | **58 passed** |

## M4.1 changes

### Share and CV integrity

- #16 and #35 are now blocked: missing ingestion. They no longer multiply per-game averages by derived games played and divide by the entire team season.
- Exact player participation and team points/assists in the games played are required; the source game logs exist but are not ingested in M4.1.
- The share calculators are unreachable for the share metric and cannot rank estimates.
- A missed-game regression test confirms the rows remain blocked with no chart data.
- #15 and #55 are blocked: missing ingestion. The source `cv` is an undocumented consistency coefficient, not verified scoring variation; `scoring_sd = score * cv` was removed.
- Player bundles record `source_cv_metric = "unverified_source_consistency"`. No source CV is presented as scoring SD/CV, and no missing stat is coerced to zero.
- #55's histogram renderer remains implemented, but no substitute histogram is shown.

### Historical ingestion and calculations

- `manage.py sync_history` performs bounded read-only ingestion of completed seasons.
- Imported: 2016-17 through 2025-26 (10 seasons), 176 team-seasons, 3,195 player-seasons.
- Source datasets: team-season list, team-game list, player-team-season list, player-team-season analytics.
- First run: 40 bounded requests (4 per season), page size 1000, 3 retries, 0.2s spacing, page limit; raw cache in gitignored `data/history/raw/`; repeat runs reuse cache unless `--refresh`.
- The active 2026-27 season is excluded from all historical aggregates. Dynamic season labels come from imported `Season` rows.
- New available calculations:
  - #10 A Decade of Pace
  - #30 The Three-Point Revolution
  - #40 Becoming a Playmaker
  - #58 From Bench to Star (minutes and scoring series)
  - #59 The Breakout Season
  - #72 Prime vs Prime (two peak-season profiles)
  - #73 Same Age, Different Eras
  - #74 The Making of a Superstar
  - #75 How the Game Changed (pace, PPP and three-point rate over ten completed seasons)
  - #76 Great Shooting Seasons
  - #77 Is Scoring Getting Easier?
  - #80 Dominant Seasons
- #32 is partial: uses the latest completed season 2025-26 because current-season `ast_pct` is zero in the source.
- #50, #57, #71 and #79 compare the latest two completed seasons (2024-25 vs 2025-26) with dynamic labels; #57 remains partial as a team-level implementation.

### Status taxonomy

- `blocked_missing_source` — the requested source field/split does not exist (#78).
- `blocked_missing_ingestion` — upstream data exists but is not safely ingested/cached (#15, #16, #35, #51, #52, #55, #56).
- `blocked_implementation_gap` — no calculator for available data. Count: **0**.
- API counts, library cards, filters and status pills expose source vs ingestion blockers separately.

### Mobile and visualization

- #48/#49 now use large paired cards with team marks, home/away identity, opponent, fixture date and round, 0/max labels and a shared points-per-possession scale. The developer-style note was removed.
- 390px phone renders inspected for #48/#49; no horizontal overflow and readable values/teams/date.
- #80 ranked bar reduced to 12 rows, record detail only for the top three, wider label column.
- #75 legend replaces colliding direct endpoint labels.
- #50 stacked shares and #71 record tables gain larger layouts for few rows.
- #72 now shows two peak-season profile cards; #58 shows minutes and scoring as two labelled series.
- #84/#85 hide the answer by default in preview. A `Reveal answer in this slide` control allows explicit reveal. A single PNG cannot show both question and answer; the two-slide reveal remains M5 work.
- Public reveal notes are "Answer hidden until revealed." / "Answer revealed."

### Visualization audit

`docs/M4.1_CHART_AUDIT.md` verifies all 20 registry families:

- 20 families implemented.
- 19 distinct renderer functions.
- 17 independent base primitives.
- 3 alternate treatments: rolling form lines -> line series; quadrant -> scatter; timeline -> line series.
- 19/20 families have an accessible design.
- Distribution histogram is implemented but #55 is blocked by the CV integrity finding; no substitute.
- No family is missing from the committed 20-family list. Literal heatmap/shot chart/waterfall/bump chart are not claimed or assigned.

## Current data and snapshots

- Active season: `2026-2027` (API id 6), resolved dynamically.
- Current validated snapshot: **#3**, 13 Dec 2026, status success.
- Current data: 20 team-season rows, 361 player-season rows (277 min-5-GP qualified), 380 games (160 completed / 220 upcoming), 760 team-game rows.
- Historical data: 10 completed seasons, 176 team-seasons, 3,195 player-seasons, cached locally.
- M2.2 snapshot #1 remains preserved.
- M3 and idea projects freeze snapshot #3.

## Final artifacts

### M4.1 matrix and gallery

- Matrix: `data/exports/m4/M4_2026-12-14_v12/matrix.json`
- CSV: `data/exports/m4/M4_2026-12-14_v12/matrix.csv`
- Summary: `data/exports/m4/M4_2026-12-14_v12/summary.json`
- Renders: `data/exports/m4/M4_2026-12-14_v12/renders/` (82 PNGs, 82 phone PNGs, 82 HTML)
- Gallery PNG: `data/exports/m4/M4_2026-12-14_v12/M4_gallery_2026-12-14.png`
- Gallery HTML: `data/exports/m4/M4_2026-12-14_v12/gallery.html`

Counts: **90 registered - 80 available - 2 partial - 8 blocked - 1 missing source - 7 missing ingestion - 0 absent calculators - 82/82 rendered - 0 failures - 19/20 families accessible.**

Earlier M4 render directories v1-v11 remain preserved.

### M3 exports retained

1. `data/exports/m3/2026-12-14/m3_002_pace_vs_ppp_095541.png`
2. `data/exports/m3/2026-12-14/m3_003_usage_vs_ts_095649.png`
3. `data/exports/m3/2026-12-14/m3_004_three_point_snipers_095550.png`
4. `data/exports/m3/2026-12-14/m3_005_team_matchup_095554.png`
5. `data/exports/m3/2026-12-14/m3_006_positional_matchup_095558.png`
6. `data/exports/m3/2026-12-14/m3_007_recent_form_095602.png`

M3 gallery: `data/exports/m3/2026-12-14/M3_gallery_2026-12-14.png` plus `gallery.html` and `gallery_manifest.json`.

## Validation state

- Canonical ideas: 90. No custom validation idea remains.
- Favorites and idea activities were cleared after browser testing so discovery starts unsuppressed.
- M4 validation project 9 remains: `M4 validation · Does Faster Mean More Efficient?`, with its earlier PNG and phone export.
- M3 projects 2-7 remain unchanged and editable.
- `data/history/raw/` is local, gitignored cache.

## Test results

| Check | Result |
|---|---|
| `pytest -q` | **58 passed** |
| `test_m4.py` | **20 passed** |
| `manage.py check` | 0 issues |
| `manage.py makemigrations --check --dry-run` | No changes detected |
| `manage.py verify_workspace` | Pass; only pre-existing R14 gaps |
| `manage.py build_m3_gallery` | 6/6 M3 exports |
| `npm.cmd run typecheck` | Pass |
| `npm.cmd run build` | Pass |
| `manage.py export_m4_matrix` | 90 - 80 - 2 - 8 - 0 - 82/82 - 0 failures |

Browser validation: library counts/filters/favorites, historical preview, blocked share detail, career detail, two-card peak profile, #48 phone layout, #84 hidden/revealed answer, discovery weights/explanations, M3 project 2 preview/save, and 390px library/detail/discovery pages. No console errors or unexpected API 4xx.

## Known limitations

1. **Seven ingestion blockers**: #15, #16, #35, #51, #52, #55, #56. The upstream game-log data exists, but safe M4.1 ingestion is not enabled; no estimates are ranked as exact.
2. **One source blocker**: #78 historical center three-point/assist splits do not exist in the normalized source.
3. **Two partials**: #32 uses the latest completed season because current `ast_pct` is zero; #57 is team-level.
4. **Histogram family has no computable idea** after the CV correction; 19/20 families are accessible. The renderer is not missing.
5. **Three alternate chart treatments** are not independent primitives; if the original list required 20 independent primitives, that remains unmet and is reported.
6. **Single-slide quiz limitation**: #84/#85 can hide or reveal, but cannot show both question and answer in one PNG; two-slide reveal is M5.
7. **Historical cache is local**: a fresh clone must run `sync_history`; without it, historical ideas block honestly.
8. **No M5+ scope**: no carousel builder, calendar automation, auto-publishing or AI caption service.
9. **No external publishing, deployment, pushes, credential access, paid services or backend changes.**

## Resume protocol

Read `docs/M4.1_REVIEW.md`, `docs/M4.1_CHART_AUDIT.md`, this file, `docs/M4_REVIEW.md` and `docs/M3_REVIEW.md`. Run:

```powershell
.\.venv\Scripts\python.exe studio\manage.py check
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe studio\manage.py export_m4_matrix
npm.cmd --prefix studio\frontend run typecheck
npm.cmd --prefix studio\frontend run build
```

Inspect `data/exports/m4/M4_2026-12-14_v12/matrix.json` and `gallery.html`. If historical data is missing, run `manage.py sync_history` (bounded, cached). Do not start M5 before user review.
