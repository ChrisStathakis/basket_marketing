# Catch & Stats Content Studio

Local EuroLeague content production Studio for Catch & Stats.

**Current state: M4 (Phases 4B–6) complete — awaiting review.**
The Studio now has the full 90-idea registry (60 Wednesday, 30 Sunday), a shared 20-type chart engine, evidence-based discovery, search/filters/favorites/duplication, live previews and project creation. The six approved M3 workflows and all prior M2.2/M3 exports remain intact. Do not start M5 or the carousel/calendar/publishing expansion until M4 is reviewed.

## Run the Studio

```powershell
cd D:\projects\potential_projects\videos
.\.venv\Scripts\python.exe studio\manage.py migrate
.\.venv\Scripts\python.exe studio\manage.py runserver 127.0.0.1:8000
```

Open:

- Studio: `http://127.0.0.1:8000/`
- 90-idea library: `http://127.0.0.1:8000/ideas`
- Discovery console: `http://127.0.0.1:8000/discover`
- Idea detail: `http://127.0.0.1:8000/ideas/1`
- M2.2 archive: `http://127.0.0.1:8000/ideas/archive`
- Create content (M3 workflows): `http://127.0.0.1:8000/create`
- Saved projects: `http://127.0.0.1:8000/projects`
- Legacy Studio: `http://127.0.0.1:8000/legacy/`

## M4 at a glance

- **90 registered** canonical ideas; **68 available**, **8 partial**, **14 blocked** by missing datasets, **0 implementation gaps**.
- **76/76** computable ideas rendered at 1080×1350 with no layout/footer overflow; 390×488 phone previews included.
- **20 visualization families**, including similarity twins, blind quiz/reveal, clue reveal, profile cards, quadrant maps, historical timelines, range bars, small multiples and category composites.
- Sunday ideas use selected real confirmed upcoming opponents; no ORTG/DRTG scatter.
- Discovery weights: **distinctiveness 30, reliability 20, novelty 20, timeliness 15, visual clarity 15**, with repeat suppression (14-day dismissals, 7-day creations) and saved-item handling.
- Library search/filters, favorites, custom duplication, preview modal, detail controls, evidence/history and create-project flow.
- Idea projects open in the existing M3 editor and use the same snapshot-bound save/preview/export pipeline.

The M4 validation project is `http://127.0.0.1:8000/projects/9`; M3 projects are `/projects/2` through `/projects/7`.

## M4 final artifacts

- Matrix: `data/exports/m4/M4_2026-12-14_v6/matrix.json`
- CSV: `data/exports/m4/M4_2026-12-14_v6/matrix.csv`
- Renders: `data/exports/m4/M4_2026-12-14_v6/renders/`
- Gallery: `data/exports/m4/M4_2026-12-14_v6/M4_gallery_2026-12-14.png`
- Gallery HTML: `data/exports/m4/M4_2026-12-14_v6/gallery.html`

Earlier M4 render versions v1–v5 are preserved.

## M3 workflows retained

**Wednesday · Stat Drop**

- Pace vs PPP Differential
- Usage vs True Shooting
- Three-Point Snipers

**Sunday · Matchup Watch**

- Team Matchup
- Positional Matchup
- Recent Form Comparison

Each supports template-appropriate controls, editable headline/subtitle, deterministic Instagram/Facebook captions, live draft preview, frozen snapshot evidence, save/reopen and unique PNG exports with 390×488 phone previews.

## Final M3 exports retained

`data/exports/m3/2026-12-14/`:

1. `m3_002_pace_vs_ppp_095541.png`
2. `m3_003_usage_vs_ts_095649.png`
3. `m3_004_three_point_snipers_095550.png`
4. `m3_005_team_matchup_095554.png`
5. `m3_006_positional_matchup_095558.png`
6. `m3_007_recent_form_095602.png`

Gallery: `data/exports/m3/2026-12-14/M3_gallery_2026-12-14.png`, `gallery.html`, `gallery_manifest.json`.

## Sync validated data

```powershell
.\.venv\Scripts\python.exe studio\manage.py sync_data --json
```

Raw snapshots: `data/snapshots/`. Sync is read-only against the public API. Saved projects keep their frozen bundle; a global refresh only affects new projects. M4 discovery and matrix generation use the local frozen bundle and make no external requests.

Refresh the canonical idea registry from the local mapping file:

```powershell
.\.venv\Scripts\python.exe studio\manage.py sync_idea_registry
```

## Verify and test

```powershell
.\.venv\Scripts\python.exe studio\manage.py check
.\.venv\Scripts\python.exe studio\manage.py verify_workspace
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe studio\manage.py build_m3_gallery
.\.venv\Scripts\python.exe studio\manage.py export_m4_matrix
```

Frontend:

```powershell
cd studio\frontend
npm.cmd install
npm.cmd run typecheck
npm.cmd run build
```

## Documentation

- `docs/M4_REVIEW.md`
- `docs/IMPLEMENTATION_PROGRESS.md`
- `docs/TEST_REPORT.md`
- `docs/M3_REVIEW.md`
- `docs/M2_VISUAL_REVIEW.md`
- `docs/API_REFERENCE.md`
- `docs/ARCHITECTURE.md`
- `docs/METRIC_DICTIONARY.md`
- `docs/DESIGN_SYSTEM.md`
- `docs/KNOWN_LIMITATIONS.md`
