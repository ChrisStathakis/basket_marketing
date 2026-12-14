# Test Report — M1 / M2.2 / M3 / M4

Date: 2026-12-14
Environment: Windows, Python 3.12.10, Django 5.2.18, Node 24, Playwright Chromium.
Snapshot used by M3/M4: **#3**, 13 Dec 2026, 2026-2027.

## Final M4 checks

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q` | **52 passed** |
| `.\.venv\Scripts\python.exe -m pytest studio/tests/test_m4.py -q` | **14 passed** |
| `.\.venv\Scripts\python.exe studio\manage.py check` | **0 issues** |
| `.\.venv\Scripts\python.exe studio\manage.py makemigrations --check --dry-run` | **No changes detected** |
| `.\.venv\Scripts\python.exe studio\manage.py verify_workspace` | **Pass**; only pre-existing R14 gaps |
| `.\.venv\Scripts\python.exe studio\manage.py build_m3_gallery` | **6/6 M3 exports** |
| `.\.venv\Scripts\python.exe studio\manage.py export_m4_matrix` | **90 registered · 68 available · 8 partial · 14 blocked · 0 gaps · 76/76 rendered · 0 failures** |
| `npm.cmd run typecheck` | **Pass** |
| `npm.cmd run build` | **Pass** |

## M4 automated coverage

`studio/tests/test_m4.py` adds 14 tests:

- Exact canonical 90-row registry from `data/social-series.html`, 60 Wednesday / 30 Sunday, exact IDs/titles/metrics.
- Every row has a supported visualization, a calculation key, required data, configurable filters and a valid status.
- All 90 evidence evaluations:
  - 68 available;
  - 8 partial;
  - 14 blocked missing data;
  - 0 implementation gaps;
  - 76 successful HTML renders with no public internal abbreviations.
- All 20 visualization families represented by real computable ideas.
- Sunday ideas resolve a real confirmed upcoming fixture; no ORTG/DRTG scatter axes.
- Derived games played is not the min-5 flag; 50/40/90 thresholds; two-season historical timeline; real paired/similarity values.
- All six M3 templates still build and render.
- Discovery exact weights, score recomputation, diversity, all five component explanations.
- Repeat suppression for dismissals (14 days), creations (7 days), saved candidates and preview novelty reduction.
- M4 library/detail/preview/favorite/duplicate/create APIs.
- Idea project opens in the M3 editor, previews, saves and renders through `/studio/render/<id>/`.
- Blocked create returns 422; mutations require CSRF.
- Idea export filenames are Windows-safe (`idea:1` → `idea_1`).
- Latest matrix has 90 rows, 76 rendered PNGs and 76 phone PNGs with no overflow failures.

The all-90 tests use `studio/tests/fixtures/m4_bundle.json.gz`, a frozen gzipped copy of the real snapshot bundle (1.2 MB raw, no local paths or credentials). It is not hand-built fake data.

## M4 render matrix and gallery

Machine-readable artifacts:

- `data/exports/m4/M4_2026-12-14_v6/matrix.json`
- `data/exports/m4/M4_2026-12-14_v6/matrix.csv`
- `data/exports/m4/M4_2026-12-14_v6/summary.json`
- `data/exports/m4/M4_2026-12-14_v6/renders/` — 76 native PNGs, 76 phone PNGs, 76 saved HTML files
- `data/exports/m4/M4_2026-12-14_v6/M4_gallery_2026-12-14.png`
- `data/exports/m4/M4_2026-12-14_v6/gallery.html`

Each available/partial row records render status, overflow result, chart-node count, PNG path, phone path and HTML path. Each blocked row records the explicit missing-data reason and was not rendered with a substitute metric.

## M4 browser validation

Chromium, local Studio, real snapshot #3:

| Area | Flow exercised | Result |
|---|---|---|
| Library | 90 cards; search “Every Possession” → 1; Sunday → 30; blocked → 14; favorites-only; custom-only | passed |
| Favorite | Toggle on/off; count and card state update | passed |
| Preview modal | Real iframe render; headline, sample, status and create action | passed |
| Create | Modal → project editor → control change → preview → save | passed |
| Export | Idea project PNG **1080×1350**; phone **390×488**; unique Windows-safe filename | passed |
| Idea detail | Controls change; evidence updates to “min 10 completed games”; history; full-size preview | passed |
| Duplicate | Custom idea 1001 created from base 1; lineage visible; detail and preview work | passed |
| Discovery | 20 candidates; five 30/20/20/15/15 weights; save; dismiss; suppressed disclosure; open idea | passed |
| M3 regression | Project 2 preview and save | passed |
| M3 render routes | `/studio/render/2` through `/studio/render/7` | 200 OK |
| Mobile 390 | Library, detail, discovery; no horizontal overflow; preview modal 390px wide | passed |

No browser console errors and no unexpected API 4xx responses in the final pass.

## Defects fixed during M4

- Player field alias for idea 28.
- Ranked-bar density caused footer overflow.
- Empty 50/40/90 table produced no chart node.
- Idea 71 mixed units on one slope axis → historical record table.
- Idea 79 mixed units → labelled positional-share slope.
- Duplicate partial-data notes.
- Authored replacement-character separators → ASCII-safe season labels.
- Idea 66 chart type corrected to record table.
- Export failed on Windows because `idea:1` contained a colon; filename sanitization added.
- Mobile discovery overflowed to 397px; non-wrapping panel label fixed.
- Quadrant labels were semantically swapped.
- Slope series lacked direct labels.
- Detail serialization reported `can_preview=false` for an available idea.
- Snapshot-angle leader copy corrections.

## M3 regression status

- All 52 tests pass, including the 38 existing M2/M3 tests.
- The six M3 templates still build and render from the frozen bundle.
- M3 projects 2–7 remain saved and editable.
- M3 gallery rebuilt: **6/6** latest exports.
- Prior M2.2 v7 exports and archive are intact.

## Existing suite coverage

- SQLite backup/archive manifest verification.
- Legacy routes/assets and old redirects.
- CSRF protection.
- SPA routes and `/asset-library/`.
- Health endpoint and M3 options.
- Metric formulas and data-quality checks.
- Sync-failure snapshot preservation.
- M2.1 G5 endpoint regression; positional pair/no-edge regression; Sunday numbering.
- M3 evidence, captions, stale-copy, export wiring and project API.

## M4 limitations of this run

- Blocked ideas cannot be rendered until their datasets are normalized; they are not approximated.
- The local render gate checks canvas/footer overflow and chart presence, not editorial judgement of every headline.
- Export requires local Playwright/Chromium.
- Discovery ranking is a transparent heuristic, not a trained model.
- The M4 matrix is intentionally canonical: 90 rows, because the validation custom idea was deleted after testing.

## Links

- M4 review: `docs/M4_REVIEW.md`
- M3 review: `docs/M3_REVIEW.md`
- M2.2 review: `docs/M2_VISUAL_REVIEW.md`
- Current gallery: `data/exports/m4/M4_2026-12-14_v6/gallery.html`
- Current matrix: `data/exports/m4/M4_2026-12-14_v6/matrix.json`
