# Architecture — M1/M2/M2.1/M2.2

## Runtime

- Local Django 5.2 app on `127.0.0.1:8000`.
- SQLite at `studio/db.sqlite3`.
- React/Vite/Tailwind production build served by WhiteNoise from `studio/static/studio/`.
- Legacy Studio under `/legacy/`; `/assets/` preserved.
- Public Catch & Stats API read-only.

## Django apps

- `library` — preserved legacy teams/assets/docs/credentials/publishing.
- `analytics` — normalized source data, snapshots, sync, metrics, prototypes, API.
- `content` — empty M3+ foundation.
- `exports` — registered prototype exports.

## Rendering variants

- `M2_2026-12-13_v6` — original M2 six.
- `M2.1_2026-12-13_v2` — phone-first redesign; preserved.
- `M2.2_2026-12-14_v7` — current final-polish candidate; preserves pinned snapshot/fixtures.

`export_prototypes_m22` pins the M2.1/v6 fixtures, verifies snapshot equivalence, renders HTML/SVG, labels actual G5 values, validates visible copy and footer overlap, writes 1080×1350 PNGs/390px previews, and generates M2.1↔M2.2 comparison sheets. `line_svg` in `prototypes_m21.py` uses individual G5 values for endpoint labels; averages are rendered separately.

## Security

- No production backend/database changes.
- Sync is CSRF-protected.
- Settings API returns no credentials.
- Local secret in gitignored `studio/studio/local_settings.py`.
- Archive ignored by Git and reversible via manifest/restore.
