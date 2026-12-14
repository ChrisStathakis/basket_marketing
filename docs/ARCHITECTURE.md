# Architecture — M1 / M2.2 / M3

## Runtime

- Local Django 5.2 app on `127.0.0.1:8000`.
- SQLite at `studio/db.sqlite3`.
- React/Vite production build served by WhiteNoise from `studio/static/studio/`.
- Legacy Studio under `/legacy/`; `/assets/` preserved.
- Public Catch & Stats API read-only.
- PNG export uses local Playwright/Chromium.

## Django apps

- `library` — preserved legacy teams/assets/docs/credentials/publishing.
- `analytics` — normalized source data, snapshots, sync, metrics, prototypes, M3 evidence/render service, APIs.
- `content` — `Project` (M3 snapshot-bound project) and the empty M4+ idea foundation.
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

M3 reuses the M2.2 palette, masthead, typography, team panels, positional table and line chart structure. Direct scatter labels are 26px; the Usage reference legend sits under the chart for phone legibility.

## Snapshot and stale policy

- New projects freeze the current validated snapshot bundle.
- Preview/export never read current global data for a saved project.
- Dynamic `stale` state reports a newer current snapshot and signature changes.
- Custom copy saved after an evidence change sets `claims_stale`; the UI warns and offers reset/regenerate.
- Saved projects are intentionally frozen; using newer data requires a new project.

## Security / boundaries

- No production backend/database changes.
- Sync and all project mutations are CSRF-protected.
- Settings API returns no credentials.
- Local secret in gitignored `studio/studio/local_settings.py`.
- Archive ignored by Git and reversible via manifest/restore.
- No publishing, push or deployment in M3.
