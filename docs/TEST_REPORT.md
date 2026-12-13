# Test Report — M1/M2

Date: 2026-12-13
Environment: Windows, Python 3.12.10, Django 5.2.18, Node 24, Playwright Chromium 140.

## Commands and results

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe studio\manage.py check` | System check identified no issues (0 silenced) |
| `.\.venv\Scripts\python.exe studio\manage.py migrate` | All migrations applied |
| `.\.venv\Scripts\python.exe studio\manage.py sync_data --json` | success; 20 team-season rows, 361 player-season rows, 380 fixtures, 160 completed, 220 upcoming, 760 team-game rows, 0 quality issues |
| `.\.venv\Scripts\python.exe -m pytest -q` | 17 passed |
| `.\.venv\Scripts\python.exe studio\manage.py verify_workspace` | `ok: true`; archive 10/10 verified; backup hash matches manifest; 6 prototypes 1080×1350; all HTTP smoke routes 200 |
| `.\.venv\Scripts\python.exe studio\manage.py export_prototypes` | 6/6 valid, 1080×1350, no DOM overflow |
| `npm.cmd run typecheck` | pass |
| `npm.cmd run build` | pass; `app.js` 214 KB, `app.css` 13 KB |
| Playwright route crawl (all ten navigation routes) | all load; 0 console errors |
| Data Manager sync button click | success; no console errors; dashboard updated |
| CSRF-protected `POST /studio-api/v1/sync/` | 200; snapshot id 2; identical counts and zero issues |
| Legacy `/legacy/`, `/legacy/calendar/`, `/legacy/credentials/`, `/legacy/publish/` | 200 |
| Legacy asset `/assets/teams/olympiacos-piraeus/posts/01_feed_4x5.png` | 200 image/png |
| New `/studio-assets/branding/logo.png` | 200 image/png |
| `/static/studio/assets/app.js`, `app.css` | 200 |
| 18 preserved legacy JS scripts (`node --check`) | 0 failures |
| Archived `puppeteer-core` + `build/ff.js` | load successfully |

## Test coverage

- Legacy URL regression and old redirects.
- CSRF enforcement on synchronization.
- New SPA routes and `/asset-library/`.
- Health endpoint.
- Metric formulas: safe conversion, PPP, PPP differential, positional shares, records.
- Quality gate: duplicate games, completed-score conflicts, positional-sum differences.
- Sync failure preserves the current snapshot and records a failed SyncRun.
- Archive manifest and bundle verification.

## Manual/visual checks

- Six full-resolution PNGs and six 390×488 mobile previews inspected.
- Defects found and corrected: aggregate id bug, wrong positional fixture, overlapping/clipped labels, footer overlap, mobile type scale.
- Dashboard, Data Manager, Asset Library, Ideas, Matchups and Exports inspected in Chromium.
- Dashboard prototype list now shows exactly the six latest registered exports.
