# Architecture — M1/M2

## Runtime

- Local Django 5.2 application on `127.0.0.1:8000`.
- SQLite at `studio/db.sqlite3`.
- React/Vite/Tailwind production build served by WhiteNoise from `studio/static/studio/`.
- Legacy Studio remains under `/legacy/`; legacy `/assets/` file URLs are preserved.
- External Catch & Stats API is read-only.

## Django apps

- `library` — preserved legacy teams/assets/documents/credentials/publishing.
- `analytics` — seasons, teams, players, team/player season rows, games, team games, snapshots, sync runs, API, synchronization, metric/prototype services.
- `content` — empty foundation for the M3+ idea/project registry.
- `exports` — registered prototype exports; future export jobs.

## M2.1 variant

`export_prototypes_m21` pins the v6 fixtures and byte-equivalent snapshot lineage, renders phone-first HTML/SVG, validates headline support and footer overlap, writes 1080?1350 PNGs plus 390?488 mobile previews, and generates v6/M2.1 comparison contact sheets. The v6 exporter and files remain intact.

## Data flow

1. `sync_data` fetches seasons, teams, current/previous team-season rows, player-season rows, game-list and game-team-list.
2. Raw payloads are written under `data/snapshots/<timestamp>_<season>/`.
3. Normalized rows are upserted in one transaction; current-season rows are replaced only within the normalized tables.
4. Counts, duplicate ids, completion separation, two-team rows per game, positional sums and percentage ranges are stored as snapshot quality metadata.
5. The React Data Manager reads the dashboard API; a sync failure preserves the previous current snapshot.
6. `export_prototypes` reads the current snapshot, dynamically selects the next Mon–Sun fixtures, renders HTML/SVG, and screenshots via Playwright Chromium at 1080×1350.

## URL map

- `/` and `/asset-library/`, `/data`, `/ideas`, `/matchups`, `/exports`, `/settings` — React Studio.
- `/studio-api/v1/...` — internal JSON API.
- `/legacy/...` — legacy Django Studio.
- `/assets/...` — preserved legacy files.
- `/studio-assets/...` — new asset library files.
- `/studio-exports/...` — registered prototype PNGs.
- `/admin/` — Django admin.

## Security and isolation

- No production backend or external database modified.
- No publishing actions in the new Studio.
- Sync is CSRF-protected.
- Settings API returns paths/season only; no credentials.
- The local secret lives in gitignored `studio/studio/local_settings.py`.
- The archive is excluded from Git and reversible via manifest/restore document.
