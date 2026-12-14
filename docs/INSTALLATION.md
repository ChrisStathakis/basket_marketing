# Installation and Startup (Windows)

Catch & Stats Studio runs locally as a single-user Django + React/Vite application. The supported Windows path is two root launchers:

- `D:\projects\potential_projects\videos\install_studio.bat`
- `D:\projects\potential_projects\videos\start_studio.bat`

Both launchers resolve their own workspace directory and work from any current directory, including paths with spaces.

## Prerequisites

- Windows 10/11.
- **Python 3.12** (Python 3.11+ is accepted by the launcher check; M8 was tested with Python 3.12.10). The Python launcher `py -3.12` or `python` must be available on `PATH`.
- **Node.js 20+ with npm** on `PATH` (tested with Node v24.21.0 / npm 11.19.0) to build the frontend from the pinned lockfile.
- Internet access during installation for pinned Python packages (`requirements.txt`), pinned npm packages (`studio/frontend/package-lock.json`) and Playwright Chromium download/verification if not already cached. Normal startup and normal Studio use require no internet access.

## Install / repair

```bat
"D:\projects\potential_projects\videos\install_studio.bat"
```

What the installer does:

1. Enters the workspace folder safely even when the path contains spaces.
2. Finds Python 3.12 (or 3.11+) and creates the isolated `.venv` environment if missing.
3. Installs exact pinned Python dependencies from `requirements.txt` with `pip install --requirement requirements.txt` and runs `pip check`.
4. Verifies Node/npm, runs `npm.cmd ci --no-audit --no-fund` in `studio\frontend` from the pinned `package-lock.json`, runs the TypeScript check and builds production assets into `studio\static\studio\`.
5. Runs `python -m playwright install chromium` and launches a headless Chromium check to verify the export renderer dependency.
6. If `studio\db.sqlite3` already exists, creates a consistent SQLite backup with SQLite's online backup API under `data\backups\studio_db_<timestamp>.sqlite3` and runs an integrity check. If backup fails, migration is aborted. No database, project, export, archive or cache file is deleted.
7. Applies Django migrations (`manage.py migrate --noinput`), runs `manage.py check` and verifies no pending migrations with `manage.py migrate --check`.
8. Writes a local install summary to `data\runtime\last_install.json`.

Running the installer again is safe and idempotent: it reuses the environment, creates another timestamped backup of the existing database and preserves all projects/exports/data. It never commits secrets or generated files.

## Start / relaunch

```bat
"D:\projects\potential_projects\videos\start_studio.bat"
```

What the startup helper does:

1. Checks that `.venv`, installed Python dependencies, the built frontend assets and the local database exist. If anything is missing it prints an actionable message and exits non-zero; **normal startup never reinstalls packages**.
2. Checks that `studio\db.sqlite3` exists and runs Django's migration plan check. Pending migrations or an unreadable database stop startup with an instruction to run `install_studio.bat` first (which backs up before migrating).
3. Probes `http://127.0.0.1:8000/health/`:
   - If this Studio is already running and ready on the target port, it reports the snapshot/database state, opens the existing Studio URL and exits 0. It does not start a duplicate server.
   - If another application owns the port, it prints an actionable port-conflict error (`Port <n> is already in use ... start_studio.bat <n+1>`) and exits 1.
4. Starts a loopback-only waitress server (`tools\serve_studio.py`) on `127.0.0.1:<port>` in a detached process, logging to `data\runtime\studio_<port>.log` and recording PID metadata in `data\runtime\studio_<port>.json`. It never binds to a non-loopback interface.
5. Waits up to a bounded timeout (default 35 seconds) for `/health/` to return `ok: true`, `service: "catch-stats-studio"`, database OK and 0 pending migrations. On failure it terminates the process tree and prints the log path and tail.
6. Opens the correct local URL in the default browser using Python's standard `webbrowser.open` (for example `http://127.0.0.1:8000/`).

### Alternate loopback port

If port 8000 is occupied by another application, pass a different port:

```bat
"D:\projects\potential_projects\videos\start_studio.bat" 8010
```

`STUDIO_PORT` is propagated to Django settings so `CSRF_TRUSTED_ORIGINS` automatically includes `http://127.0.0.1:8010` and `http://localhost:8010` for local mutations on that port.

### Non-interactive test flags

For automated checks, set `STUDIO_NO_PAUSE=1` and `STUDIO_NO_BROWSER=1`, or pass `--no-browser` to `start_studio.bat`. `install_studio.bat --skip-pip --skip-npm` exists only for diagnostics and is not used for normal installs.

## Health check endpoint

`GET http://127.0.0.1:8000/health/` returns JSON with:

- `ok`: database connection succeeded;
- `service`: `catch-stats-studio` (used by the launcher to distinguish Studio from other services on the port);
- `ready`: database OK, no migration-check error and 0 pending migrations;
- `database`: `{ok, error, pending_migrations}`;
- `snapshot`: current validated snapshot metadata or `null` on a fresh workspace;
- `season`, `timezone` (`Europe/Athens`).

## Fresh workspace data bootstrap

A clean install creates the schema and local directories but does not download basketball data automatically. To populate the validated workspace:

1. Start Studio and open **Data Manager** (`/data`) -> click **Sync data** (explicit read-only live fetch). Or run:
   ```powershell
   .\.venv\Scripts\python.exe studio\manage.py sync_data --json
   ```
2. Import completed-season history for historical ideas (bounded cached requests):
   ```powershell
   .\.venv\Scripts\python.exe studio\manage.py sync_history
   ```
3. Import exact player game logs and active-season player analytics for #15/#16/#32/#35/#51/#52/#55/#56 (bounded cached requests: one analytics request + one request per completed game, default hard cap 220 requests; first full run 161 requests, repeat runs 0):
   ```powershell
   .\.venv\Scripts\python.exe studio\manage.py sync_game_logs
   ```
4. If needed, refresh the canonical registry:
   ```powershell
   .\.venv\Scripts\python.exe studio\manage.py sync_idea_registry
   ```

The M8 validated workspace in `D:\projects\potential_projects\videos` already has snapshot #3, historical cache, game-log cache and active analytics data; frozen projects 94-98 and 149-150 remain bound to snapshot #3.

## Manual local start (development only)

```powershell
cd D:\projects\potential_projects\videos
.\.venv\Scripts\python.exe studio\manage.py migrate
.\.venv\Scripts\python.exe studio\manage.py runserver 127.0.0.1:8000
```

Manual runserver is only for development/debugging; the supported one-click startup uses waitress via `start_studio.bat`.

## Isolation and safety

- Python dependencies live in workspace `.venv`; Node dependencies live in `studio\frontend\node_modules`; Chromium is cached by Playwright in the user profile cache (or `PLAYWRIGHT_BROWSERS_PATH` if set).
- Secrets and local overrides live only in gitignored `studio\studio\local_settings.py` / `.env`; neither launcher reads, prints or copies secrets.
- The database, snapshots, history/game-log caches, runtime logs/PIDs, backups, exports, archive and assets are local/gitignored. No publishing, external scheduling, cloud packaging or deployment is performed.
- Backup and restore procedures: see `docs/BACKUP_RESTORE.md`.

## Troubleshooting

| Message | Action |
|---|---|
| Python 3.12 (or 3.11+) was not found on PATH | Install Python 3.12 from python.org, tick "Add python.exe to PATH", reopen the terminal and rerun `install_studio.bat`. |
| Node.js and npm are required ... | Install Node.js 20+ (with npm), reopen the terminal and rerun `install_studio.bat`. |
| Studio is not installed in this workspace | Run `install_studio.bat` from the workspace root. |
| Database has pending migrations | Run `install_studio.bat`; it backs up `studio\db.sqlite3` first, then migrates. |
| Database is not initialized | Run `install_studio.bat` to create and migrate the database. |
| Port 8000 is already in use by another application | Close the other app or run `start_studio.bat 8010` (or another free port). |
| Studio already running ... | No action needed; the launcher reuses the running process and opens the URL. |
| Studio did not pass the bounded health check | Read the reported `data\runtime\studio_<port>.log` tail. Common causes: occupied port, broken database, blocked local security policy. |
| Export fails with browser/Playwright error | Run `.\.venv\Scripts\python.exe -m playwright install chromium` and retry `install_studio.bat`; no fake export is created. |

## Isolated clean-workspace verification (M8)

The actual installer was tested on 2026-12-15 in an isolated clean copy without `.venv`, `node_modules`, `data`, database or built frontend assets, under a path containing spaces:

`C:\Users\lirag\AppData\Local\Temp\opencode\M8 Install Test\Catch Stats Studio`

Results: install exit 0; isolated Python 3.12.10; pinned pip requirements installed; `npm ci`, typecheck and build succeeded; Chromium verified; migrations applied; Django check passed; second install created a safe SQLite backup containing the probe project and preserved data; `start_studio.bat 8012 --no-browser` passed bounded health check from another working directory; relaunch detected the already-running process and did not duplicate it; stop/restart preserved the probe project; port conflict, missing `.venv` and missing database errors were actionable with exit code 1. The real workspace Studio remains available at `http://127.0.0.1:8000/`. Evidence: `data\exports\m8\M8_2026-12-14_qa\launcher_verification.json`.

Limitation: automated tests used `--no-browser`/`STUDIO_NO_BROWSER=1` to avoid opening desktop browser windows; the default-browser open path uses standard-library `webbrowser.open(url)` with the verified loopback URL.
