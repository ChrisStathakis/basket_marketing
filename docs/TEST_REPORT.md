# Test Report — M1 / M2.2 / M3

Date: 2026-12-14
Environment: Windows, Python 3.12.10, Django 5.2.18, Node 24, Playwright Chromium.

## Final M3 checks

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q` | **38 passed** |
| `.\.venv\Scripts\python.exe studio\manage.py check` | **0 issues** |
| `.\.venv\Scripts\python.exe studio\manage.py verify_workspace` | **pass** |
| `.\.venv\Scripts\python.exe studio\manage.py build_m3_gallery` | **6/6 latest exports** |
| `npm.cmd run typecheck` | **pass** |
| `npm.cmd run build` | **pass** |

## M3 automated coverage

`studio/tests/test_m3.py` adds 16 tests:

- Pace evidence: approved slower-pace headline when supported; claim suppression and neutral headline when top three are not all below median pace; data-driven top three and labels.
- Usage evidence: true-shooting percentage scale (not decimals); median line; Nunn/Hifi labels; high-usage group.
- Three-point evidence: Bonga accuracy and Grigonis volume labels/headline.
- Team matchup: default OLY/PAR fixture, clean takeaway, three approved metrics, no ORTG/DRTG public copy.
- Positional matchup: automatic forward focus, team-possession denominator, bright-spot takeaway, no edge claim.
- Recent Form: G5 endpoint values vs separate five-game averages; G3 window labels and 3-game averages; insufficient-window warning with a partial form set.
- Config normalization: clamps, invalid highlight ids removed, boolean handling.
- Default fixture selection: role-specific selections (team, positional, recent form).
- Captions: deterministic, source/filters traceable, Instagram and Facebook distinct, custom headline reflected.
- Evidence signature changes when inputs change.
- API create/options/list/detail/preview/save/render; CSRF required.
- Snapshot refresh simulation: saved project evidence/headline unchanged; stale state reported.
- Export wiring: same HTML renderer used; unavailable evidence blocks export.

## Existing suite

- SQLite backup/archive manifest verification.
- Legacy routes/assets and old redirects.
- CSRF protection.
- SPA routes and `/asset-library/`.
- Health endpoint.
- Metric formulas and data-quality checks.
- Sync-failure snapshot preservation.
- M2.1 G5 endpoint regression.
- Positional pair/no-edge regression.
- Sunday numbering.

## M3 browser validation

All six workflows were exercised from `/create` in Chromium:

| Template | Inputs exercised | Result |
|---|---|---|
| Pace | min games 30 → unavailable; ASVEL highlight; restore | passed |
| Usage | 40 MPG → unavailable; 35% usage changed leader; Nunn highlight; caption edit/reload | passed |
| Three-Point | 300 attempts → unavailable; 50-attempt floor changed headline | passed |
| Team | current double-round week; week 21; Real Madrid–Bayern fixture; min games 40 → unavailable; stale-copy warning | passed |
| Positional | Guards focus; ASVEL–Dubai fixture; min games 40 → unavailable | passed |
| Recent Form | G5/averages; 3-game window → G3; OLY/PAR fixture; restore | passed |

All six were then saved, reopened, reset to evidence copy, regenerated captions and exported. A simulated newer global snapshot (#4) showed the frozen-snapshot warning while the project stayed on snapshot #3; the original current snapshot #3 was restored afterward.

## Export and visual QA

- Six native PNGs: **1080×1350**.
- Six phone previews: **390×488**.
- Preview/export parity: fresh screenshots of `/studio/render/<id>/` at 1080×1350 compared with the final PNGs: **0.0 mean pixel difference, max 0** for all six.
- Public visible-text scan: no `snapshot`, `ppp`, `ortg`, `drtg`, `matchup edge`, `validation` or `descriptive comparison`.
- Native and phone renders inspected for all six.
- Defects fixed during M3:
  - Usage chart y-axis plotted true-shooting decimals instead of percentages.
  - Pace median label collided with the leader label.
  - Scatter reference labels were drawn underneath data dots.
  - Usage median label was replaced with a clean dashed-line legend for phone legibility.
  - Team finding date changed from raw ISO to a readable date.

## M2.2 regression status

The approved M2.2 v7 exports and tests remain intact:

- `test_recent_form_endpoint_labels_are_g5_values_not_averages`
- `test_recent_form_aligns_shared_game_order_but_keeps_team_specific_schedules`
- `test_recent_form_requires_five_completed_games_per_team`
- `test_positional_comparison_pairs_correct_values_and_has_no_edge_claim`
- `test_sunday_numbering_is_dynamic_and_unique`

M2.2 final paths remain under `data/exports/prototypes/M2.2_2026-12-14_v7/`.

## M3 final paths

Native PNGs:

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

## Limitations of this test run

- Recent Form's live-data insufficient-window state cannot be triggered because every current team has 16 completed games; the automated synthetic test covers it.
- The global refresh button uses the existing live Catch & Stats sync. The no-silent-change behavior was verified by creating a simulated newer current snapshot rather than mutating the live external data.
- Export tests use local Playwright/Chromium. Browser availability is an environment dependency, not a shipped cloud service.
