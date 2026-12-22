# Installation and Startup (Windows)

Catch & Stats Studio runs locally as a single-user Django + React/Vite application. The supported Windows path is three root launchers (all resolve their own workspace directory and work from any current directory, including paths with spaces):

- `<Studio folder>\install_studio.bat` — install/repair dependencies, build frontend, back up and migrate
- `<Studio folder>\start_studio.bat` — dependency/database checks, loopback-only startup, port fallback, health check
- `<Studio folder>\stop_studio.bat` — safe shutdown of only this workspace's verified Studio process

## Prerequisites

- Windows 10/11.
- **Python 3.12** (Python 3.11+ is accepted by the launcher check; tested with Python 3.12.10). The Python launcher `py -3.12` or `python` must be available on `PATH`.
- **Node.js 20+ with npm** on `PATH` (tested with Node v24.21.0 / npm 11.19.0) to build the frontend from the pinned lockfile.
- **FFmpeg and ffprobe with libx264 support** on `PATH` (tested with FFmpeg/ffprobe 9.0.2-full_build). Both launchers check that `ffmpeg -version`, `ffprobe -version` and `ffmpeg -encoders` (for `libx264`) work and stop with an actionable message if they are missing. `M9_FFMPEG` / `M9_FFPROBE` may point to explicit executables.
- Internet access during installation for pinned Python packages (`requirements.txt`), pinned npm packages (`studio/frontend/package-lock.json`) and Playwright Chromium download/verification if not already cached. Normal startup and normal Studio use require no internet access.

## Install / repair

```bat
"<Studio folder>\install_studio.bat"
```

What the installer does:

1. Enters the workspace folder safely even when the path contains spaces.
2. Finds Python 3.12 (or 3.11+) and creates the isolated `.venv` environment if missing.
3. Checks FFmpeg/ffprobe availability and the `libx264` encoder; records versions in `data\runtime\last_install.json`.
4. Installs exact pinned Python dependencies from `requirements.txt` with `pip install --requirement requirements.txt` and runs `pip check`.
5. Verifies Node/npm, runs `npm.cmd ci --no-audit --no-fund` in `studio\frontend` from the pinned `package-lock.json`, runs the TypeScript check and builds production assets into `studio\static\studio\`.
6. Runs `python -m playwright install chromium` and launches a headless Chromium check to verify the export renderer dependency.
7. If `studio\db.sqlite3` already exists, creates a consistent SQLite backup with SQLite's online backup API under `data\backups\studio_db_<timestamp>.sqlite3` and runs an integrity check. If backup fails, migration is aborted. No database, project, export, archive or cache file is deleted.
8. Applies Django migrations (`manage.py migrate --noinput`), runs `manage.py check` and verifies no pending migrations with `manage.py migrate --check`.
9. Writes a local install summary to `data\runtime\last_install.json`.

Running the installer again is safe and idempotent: it reuses the environment, creates another timestamped backup of the existing database and preserves all projects/exports/data. It never commits secrets or generated files.

## Start / relaunch

```bat
"<Studio folder>\start_studio.bat"
```

What the startup helper does:

1. Checks that `.venv`, installed Python dependencies, FFmpeg/ffprobe (including `libx264`), the built frontend assets and the local database exist. If anything is missing it prints an actionable message and exits non-zero; **normal startup never reinstalls packages**.
2. Checks that `studio\db.sqlite3` exists and runs Django's migration plan check. Pending migrations or an unreadable database stop startup with an instruction to run `install_studio.bat` first (which backs up before migrating).
3. Probes the preferred loopback port (default `8000`, or `STUDIO_PORT` / positional port / `--port`):
   - If this Studio is already running and ready on the preferred port or a recorded fallback port for this workspace, it reports PID/snapshot/database state, opens the existing Studio URL and exits 0. It does not start a duplicate server.
   - If the preferred port is occupied by another application, it automatically tries consecutive loopback ports (`preferred+1` … up to `--max-port-tries`, default 25) and uses the first free one. The other application is never signalled or stopped. The chosen URL is printed.
   - `--strict-port` (or `STUDIO_STRICT_PORT=1`) disables fallback and returns the actionable port-conflict error instead.
4. Starts a loopback-only waitress server (`tools\serve_studio.py`) on `127.0.0.1:<port>` in a detached process, logging to `data\runtime\studio_<port>.log` and recording PID/port/token metadata in `data\runtime\studio_<port>.json`. It never binds to a non-loopback interface (non-loopback `--host` is rejected).
5. Waits up to a bounded timeout (default 35 seconds) for `/health/` to return `ok: true`, `service: "catch-stats-studio"`, database OK and 0 pending migrations. On failure it terminates only its own spawned process tree and prints the log path and tail.
6. Opens the correct local URL in the default browser using Python's standard `webbrowser.open` (for example `http://127.0.0.1:8000/`, or `http://127.0.0.1:8002/` after fallback).

### Safe stop / shutdown

```bat
"<Studio folder>\stop_studio.bat"
"<Studio folder>\stop_studio.bat" 8002
```

`stop_studio.bat` calls `tools\stop_studio.py`. By default it scans `data\runtime\studio_*.json` for this workspace; with a port argument it targets that loopback port only. For each candidate it:

1. Calls `GET http://127.0.0.1:<port>/health/` and requires `service == "catch-stats-studio"` and a matching PID between live health and runtime metadata. A different application on the port, or a PID mismatch, is reported and left untouched.
2. Sends a token-protected `POST /__studio_shutdown__` (token from the workspace runtime JSON) so the waitress process closes cleanly and records `state: stopped`.
3. Only if graceful shutdown does not complete within the bounded timeout, terminates the verified PID/process tree and confirms the Studio health endpoint is gone.

If Studio was stopped while a render was active, the M9.9 render queue recovery marks that active render `failed` (`Interrupted`, partial MP4 removed, `error.txt` kept) on the next worker start; queued renders remain and resume. See `docs/M9.9_REVIEW.md`.

### Alternate loopback port and non-interactive flags

If you prefer a specific port, pass it; it is a preferred port when fallback is allowed:

```bat
"<Studio folder>\start_studio.bat" 8010
```

`STUDIO_PORT` is propagated to Django settings so `CSRF_TRUSTED_ORIGINS` automatically includes `http://127.0.0.1:<port>` and `http://localhost:<port>` for local mutations on that port (including automatically chosen fallback ports).

For automated checks, set `STUDIO_NO_PAUSE=1` and `STUDIO_NO_BROWSER=1`, or pass `--no-browser` to `start_studio.bat`. `start_studio.bat --strict-port` keeps fail-fast port-conflict behavior. `install_studio.bat --skip-pip --skip-npm` exists only for diagnostics and is not used for normal installs.

## Health check endpoint

`GET http://127.0.0.1:<port>/health/` returns JSON with:

- `ok`: database connection succeeded;
- `service`: `catch-stats-studio` (used by the launchers to distinguish Studio from other services on the port);
- `pid`: server process id (used by safe stop/reuse verification);
- `ready`: database OK, no migration-check error and 0 pending migrations;
- `database`: `{ok, error, pending_migrations}`;
- `snapshot`: current validated snapshot metadata or `null` on a fresh workspace;
- `season`, `timezone` (`Europe/Athens`).

## Release package: install, update, backup and recovery

The M9.10 local release package is `release\CatchStatsStudio_M9.10_2026-12-22.zip` with sidecar `CatchStatsStudio_M9.10_2026-12-22.zip.sha256` and `CatchStatsStudio_M9.10_2026-12-22.manifest.json`. It contains the application source, launchers, tools, operational docs, tests + official fixture, pinned dependency manifests, built frontend assets and official branding logo. It excludes secrets/local overrides (`local_settings.py`, `.env`), databases, runtime exports/media/audio, snapshots, history caches, backups, runtime logs/PIDs/locks, `node_modules`, `.venv`, `__pycache__`/`.pytest_cache`, archives, private workspace data and milestone review/progress logs.

Verify and extract into a path with spaces if desired:

```powershell
$zip = "release\CatchStatsStudio_M9.10_2026-12-22.zip"
$expected = (Get-Content "$zip.sha256").Split()[0]
$actual = (Get-FileHash $zip -Algorithm SHA256).Hash.ToLower()
if ($actual -ne $expected) { throw "Release checksum mismatch" }
Expand-Archive -Path $zip -DestinationPath "C:\Studio\Catch Stats Studio"
```

### Install from the package

1. Extract the zip; the root folder is `CatchStatsStudio_M9.10_2026-12-22`.
2. From any working directory run `"<extracted folder>\install_studio.bat"` (it resolves its own path and supports spaces). This creates `.venv`, installs pinned dependencies, builds the frontend, verifies Chromium, creates/migrates a fresh `studio\db.sqlite3` and runs Django checks.
3. Run `"<extracted folder>\start_studio.bat"`; it prints the chosen loopback URL and opens it.
4. Fresh workspaces start with an empty validated database. Populate data without any live API call only if you have local snapshots/caches; otherwise use Data Manager -> **Sync data** (explicit read-only live fetch) and the bounded cache commands below.
5. Stop with `"<extracted folder>\stop_studio.bat"`.

### Update an existing installation (preserving data)

1. Stop Studio with `stop_studio.bat`.
2. Back up at least `studio\db.sqlite3` and `data\` (snapshots, history, exports, audio, assets); the installer also creates a timestamped SQLite backup before migrations. See `docs/BACKUP_RESTORE.md`.
3. Extract the new release package to a new folder (recommended) or replace application files in the existing folder **without** overwriting `studio\db.sqlite3`, `data\`, `studio\studio\local_settings.py`, `.env`, `.venv` or `studio\frontend\node_modules`.
4. Copy your existing `studio\db.sqlite3`, `data\` (or keep the old folder's data paths) and any local override into the new folder only if you are moving to a new folder; never copy package-provided data into a folder with newer user data.
5. Run `install_studio.bat` in the updated folder. It re-checks dependencies including FFmpeg, rebuilds the frontend, creates a safe SQLite backup of the existing database, applies migrations and runs checks. Existing projects, snapshots, exports and audio are preserved.
6. Run `start_studio.bat`; verify `/health/` shows database OK, 0 pending migrations and the expected snapshot. Run `manage.py verify_workspace` for a read-only workspace check.

### Backup and recovery

- Automatic backup before migration: `data\backups\studio_db_<timestamp>.sqlite3` (SQLite online backup API, integrity checked; old backups never deleted automatically).
- Manual backup/restore, file-level backups and frozen-project rules: `docs/BACKUP_RESTORE.md`.
- Recovery outline: stop Studio (`stop_studio.bat`); copy the chosen `data\backups\studio_db_*.sqlite3` over `studio\db.sqlite3`; restore matching `data\exports\`, `data\snapshots\` or `data\history\` folders if needed; run `manage.py check`, `manage.py migrate --check` and `manage.py verify_workspace`; start with `start_studio.bat`. A failed update never deletes the original database, backups, exports or local overrides.
- If the installed `.venv` or frontend build is broken, rerun `install_studio.bat`; it repairs dependencies and rebuilds assets without deleting user data.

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
3. Import exact player game logs and active-season player analytics for #15/#16/#32/#35/#51/#52/#55/#56 (bounded cached requests; repeat runs 0):
   ```powershell
   .\.venv\Scripts\python.exe studio\manage.py sync_game_logs
   ```
4. If needed, refresh the canonical registry:
   ```powershell
   .\.venv\Scripts\python.exe studio\manage.py sync_idea_registry
   ```

Offline import from existing caches without any network is available via `manage.py sync_history --cached-only` and `manage.py sync_game_logs --cached-only`. 10 of 170 current completed games may have no cached logs and remain explicitly listed/blocked for #55 rather than inferred. If historical or game-log caches are absent, affected ideas return honest missing-ingestion blocks rather than estimates.

## Manual local start (development only)

```powershell
cd "<Studio folder>"
.\.venv\Scripts\python.exe studio\manage.py migrate
.\.venv\Scripts\python.exe studio\manage.py runserver 127.0.0.1:8000
```

Manual runserver is only for development/debugging; the supported one-click startup uses waitress via `start_studio.bat`.

## Isolation and safety

- Python dependencies live in workspace `.venv`; Node dependencies live in `studio\frontend\node_modules`; Chromium is cached by Playwright in the user profile cache (or `PLAYWRIGHT_BROWSERS_PATH` if set).
- Secrets and local overrides live only in gitignored `studio\studio\local_settings.py` / `.env`; neither launcher reads, prints or copies secrets, and release packaging rejects them.
- The database, snapshots, history/game-log caches, runtime logs/PIDs/tokens, backups, exports, archive and assets are local/gitignored. No publishing, external scheduling, cloud packaging or deployment is performed.
- Release packaging uses an explicit whitelist and fails if secret/private paths or databases/exports/caches are included.
- Tests use a temporary `DATA_ROOT` (see `studio/tests/conftest.py`) so pytest never writes to the real `data\` tree; still do not run real generation/export jobs concurrently with pytest because legacy M6/M7 cleanup semantics are safest when separated.
- Backup and restore procedures: see `docs/BACKUP_RESTORE.md`.

## Troubleshooting

| Message | Action |
|---|---|
| Python 3.12 (or 3.11+) was not found on PATH | Install Python 3.12 from python.org, tick "Add python.exe to PATH", reopen the terminal and rerun `install_studio.bat`. |
| Node.js and npm are required ... | Install Node.js 20+ (with npm), reopen the terminal and rerun `install_studio.bat`. |
| FFmpeg and ffprobe are required ... / does not report the libx264 encoder | Install a full FFmpeg build with libx264 and make sure `ffmpeg.exe` and `ffprobe.exe` are on PATH (or set `M9_FFMPEG`/`M9_FFPROBE`), then rerun the launcher. |
| Studio is not installed in this workspace | Run `install_studio.bat` from the workspace root. |
| Database has pending migrations | Run `install_studio.bat`; it backs up `studio\db.sqlite3` first, then migrates. |
| Database is not initialized | Run `install_studio.bat` to create and migrate the database. |
| Preferred port 8000 is in use by another application ... Using next free loopback port 8001 | No action needed; Studio is using 8001 and the other application was not touched. Use `--strict-port` to fail instead. |
| Studio already running ... | No action needed; the launcher reuses the running process and opens its URL. |
| Studio did not pass the bounded health check | Read the reported `data\runtime\studio_<port>.log` tail. Common causes: occupied port, broken database, blocked local security policy. |
| Studio did not stop / refusing to stop | Run `stop_studio.bat`; it verifies health/PID and never kills unrelated processes. If a stale runtime file points at a mismatched PID, it refuses safely; stop the verified Studio manually or restart the machine. |
| Export fails with browser/Playwright error | Run `.\.venv\Scripts\python.exe -m playwright install chromium` and retry `install_studio.bat`; no fake export is created. |

## Isolated clean-workspace verification

M9.10 verified the packaged startup in a separate clean extraction folder containing spaces in its path (install, health check, already-running reuse, port fallback past an unrelated occupied loopback port without touching that listener, safe stop, and preservation of a probe project across update/restart). Exact paths, checksum, commands and evidence are recorded in `docs/M9.10_REVIEW.md` and the local M9.10 evidence folder under `data\exports\m9\release\`.

Earlier M8 verified the launcher chain in an isolated clean copy without `.venv`, `node_modules`, `data`, database or built frontend assets; see `docs/M8_REVIEW.md` and `data\exports\m8\M8_2026-12-14_qa\launcher_verification.json`. Limitation: automated checks used `--no-browser`/`STUDIO_NO_BROWSER=1`; the default-browser open path uses standard-library `webbrowser.open(url)` with the verified loopback URL.
