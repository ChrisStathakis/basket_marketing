# Architecture - Catch & Stats Studio (M1-M8)

## Runtime

- Local Django 5.2 application with React 19 + Vite 7 production build served by WhiteNoise from `studio/static/studio/`.
- SQLite database at `studio/db.sqlite3` (gitignored).
- Local data root `data/` (gitignored snapshots, history/game-log caches, exports, backups, runtime metadata; legacy media/assets preserved).
- Supported Windows launchers: `install_studio.bat` -> `tools/install_studio.py`; `start_studio.bat` -> `tools/start_studio.py` -> `tools/serve_studio.py` (waitress, loopback-only `127.0.0.1:<port>`).
- Legacy Studio remains under `/legacy/`; `/assets/` preserved.
- Public Catch & Stats API is read-only; no production backend/database is modified.
- PNG/ZIP export uses local Playwright/Chromium; no external rendering or AI service.

## Django apps

- `library` - preserved legacy teams/assets/docs/credentials/publishing routes.
- `analytics` - normalized source data, snapshots, sync, metrics, prototypes, M3 evidence/render service, M4 registry/calculators/chart engine/discovery, M5 matchups/projects/rendering, M6 copy/export/calendar, M7 generation/jobs, M8 player game logs/audit; APIs live in `analytics/api.py`, `m3_api.py` ... `m7_api.py`, `m4_api.py`.
- `content` - `Project`, `ContentIdea`, `IdeaFavorite`, `IdeaActivity`, `GenerationJob`, `ProjectRevision`.
- `exports` - `PrototypeExport`, `ProjectExport`, `ExportVersion`.
- `studio` - SPA shell, settings, routes, readiness health.

## Data flow

### Active snapshot and validated bundle

```text
Catch & Stats public API (read-only)
  -> sync_catchstats / Data Manager "Sync data" (explicit live fetch)
  -> raw snapshot data/snapshots/<timestamp>_<season>/ + normalized SQLite rows
  -> DataSnapshot quality gate (counts, duplicate ids, completion separation, positional sums, percentage ranges)
  -> m3.build_bundle():
       teams (pace/PPP/allowed PPP/positional metrics/aggregates),
       players (stats incl. current-season analytics enrichment),
       fixtures (confirmed upcoming), weeks (Athens Monday-Sunday),
       form (last 12 completed games), team_game_logs (quarters/OT detection/halves),
       player_game_logs (exact completed-game logs, zero-minute DNP excluded),
       history (10 completed seasons, team and player seasons)
  -> frozen into new Project.data_bundle
```

- M8 bundle additions: `player_game_logs` keyed by local player-season id, compact per-game fields incl. team points/assists from matching TeamGame rows; `history.player_seasons` includes `three_attempts_per_game`; `data_notes` documents sources and policies.
- Overtime detection: `_team_game_logs` computes `regulation_points = sum(quarters)`, `overtime_points = max(0, points - regulation)`, `overtime_detected = source extra_periods or overtime_points > 0.01`; source quarter scores/points are never invented.

### M8 bounded ingestion layer

`analytics/services/player_logs.py` + `manage.py sync_game_logs`:

- One request to `analytics/player-team-season-analytics/?player_team_season__season=<active>` (bounded page 1000, 361 rows) cached in `data/history/game_logs/<season>/active_player_analytics.json`; merges real `ast_pct`/`usage_pct`/analytics keys into active `PlayerTeamSeason.stats` for new bundles only.
- One request per completed active-season game to `players/player-game-stats/?game=<api_id>&page_size=1000` (160 completed games in snapshot #3), cached as `data/history/game_logs/<season>/game_<api_id>.json`.
- Upserts `PlayerGameLog` rows (3,829 raw rows; 230 zero-minute DNP excluded from participation calculations; 3,599 participating rows; 311 players).
- Quality checks per game: row team mapping, points sum and assists sum vs matching TeamGame; verified 0 issues across all 160 games.
- Hard request bound `--max-requests 220`; repeat runs use cache (0 requests); `--limit`, `--refresh`, `--no-db` options.
- Does not modify `DataSnapshot` rows, raw snapshots, frozen project bundles, exports or archive.

### M4/M8 idea engine

- `m4_catalog.py`: canonical 90 metadata rows, 20 visualization types, filter schemas, statuses/reasons, `build_registry`/`load_registry`.
- `m4_ideas.py`: per-idea calculators, config normalization, evidence construction, availability/blocked fallback, `matrix_rows`.
  - M8 calculators: `calc_player_scoring_sd` (#15), `calc_player_game_points_share` (#16), `calc_player_ast_usage_current` (#32 with completed-season partial fallback), `calc_player_game_assists_share` (#35), `calc_player_last5_scoring` (#51), `calc_player_last5_ts` (#52), `calc_player_scoring_cv` (#55), `calc_player_game_scoring` (#56), `calc_player_history_improvers` (#57), `calc_league_center_history` (#78).
  - `_history_player_series` combines multiple team rows for one player-season weighted by games; #57 does the same and matches players by source player id across teams.
- `m4_charts.py`: 20-family renderer map (19 renderer functions, 17 base primitives, 3 alternate treatments: rolling_lines->line_series, quadrant->scatter, timeline->line_series).
- `m4_discovery.py`: evidence-based ranking (distinctiveness 30%, reliability 20%, novelty 20%, timeliness 15%, visual clarity 15%), repeat suppression and diversity.
- `m4_api.py`: library/detail/preview/favorite/duplicate/create/discovery/matrix endpoints; latest render matrix search includes M8 audit before M4 matrices.
- `export_m8_audit.py`: evaluates/renders all 90 canonical ideas from current bundle; writes machine-readable `matrix.json`/`matrix.csv`, 90 native PNGs + 390px previews + HTML, `gallery.html`/PNG and `summary.json` under `data/exports/m8/M8_<date>_audit*`.

### M3/M5 editorial and rendering

- `m3.py`: six approved M3 templates, evidence builders, shared HTML/CSS/SVG renderer, bundle builders (`build_bundle`, `_history_bundle`, `_team_game_logs`, `_player_game_logs`, `_player_bundle_stats`).
- `m5_editorial.py`: Wednesday/Sunday editorial carousel generation anchored to selected idea/subject/filters/fixtures/order; quiz identity hiding until explained reveal; no filler.
- `m5_render.py`: M2.2-based page renderer for designed single/cover/closing/highlight/takeaway/evidence/quiz/reveal slides.
- `m5_matchups.py`: Athens weeks/double rounds/dedupe/unplaced/ranking/analysis.
- `m5_projects.py`: single/carousel creation, save/reopen, revisions, duplicate, restore, template changes, regeneration (locked slides retained), explicit data update.
- `m5_api.py`: dashboard, matchups, editor, revisions, update-data, ordered export endpoints.
- `m6_copy.py` / `m6_ai.py`: deterministic offline English copy, manual flags, validation, quiz stripping/leak checks, stale-copy review, opt-in mock provider boundary only.
- `m6_exports.py` / `m6_render.py`: native/square/story responsive render/validation and ZIP packages; `ExportVersion` history/retry/download.
- `m6_calendar.py` / `m6_api.py`: local manual statuses, planned dates, Athens week/month calendar, conflict warnings/dismissal.
- `m7_generate.py` / `m7_api.py` / `m7.tsx`: on-demand Wednesday/Sunday evaluation, ranking/suppression, fixture verification, angle selection, editable Draft creation, jobs/progress/cancel/retry/idempotency, M6 integration, local-vs-live sync status metadata.
- `player_logs.py` / `sync_game_logs`: M8 bounded cached player game logs/active analytics.

## Models

### `content`
- `Project`: name, template_key, series, kind (`single`/`carousel`), snapshot FK, frozen `data_bundle`, config, design, slides, evidence, headline/subtitle/captions, `copy_data`, `claims_stale`, status workflow (Draft/In Review/Ready/Exported/Published/Archived), planned_date, archived_at, timestamps, archived metadata.
- `ProjectRevision`: manual save/autosave/restore/update-data revisions (pre-update revisions retain old bundle).
- `ContentIdea`: canonical 1-90 and custom 1001+ ideas, status/blocked reason, filters/required data, lineage.
- `IdeaFavorite`, `IdeaActivity`: favorites and discovery/history activity.
- `GenerationJob`: unique idempotency_key, series, status/stage/progress, request/result JSON, project FK, error, cancel_requested, timestamps.

### `analytics`
- `DataSnapshot`, `Season`, `Team`, `Player`, `TeamSeason`, `PlayerTeamSeason`, `Game`, `TeamGame`, `SyncRun`.
- `PlayerGameLog` (M8): unique api_id, game/game_team/player/player_season/team/season FKs, date_played, stats JSON; indexes season/date and player-season/game.

### `exports`
- `PrototypeExport`, `ProjectExport`, `ExportVersion` (format native/square/story, sequence_id, status/progress/error, out_dir/zip_path, slide_count, dimensions, metadata incl. snapshot/revision/public validation).

## Routes

SPA routes: `/`, `/create`, `/generate/wednesday`, `/generate/sunday`, `/discover`, `/ideas`, `/ideas/<id>`, `/ideas/archive`, `/matchups`, `/projects`, `/projects/<id>`, `/calendar`, `/asset-library`, `/exports`, `/data`, `/settings`, plus preserved `/legacy/*`.

API routes: see `docs/API_REFERENCE.md` for all `/studio-api/v1/...` endpoints. Static exports: `/studio-exports/m3/<path>`, `/m5/`, `/m6/`, `/m7/`, `/m8/` served before generic prototypes route. `/health/` and `/studio-api/v1/health/` return service/readiness/migration status; `/studio/render/<id>/` serves saved HTML.

## Windows launcher architecture

- `install_studio.bat`: cmd bootstrap; finds Python 3.12/3.11+, creates `.venv` if absent, invokes `tools/install_studio.py`.
- `tools/install_studio.py`: pinned pip install + pip check, npm ci/typecheck/build, frontend asset check, `playwright install chromium` + headless launch check, SQLite online backup + integrity check, migrate/check/migrate --check, writes `data/runtime/last_install.json`.
- `start_studio.bat`: cmd bootstrap; checks `.venv`, invokes `tools/start_studio.py`.
- `tools/start_studio.py`: prerequisite/static/DB checks; pending migration check via `MigrationExecutor`; probe health/service marker; reuse already-running Studio; actionable port conflict; detached waitress launch; bounded health wait; runtime JSON/log; default browser open via `webbrowser.open`.
- `tools/serve_studio.py`: loopback-only waitress server; sets `STUDIO_PORT` before Django setup so `CSRF_TRUSTED_ORIGINS` includes alternate local port; records actual server PID/state in `data/runtime/studio_<port>.json`.

## Snapshot, stale and security policy

- Every saved project freezes its snapshot bundle; previews/exports read that bundle; global sync/refresh and `sync_game_logs` updates never rewrite frozen projects.
- Data Manager `Sync data` is explicit read-only live fetch; M7 wizard `Refresh validated data (local)` makes zero external calls and falls back visibly on failure/stale state.
- CSRF protection on mutating local APIs; host allowlist localhost/127.0.0.1/testserver; loopback-only waitress; local secret in gitignored `studio/studio/local_settings.py`; no credentials in API responses; no publishing/push/deployment/external backend changes.
- Legacy read-only library/assets preserved under `/legacy/` and `/assets/`; archive under `archive/` gitignored and reversible via `tools/archive_workspace.py`.
- Generated media, DBs, caches, backups, runtime files, exports and secrets are excluded from Git.
