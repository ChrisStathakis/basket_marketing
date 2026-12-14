# Catch & Stats Content Studio

Local EuroLeague content production Studio for Catch & Stats. M1 through M7 are complete and frozen; **M8 (Phases 14-15: final QA, audit and Windows packaging) is complete and awaiting final review.**

- 90 canonical ideas (60 Wednesday / 30 Sunday), all computed and rendered in the current validated workspace.
- On-demand **Generate Wednesday Content** and **Generate Sunday Preview** save editable Drafts; nothing is published or scheduled automatically.
- Evidence-backed editor, deterministic English copy studio with validation, responsive native/square/story exports and ZIP history, and a local Europe/Athens content calendar.
- Windows one-click install and start launchers in the workspace root.

## Quick start on Windows

From any working directory (paths with spaces are supported):

```bat
"D:\projects\potential_projects\videos\install_studio.bat"
"D:\projects\potential_projects\videos\start_studio.bat"
```

`install_studio.bat` creates/uses the isolated `.venv`, installs the pinned Python and frontend dependencies, builds the frontend, verifies Playwright Chromium, creates a safe SQLite backup of any existing `studio\db.sqlite3`, applies migrations and runs checks. `start_studio.bat` checks prerequisites/database readiness, reuses an already-running Studio or reports port conflicts with an actionable message, starts a loopback-only waitress server on `127.0.0.1:8000` (or a supplied port), waits for a bounded health check and opens `http://127.0.0.1:8000/` in the default browser. Normal startup never reinstalls packages.

See [docs/INSTALLATION.md](docs/INSTALLATION.md) for prerequisites, port selection, data bootstrap commands and troubleshooting, and [docs/BACKUP_RESTORE.md](docs/BACKUP_RESTORE.md) for backup/restore details.

## Local URLs

When Studio is running at `http://127.0.0.1:8000`:

- Studio dashboard: `http://127.0.0.1:8000/`
- Create Content: `http://127.0.0.1:8000/create`
- Generate Wednesday: `http://127.0.0.1:8000/generate/wednesday`
- Generate Sunday: `http://127.0.0.1:8000/generate/sunday`
- Discover Insights: `http://127.0.0.1:8000/discover`
- Ideas Library: `http://127.0.0.1:8000/ideas` (90 ideas)
- Matchup Center: `http://127.0.0.1:8000/matchups`
- My Projects: `http://127.0.0.1:8000/projects`
- Content Calendar: `http://127.0.0.1:8000/calendar`
- Export Center: `http://127.0.0.1:8000/exports`
- Data Manager (explicit live sync): `http://127.0.0.1:8000/data`
- Legacy Studio (unchanged): `http://127.0.0.1:8000/legacy/`
- M8 audit gallery: `http://127.0.0.1:8000/studio-exports/m8/M8_2026-12-15_audit/gallery.html`
- M7 gallery: `http://127.0.0.1:8000/studio-exports/m7/M7_2026-12-14_gallery/gallery.html`
- M6 gallery: `http://127.0.0.1:8000/studio-exports/m6/M6_2026-12-14_gallery/gallery.html`

## Local snapshot revalidation vs live sync

Two separate actions exist and are visibly distinguished in the UI and docs:

- **Refresh validated data (local)** in the M7 generation wizards only re-validates the frozen local snapshot. It makes **0 external calls**, never mutates snapshots and never changes frozen projects. It shows stale/offline fallback warnings when relevant.
- **Data Manager -> Sync data** is the explicit read-only live fetch from the public Catch & Stats API. A successful sync writes a new validated snapshot used by new projects only; existing saved projects and exports keep their frozen bundle. The wizards link directly to Data Manager (`Data Manager - Live sync`).

## Data bootstrap for a fresh workspace

The validated snapshot, historical cache, game-log cache and exports live under gitignored `data/` and `studio/db.sqlite3`. A fresh clone or clean install starts with an empty database and no validated snapshot:

1. Open Data Manager and click **Sync data** (or run `.\.venv\Scripts\python.exe studio\manage.py sync_data --json`) to fetch the active-season snapshot.
2. Run `.\.venv\Scripts\python.exe studio\manage.py sync_history` for the ten completed seasons used by historical ideas (bounded, cached under `data/history/raw/`).
3. Run `.\.venv\Scripts\python.exe studio\manage.py sync_game_logs` for exact completed-game player logs and active-season player analytics (bounded, cached under `data/history/game_logs/`; first run 161 requests max, repeat runs 0 requests).
4. Refresh the canonical registry when needed: `.\.venv\Scripts\python.exe studio\manage.py sync_idea_registry`.

If historical or game-log caches are absent, affected ideas return honest missing-ingestion blocks rather than estimates.

## M8 final audit result

- **90 / 90** canonical ideas available and rendered as full coverage: 60 Wednesday / 30 Sunday; 0 partial; 0 missing-source; 0 missing-ingestion; 0 implementation gaps.
- All 10 M4.1 blocked/partial IDs rechecked and resolved with supported data: #15, #16, #32, #35, #51, #52, #55, #56, #57, #78. The histogram family is now accessible via #55, so **20 / 20** chart families have a computable render (19 distinct renderer functions, 17 base primitives, 3 alternate treatments).
- M8 audit: 90 native 1080x1350 PNGs, 90 phone-width 390x488 review previews, 90 HTML renders; 0 overflow, 0 clipped SVG text, 0 banned public-copy terms, 0 render failures.
- Backend tests: **102 passed** (including 10 new M8 tests). Django check: 0 issues; no pending migrations; frontend typecheck/build pass.
- Browser QA: full fresh-session Wednesday and Sunday flows, 10 QA scenarios, editing/copy/locking/revisions/save/reopen/calendar/export/re-download, edge cases, 18 validation ZIPs / 75 slides audited; 0 normal console errors, 0 broken images, 12/12 mobile routes at 390px without horizontal overflow. Temporary browser projects were cleaned; validation projects 94-98 and 149-150 remain untouched.
- Launchers verified in an isolated clean workspace path with spaces: install, relaunch, already-running reuse, stop/restart persistence, safe backup on reinstall, port-conflict, missing-venv and missing-database errors.

See [docs/M8_REVIEW.md](docs/M8_REVIEW.md) for the full M1-M8 acceptance matrix, evidence, counts, residual limitations and paths.

## Manual development / verification commands

```powershell
# from the workspace root
.\.venv\Scripts\python.exe studio\manage.py check
.\.venv\Scripts\python.exe studio\manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe studio\manage.py verify_workspace
.\.venv\Scripts\python.exe studio\manage.py export_m8_audit

cd studio\frontend
npm.cmd run typecheck
npm.cmd run build
```

Existing validation projects remain at `/projects/94` through `/projects/98` (M6) and `/projects/149`, `/projects/150` (M7). Generated media, databases, backups, runtime files, credentials and exports are local/gitignored and are not committed.

## Documentation

- [docs/M8_REVIEW.md](docs/M8_REVIEW.md) - final M1-M8 acceptance review, evidence and readiness verdict
- [docs/INSTALLATION.md](docs/INSTALLATION.md) - Windows installer/startup, prerequisites and troubleshooting
- [docs/USER_GUIDE.md](docs/USER_GUIDE.md) - end-to-end Studio workflows
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) - runtime, services, data flow, models and routes
- [docs/API_REFERENCE.md](docs/API_REFERENCE.md) - external data sources and local Studio API
- [docs/METRIC_DICTIONARY.md](docs/METRIC_DICTIONARY.md) - metric definitions, units, denominators and audit notes
- [docs/CONTENT_LIBRARY.md](docs/CONTENT_LIBRARY.md) - all 90 canonical ideas, status and caveats
- [docs/DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md) and [docs/TEMPLATE_GUIDE.md](docs/TEMPLATE_GUIDE.md) - visual system, templates and formats
- [docs/BACKUP_RESTORE.md](docs/BACKUP_RESTORE.md) - backups, recovery and preserving frozen data
- [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) - honest constraints and residual limitations by ID
- [docs/TEST_REPORT.md](docs/TEST_REPORT.md) - automated, browser, ZIP and launcher verification results
- [docs/IMPLEMENTATION_PROGRESS.md](docs/IMPLEMENTATION_PROGRESS.md) - milestone progress and resume protocol
- Historical milestone records: `docs/M7_REVIEW.md`, `docs/M6_REVIEW.md`, `docs/M5.1_REVIEW.md`, `docs/M5_REVIEW.md`, `docs/M4.1_REVIEW.md`, `docs/M4.1_CHART_AUDIT.md`, `docs/M4_REVIEW.md`, `docs/M3_REVIEW.md`, `docs/M2_VISUAL_REVIEW.md`
