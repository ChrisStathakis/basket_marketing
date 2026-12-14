
# Test Report - M1 / M2.2 / M3 / M4 / M4.1 / M5

## M5 final checks (latest)

Date: 2026-12-14 (Europe/Athens). Snapshot #3. M5 phases 7?9.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q` | **63 passed** |
| `.\.venv\Scripts\python.exe -m pytest studio/tests/test_m5.py -q` | **5 passed** |
| `.\.venv\Scripts\python.exe studio\manage.py check` | **0 issues** |
| `.\.venv\Scripts\python.exe studio\manage.py makemigrations --check --dry-run` | **No changes detected** |
| `npm.cmd --prefix studio\frontend run typecheck` | **Pass** |
| `npm.cmd --prefix studio\frontend run build` | **Pass** |
| `.\.venv\Scripts\python.exe studio\manage.py export_m5_gallery` | **4 projects / 18 slides / gallery + manifest** |

M5 browser validation: dashboard status/discoveries/fixtures/recent projects; 18-week Matchup Center including empty weeks; opponent analysis; two-game Sunday carousel; Wednesday full-sequence preview; quiz question/reveal no leakage; single-image gallery; M3 project 2 open/save; partial idea 32 open/save; M4 90-idea library and 20 discovery candidates; 390px dashboard, Matchup Center, carousel, quiz, single, Create, Ideas and Discovery with no horizontal overflow or console errors.

M5 gallery: `data/exports/m5/M5_2026-12-14_gallery_v2/gallery.html`, `gallery.png`, `manifest.json`. Four isolated projects: 23 Wednesday (5 slides), 24 Sunday (6), 25 quiz/reveal (6), 26 single (1). 18 native PNGs at 1080?1350, 18 phone PNGs at 390?488, 18 HTML files. Export sequences never overwrite prior files.

M5 limitations: tip times are Time TBC; no explicit postponement flag; verified rivalry/history only when a current-season H2H exists; chart axis labels stay evidence-bound; single-image quiz is question-only; M6 export center/ZIP/calendar/publishing not started.

## M4.1 final checks


Date: 2026-12-14
Environment: Windows, Python 3.12.10, Django 5.2.18, Node 24, Playwright Chromium.
Snapshot: #3, 13 Dec 2026, 2026-2027. Historical: 10 completed seasons, 2016-17 through 2025-26.

## Final M4.1 checks

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q` | **58 passed** |
| `.\.venv\Scripts\python.exe -m pytest studio/tests/test_m4.py -q` | **20 passed** |
| `.\.venv\Scripts\python.exe studio\manage.py check` | **0 issues** |
| `.\.venv\Scripts\python.exe studio\manage.py makemigrations --check --dry-run` | **No changes detected** |
| `.\.venv\Scripts\python.exe studio\manage.py verify_workspace` | **Pass**; only pre-existing R14 gaps |
| `.\.venv\Scripts\python.exe studio\manage.py build_m3_gallery` | **6/6 M3 exports** |
| `.\.venv\Scripts\python.exe studio\manage.py export_m4_matrix` | **90 - 80 available - 2 partial - 8 blocked - 0 absent calculators - 82/82 rendered - 0 failures** |
| `npm.cmd --prefix studio\frontend run typecheck` | **Pass** |
| `npm.cmd --prefix studio\frontend run build` | **Pass** |

## Final matrix

- `data/exports/m4/M4_2026-12-14_v12/matrix.json`
- `data/exports/m4/M4_2026-12-14_v12/matrix.csv`
- `data/exports/m4/M4_2026-12-14_v12/summary.json`
- `data/exports/m4/M4_2026-12-14_v12/renders/` — 82 PNGs, 82 phone PNGs, 82 HTML files
- `data/exports/m4/M4_2026-12-14_v12/M4_gallery_2026-12-14.png`
- `data/exports/m4/M4_2026-12-14_v12/gallery.html`

Counts: registered 90; available 80; partial 2; blocked 8 (1 missing source + 7 missing ingestion); absent calculators 0; rendered 82; overflow failures 0; 20 families implemented; 19/20 families accessible; 17 base primitives; 3 alternate treatments.

## M4.1 automated coverage

`studio/tests/test_m4.py` adds 20 tests:

- exact 90-row canonical registry and 60/30 split;
- 80/2/1/7/0 status taxonomy and configurable filters;
- source `cv` is not scoring variation, no `scoring_sd`, no missing-to-zero claim;
- #16/#35 share-in-games-played blocked, plus a missed-game fixture regression;
- ten completed historical seasons, dynamic labels, 176 team-seasons and 3,195 player-seasons;
- real #10/#30/#40/#58/#73/#75/#76/#77/#80 data shapes;
- #72 two peak profiles and #58 two series;
- #48/#49 large paired layout with marks, date, opponent and shared scale;
- #84/#85 hidden-by-default and explicitly revealed answers;
- 20-family audit (19 renderer functions, 17 primitives, 3 alternates, histogram blocked);
- all 90 evidence evaluations and 82 clean renders with public-copy scan;
- discovery weights/repeat suppression on the 82-idea active pool;
- library/detail/preview/favorite/duplicate/create APIs;
- M3 project editor compatibility, save, preview and render for an idea project;
- blocked create 422, CSRF and Windows-safe export filenames;
- latest v12 matrix and every native/phone file.

The all-90 tests use `studio/tests/fixtures/m4_bundle.json.gz`, a gzipped copy of the real frozen snapshot plus completed-season history.

## M4.1 browser validation

Chromium, local Studio:

| Area | Flow exercised | Result |
|---|---|---|
| Library | 90 cards; 90/80/2/8/0 counts; blocked card 1 source + 7 ingestion; missing-source 1; missing-ingestion 7; favorite on/off | passed |
| Historical preview | #10 Decade of Pace iframe and headline | passed |
| Blocked integrity | #16 no iframe; exact participation reason | passed |
| Career | #40 preview, controls and history | passed |
| Peak pair | #72 two profile cards in iframe | passed |
| Mobile pair | #48 Phone 390; large cards, fixture date, marks, shared scale; no overflow | passed |
| Quiz reveal | #84 hidden summary; answer hidden; reveal expands; reveal control removes summary and shows answer | passed |
| Discovery | 20 candidates; five weights; five explanation rows | passed |
| M3 regression | Project 2 preview and save | passed |
| Mobile | `/ideas`, `/ideas/48`, `/ideas/72`, `/discover` at 390px; no horizontal overflow; console clean | passed |

No browser console errors and no unexpected API 4xx in the final pass.

## Defects found and fixed in M4.1

- #16/#35 estimated share formulas removed and blocked.
- #15/#55 source CV no longer presented as scoring SD/CV.
- Historical 3PA series was missing from #75; added from ten seasons of team-game totals.
- #80 ranked bar overflow reduced to 12 rows; labels widened; detail only for top three.
- #75 endpoint labels collided; replaced with a legend.
- #50 stacked shares and #71 record tables enlarged for sparse rows.
- #48/#49 tiny paired chart replaced with large team cards, fixture band, marks/date and shared scale.
- #72 single profile card replaced with two peak-season cards matching the canonical metric.
- #58 added the scoring series and legend to match "Minutes and scoring over time".
- #84/#85 answers hidden by default with a reveal control; single-slide limitation documented.
- Public notes simplified; internal field names removed from public copy.
- Historical labels are dynamic; no hardcoded 2025-26/2026-27 in the calculators.

## M3 regression status

- 58 tests pass, including the six M3 workflow evidence tests.
- Projects 2-7 remain saved and editable.
- Project 2 opened, previewed and saved in Chromium.
- M3 gallery: 6/6 latest exports.
- M2.2 v7 archive and prior M3/M4 exports remain in place.

## Limitations of this run

- Seven ingestion blockers remain; player game logs and exact participation are not ingested.
- One source blocker remains (#78 historical center three-point/assist splits).
- #32 is a latest-completed-season fallback; #57 is team-level.
- Histogram family is implemented but no idea is computable after the CV correction; 19/20 accessible.
- Three alternate chart treatments are not independent primitives.
- Single-slide quizzes cannot show question and answer together; two-slide reveal is M5.
- Historical raw cache is local and ignored; run `sync_history` on a fresh workspace.
- Export requires local Playwright/Chromium.

## Documentation

- `docs/M4.1_REVIEW.md`
- `docs/M4.1_CHART_AUDIT.md`
- `docs/IMPLEMENTATION_PROGRESS.md`
- `docs/M4_REVIEW.md`
- `docs/M3_REVIEW.md`
- `docs/M2_VISUAL_REVIEW.md`
- `docs/API_REFERENCE.md`
- `docs/ARCHITECTURE.md`
- `docs/METRIC_DICTIONARY.md`
- `docs/KNOWN_LIMITATIONS.md`
