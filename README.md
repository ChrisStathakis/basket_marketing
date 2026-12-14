# Catch & Stats Content Studio

Local EuroLeague content production Studio for Catch & Stats.

**Current state: M3 (Phase 4A) functional MVP complete — awaiting review.**
Six approved M2.2 designs are now editable, snapshot-bound projects with live preview, deterministic captions, save/reopen and 1080×1350 PNG export. M2.2 exports remain untouched. Do not start M4 or the 90-idea expansion until M3 is reviewed.

## Run the Studio

```powershell
cd D:\projects\potential_projects\videos
.\.venv\Scripts\python.exe studio\manage.py migrate
.\.venv\Scripts\python.exe studio\manage.py runserver 127.0.0.1:8000
```

Open:

- Studio: `http://127.0.0.1:8000/`
- Create content: `http://127.0.0.1:8000/create`
- Saved projects: `http://127.0.0.1:8000/projects`
- Legacy Studio: `http://127.0.0.1:8000/legacy/`

## M3 workflows

**Wednesday · Stat Drop**

- Pace vs PPP Differential
- Usage vs True Shooting
- Three-Point Snipers

**Sunday · Matchup Watch**

- Team Matchup
- Positional Matchup
- Recent Form Comparison

Each workflow supports template-appropriate controls, data-driven defaults, editable headline/subtitle, deterministic Instagram/Facebook captions, live draft preview, project save/reopen, frozen snapshot evidence and unique PNG exports with 390×488 phone previews.

## Final M3 exports

`data/exports/m3/2026-12-14/`:

1. `m3_002_pace_vs_ppp_095541.png`
2. `m3_003_usage_vs_ts_095649.png`
3. `m3_004_three_point_snipers_095550.png`
4. `m3_005_team_matchup_095554.png`
5. `m3_006_positional_matchup_095558.png`
6. `m3_007_recent_form_095602.png`

Gallery:

- `data/exports/m3/2026-12-14/M3_gallery_2026-12-14.png`
- `data/exports/m3/2026-12-14/gallery.html`
- `data/exports/m3/2026-12-14/gallery_manifest.json`

## Sync validated data

```powershell
.\.venv\Scripts\python.exe studio\manage.py sync_data --json
```

Raw snapshots: `data/snapshots/`. Sync is read-only against the public API. Saved M3 projects keep their frozen bundle; a global refresh only affects new projects.

## Verify and test

```powershell
.\.venv\Scripts\python.exe studio\manage.py check
.\.venv\Scripts\python.exe studio\manage.py verify_workspace
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe studio\manage.py build_m3_gallery
```

Frontend:

```powershell
cd studio\frontend
npm.cmd install
npm.cmd run typecheck
npm.cmd run build
```

## Documentation

- `docs/IMPLEMENTATION_PROGRESS.md`
- `docs/M3_REVIEW.md`
- `docs/M2_VISUAL_REVIEW.md`
- `docs/API_REFERENCE.md`
- `docs/METRIC_DICTIONARY.md`
- `docs/DESIGN_SYSTEM.md`
- `docs/TEST_REPORT.md`
- `docs/KNOWN_LIMITATIONS.md`
- `docs/ARCHITECTURE.md`
