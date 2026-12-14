# Catch & Stats Content Studio

Local EuroLeague content production Studio for Catch & Stats.

**Current state: M2.2 complete — awaiting explicit visual approval.**
The six M2.2 PNGs are in `data/exports/prototypes/M2.2_2026-12-14_v7/`. M2.1 and v6 remain intact. Do not begin M3 or mass template development until the user explicitly approves.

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

Raw snapshots: `data/snapshots/`. The sync is read-only against the public API.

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

## Re-export M2.2

```powershell
.\.venv\Scripts\python.exe studio\manage.py export_prototypes_m22
```

Pins the M2.1/v6 snapshot and fixtures, validates headline support and G5 endpoint labels, writes a fresh versioned directory, and generates M2.1↔M2.2 comparison/contact sheets.

## Documentation

- `docs/IMPLEMENTATION_PROGRESS.md`
- `docs/M2_VISUAL_REVIEW.md`
- `docs/API_REFERENCE.md`
- `docs/METRIC_DICTIONARY.md`
- `docs/DESIGN_SYSTEM.md`
- `docs/TEST_REPORT.md`
- `docs/KNOWN_LIMITATIONS.md`
- `docs/ARCHITECTURE.md`
