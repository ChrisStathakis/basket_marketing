# Catch & Stats Studio — Implementation Progress

Last updated: 2026-12-14 (Europe/Athens)
Current milestone: **M3 (Phase 4A) functional MVP — complete, awaiting review**
Current phase: **Six approved workflows as editable, snapshot-bound Studio projects**
Next action: **User review of the M3 acceptance matrix, six final PNGs and gallery. Do not begin M4.**

## Completion summary

| Scope | Status | Acceptance |
|---|---|---:|
| M1 — Phases 0–2 | Complete | 14 / 14 |
| M2.2 — final visual polish | Approved by user | 12 / 12 |
| M3 — Phase 4A functional MVP | Complete, awaiting review | 6 / 6 templates + cross-cutting checks |
| Full roadmap M1–M8 | 3 / 8 milestones | M4 not started |

M4+ is not implemented: no 90-idea registry, discovery engine, carousel builder, calendar automation, automatic publishing or AI caption service.

## M3 — what was built

### Data and models

- `content.Project`: frozen `data_bundle`, normalized `config`, evidence summary, headline, subtitle, Instagram/Facebook captions, `claims_stale`, snapshot FK.
- `exports.ProjectExport`: project FK, unique PNG path, 1080×1350 dimensions, source/filters/sample/signature metadata, HTML and phone-preview paths.
- Migrations `content.0002_project` and `exports.0002_projectexport` applied.
- `analytics/services/m3.py`:
  - builds a compact active-season bundle (teams, team aggregates, players, confirmed upcoming fixtures, Monday–Sunday weeks and completed-game form);
  - six data-driven evidence builders with units, qualifications, sample sizes, findings and warnings;
  - deterministic Instagram/Facebook captions;
  - signature-based stale-copy detection;
  - shared 1080×1350 HTML/SVG renderer built on the approved M2.2 visual language.
- `analytics/m3_api.py`: project create/list/detail/save/preview/export, render route, exports list, templates/options endpoints.
- Playwright export: fresh timestamped PNG, 390×488 phone preview, saved HTML, layout/footer overflow gate, dimension/integrity checks, metadata.
- Gallery command `build_m3_gallery`.

### Studio UI

- `/create`: six approved template cards, data status (API, active season, snapshot, data date, last sync) and manual “Refresh global data”.
- `/projects`: saved project list with stale flags and export counts.
- `/projects/:id`:
  - template-specific controls (weeks, confirmed fixtures, teams, players, highlights, min games/minutes/attempts, usage/volume thresholds, metrics, featured position, form window, takeaway/details);
  - live draft iframe preview, Feed 1080 / Phone 390 toggle;
  - editable headline and subtitle;
  - deterministic editable Instagram/Facebook captions with regenerate;
  - Evidence tab with source, filters, sample, units, qualifications and warnings;
  - Save, Export PNG, Exports history, frozen-snapshot and stale-copy warnings.
- `/exports`: M3 project exports plus the preserved M2.2 archive.
- Existing dashboard, Matchup Center, Data Manager, Asset Library, Settings and legacy routes remain.

## Approved visual rules retained

- Orange Wednesday / blue-turquoise Sunday identity.
- Recognizable short team names and API abbreviation fallback marks; full names retained.
- Recent Form actual **G5 endpoint values**: ASVEL −37.8, Dubai +28.1; five-game averages separately: ASVEL −28.1, Dubai +10.0.
- Independent Recent Form opponent schedules and dates retained.
- Positional values on the **team-possession** denominator; descriptive, no predictive “edge”.
- No ORTG vs DRTG scatter.
- Source, data date, fixture date/round, sample, units and qualifications remain on public graphics.
- Direct chart labels increased to 26px; Usage reference lines use a clean under-chart legend for phone legibility.

## Current data and final M3 snapshot

- Active season: `2026-2027` (API id 6), resolved dynamically.
- Current validated snapshot: **#3**, 13 Dec 2026, status success.
- Data: 20 current team-season rows, 361 player-season rows (277 min-5-GP qualified), 380 games (160 completed / 220 upcoming), 320 completed team-game rows.
- Frozen M3 projects use snapshot #3. The earlier pinned M2.2 snapshot #1 remains preserved.
- M3 form rows are completed games only; no upcoming game ids appear in recent-form data.
- Confirmed upcoming weeks: 16, including six double-round weeks. The current week 14–20 Dec 2026 has 20 games over Rounds 17–18.

## Final M3 exports

All native PNGs are 1080×1350; phone files are 390×488.

1. `D:\projects\potential_projects\videos\data\exports\m3\2026-12-14\m3_002_pace_vs_ppp_095541.png`
2. `D:\projects\potential_projects\videos\data\exports\m3\2026-12-14\m3_003_usage_vs_ts_095649.png`
3. `D:\projects\potential_projects\videos\data\exports\m3\2026-12-14\m3_004_three_point_snipers_095550.png`
4. `D:\projects\potential_projects\videos\data\exports\m3\2026-12-14\m3_005_team_matchup_095554.png`
5. `D:\projects\potential_projects\videos\data\exports\m3\2026-12-14\m3_006_positional_matchup_095558.png`
6. `D:\projects\potential_projects\videos\data\exports\m3\2026-12-14\m3_007_recent_form_095602.png`

Gallery:

- `D:\projects\potential_projects\videos\data\exports\m3\2026-12-14\M3_gallery_2026-12-14.png`
- `D:\projects\potential_projects\videos\data\exports\m3\2026-12-14\gallery.html`
- `D:\projects\potential_projects\videos\data\exports\m3\2026-12-14\gallery_manifest.json`

## Test results

| Check | Result |
|---|---|
| `pytest -q` | **38 passed** (22 existing + 16 M3) |
| `manage.py check` | 0 issues |
| `manage.py verify_workspace` | pass |
| `npm run typecheck` | pass |
| `npm run build` | pass |
| `manage.py build_m3_gallery` | 6/6 latest exports |
| Native export dimensions | 6/6 at 1080×1350 |
| Phone preview dimensions | 6/6 at 390×488 |
| Preview/export pixel parity | 0.0 mean difference for all six |
| Public-copy scan | no forbidden internal terms |
| Browser validation | all six create/change/edit/save/reopen/export flows |

## Known limitations

1. **Player games qualification is source-level.** The data layer provides a min-5-GP flag, not arbitrary player game counts. Player templates use that flag plus configurable minutes and attempts; team templates expose arbitrary completed-game minimums.
2. **Recent Form insufficiency not reachable with current live data.** All teams have 16 completed games; the synthetic M3 test covers the insufficient-window state.
3. **No authentic team logos/photos/team colors.** The system exposes none. Recognizable abbreviation slots, short/full names and approved series palettes are used; licensed upload space remains reserved.
4. **Local export dependency.** Playwright/Chromium must be available. Failures are explicit and do not create a fake export.
5. **Local single-user Studio.** No authentication, collaboration or remote deployment in M3.
6. **No M4 scope.** No 90-idea registry, discovery, carousel, calendar, automatic publishing or AI caption service.
7. **No publishing, push, deployment or external backend changes.**
8. **Pre-existing R14 gap.** 42 legacy asset rows and 3 document rows point to files missing before M1; all non-R14 paths resolve.

## Resume protocol

Read this file, `docs/M3_REVIEW.md`, `docs/M2_VISUAL_REVIEW.md` and `docs/METRIC_DICTIONARY.md`, then run tests and `verify_workspace`.
Do not start M4 or expand to 90 ideas until the user has reviewed M3.
