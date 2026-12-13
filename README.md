# Catch & Stats Content Studio

Local EuroLeague content production Studio for Catch & Stats.

**Current state: M1 and M2 complete. Hard stop for visual approval.**
The six M2 prototype PNGs are in `data/exports/prototypes/M2_2026-12-13_v6/`. Do not begin M3 or mass template development until the user explicitly approves the visual direction.

## Run

```powershell
.\.venv\Scripts\python.exe studio\manage.py migrate
.\.venv\Scripts\python.exe studio\manage.py runserver 127.0.0.1:8000
```

Open `http://127.0.0.1:8000/`. Legacy Studio: `http://127.0.0.1:8000/legacy/`.

## Sync validated data

```powershell
.\.venv\Scripts\python.exe studio\manage.py sync_data --json
```

Raw snapshots: `data/snapshots/`. The sync is read-only against the public API and never edits the production backend.

## Verify and test

```powershell
.\.venv\Scripts\python.exe studio\manage.py verify_workspace
.\.venv\Scripts\python.exe -m pytest -q
```

Frontend:

```powershell
cd studio\frontend
npm.cmd install
npm.cmd run typecheck
npm.cmd run build
```

## Re-export the six M2 prototypes

```powershell
.\.venv\Scripts\python.exe studio\manage.py export_prototypes
```

The generator dynamically selects the next Monday–Sunday fixtures in Europe/Athens and refuses to invent games or dates.

## Archive

Obsolete projects are preserved under `archive/2026-12-13/` with a SHA-256 manifest and restore procedure. Nothing was deleted.

## Documentation

- `docs/IMPLEMENTATION_PROGRESS.md`
- `docs/API_REFERENCE.md`
- `docs/METRIC_DICTIONARY.md`
- `docs/DESIGN_SYSTEM.md`
- `docs/M2_VISUAL_REVIEW.md`
- `docs/TEST_REPORT.md`
- `docs/KNOWN_LIMITATIONS.md`
- `docs/ARCHITECTURE.md`
