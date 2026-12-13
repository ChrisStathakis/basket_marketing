# Catch & Stats Content Studio

Local EuroLeague content production Studio for Catch & Stats.

**Current state: M2.1 complete — awaiting explicit visual approval.**
The six M2.1 PNGs are in `data/exports/prototypes/M2.1_2026-12-13_v2/`. The v6 exports remain intact. Do not begin M3 or mass template development until the user explicitly approves.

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

## Re-export M2.1

```powershell
.\.venv\Scripts\python.exe studio\manage.py export_prototypes_m21
```

The command pins the v6 snapshot/fixtures, validates headline support, writes a fresh versioned directory, and generates mobile previews plus before/after contact sheets.

## Documentation

- `docs/IMPLEMENTATION_PROGRESS.md`
- `docs/M2_VISUAL_REVIEW.md`
- `docs/API_REFERENCE.md`
- `docs/METRIC_DICTIONARY.md`
- `docs/DESIGN_SYSTEM.md`
- `docs/TEST_REPORT.md`
- `docs/KNOWN_LIMITATIONS.md`
- `docs/ARCHITECTURE.md`
