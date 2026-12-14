# Architecture - M1 / M2.2 / M3 / M4 / M4.1 / M5

## Runtime

- Local Django 5.2 app on `127.0.0.1:8000`.
- SQLite at `studio/db.sqlite3`.
- React/Vite production build served by WhiteNoise from `studio/static/studio/`.
- Legacy Studio under `/legacy/`; `/assets/` preserved.
- Public Catch & Stats API read-only.
- PNG export uses local Playwright/Chromium.

## Django apps

- `library` — preserved legacy teams/assets/docs/credentials/publishing.
- `analytics` — normalized source data, snapshots, sync, metrics, prototypes, M3 evidence/render service, M4 registry/calculators/chart engine/discovery, APIs.
- `content` — `Project` (snapshot-bound project), canonical/custom `ContentIdea`, `IdeaFavorite`, `IdeaActivity`.
- `exports` — registered M2 `PrototypeExport` and M3 `ProjectExport`.
- `studio` — SPA shell, settings, routes.

## M3 data flow

```text
Catch & Stats API
  -> sync / normalized SQLite rows
  -> build_bundle(): teams, aggregate eFG, players, completed-game form, confirmed upcoming weeks
  -> Project.data_bundle (frozen)
  -> build_evidence(template_key, bundle, config)
  -> render_evidence_html() (M2.2 CSS/page + SVG charts)
  -> iframe srcDoc preview
  -> Playwright screenshot 1080x1350 -> ProjectExport + 390x488 preview + HTML
```

The same `render_evidence_html` output is used by the preview API, the `/studio/render/<id>/` route and the export screenshot. The parity check recorded 0.0 pixel difference for all six final projects.

## M4 data flow

```text
data/social-series.html (canonical IDs, series, titles, metrics)
  -> m4_catalog.build_registry()
  -> studio/content/idea_registry.json (committed)
  -> ContentIdea seed / sync_idea_registry

build_bundle() frozen snapshot
  -> m4_ideas.build_evidence(idea_id, bundle, config)
  -> m4_charts.render_chart(chart_type, chart_data, evidence)
  -> m3.render_evidence_html() (approved M2.2 page frame)
  -> iframe preview / 1080x1350 PNG / 390x488 phone

m4_ideas.matrix_rows()
  -> m4_discovery.rank() (30/20/20/15/15 weights, suppression)
  -> /ideas library, /discover console

idea:<id> project
  -> existing M3 Project model + editor + save/preview/export
```

Registry generation reads only the local mapping file. Discovery and matrix reads use the frozen local bundle and a 300-second cache.

### M4.1 historical import

```text
manage.py sync_history (bounded read-only)
  -> completed seasons 2016-17 through 2025-26
  -> team-season list + team-game list
  -> player-team-season list + player-team-season analytics
  -> raw cache data/history/raw/ (gitignored)
  -> TeamSeason / PlayerTeamSeason historical rows
  -> build_bundle().history {seasons, team_seasons, player_seasons}
  -> historical calculators (#10, #30, #40, #58, #59, #72, #73, #74, #75, #76, #77, #80, etc.)
```

The import is four bounded requests per season, with retries and cache reuse. It is not invoked from page requests. The active 2026-27 partial season is excluded from historical aggregates. If the cache/DB is absent, historical ideas block as missing ingestion rather than fetching on demand.

## M4 idea layers

- `m4_catalog.py`: 90 canonical metadata rows, 20 visualization types, filter schemas, statuses and blocked reasons.
- `m4_ideas.py`: per-idea calculators, config normalization, evidence construction, default fixtures, availability checks and `idea:<id>` template dispatch.
- `m4_charts.py`: 20-family renderer map (19 renderer functions, 17 base primitives, 3 alternate treatments) injected into the M3 page renderer.
- `m4_discovery.py`: weighted evidence ranking, novelty/timeliness, repeat suppression and diversity.
- `m4_api.py`: library/detail/preview/favorite/duplicate/create/discovery/matrix endpoints.
- `history.py` + `sync_history`: bounded completed-season ingestion, raw cache, validation and normalized upserts.
- `export_m4_matrix.py`: all-90 evaluation, Playwright render gate, matrix JSON/CSV, 20-slot gallery and phone previews.

## Template evidence builders

`analytics/services/m3.py` contains six builders:

- `_evidence_pace`: qualified teams, top three by PPP differential, median pace, configurable highlights/labels/median line.
- `_evidence_usage`: qualified players, minutes/usage thresholds, true-shooting leader among high usage, median line, configurable highlights/reference lines.
- `_evidence_three`: attempt floor, accuracy leader and volume leader among a configurable 3P% scope.
- `_evidence_team`: confirmed fixture, selected metrics, effective FG, derived descriptive takeaway.
- `_evidence_positional`: guard/forward/center table on team-possession denominator, automatic or explicit featured position, descriptive focus.
- `_evidence_recent`: independent completed-game windows, G{N} endpoint labels, separate N-game averages, optional opponent detail.

Common evidence fields: source/data date, filter items, sample text, units, qualifications, warnings, findings, config, resolved values and a SHA-256 signature.

## Models

### `content.Project`

- `name`, `template_key`, `series`
- `snapshot` FK (frozen source snapshot)
- `data_bundle` JSON (teams, players, fixtures, weeks, completed form, source metadata)
- `config` JSON (normalized template controls)
- `evidence` JSON (public evidence summary + suggestions + signature)
- `headline`, `subtitle`, `captions`
- `claims_stale`
- `created_at`, `updated_at`

### `exports.ProjectExport`

- `project` FK, `path`, `width`, `height`
- `metadata` JSON: snapshot, evidence signature, config, headline, subtitle, captions, source, filters, sample, units, HTML path, phone path, bytes, export time.

### `content.ContentIdea`

- `permanent_id` (1–90 canonical; 1001+ custom), `title`, `series`, `is_custom`, `base_idea` lineage
- `metric`, `description`, `chart_type`, `entity_type`, `calculation_key`
- `required_data`, `filters`, `data_status`, `status_note`, `blocked_reason`
- `visual_clarity`, `temporal_scope`, timestamps.

### `content.IdeaFavorite`

- One-to-one favorite marker for an idea.

### `content.IdeaActivity`

- `idea` FK, `kind` (view, preview, open, favorite, unfavorite, saved_candidate, dismiss, create, export, duplicate)
- `snapshot_id`, `metadata`, timestamp
- Drives history and discovery novelty/repeat suppression.

## M4 routes

- SPA: `/ideas`, `/ideas/<id>`, `/ideas/archive`, `/discover`.
- JSON: `/studio-api/v1/m4/ideas/`, `/ideas/<id>/`, `/preview/`, `/favorite/`, `/duplicate/`, `/create/`, `/open/`, `/discovery/`, `/discovery/<id>/save/`, `/discovery/<id>/dismiss/`, `/matrix/`.
- Idea projects reuse `/studio-api/v1/m3/projects/...` and `/studio/render/<id>/`.

## M3 routes

- SPA routes: `/create`, `/projects`, `/projects/:id`, `/exports`.
- JSON API: `/studio-api/v1/m3/templates/`, `/options/`, `/projects/`, `/projects/<id>/`, `/save/`, `/preview/`, `/export/`, `/exports/`.
- HTML render: `/studio/render/<id>/`.
- Static M3 exports: `/studio-exports/m3/<path>` (declared before the preserved prototypes route).

## Rendering variants

- `M2_2026-12-13_v6` — original M2 six; preserved.
- `M2.1_2026-12-13_v2` — phone-first redesign; preserved.
- `M2.2_2026-12-14_v7` — approved design reference; preserved.
- `M3 / data/exports/m3/2026-12-14/` — editable project exports and gallery.
- `M4.1 / data/exports/m4/M4_2026-12-14_v12/` - 90-ID matrix, 82 native/phone renders, 20-slot gallery with 19 accessible families and the blocked histogram slot. v1-v11 are preserved.

M3 reuses the M2.2 palette, masthead, typography, team panels, positional table and line chart structure. Direct scatter labels are 26px; the Usage reference legend sits under the chart for phone legibility. M4 injects its 20 chart families into the same page frame and keeps the approved orange/blue editorial identity.

## Snapshot and stale policy

- New M3 and M4 projects freeze the current validated snapshot bundle.
- Preview/export never read current global data for a saved project.
- Dynamic `stale` state reports a newer current snapshot and signature changes.
- Custom copy saved after an evidence change sets `claims_stale`; the UI warns and offers reset/regenerate.
- Saved projects are intentionally frozen; using newer data requires a new project.
- Idea projects store the same frozen `data_bundle`, config and evidence as M3 projects.
- Discovery reads the current frozen bundle but never rewrites saved projects.

## Security / boundaries

- No production backend/database changes.
- Sync and all project mutations are CSRF-protected.
- Settings API returns no credentials.
- Local secret in gitignored `studio/studio/local_settings.py`.
- Archive ignored by Git and reversible via manifest/restore.
- No publishing, push or deployment in M3, M4 or M5.
- M4 blocked ideas expose missing-data requirements only; no substitute metrics or fake renders.
- M4.1 separates `blocked_missing_source` (field does not exist) from `blocked_missing_ingestion` (upstream data exists but is not cached).
- Registry generation reads a local HTML file. Historical ingestion is a separate bounded command. Discovery and matrix generation make no external API calls.
- Source `cv` is stored as an unverified consistency coefficient, never as scoring SD/CV; share-in-games-played rows are blocked until exact participation logs are ingested.

## M5 architecture

### Models

- `Project.kind`: `single` or `carousel`.
- `Project.design`: project-level colors, typography, layout, branding, numbering, footer and annotation.
- `Project.slides`: ordered JSON slide payloads for carousels. Each slide stores kind, template/idea, config, evidence, copy, design override, lock/approve state, pair ids and (for a reveal) the answer.
- `ProjectRevision`: manual save, autosave, restore, update-data and pre-update bundle snapshots. Pre-update revisions include the old frozen bundle for exact rollback.

### Services

- `m5_render.py`: M2.2-based page renderer for designed single slides, cover/text/closing/highlight/takeaway slides, evidence chart slides and separate reveal slides. It injects the existing M3/M4 CSS and keeps source/sample/scale metadata.
- `m5_matchups.py`: Athens weeks, dedupe, unplaced games, ranking components/renormalization and opponent analysis.
- `m5_projects.py`: carousel creation, quiz/reveal pairs, save/reopen, revisions, duplicate, restore, template changes, regeneration and explicit data updates.
- `m5_api.py`: dashboard, matchup, editor, revision, update-data and ordered export endpoints.
- `export_m5_gallery.py`: isolated review projects and gallery/manifest generation.

### Routes

- SPA: `/` (M5 dashboard), `/matchups`, `/projects/<id>` (unified single/carousel editor), `/create`.
- JSON: all `/studio-api/v1/m5/...` routes listed in `docs/API_REFERENCE.md`.
- Ordered exports: `/studio-exports/m5/<path>` (declared before the generic prototypes export route).

### Data and export guarantees

- All M5 calculations read the frozen project `data_bundle`; previews and saved slides never silently read a newer global snapshot.
- The question side of #84/#85 is stored and rendered without the answer. The reveal slide is the only answer location.
- Matchup ranking uses nominal weights 30/25/20/15/10 and renormalizes over available evidence. Verified history requires a real current-season H2H row.
- Export renders each slide at 1080?1350, validates dimensions/blank/overflow, writes a phone 390?488 render and HTML, records a `ProjectExport` row per slide, and refuses to reuse an existing sequence filename.
- M5 does not add publishing, ZIP packaging, the export center, calendar automation or external backend calls.
