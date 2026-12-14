# Catch & Stats API Reference — Studio Use

The Studio reads the public Catch & Stats API read-only. No production backend or database was modified.

External base: `https://www.catchandstats.com/api`
User agent: `CatchStatsStudio/0.1 (local editorial tool)`
Timeout: 45s, 3 bounded retries, pagination max 30 pages.

## External endpoints used by M1/M2/M3/M4

| Endpoint | Filters / notes | Use |
|---|---|---|
| `GET /teams/seasons/list/` | Returns 11 seasons; `active` and `default_season` flags | Resolve active season dynamically |
| `GET /teams/team/list/` | `page_size=1000` | Canonical team identity, code and tv_code |
| `GET /teams/team-season/list/` | `season=<numeric id>` required for historical; current season defaults if omitted | Team pace, PPP, allowed PPP, positional PPP |
| `GET /players/player-team-season/` | `season=<numeric>`, `min_games`, `min_minutes`, `min_usage`, `page_size=1000` | Player usage/TS and three-point screens |
| `GET /games/game-list/` | `season=<numeric>`, `is_played=true/false`, `page_size=500` | Authoritative completion flag and fixtures |
| `GET /games/game-team-list/` | `season=<numeric>`, `page_size=1000` | Scores, quarters, team-game stats, records, form |
| `GET /players/player-game-stats/` | Supports `player`, `team`, `game`, `game_team`; **not** `season` on production; max page_size 1000 | Not used by M2/M3/M4; future game logs |

## Current snapshot (2026-12-13)

| Object | Count |
|---|---:|
| Seasons | 11 |
| Teams (historical list) | 32 |
| Current team-season rows | 20 |
| Current player-season rows | 361 |
| Current player-season rows with min 5 GP | 277 |
| Fixtures | 380 |
| Completed games | 160 |
| Upcoming games | 220 |
| Team-game rows | 760 |

Active season: id 6, `E2026`, `2026-2027`.
Current validated snapshot: id 3.

## Critical rules

- Resolve the active season dynamically from `active`/`default_season`; never hardcode id 6.
- `is_played` is the authoritative completion flag. Do not infer completion from `win_status` or zero scores alone.
- Upcoming games are excluded from every performance calculation.
- Join `game-team-list` to `game-list` by game id; `game-team-list` includes upcoming zero rows.
- Team-game rows use the base `Team` id; team-season rows use a separate `TeamSeason` id. Do not mix namespaces.
- `player-game-stats.team` is a **PlayerTeamSeason** FK, not a base Team FK.
- Percentages are mixed scale in the API. `ts_pct`, `efg_pct`, `tov_pct`, `orb_pct`, `ft_rate` are fractions; `usage_pct`, `ast_pct`, `oreb_pct`, `drb_pct`, `trb_pct`, and shooting percentages are on a 0–100 scale.
- Positional PPP values sum to team PPP in most rows; use total PPP for efficiency and the three-position sum for positional shares. The sync quality gate flags differences.
- Player min-games is exposed as the source's `qualified_min_games` flag (min 5 GP), not as an arbitrary games count.

## Proposed season filter for `player-game-stats` (not deployed)

The local backend view (`players/api/views.py`) currently has:

```python
filterset_fields = ['player', 'team', 'game', 'game_team']
```

A proposed additive filter set (no schema migration) would add:

```python
class PlayerGameStatsFilter(d_filters.FilterSet):
    season = d_filters.NumberFilter(field_name='game__season')
    season_id = d_filters.CharFilter(field_name='game__season__season_id')
    is_played = d_filters.BooleanFilter(field_name='game__is_played')
    min_minutes = d_filters.NumberFilter(field_name='time_played', lookup_expr='gte')
    date_from = d_filters.DateFilter(field_name='game__date_played', lookup_expr='gte')
    date_to = d_filters.DateFilter(field_name='game__date_played', lookup_expr='lte')
    player__in = d_filters.BaseInFilter(field_name='player')
    team__in = d_filters.BaseInFilter(field_name='team')

    class Meta:
        model = PlayerGameStats
        fields = ['player', 'team', 'game', 'game_team']
```

Add `OrderingFilter` with a deterministic `id` tie-breaker, `select_related('player__position', ...)`, serializer audit fields (`season_id`, `game_date`) and tests. Roll out to staging first, gate the Studio behind a config flag and retain the per-game-team fallback. **No external backend change was made in M1, M2, M3 or M4.**

## Local Studio API — M3 project workflows

Base: `http://127.0.0.1:8000`
All mutations require the Django CSRF cookie/header (`X-CSRFToken`). Projects and exports are local.

| Method / path | Purpose |
|---|---|
| `GET /studio-api/v1/m3/templates/` | Six template definitions and control schemas |
| `GET /studio-api/v1/m3/options/` | Current validated options: teams, players, weeks/confirmed fixtures, metrics, data status and API connectivity |
| `GET /studio-api/v1/m3/projects/` | List saved projects |
| `POST /studio-api/v1/m3/projects/` | Create a project from `{template_key}`; freezes the current bundle |
| `GET /studio-api/v1/m3/projects/<id>/` | Full project: saved config/copy/captions, evidence summary, exports, options, stale state |
| `POST /studio-api/v1/m3/projects/<id>/save/` | Persist `{name, config, headline, subtitle, captions, auto_captions}`; recomputes evidence |
| `POST /studio-api/v1/m3/projects/<id>/preview/` | Render a draft without saving; returns HTML, compact evidence, suggestions, captions and custom flags |
| `POST /studio-api/v1/m3/projects/<id>/export/` | Save the draft, render the same HTML, screenshot 1080×1350, write a unique PNG + 390×488 preview + HTML, record a `ProjectExport` |
| `GET /studio-api/v1/m3/exports/` | All M3 project exports with PNG/phone URLs and project/snapshot metadata |
| `GET /studio/render/<id>/` | Full-size server-rendered preview of the saved project |
| `GET /studio-exports/m3/<path>` | Serve M3 PNGs, phone previews and saved HTML |

## Local historical cache - M4.1

Historical calculations use a bounded local import, not page-time scraping:

```powershell
.\.venv\Scripts\python.exe studio\manage.py sync_history
.\.venv\Scripts\python.exe studio\manage.py sync_history --seasons 4,5
```

- Completed seasons: 2016-17 through 2025-26 (10 seasons).
- Four source datasets per season: team-season list, team-game list, player-team-season list and player-team-season analytics.
- First run: 40 bounded requests, page size 1000, 3 retries, 0.2s spacing and a page cap.
- Raw JSON cache: `data/history/raw/` (gitignored); repeated runs reuse it unless `--refresh`.
- Normalized rows: 176 historical team-seasons and 3,195 historical player-seasons in the existing tables.
- The active 2026-27 season is excluded from historical aggregates.
- No player game logs are mass-requested. The 7 ingestion blockers remain visible until a bounded game-log ingestion path is added.

## Local Studio API - M4 ideas and discovery

Base: `http://127.0.0.1:8000`
All POST mutations are CSRF-protected. Reads use the frozen local bundle; no external retrieval is triggered by these endpoints.

| Method / path | Purpose |
|---|---|
| `GET /studio-api/v1/m4/ideas/` | Library with exact counts, chart taxonomy, render-matrix path and filtered results. Query: `q`, `series`, `chart_type`, `entity`, `status` (`available`, `partial`, `blocked`, `missing_source`, `missing_ingestion`, `implementation_gap`), `favorite=1`, `custom=1`, `offset`, `limit` |
| `GET /studio-api/v1/m4/ideas/<id>/` | Idea detail with fresh evidence, default config, history, favorite state and create/preview availability |
| `POST /studio-api/v1/m4/ideas/<id>/preview/` | Render a draft from `{config}` with the shared renderer; returns HTML, public evidence, captions, status, reason and normalized config |
| `POST /studio-api/v1/m4/ideas/<id>/favorite/` | Toggle favorite; returns `{favorite}` |
| `POST /studio-api/v1/m4/ideas/<id>/duplicate/` | Create a custom idea from `{title, description?}`; inherits the base calculation, chart and data status; custom IDs start at 1001 |
| `POST /studio-api/v1/m4/ideas/<id>/create/` | Create a snapshot-bound project from `{name?, config?}`; returns project editor/preview URLs. Blocked evidence returns 422 |
| `POST /studio-api/v1/m4/ideas/<id>/open/` | Record an open activity (30-minute dedupe) |
| `GET /studio-api/v1/m4/discovery/` | Weighted candidate ranking. Query: `series`, `limit`, `include_saved=1` |
| `POST /studio-api/v1/m4/discovery/<id>/save/` | Save candidate as favorite and record `saved_candidate` |
| `POST /studio-api/v1/m4/discovery/<id>/dismiss/` | Record a dismissal (14-day suppression) |
| `GET /studio-api/v1/m4/matrix/` | 90-row status matrix plus attached render-matrix counts when an export exists |

### M4 ranking and status rules

- Weights are exactly distinctiveness 0.30, reliability 0.20, novelty 0.20, timeliness 0.15, visual clarity 0.15.
- Dismissal suppresses for 14 days; creation for 7 days; previews/views reduce novelty for 3 days; saved items are hidden unless `include_saved=1`.
- Candidate responses include `scores`, `weights`, `total`, per-component `explanations`, `summary`, `saved`, `suppressed` and `open_url`.
- Availability values are `available`, `partial`, `blocked_missing_source`, `blocked_missing_ingestion` or `blocked_implementation_gap`.
- Current M4.1 build: **80 available, 2 partial, 1 missing source, 7 missing ingestion, 0 absent calculators**.
- `blocked_missing_source` means the requested source field/split does not exist. `blocked_missing_ingestion` means upstream data exists but is not safely ingested/cached. These are reported separately.
- Custom ideas are duplicates of canonical calculations with their own title/lineage; they never invent a new metric.
- Idea projects use `template_key="idea:<id>"` and the normal M3 project APIs for save, preview, export and render.
- Export filename segments are sanitized for Windows (`idea:1` → `idea_1`).
- #84/#85 accept `reveal_answer` boolean config. Default hides the answer behind a `<details>` reveal; `true` renders the answer directly. A single PNG cannot contain both question and answer.
- Historical ideas use imported completed seasons and completed-season labels; the active partial season is excluded.
- Historical ingestion is a separate bounded command, not a synchronous API read: `manage.py sync_history`. It uses the public team-season, team-game, player-season and player-season analytics lists, caches raw JSON under `data/history/raw/`, and writes normalized historical rows. The API itself reads only the local frozen bundle.

### Response policy

- A project stores a frozen `data_bundle` and a `config`; previews and exports read that bundle, not the current global snapshot.
- A new global snapshot does not rewrite saved projects. `GET /projects/<id>/` reports `stale.snapshot_changed` and the current/project snapshot ids.
- `claims_stale` is set when custom copy is saved after the evidence signature changed. The UI shows a warning and offers evidence-copy reset and caption regeneration.
- Export blocked states return HTTP 422 with the evidence warning or layout error; no fake `ProjectExport` row is created.
- Export files always receive a new timestamped filename. Previous exports are retained.
- Public graphics intentionally omit snapshot ids and internal validation terminology; those details live in project/export metadata.
- M4 blocked ideas return their missing-data reason. They never fall back to a generic chart or another metric.
- M4 preview/create use the frozen bundle and the shared M3 renderer. Discovery and matrix responses are cached for 300 seconds and invalidated by snapshot/custom-idea changes.
- Canonical registry rows live in `studio/content/idea_registry.json`; `manage.py sync_idea_registry` refreshes them from `data/social-series.html` without deleting custom ideas.

## Local Studio API - M5 dashboard, matchups, posts and carousels

All M5 reads use the frozen local bundle. Mutations are local SQLite only.

| Endpoint | Purpose |
|---|---|
| `GET /studio-api/v1/m5/dashboard/` | Real API/snapshot status, next Athens week, discoveries, favorites, recent projects and actions. |
| `GET /studio-api/v1/m5/matchups/?week_start=YYYY-MM-DD` | Selectable weeks, deduplicated confirmed fixtures, suggestions, component scores, effective weights, unplaced games. |
| `GET /studio-api/v1/m5/matchups/<game_id>/analysis/` | Records, pace, efficiency, shooting, rebounding, ball control, positions, key players, form, splits, quarters and verified H2H. |
| `POST /studio-api/v1/m5/matchups/<game_id>/open/` | Create a Sunday single project for the selected game. Body: `{"template_key": "team_matchup"}` (or `positional_matchup`, `recent_form`). |
| `POST /studio-api/v1/m5/carousels/` | Create a Wednesday or Sunday carousel, or a single image. Body: `series`, optional `idea_id`, `game_ids`, `single`, `design`, `name`. |
| `GET /studio-api/v1/m5/projects/<id>/` | Unified single/carousel project, ordered slides, evidence, previews, revisions, exports and options. |
| `POST /studio-api/v1/m5/projects/<id>/save/` | Save a single or carousel. `autosave: true` records an autosave revision and skips preview payloads. |
| `POST /studio-api/v1/m5/projects/<id>/preview/` | Single-post live preview with config, design, headline and subtitle. |
| `POST /studio-api/v1/m5/projects/<id>/preview-slide/` | One unsaved carousel slide preview. Body includes `slide`, `index`, `total`, `design`. |
| `POST /studio-api/v1/m5/projects/<id>/preview-sequence/` | Ordered sequence preview for all or draft slides. |
| `POST /studio-api/v1/m5/projects/<id>/duplicate/` | Duplicate the frozen project and slide evidence. |
| `POST /studio-api/v1/m5/projects/<id>/rename/` | Rename and create a revision. |
| `GET /studio-api/v1/m5/projects/<id>/revisions/` | Revision ledger. |
| `POST /studio-api/v1/m5/projects/<id>/revisions/<revision_id>/restore/` | Explicit restore; creates a restore revision. |
| `GET /studio-api/v1/m5/projects/<id>/update-data/diff/` | Snapshot and per-slide before/after diff. Does not mutate. |
| `POST /studio-api/v1/m5/projects/<id>/update-data/apply/` | Confirm update with `expected_snapshot_id`; preserves manual copy and locked slides, warns on unsupported evidence. |
| `POST /studio-api/v1/m5/projects/<id>/regenerate/` | Regenerate selected or all unlocked chart slides; locked slides retained. |
| `POST /studio-api/v1/m5/projects/<id>/slides/new/` | Add text/chart/quiz slide. A quiz idea creates a question + separate reveal pair. |
| `POST /studio-api/v1/m5/projects/<id>/slides/<slide_id>/template/` | Change a slide template or text-slide kind. |
| `POST /studio-api/v1/m5/projects/<id>/export/` | Save the draft and render ordered 1080?1350 PNG, 390?488 phone PNG and HTML files. |
| `GET /studio-api/v1/m5/projects/<id>/render/?slide_id=...` | Full-size HTML for one saved slide/single. |

### M5 semantic guarantees

- `#84`/`#85` question slides contain no answer in JSON, HTML or captions; the separate reveal slide is the only answer location.
- Matchup ranking nominal weights are 30/25/20/15/10. Missing components are removed and effective weights renormalized. Verified history requires a current-season H2H row.
- Tip time is not normalized; `time_label` is `Time TBC`. Undated or incomplete games are returned as `unplaced`, never inserted into a week.
- Data updates preserve frozen bundles until explicit Confirm. A pre-update revision stores the old bundle for exact restore.
- Export sequences use a new sequence id/filename; previous exports are never overwritten.
- Dashboard, matchup and preview reads do not modify the external Catch & Stats backend.

### M5 test/gallery commands

```powershell
.\.venv\Scripts\python.exe -m pytest studio/tests/test_m5.py -q
.\.venv\Scripts\python.exe studio\manage.py export_m5_gallery
```

Gallery: `data/exports/m5/M5_2026-12-14_gallery_v2/gallery.html`, `gallery.png`, `manifest.json`.
