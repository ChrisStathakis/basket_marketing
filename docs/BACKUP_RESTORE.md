# Backup, Update and Restore

Catch & Stats Studio is a local single-user application. All persistent state is stored on disk in the workspace; nothing is stored in the cloud.

## What to back up

| Path | Contents | Git status |
|---|---|---|
| `studio\db.sqlite3` | Canonical projects, revisions, ideas/favorites/activity, snapshots metadata, exports metadata, jobs, auth/session tables | ignored |
| `data\snapshots\` | Raw validated API snapshots (preserved snapshot history) | ignored |
| `data\history\raw\` | Cached completed-season history (2016-17 through 2025-26) | ignored |
| `data\history\game_logs\` | Cached active-season analytics + completed-game player log files | ignored |
| `data\exports\` | Exported PNGs, HTML, ZIPs, galleries, validation artifacts, MP4s | ignored |
| `data\audio\` | Local Audio Library built-ins and uploaded audio assets | ignored |
| `data\assets\`, `data\images\`, `data\teams\`, `data\players\`, `data\videos\` and other legacy media | Licensed/legacy assets and archives | ignored; preserve |
| `archive\` | Frozen M1/M2 archive and original backup manifest | ignored; preserve |
| `data\backups\` | Timestamped SQLite backups created by the installer | ignored |
| `data\runtime\` | Launcher runtime JSON/PID/token/log files | ignored; ephemeral |
| `studio\studio\local_settings.py` / `.env` | Optional local overrides/secrets | ignored; never commit, share or include in a release package |

## Automatic safe backup on install/update

`install_studio.bat` calls `tools\install_studio.py`. Before any migration:

1. If `studio\db.sqlite3` exists and is non-empty, it creates a consistent copy using SQLite's online backup API (safe if Studio is running) at:
   `data\backups\studio_db_YYYYMMDD_HHMMSS.sqlite3` (with `_2`, `_3` suffix if needed).
2. It verifies the backup file exists and passes `PRAGMA integrity_check`.
3. If the backup fails, migration is aborted with an actionable error; the original database is untouched.
4. Old backups are never deleted automatically.

## Updating from a release package (safe procedure)

1. **Stop Studio** with `stop_studio.bat` (do not overwrite the database while Studio is running).
2. **Back up** `studio\db.sqlite3` and `data\` as described below. The installer will also create its own timestamped SQLite backup before migrating.
3. **Extract the new release zip** to a new folder (paths with spaces are supported), or replace only application files in the existing folder. Never overwrite or delete `studio\db.sqlite3`, `data\`, `studio\studio\local_settings.py`, `.env` or your backups.
4. If moving to a new folder, copy the existing `studio\db.sqlite3` and `data\` folders (snapshots, history, exports, audio, assets) and local overrides into the new folder. The release package itself intentionally contains no databases, snapshots, exports, caches or secrets.
5. Run `install_studio.bat` in the updated folder. It re-checks Python/Node/FFmpeg/Playwright, rebuilds the frontend, creates a timestamped safe SQLite backup, applies migrations and runs Django checks.
6. Run `start_studio.bat`, verify `/health/` reports database OK, 0 pending migrations and the expected snapshot, and spot-check saved projects/packages/exports. If anything is wrong, stop Studio and follow **Restore** below.

## Manual backup

While Studio is stopped (or using SQLite backup API if it must remain running):

```powershell
cd "<Studio folder>"
# Simple file copy while Studio is stopped:
New-Item -ItemType Directory -Force data\backups | Out-Null
Copy-Item studio\db.sqlite3 "data\backups\studio_db_manual_$(Get-Date -Format yyyyMMdd_HHmmss).sqlite3"
# Copy exports/snapshots/history for a full workspace backup:
Copy-Item data\snapshots,data\history,data\exports,data\audio -Destination "data\backups\files_$(Get-Date -Format yyyyMMdd_HHmmss)" -Recurse
```

## Restore / recovery

1. Stop any running Studio process safely: `"<Studio folder>\stop_studio.bat"` (or find the listener PID from `data\runtime\studio_<port>.json`). Do not overwrite the database while the server is running. The stop helper verifies the Studio health service/PID and never touches unrelated applications.
2. Optionally back up the current broken database first.
3. Copy the chosen backup over `studio\db.sqlite3`:
   ```powershell
   Copy-Item "data\backups\studio_db_20261215_002127.sqlite3" studio\db.sqlite3 -Force
   ```
4. Restore `data\exports\`, `data\audio\`, `data\snapshots\` and/or `data\history\` folders from the same backup date if needed. Frozen projects store their own `data_bundle` in SQLite, so restoring the database alone restores all saved projects, revisions, calendar entries and export metadata; exported files require their matching files under `data\exports\`.
5. If an update broke the installed environment, rerun `install_studio.bat` (it repairs `.venv`, dependencies and frontend build without deleting user data).
6. Run verification without modifying data:
   ```powershell
   .\.venv\Scripts\python.exe studio\manage.py check
   .\.venv\Scripts\python.exe studio\manage.py migrate --check
   .\.venv\Scripts\python.exe studio\manage.py verify_workspace
   ```
7. Start with `start_studio.bat`; it checks FFmpeg/dependencies and database readiness before serving.

## Frozen data and restoration rules

- A saved/frozen project keeps its own `data_bundle`, configuration, slides, copy and revisions. Refreshing/syncing global data or restoring a newer snapshot does not rewrite old projects.
- The legacy archive (`archive\2026-12-13\MANIFEST.json` and `archive_workspace.py`) is preserved; `manage.py verify_workspace` verifies archive/DB integrity and reports pre-existing R14 legacy gaps only.
- Do not delete `data\history`, `data\snapshots`, `data\exports`, `data\audio`, `archive`, `data\assets`, `data\teams`, `data\players` or saved projects during cleanup. Temporary validation projects should be removed only by ID after confirmation; M6 projects 94-98 and M7 projects 149-150 are retained public validation evidence.
- Never commit `studio\db.sqlite3`, `data\`, `archive\`, `.venv`, `node_modules`, exported media or secrets; the release packager whitelists only application source/docs/tests/branding/built frontend assets.
- Pytest is isolated to a temporary `DATA_ROOT` (`studio/tests/conftest.py`); do not run real generation/export jobs concurrently with pytest.
