# Test Report — M1/M2/M2.1

Date: 2026-12-13
Environment: Windows, Python 3.12.10, Django 5.2.18, Node 24, Playwright Chromium 140.

## Final M2.1 checks

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q` | **21 passed** |
| `.\.venv\Scripts\python.exe studio\manage.py check` | 0 issues |
| `.\.venv\Scripts\python.exe studio\manage.py export_prototypes_m21` | 6/6 valid; 1080×1350; no DOM overflow/footer overlap |
| `npm.cmd run typecheck` | pass |
| `npm.cmd run build` | pass |
| Pinned snapshot equivalence | 4/4 raw payload hashes match |
| Native + 390px visual review | all six inspected; final v2 fixes applied |
| Legacy routes/assets | previously verified; unchanged |
| CSRF sync | previously verified; unchanged |

## M2.1 regression tests

- `test_recent_form_aligns_shared_game_order_but_keeps_team_specific_schedules`
- `test_recent_form_requires_five_completed_games_per_team`
- `test_positional_comparison_pairs_correct_values_and_has_no_edge_claim`
- `test_sunday_numbering_is_dynamic_and_unique`

## Existing suite

- Legacy routes and old redirects.
- CSRF protection.
- New SPA routes and `/asset-library/`.
- Health endpoint.
- Metric formulas.
- Quality gate.
- Sync-failure snapshot preservation.
- Archive manifest.

## Visual QA

- Six native 1080×1350 PNGs inspected.
- Six 390×488 phone previews inspected.
- Defects found and fixed in M2.1: 3P label collision, recent-form endpoint clipping, positional footer overlap, dynamic numbering, headline support, recent-form schedule alignment.
- Before/after gallery: `data/exports/prototypes/M2.1_2026-12-13_v2/comparison_v6_vs_m21.png`.
