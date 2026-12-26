# basket_marketing

**Catch and Stats Studio** is a local-first EuroLeague basketball content production workspace for Catch & Stats. It turns validated season data, historical caches and game logs into editable post ideas, deterministic copy, charts, carousels, reels and story exports. It includes 90 canonical content ideas (60 Wednesday / 30 Sunday), a Video Studio and template library, Convert to Reel, a content calendar, an export center, and an explicit Data Manager for read-only live sync. Everything runs locally on Windows through one-click launchers; nothing is published or scheduled automatically.

## Fresh clone setup (Windows)

1. Clone the repository and open the project root.
2. **Optional database restore:** if a `database/database.zip` is provided, it contains `db.sqlite3`. Extract it to `studio/db.sqlite3` **before the first install**, and **only if `studio/db.sqlite3` does not already exist** (never overwrite an existing database). The optional database does **not** include an admin account, and external snapshot and media files are excluded.
3. Run `install_studio.bat` from the project root. It creates/uses the isolated `.venv`, installs pinned Python and frontend dependencies, builds the frontend, backs up any existing database, applies migrations and runs checks.
4. Run `start_studio.bat` and open the local URL it prints (default `http://127.0.0.1:8000/`). Use `stop_studio.bat` to stop the Studio.

Prerequisites: Windows, Python 3.11+ (3.12 recommended), Node.js/npm, FFmpeg/ffprobe with `libx264`, and Playwright Chromium. The launchers check these and report actionable errors.

## Without the optional database

A fresh clone starts with an empty database and no validated data snapshot. After installing, open **Data Manager** and use **Sync data**, or run the sync commands below from the project root to populate data under the gitignored `data/` directory:

```powershell
.\.venv\Scripts\python.exe studio\manage.py sync_data --json
.\.venv\Scripts\python.exe studio\manage.py sync_history
.\.venv\Scripts\python.exe studio\manage.py sync_game_logs
.\.venv\Scripts\python.exe studio\manage.py sync_idea_registry
```

If historical or game-log caches are absent, affected ideas show explicit missing-data blocks instead of estimates.

## Security and local files

- `studio/studio/local_settings.py`, `.env`, `studio/db.sqlite3`, `data/` runtime files, snapshots, media, caches and exports are local-only and gitignored.
- Django's `SECRET_KEY` can be overridden in `local_settings.py` or through the `DJANGO_SECRET_KEY` environment variable. Without either, Studio generates a unique random key on first run and persists it in the gitignored `data/runtime/` directory for that installation.
- No secrets, databases, generated media, external snapshots or runtime files are committed to Git.

## Development checks

```powershell
.\.venv\Scripts\python.exe studio\manage.py check
.\.venv\Scripts\python.exe -m pytest -q
cd studio\frontend
npm.cmd run typecheck
npm.cmd run build
```

## Documentation

- [docs/INSTALLATION.md](docs/INSTALLATION.md) — install, run, update, backup and troubleshooting
- [docs/USER_GUIDE.md](docs/USER_GUIDE.md) — Studio workflows
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) — runtime, services, data flow and routes
- [docs/API_REFERENCE.md](docs/API_REFERENCE.md) — external data sources and local Studio API
- [docs/BACKUP_RESTORE.md](docs/BACKUP_RESTORE.md) — backups and recovery
- [docs/KNOWN_LIMITATIONS.md](docs/KNOWN_LIMITATIONS.md) — constraints and residual limitations
