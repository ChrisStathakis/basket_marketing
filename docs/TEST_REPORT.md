# Test Report — M1/M2/M2.1/M2.2

Date: 2026-12-14
Environment: Windows, Python 3.12.10, Django 5.2.18, Node 24, Playwright Chromium 140.

## Final M2.2 checks

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q` | **22 passed** |
| `.\.venv\Scripts\python.exe studio\manage.py check` | 0 issues |
| `.\.venv\Scripts\python.exe studio\manage.py export_prototypes_m22` | 6/6 valid; 1080×1350; no overflow/footer collision |
| `.\.venv\Scripts\python.exe studio\manage.py verify_workspace` | **`ok: true`**; six M2.2 prototypes at 1080?1350 |
| `npm.cmd run typecheck` | pass |
| `npm.cmd run build` | pass |
| Native and 390px visual review | all six inspected; final v7 |

## M2.2 regressions

- `test_recent_form_endpoint_labels_are_g5_values_not_averages`: verifies rendered G5 labels use **G5 DUB +28.1** and **G5 ASV −37.8**, not averages **+10.0 / −28.1**.
- `test_recent_form_aligns_shared_game_order_but_keeps_team_specific_schedules`: different dates/opponents retained.
- `test_recent_form_requires_five_completed_games_per_team`.
- `test_positional_comparison_pairs_correct_values_and_has_no_edge_claim`.
- `test_sunday_numbering_is_dynamic_and_unique`.

## Existing suite

- SQLite backup/archive manifest verification.
- Legacy routes/assets and old redirects.
- CSRF protection.
- New SPA routes and `/asset-library/`.
- Health endpoint.
- Metric formulas and data-quality checks.
- Sync-failure snapshot preservation.

## Visual QA

- Six native 1080×1350 PNGs inspected.
- Six 390×488 phone previews inspected.
- Defects fixed in M2.2: wrong G5 labels, recent-form footer collision, 3P label/floor collision, usage median label, positional unused gap, technical public copy.
- M2.1 vs M2.2 comparison: `data/exports/prototypes/M2.2_2026-12-14_v7/comparison_m21_vs_m22.png`.
