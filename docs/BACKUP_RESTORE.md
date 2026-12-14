# Backup and Restore

Catch & Stats Studio is a local single-user application. All persistent state is stored on disk in the workspace; nothing is stored in the cloud.

## What to back up

| Path | Contents | Git status |
|---|---|---|
| `studio\db.sqlite3` | Canonical projects, revisions, ideas/favorites/activity, snapshots metadata, exports metadata, jobs, auth/session tables | ignored |
| `data\snapshots\` | Raw validated API snapshots (preserved snapshot #1, #2, #3 history) | ignored |
| `data\history\raw\` | Cached completed-season history (2016-17 through 2025-26) | ignored |
| `data\history\game_logs\` | Cached active-season analytics + 160 completed-game player log files | ignored |
| `data\exports\` | Exported PNGs, HTML, ZIPs, galleries, validation artifacts | ignored |
| `data\assets\`, `data\images\`, `data\teams\`, `data\players\`, `data\videos\` and other legacy media | Licensed/legacy assets and archives | ignored; preserve |
| `archive\` | Frozen M1/M2 archive and original backup manifest | ignored; preserve |
| `data\backups\` | Timestamped SQLite backups created by the installer | ignored |
| `data\runtime\` | Launcher runtime JSON/pid/log files | ignored |
| `studio\studio\local_settings.py` / `.env` | Optional local overrides/secrets | ignored; never commit or share |

## Automatic safe backup on install/upgrade

`install_studio.bat` calls `tools/install_studio.py`. Before any migration:

1. If `studio\db.sqlite3` exists and is non-empty, it creates a consistent copy using SQLite's online backup API (safe if Studio is running) at:
   `data\backups\studio_db_YYYYMMDD_HHMMSS.sqlite3` (with `_2`, `_3` suffix if needed).
2. It verifies the backup file exists and passes `PRAGMA integrity_check`.
3. If the backup fails, migration is aborted with an actionable error; the original database is untouched.
4. Old backups are never deleted automatically.

M8 isolated verification created backups such as `...\M8 Install Test\Catch Stats Studio\data\backups\studio_db_20261215_002127.sqlite3` and confirmed the probe project was present both in the live database after reinstall and in the backup file.

## Manual backup

While Studio is stopped (or using SQLite backup API if it must remain running):

```powershell
cd D:\projects\potential_projects\videos
# Simple file copy while Studio is stopped:
New-Item -ItemType Directory -Force data\backups | Out-Null
Copy-Item studio\db.sqlite3 "data\backups\studio_db_manual_$(Get-Date -Format yyyyMMdd_HHmmss).sqlite3"
# Copy exports/snapshots/history for a full workspace backup:
Copy-Item data\snapshots,data\history,data\exports -Destination "data\backups\files_$(Get-Date -Format yyyyMMdd_HHmmss)" -Recurse
```

## Restore

1. Stop any running Studio process (find the listener PID or `data\runtime\studio_<port>.json` and stop it). Do not overwrite the database while the server is running.
2. Optionally back up the current broken database first.
3. Copy the chosen backup over `studio\db.sqlite3`:
   ```powershell
   Copy-Item "data\backups\studio_db_20261215_002127.sqlite3" studio\db.sqlite3 -Force
   ```
4. Restore `data\exports\` / `data\snapshots\` / `data\history\` folders from the same backup date if needed. Frozen projects store their own `data_bundle` in SQLite, so restoring the database alone restores all saved projects, revisions, calendar entries and export metadata; exported files require their matching files under `data\exports\`.
5. Run verification without modifying data:
   ```powershell
   .\.venv\Scripts\python.exe studio\manage.py check
   .\.venv\Scripts\python.exe studio\manage.py migrate --check
   .\.venv\Scripts\python.exe studio\manage.py verify_workspace
   ```
6. Start with `start_studio.bat`; it checks database readiness and migrations before serving.

## Frozen data and restoration rules

- A saved/frozen project keeps its own `data_bundle`, configuration, slides, copy and revisions. Refreshing/syncing global data or restoring a newer snapshot does not rewrite old projects.
- The legacy archive (`archive\2026-12-13\MANIFEST.json` and `archive_workspace.py`) is preserved; `manage.py verify_workspace` verifies archive/DB integrity and reports pre-existing R14 legacy gaps only.
- Do not delete `data\history`, `data\snapshots`, `data\exports`, `archive`, `data\assets`, `data\teams`, `data\players` or saved projects during cleanup. Temporary validation projects should be removed only by ID after confirmation; M6 projects 94-98 and M7 projects 149-150 are retained public validation evidence.
- Never commit `studio\db.sqlite3`, `data\`, `archive\`, `.venv`, `node_modules`, exported media or secrets.
