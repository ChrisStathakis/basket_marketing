# Catch & Stats Content Studio

Local EuroLeague content production Studio for Catch & Stats. M1 through M8, M9.3 v2, M9.4–M9.9 and **M9.10 Final QA and Packaging** are complete; **M9.10 is awaiting review.**

- 90 canonical ideas (60 Wednesday / 30 Sunday), all computed and rendered in the validated workspace.
- On-demand **Generate Wednesday Content** and **Generate Sunday Preview** save editable Drafts; nothing is published or scheduled automatically.
- Evidence-backed editor, deterministic English copy studio with validation, responsive native/square/story exports and ZIP history, and a local Europe/Athens content calendar.
- Windows one-click install and start launchers in the workspace root.
- **M9.3 approved examples:** six silent 1080×1920 30 fps H.264 prototypes (V01–V06) with deterministic native component animation, gallery, thumbnails, storyboards, source_data and validation under `data\exports\m9\prototypes\M9_2026-12-21_prototypes_v2\` (retained untouched).
- **M9.4 Video Studio:** integrated dashboard/editor at `/video` and `/video/<id>` — all six templates as editable snapshot-pinned compositions, scene list, live deterministic portrait preview, frame-accurate zoomable timeline, properties (copy, data controls, chart/animation/easing/speed/delay, transitions, colors/fonts/background/logo, safe-zone preview overlay), drag+keyboard reorder, duplicate/remove/add compatible scenes, scene lock, undo/redo, autosave + local draft recovery, revision restore, explicit before/after data refresh with cancel/apply + stale-claim warnings, and bounded local silent MP4 export/download with progress, validation and actionable errors. New validation gallery: `data\exports\m9\studio\M9_2026-12-21_studio_v1\gallery.html`.
- **M9.5 Convert to Reel:** `Convert to Reel` actions in the single-post editor, carousel editor and My Projects list open a shared modal with 15s Quick Stat / 30s Standard Reel default / 45s Extended Reel / 60s Weekly Preview presets, three animation styles, editable storyboard (scene inclusion, locked-content enforcement, quiz/reveal pairing, headline overrides), honest duration/readability conflict explanations, live deterministic preview, unsaved-edit Save-or-saved-revision prompt, cancellation without source mutation, idempotent creation and pinned source/revision/snapshot provenance. Underlying evidence and ordered slides compile to native animated chart/text scenes (not screenshot pans) with M9.4 editing, revisions, preview and silent MP4 export; converted reels are independent and refresh-disabled. New versioned gallery: `data\exports\m9\studio\M9_2026-12-21_convert_v1\gallery.html`. M9.6 is built on top of it; M9.7+ has not started.
- **M9.6 Video Template Library:** integrated searchable `/video/templates` library connected to the 90-idea Ideas Library with 20 reusable native-motion templates (T01-T20, exact default durations 15/20/25/30/45/60s with allowed alternatives), live deterministic previews, editable M9.4 composition creation, pinned provenance (refresh disabled), duration/readability conflict handling, quiz secrecy, confirmed-upcoming fixtures only, observed-history ranking race and weekly discoveries. Compiler-confirmed 90-idea matrix (JSON/CSV: 373 supported pairs, 90 compatible, 0 blocked), native animated histogram support for #55 using offline cached real logs (160/170 games, 3,829 rows, zero network) with explicit legacy missing-log blocking. 20/20 full 1080x1920 CFR30 production template MP4s + 91/91 validated 540x960 24fps draft QA idea samples (clearly labelled draft, not production), browser QA 16/16 in installed Chrome, Chrome playback 111/111, preservation audit pass, 143 tests. New versioned gallery: `data\exports\m9\templates\M9_2026-12-21_library_v1\gallery.html`.

## Quick start on Windows

From any working directory (paths with spaces are supported). Replace `<Studio folder>` with your extracted Studio or release-package folder:

```bat
"<Studio folder>\install_studio.bat"
"<Studio folder>\start_studio.bat"
"<Studio folder>\stop_studio.bat"
```

`install_studio.bat` checks Python, FFmpeg/ffprobe (including the `libx264` encoder), Node/npm and Playwright Chromium; creates/uses the isolated `.venv`, installs the pinned Python and frontend dependencies, builds the frontend, creates a safe SQLite backup of any existing `studio\db.sqlite3`, applies migrations and runs checks. `start_studio.bat` checks prerequisites (including FFmpeg), database readiness and loopback-only startup; it reuses an already-running Studio for this workspace or automatically falls back to the next free loopback port when the preferred port is occupied by another application (without disturbing that application), waits for a bounded health check and opens the chosen `http://127.0.0.1:<port>/` URL in the default browser. Normal startup never reinstalls packages. `stop_studio.bat` safely stops only this workspace's verified Studio process (graceful loopback shutdown first, verified process-tree fallback; unrelated applications are never touched).

Release package (M9.10): `release\CatchStatsStudio_M9.10_2026-12-22.zip` with `.sha256` and `.manifest.json`; see [docs/INSTALLATION.md](docs/INSTALLATION.md) for install, run, update and recovery steps, [docs/BACKUP_RESTORE.md](docs/BACKUP_RESTORE.md) for backup/restore details and [docs/M9.10_REVIEW.md](docs/M9.10_REVIEW.md) for final QA evidence and checksum.

## Local URLs

When Studio is running at `http://127.0.0.1:8000`:

- Studio dashboard: `http://127.0.0.1:8000/`
- Create Content: `http://127.0.0.1:8000/create`
- Generate Wednesday: `http://127.0.0.1:8000/generate/wednesday`
- Generate Sunday: `http://127.0.0.1:8000/generate/sunday`
- Discover Insights: `http://127.0.0.1:8000/discover`
- Ideas Library: `http://127.0.0.1:8000/ideas` (90 ideas)
- Video Studio: `http://127.0.0.1:8000/video`
- Video Templates Library: `http://127.0.0.1:8000/video/templates` (20 templates, connected to Ideas Library; try `?idea=55`)
- Matchup Center: `http://127.0.0.1:8000/matchups`
- My Projects: `http://127.0.0.1:8000/projects`
- Content Calendar: `http://127.0.0.1:8000/calendar`
- Export Center: `http://127.0.0.1:8000/exports`
- Data Manager (explicit live sync): `http://127.0.0.1:8000/data`
- Legacy Studio (unchanged): `http://127.0.0.1:8000/legacy/`
- M8 audit gallery: `http://127.0.0.1:8000/studio-exports/m8/M8_2026-12-15_audit/gallery.html`
- M9.6 Video Template Library gallery: `http://127.0.0.1:8000/studio-exports/m9/templates/M9_2026-12-21_library_v1/gallery.html`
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
3. Run `.\.venv\Scripts\python.exe studio\manage.py sync_game_logs` for exact completed-game player logs and active-season player analytics (bounded, cached under `data/history/game_logs/`; first run 161 requests max, repeat runs 0 requests). Offline import from existing caches without any network is available via `sync_game_logs --cached-only` and `sync_history --cached-only`; 10 of 170 current completed games have no cached logs and remain explicitly listed/blocked for #55 rather than inferred. Offline import from existing caches without any network is available via `sync_game_logs --cached-only` and `sync_history --cached-only`; 10 of 170 current completed games have no cached logs and remain explicitly listed/blocked for #55 rather than inferred. Offline import from existing caches without any network is available via `sync_game_logs --cached-only` and `sync_history --cached-only`; 10 of 170 current completed games have no cached logs and remain explicitly listed/blocked for #55 rather than inferred. Offline import from existing caches without any network is available via `sync_game_logs --cached-only` and `sync_history --cached-only`; 10 of 170 current completed games have no cached logs and remain explicitly listed/blocked for #55 rather than inferred.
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

## M9.4 Video Studio commands, URLs and gallery

```powershell
# from the workspace root (local server for the browser UI)
.\.venv\Scripts\python.exe studio\manage.py runserver 127.0.0.1:8000 --noreload
.\.venv\Scripts\python.exe -m pytest studio\tests\test_m9_studio.py -q
.\.venv\Scripts\python.exe -m pytest -q
# frontend
cd studio\frontend; npm.cmd run typecheck; npm.cmd run build
```

- Dashboard: `http://127.0.0.1:8000/video` (approved example cards retained for comparison; new/open/resume/rename/duplicate).
- Editor: `http://127.0.0.1:8000/video/<id>` (six final validation compositions #15, #16, #17, #19, #20, #21; refresh/renderer-error validation #7; editor features QA #27).
- New versioned M9.4 gallery: `data\exports\m9\studio\M9_2026-12-21_studio_v1\gallery.html` → `http://127.0.0.1:8000/studio-exports/m9/studio/M9_2026-12-21_studio_v1/gallery.html`.
- Approved M9.3 v2 gallery (untouched): `http://127.0.0.1:8000/studio-exports/m9/prototypes/M9_2026-12-21_prototypes_v2/gallery.html`.
- M9.4 exports are silent 1080×1920, CFR 30 fps, H.264 High/yuv420p/CRF 19/faststart with no audio, one bounded background render at a time, unique output folder per export, validation before completion. Full paths/evidence/limitations: `docs\M9.4_REVIEW.md`; architecture: section 3 of `docs\M9_ARCHITECTURE.md`.

## M9.5 Convert to Reel commands, URLs and gallery

```powershell
# from the workspace root (local server for the browser UI)
.\.venv\Scripts\python.exe studio\manage.py runserver 127.0.0.1:8000 --noreload
.\.venv\Scripts\python.exe -m pytest studio\tests\test_m9_convert.py -q
.\.venv\Scripts\python.exe -m pytest -q
# frontend
cd studio\frontend; npm.cmd run typecheck; npm.cmd run build
```

- Convert actions: open any validation source at `http://127.0.0.1:8000/projects/166` ... `/projects/173` and use **Convert to Reel**, or use the **Convert to Reel** button on each project card at `/projects`.
- New versioned M9.5 gallery: `data\exports\m9\studio\M9_2026-12-21_convert_v1\gallery.html` -> `http://127.0.0.1:8000/studio-exports/m9/studio/M9_2026-12-21_convert_v1/gallery.html` (8 UI-exported MP4s, source-to-Reel comparisons, screenshots, parity/mobile sheets, reports).
- Coverage endpoint: `http://127.0.0.1:8000/studio-api/v1/m9/convert/coverage/`; preview/create APIs under `/studio-api/v1/m9/convert/` (CSRF-protected local POSTs).
- Full paths, eight-case matrix, timings, limitations and remaining work: `docs\M9.5_REVIEW.md`; architecture: section 4 of `docs\M9_ARCHITECTURE.md`.

## M9.0–M9.3 Video & Reels Studio commands (approved/historical)

```powershell
# from the workspace root
.\.venv\Scripts\python.exe studio\manage.py export_m9_storyboards
.\.venv\Scripts\python.exe studio\manage.py export_m9_prototypes
.\.venv\Scripts\python.exe studio\manage.py validate_m9_prototypes --dir data\exports\m9\prototypes\M9_2026-12-21_prototypes_v2
.\.venv\Scripts\python.exe -m pytest studio\tests\test_m9.py -q
```

M9.3 output: `data\exports\m9\prototypes\M9_2026-12-21_prototypes_v2\` (gallery.html, 6 MP4s, thumbnails, storyboards, source_data, metadata, validation_report). M9.1 design storyboards: `data\exports\m9\design_system\M9_2026-12-21_storyboards\`. See `docs/M9_REVIEW.md` and section 2 of `docs/M9_ARCHITECTURE.md`.

## Documentation

- [docs/M9.10_REVIEW.md](docs/M9.10_REVIEW.md) - M9.10 final QA, launcher improvements, release package path/checksum, isolated packaged startup evidence, preservation audit, limitations, untested cases and release verdict
- [docs/INSTALLATION.md](docs/INSTALLATION.md) - Windows installer/start/stop launchers, prerequisites (including FFmpeg), port fallback, release-package update, backup/recovery and troubleshooting
- [docs/BACKUP_RESTORE.md](docs/BACKUP_RESTORE.md) - backups, update recovery and preserving frozen data
- [docs/M9.9_REVIEW.md](docs/M9.9_REVIEW.md) - M9.9 Render Queue and Export Center review, profiles, queue/cancel/retry/restart evidence and limitations
- [docs/M9.5_REVIEW.md](docs/M9.5_REVIEW.md) - M9.5 Convert Post or Carousel to Reel review, eight-case browser acceptance matrix, absolute MP4 paths, gallery, timings, defects and limitations
- [docs/M9.4_REVIEW.md](docs/M9.4_REVIEW.md) - M9.4 Video Studio review, per-template browser acceptance matrix, absolute MP4 paths, gallery, timings, defects and limitations
- [docs/M9_REVIEW.md](docs/M9_REVIEW.md) - M9.0-M9.3 phase reviews, six approved MP4 absolute paths, validation evidence, performance and limitations
- [docs/M9_ARCHITECTURE.md](docs/M9_ARCHITECTURE.md) - M9 audit, deterministic engine architecture, component coverage and reproducible render commands
- [docs/M8_REVIEW.md](docs/M8_REVIEW.md) - M1-M8 acceptance review, evidence and readiness verdict
- [docs/USER_GUIDE.md](docs/USER_GUIDE.md) - end-to-end Studio workflows
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) - runtime, services, data flow, models and routes
- [docs/API_REFERENCE.md](docs/API_REFERENCE.md) - external data sources and local Studio API
- [docs/METRIC_DICTIONARY.md](docs/METRIC_DICTIONARY.md) - metric definitions, units, denominators and audit notes
- [docs/CONTENT_LIBRARY.md](docs/CONTENT_LIBRARY.md) - all 90 canonical ideas, status and caveats
- [docs/DESIGN_SYSTEM.md](docs/DESIGN_SYSTEM.md) and [docs/TEMPLATE_GUIDE.md](docs/TEMPLATE_GUIDE.md) - visual system, templates and formats
- [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) - honest constraints and residual limitations by ID
- [docs/TEST_REPORT.md](docs/TEST_REPORT.md) - automated, browser, ZIP and launcher verification results
- [docs/IMPLEMENTATION_PROGRESS.md](docs/IMPLEMENTATION_PROGRESS.md) - milestone progress and resume protocol
- Historical milestone records: `docs/M7_REVIEW.md`, `docs/M6_REVIEW.md`, `docs/M5.1_REVIEW.md`, `docs/M5_REVIEW.md`, `docs/M4.1_REVIEW.md`, `docs/M4.1_CHART_AUDIT.md`, `docs/M4_REVIEW.md`, `docs/M3_REVIEW.md`, `docs/M2_VISUAL_REVIEW.md`
