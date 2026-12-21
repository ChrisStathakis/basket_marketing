# Catch & Stats API Reference - Local Studio and Public Source

The Studio reads the public Catch & Stats API read-only. No production backend or database was modified. All Studio mutations are local SQLite only, CSRF-protected where they are POST/PATCH requests.

External base: `https://www.catchandstats.com/api`; User-Agent `CatchStatsStudio/0.1 (local editorial tool)`; timeout 45s, 3 retries, pagination cap 30 pages.

## 1. External public endpoints used

| Endpoint | Filters / notes | Use |
|---|---|---|
| `GET /teams/seasons/list/` | Returns 11 seasons; active/default flags | Resolve active season dynamically |
| `GET /teams/team/list/` | `page_size=1000` | Canonical team identities |
| `GET /teams/team-season/list/` | `season=<id>`, `page_size=1000` | Current/historical team pace, PPP, allowed PPP, positional PPP |
| `GET /players/player-team-season/` | `season=<id>`, `min_games`, `min_minutes`, `min_usage`, `page_size=1000` | Player season stats and qualification |
| `GET /games/game-list/` | `season=<id>`, `is_played`, `page_size=500` | Authoritative completion flag and fixtures |
| `GET /games/game-team-list/` | `season=<id>`, `page_size=1000` | Scores, quarters, team-game stats, OT partials |
| `GET /analytics/player-team-season-analytics/` | `player_team_season__season=<id>`, `page_size=1000` | Historical analytics (M4.1 `sync_history`) and active-season real `ast_pct`/`usage_pct` (M8 `sync_game_logs`) |
| `GET /players/player-game-stats/` | Supports `player`, `team`, `game`, `game_team`; **no working `season` filter**; `page_size=1000` | M8 bounded per-game ingestion by `game=<api_id>` only (one request per completed game; cached) |

Critical rules: active season resolved dynamically; `is_played` is authoritative; upcoming games never enter performance calculations; percentages have mixed source scales (fractions `ts_pct`, `efg_pct`, `tov_pct`, `orb_pct`, `ft_rate`; 0-100 scale `usage_pct`, `ast_pct`, `oreb_pct`, `drb_pct`, `trb_pct`, shooting percentages); positional PPP values share a team-possession denominator; player min-games flag is source-qualified min-5-GP.

### Current validated snapshot (snapshot #3, 13 Dec 2026, season 2026-2027)

- Seasons 11, teams 32, current team-seasons 20, current player-seasons 361 (277 min-5-GP qualified), games 380 (160 completed / 220 upcoming), team-game rows 760.
- M8 caches: active analytics 361 rows (361 matched; 295 nonzero `ast_pct`, zero values preserved as real zeros); completed-game player logs 160/160 games, 3,829 raw rows, 3,599 participating rows (230 zero-minute DNP excluded), 311 players with logs; 0 quality issues (points/assists sums equal matching TeamGame rows across all games). Bounded requests: first full `sync_game_logs` run 161 requests total incl. analytics, hard cap 220; cached reruns 0.
- History: 10 completed seasons 2016-17 through 2025-26; 176 team-seasons; 3,195 player-seasons; active partial season excluded.

### Proposed (not deployed) external change

The public `player-game-stats` endpoint lacks a season query filter; M8 does not require an external backend change and uses bounded per-game cached reads. A future additive backend filter proposal remains documentation only; no external backend was modified.

## 2. Health and readiness

| Method / path | Purpose |
|---|---|
| `GET /health/` or `GET /studio-api/v1/health/` | `{"ok": db_ok, "service": "catch-stats-studio", "ready": db_ok && !error && pending_migrations==0, "database": {"ok", "error", "pending_migrations"}, "snapshot": {...} or null, "season", "timezone": "Europe/Athens"}`. Used by the Windows launcher to detect already-running Studio and database readiness. |

## 3. M1-M2/M3 API

| Method / path | Purpose |
|---|---|
| `GET /studio-api/v1/dashboard/` | Snapshot/API status, counts, next week fixtures, warnings, prototypes |
| `POST /studio-api/v1/sync/` | Explicit Data Manager live sync (read-only external fetch + new validated snapshot; CSRF-protected) |
| `GET /studio-api/v1/sync/status/` | Last sync run and snapshot |
| `GET /studio-api/v1/seasons/`, `/teams/`, `/players/`, `/games/` | Read local normalized data |
| `GET /studio-api/v1/assets/`, `/settings/`, `/prototypes/`, `/matchups/selection/` | Legacy/asset/status helpers |
| `GET /studio-api/v1/m3/templates/`, `/options/` | Six templates and active options |
| `GET/POST /studio-api/v1/m3/projects/`; `GET /m3/projects/<id>/`; `POST .../save/`, `/preview/`, `/export/` | M3 project workflow; `GET /m3/exports/`; `GET /studio/render/<id>/` |
| `GET /studio-exports/m3/<path>` | Serve M3 exported PNG/phone/HTML |

## 4. M4/M4.1/M8 ideas and discovery API

| Method / path | Purpose |
|---|---|
| `GET /studio-api/v1/m4/ideas/` | 90-idea library with counts, chart types, filtered results. Query `q`, `series`, `chart_type`, `entity`, `status` (`available`, `partial`, `blocked`, `missing_source`, `missing_ingestion`, `implementation_gap`), `favorite`, `custom`, `offset`, `limit` |
| `GET /studio-api/v1/m4/ideas/<id>/` | Idea detail with current evidence/config/status/history/favorite |
| `POST /studio-api/v1/m4/ideas/<id>/preview/` | Preview `{config}`; blocked/unavailable evidence returns available=false |
| `POST /studio-api/v1/m4/ideas/<id>/favorite/` | Toggle favorite |
| `POST /studio-api/v1/m4/ideas/<id>/duplicate/` | Duplicate as custom idea inheriting calculation/chart (IDs 1001+) |
| `POST /studio-api/v1/m4/ideas/<id>/create/` | Create snapshot-bound idea project; returns 422 with reason if evidence unavailable (e.g., synthetic bundle missing game logs) |
| `POST /studio-api/v1/m4/ideas/<id>/open/` | Record open activity |
| `GET /studio-api/v1/m4/discovery/` | Weighted evidence ranking (30/20/20/15/15) with suppression |
| `POST /studio-api/v1/m4/discovery/<id>/save/`, `/dismiss/` | Favorite/save candidate or 14-day dismiss |
| `GET /studio-api/v1/m4/matrix/` | Matrix rows/counts; attaches latest render matrix counts from newest M8 audit or M4 matrix |
| `GET /studio-exports/m8/<path>` | Serve M8 audit/gallery/QA artifacts |

M8 status: **90 available, 0 partial, 0 missing source, 0 missing ingestion, 0 implementation gaps**. Cache-dependent ideas return honest `blocked_missing_ingestion` if caches are absent; #32 falls back with `partial` status only when active analytics cache is absent.

## 5. M5 API - dashboard, matchups, projects, carousels

All reads use the frozen local bundle; mutations are local SQLite only.

| Endpoint | Purpose |
|---|---|
| `GET /studio-api/v1/m5/dashboard/` | API/snapshot status, next Athens week, discoveries, favorites, recent projects/actions |
| `GET /studio-api/v1/m5/matchups/?week_start=YYYY-MM-DD` | Selectable weeks, deduped fixtures, suggestions, weighted ranking, unplaced games |
| `GET /studio-api/v1/m5/matchups/<game_id>/analysis/` | Records, pace, efficiency, shooting, rebounding, ball control, positions, key players, form, home/road splits, quarters (regulation) and verified H2H |
| `POST /studio-api/v1/m5/matchups/<game_id>/open/` | Create Sunday single project (`team_matchup`, `positional_matchup`, `recent_form`) |
| `POST /studio-api/v1/m5/carousels/` | Create Wednesday/Sunday carousel or single image (`series`, `idea_id`, `game_ids`, `single`, `design`, `name`, `config`) |
| `GET /studio-api/v1/m5/projects/<id>/` | Unified single/carousel project with slides, previews, revisions, exports, options, stale state |
| `POST .../save/`, `/preview/`, `/preview-slide/`, `/preview-sequence/` | Save/autosave, single preview, slide preview, sequence preview |
| `POST .../duplicate/`, `/rename/`, `/regenerate/`, `/slides/new/`, `/slides/<slide_id>/template/` | Project/slide editing actions; regeneration retains locked slides |
| `GET .../revisions/`; `POST .../revisions/<revision_id>/restore/` | Revision ledger and explicit restore |
| `GET .../update-data/diff/`; `POST .../update-data/apply/` | Explicit snapshot/evidence diff and confirm update |
| `POST .../export/`; `GET .../render/` | Legacy M5 ordered PNG/phone/HTML export and full-size HTML |

## 6. M6 API - copy, exports, calendar

| Method / path | Purpose |
|---|---|
| `GET /studio-api/v1/m6/projects/` | Project search/filter/list with status/planned/history metadata |
| `POST .../projects/<id>/status/` | Manual status change (Draft/In Review/Ready/Exported/Published/Archived) |
| `POST .../projects/<id>/schedule/` | Manual planned date assignment/removal in Europe/Athens; returns conflict warnings |
| `POST .../projects/<id>/archive/`, `/restore/`, `/duplicate/` | Reversible archive, restore, duplicate |
| `GET .../projects/<id>/history/` | Project + export + revision history |
| `GET/POST .../projects/<id>/copy/`, `POST .../copy/generate/`, `POST .../copy/save/` | Read copy/validation/suggestions/stale review; deterministic generation; save manual copy fields |
| `POST .../projects/<id>/preview/` | Preview format (`native`/`square`/`story`) with optional draft config/design/copy |
| `POST .../projects/<id>/export/` | Export package `{format, include_evidence_csv, save_payload?}`; validates copy/claims/layout and writes unique version/ZIP |
| `GET .../m6/exports/` | Export history filters (`project_id`, `series`, `format`, `status`) |
| `GET .../m6/exports/<version_id>/` | Version detail |
| `POST .../m6/exports/<version_id>/retry/` | Safe retry creating a new version linked to failed version |
| `GET .../m6/exports/<version_id>/download/` | Download completed ZIP |
| `GET .../m6/calendar/` | Athens week/month calendar (`view=week|month`, `date`, `series`), upcoming slots, unscheduled projects, conflicts |
| `POST .../m6/conflicts/dismiss/` | Persist dismissal of a calendar conflict key |
| `GET /studio-exports/m6/<path>` | Serve M6 export files/ZIPs/galleries |

## 7. M7 API - on-demand generation

| Method / path | Purpose |
|---|---|
| `GET /studio-api/v1/m7/data-status/?refresh=0|1` | Local validated snapshot status. `refresh=1` re-validates local bundle only (0 external calls; fallback `offline_fallback` on failure). Includes `live_sync: {path: "/data", action: "Sync data", label, description}` distinguishing local revalidation from Data Manager live sync |
| `GET /studio-api/v1/m7/wednesday/candidates/?refresh=0|1&target_date=YYYY-MM-DD` | Evaluate all 60 Wednesday ideas, exclude blocked, label partial, suppress repeats, rank up to 5 distinct candidates with preview HTML/key figures/sample/filters/source/reason |
| `POST /studio-api/v1/m7/preview/` | Preview concept `{idea_id, config}`; quiz answers stripped/hidden until reveal |
| `GET /studio-api/v1/m7/sunday/workbench/?publication_sunday=YYYY-MM-DD&refresh=0|1` | Publication Sunday -> following Athens Monday-Sunday window; 18 selectable weeks incl. double rounds/empty; verified fixtures/exclusions; M5-ranked suggestions up to 3 |
| `POST /studio-api/v1/m7/sunday/angles/` | Evaluate all 30 concepts per selected confirmed fixture `{publication_sunday, game_ids[], refresh?}`; returns per-fixture concepts, primary/complementary recommendations and counts |
| `POST /studio-api/v1/m7/jobs/` | Create generation job `{series, idempotency_key, request}`. Same key + same request returns existing job (`created:false`); same key + different request 409; duplicate-safe |
| `GET /studio-api/v1/m7/jobs/<id>/` | Job status/stage/progress/result/project/error |
| `POST /studio-api/v1/m7/jobs/<id>/run/` | Execute queued/failed job synchronously; creates editable Draft only on validation pass; cancellation cleans partial draft |
| `POST /studio-api/v1/m7/jobs/<id>/cancel/` | Cancel queued job or request cancellation at checkpoints |
| `POST /studio-api/v1/m7/jobs/<id>/retry/` | Reset failed/cancelled job for same idempotency key; completed job returns existing project |

## 8. Local CLI commands (M4.1/M8)

```powershell
.\.venv\Scripts\python.exe studio\manage.py sync_data --json     # explicit live snapshot sync (same as Data Manager)
.\.venv\Scripts\python.exe studio\manage.py sync_history         # bounded cached completed-season history
.\.venv\Scripts\python.exe studio\manage.py sync_game_logs       # bounded cached active analytics + completed-game player logs (default max 220 requests)
.\.venv\Scripts\python.exe studio\manage.py sync_game_logs --limit 5 --delay 0.1
.\.venv\Scripts\python.exe studio\manage.py sync_idea_registry   # regenerate canonical registry JSON + ContentIdea rows
.\.venv\Scripts\python.exe studio\manage.py export_m8_audit      # M8 90-ID audit matrix + 90 renders + gallery + summary
.\.venv\Scripts\python.exe studio\manage.py export_m7_gallery --reuse-exports
.\.venv\Scripts\python.exe studio\manage.py export_m6_gallery    # preserved M6 gallery command
.\.venv\Scripts\python.exe studio\manage.py verify_workspace
```

`sync_game_logs` options: `--season <api_id>`, `--refresh`, `--delay`, `--max-requests` (hard bound), `--limit`, `--no-db`. Raw cache under gitignored `data/history/game_logs/`; report includes `requests_made`, `truncated`, `quality_issues`, `analytics` match counts, `db_rows`. `export_m8_audit` options: `--out-dir`, `--no-render`; writes `matrix.json`, `matrix.csv`, `summary.json`, `renders/`, `gallery.html`, `M8_audit_gallery_<date>.png`.

## 9. Response and safety policy

- A project stores frozen `data_bundle`; previews/exports read that bundle, never current global data.
- New global snapshots/syncs do not rewrite saved projects; project detail reports stale snapshot/signature state.
- Public copy validation blocks M6 export on unsupported contract/claims; quiz answers stay hidden pre-reveal; retry/export errors record failed versions with no fake ZIP/PNG.
- Export filenames are unique and Windows-safe; previous exports are retained.
- M7 data refresh never makes external calls; explicit live sync remains Data Manager `POST /studio-api/v1/sync/`.
- No publishing, deployment, external scheduling, credentials exposure or external backend changes.


## 10. M9.6 Video Template Library API

| Method | Endpoint | Notes |
|---|---|---|
| GET | `/studio-api/v1/m9/templates/` | List/filter 20 templates. Query: `q`, `series=wednesday|sunday`, `duration=<seconds>`, `adaptation=idea_driven|quiz|bundle|fixture`, `tag`, `idea_id=<1..90>`. Returns `templates[]` (id/title/description/tags/components/scene_order/durations/default_seconds/default_idea_id/adaptation/preview_video_url/poster_url/supported_idea_count/recommended_idea_count...), `summary` (template_count/filtered_count/all_tags/duration_options/matrix_loaded/matrix_counts), `idea_context` when filtered by idea, `matrix_urls`. |
| GET | `/studio-api/v1/m9/templates/<Txx>/` | Detail + `compatible_ideas[]` (id/title/series/chart_type/entity_type/recommended/durations/available/blocker_reason/sample_video) + `default_controls`. 404 `invalid_template`. |
| GET | `/studio-api/v1/m9/templates/for-idea/<idea_id>/` | Supported/recommended templates for one canonical idea; reads versioned matrix when present, otherwise live compile check. 404 `unknown_idea`. |
| POST | `/studio-api/v1/m9/templates/preview/` | CSRF-protected. Body: `template_id` (T01-T20), optional `idea_id`, `duration_seconds`, `style=editorial|punchy|cinematic`, `fixture_id`. Side-effect-free deterministic preview `{ok, template, idea, settings, durations, styles, fit, scenes[], meta, html, evidence, source_meta, warnings}`. |
| POST | `/studio-api/v1/m9/templates/create/` | CSRF-protected. Same body + optional `name`. Creates independent pinned `VideoComposition` (`template_key=Txx`, initial revision, provenance) and returns HTTP 201 `{ok, composition, editor_url:"/video/<id>", message, source_meta}`. |

Errors use `{ok:false,error,code,details}` with statuses: 400 `invalid_json`/`invalid_config`, 404 `invalid_template`/`unknown_idea`, 409 `template_pinned` (on refresh of a template composition via existing M9.4 `/refresh/diff|apply`), 422 `invalid_duration`/`invalid_style`/`invalid_fixture`/`unconfirmed_fixture`/`incompatible_idea`/`insufficient_evidence`/`insufficient_fixture_data`/`insufficient_history`/`duration_conflict`/`copy_too_long`/`blocked_evidence`/`quiz_leak`/`too_many_scenes`/`quiz_template_required`, 500 `internal_error`. Existing M9.4 composition APIs work unchanged for template compositions; template renders retain `template_library`, `template_id`, `idea_id` metadata.

CLI: `manage.py sync_game_logs --cached-only`, `manage.py sync_history --cached-only` (offline local cache only, zero network), `manage.py export_m9_6_templates --phase matrix|plan|create|render-templates|render-ideas [--only ...] [--limit N]`. Matrix artifacts: `/studio-exports/m9/templates/M9_2026-12-21_library_v1/matrix/m9_6_idea_template_matrix.json|.csv`; gallery: `/studio-exports/m9/templates/M9_2026-12-21_library_v1/gallery.html`.
