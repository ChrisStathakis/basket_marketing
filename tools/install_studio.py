"""Reproducible Windows installer helper called by install_studio.bat.

Creates/uses the isolated .venv, installs pinned Python and Node dependencies,
builds the frontend, installs Chromium for Playwright, backs up the existing
SQLite database with SQLite's online backup API, then applies migrations and
checks readiness. It never deletes user data or exports and does not publish or
contact any external backend except the package/browser registries required by
pip, npm and Playwright.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

from runtime_checks import DependencyError, check_ffmpeg

ROOT = Path(__file__).resolve().parent.parent
VENV_PY = ROOT / ".venv" / "Scripts" / "python.exe"
VENV_PY_POSIX = ROOT / ".venv" / "bin" / "python"
DB_PATH = ROOT / "studio" / "db.sqlite3"
BACKUP_DIR = ROOT / "data" / "backups"


class InstallError(RuntimeError):
    pass


def venv_python() -> Path:
    if VENV_PY.exists():
        return VENV_PY
    if VENV_PY_POSIX.exists():
        return VENV_PY_POSIX
    return Path(sys.executable)


def run(cmd: list[str], *, cwd: Path | None = None, timeout: int | None = None, env: dict | None = None, capture: bool = False, label: str = "") -> subprocess.CompletedProcess:
    clean_cmd = [str(part) for part in cmd]
    display = " ".join(clean_cmd)
    if label:
        print(f"\n[{label}]")
    print(f"> {display}", flush=True)
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    try:
        if capture:
            proc = subprocess.run(
                clean_cmd, cwd=str(cwd or ROOT), env=merged_env, timeout=timeout,
                capture_output=True, text=True, encoding="utf-8", errors="replace",
            )
        else:
            proc = subprocess.run(clean_cmd, cwd=str(cwd or ROOT), env=merged_env, timeout=timeout)
    except FileNotFoundError as exc:
        raise InstallError(f"Required command not found: {clean_cmd[0]} ({exc})") from exc
    except subprocess.TimeoutExpired as exc:
        raise InstallError(f"Command timed out after {timeout}s: {display}") from exc
    if proc.returncode != 0:
        detail = ""
        if capture:
            detail = ((proc.stderr or "") + "\n" + (proc.stdout or "")).strip()[-1200:]
        message = f"Command failed with exit code {proc.returncode}: {display}"
        if detail:
            message += f"\n{detail}"
        raise InstallError(message)
    return proc


def backup_database() -> Path | None:
    if not DB_PATH.exists() or DB_PATH.stat().st_size == 0:
        print("[backup] No existing studio/db.sqlite3 found; nothing to back up yet.")
        return None
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    target = BACKUP_DIR / f"studio_db_{stamp}.sqlite3"
    suffix = 2
    while target.exists():
        target = BACKUP_DIR / f"studio_db_{stamp}_{suffix}.sqlite3"
        suffix += 1
    try:
        source = sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True, timeout=10)
        dest = sqlite3.connect(str(target))
        with dest:
            source.backup(dest)
        dest.execute("PRAGMA integrity_check").fetchone()
        dest.close()
        source.close()
    except Exception as exc:  # noqa: BLE001
        if target.exists():
            try:
                target.unlink()
            except OSError:
                pass
        raise InstallError(
            f"Could not create a safe SQLite backup of {DB_PATH}: {exc}. "
            "Migration was NOT run. Check that the database file is accessible and not corrupted, then retry install_studio.bat."
        ) from exc
    if not target.exists() or target.stat().st_size == 0:
        raise InstallError("Database backup file was not created; migration was NOT run.")
    print(f"[backup] Safe SQLite backup created: {target}")
    return target


def check_frontend_assets() -> dict:
    index = ROOT / "studio" / "static" / "studio" / "index.html"
    assets_dir = index.parent / "assets"
    assets = sorted(p.name for p in assets_dir.glob("app.*")) if assets_dir.exists() else []
    if not index.exists() or index.stat().st_size == 0 or not any(name.endswith(".js") for name in assets) or not any(name.endswith(".css") for name in assets):
        raise InstallError(
            "Frontend production assets are missing after build. "
            "Run (in studio/frontend): npm.cmd ci && npm.cmd run build. If the error persists, check the npm output above."
        )
    return {"index": str(index), "assets": assets, "bytes": index.stat().st_size}


def verify_playwright_browser(py: Path) -> None:
    code = (
        "from playwright.sync_api import sync_playwright\n"
        "with sync_playwright() as pw:\n"
        "    browser = pw.chromium.launch(headless=True)\n"
        "    page = browser.new_page()\n"
        "    page.set_content('<h1>Catch &amp; Stats Studio</h1>')\n"
        "    assert 'Catch' in page.inner_text('h1')\n"
        "    browser.close()\n"
        "print('Chromium OK')\n"
    )
    run([str(py), "-c", code], timeout=120, label="Verify Chromium/Playwright")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Install/repair Catch & Stats Studio dependencies safely.")
    parser.add_argument("--skip-pip", action="store_true", help="Skip Python dependency installation (diagnostics only).")
    parser.add_argument("--skip-npm", action="store_true", help="Skip npm ci/build (diagnostics only).")
    args = parser.parse_args(argv)
    print("=" * 72)
    print("Catch & Stats Studio - Windows installer")
    print(f"Workspace: {ROOT}")
    print("=" * 72)
    if not (ROOT / "studio" / "manage.py").exists() or not (ROOT / "requirements.txt").exists():
        raise InstallError("This script must run from the Studio workspace root (studio/manage.py not found).")
    py = venv_python()
    if not py.exists():
        raise InstallError("Isolated Python environment .venv is missing. Run install_studio.bat from the workspace root.")
    env_py = os.environ.get("STUDIO_VENV_PYTHON")
    if env_py:
        py = Path(env_py)
    print(f"Python environment: {py}")
    version = run([str(py), "-c", "import sys; print(sys.version.split()[0] if sys.version_info >= (3, 11) else (_ for _ in ()).throw(SystemExit('Python 3.11+ required')))"], capture=True, timeout=30, label="Check Python").stdout.strip()
    print(f"Python version: {version}")
    ffmpeg_info = check_ffmpeg()
    print(
        f"[dependencies] FFmpeg {ffmpeg_info['ffmpeg_version']} (libx264) at {ffmpeg_info['ffmpeg']} | "
        f"ffprobe {ffmpeg_info['ffprobe_version']} at {ffmpeg_info['ffprobe']}"
    )

    if not args.skip_pip:
        run([str(py), "-m", "pip", "install", "--disable-pip-version-check", "--no-input", "--requirement", "requirements.txt"], timeout=1200, label="Install pinned Python dependencies (requirements.txt)")
        run([str(py), "-m", "pip", "check"], timeout=120, label="Python dependency consistency check")

    if not args.skip_npm:
        npm = shutil.which("npm.cmd") or shutil.which("npm")
        node = shutil.which("node") or shutil.which("node.exe")
        if not npm or not node:
            raise InstallError(
                "Node.js and npm are required to build the frontend but were not found on PATH. "
                "Install Node.js 20+ (including npm), reopen the terminal and rerun install_studio.bat."
            )
        frontend = ROOT / "studio" / "frontend"
        if not (frontend / "package-lock.json").exists():
            raise InstallError("studio/frontend/package-lock.json is missing; reproducible npm ci cannot run.")
        run([npm, "ci", "--no-audit", "--no-fund"], cwd=frontend, timeout=900, label="Install pinned frontend dependencies (npm ci)")
        run([npm, "run", "typecheck"], cwd=frontend, timeout=300, label="Frontend TypeScript check")
        run([npm, "run", "build"], cwd=frontend, timeout=600, label="Build frontend production assets")
    assets = check_frontend_assets()
    print(f"[frontend] Production assets ready: {', '.join(assets['assets'])}")

    run([str(py), "-m", "playwright", "install", "chromium"], timeout=900, label="Install/verify Playwright Chromium")
    verify_playwright_browser(py)

    backup = backup_database()
    run([str(py), "studio/manage.py", "migrate", "--noinput"], timeout=300, label="Apply safe database migrations")
    run([str(py), "studio/manage.py", "check"], timeout=120, label="Django system check")
    run([str(py), "studio/manage.py", "migrate", "--check"], timeout=120, label="Verify no pending migrations")
    summary = {
        "ok": True,
        "installed_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "workspace": str(ROOT),
        "python": str(py),
        "python_version": version,
        "ffmpeg": ffmpeg_info,
        "backup": str(backup) if backup else None,
        "frontend_assets": assets,
        "next_step": "Run start_studio.bat (it reuses the running Studio or chooses the next free loopback port if the preferred port is occupied).",
        "data_note": "For a fresh workspace, open Data Manager -> Sync data to fetch the public snapshot. Historical ideas require: python studio/manage.py sync_history. Exact player game logs require: python studio/manage.py sync_game_logs. Existing data, snapshots, projects and exports were not deleted.",
    }
    runtime_dir = ROOT / "data" / "runtime"
    runtime_dir.mkdir(parents=True, exist_ok=True)
    (runtime_dir / "last_install.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print("\n" + "=" * 72)
    print("Installation complete.")
    print(f"Start Studio: {ROOT / 'start_studio.bat'}")
    if backup:
        print(f"Database backup: {backup}")
    print(summary["data_note"])
    print("=" * 72)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except InstallError as exc:
        print(f"\n[ERROR] {exc}", file=sys.stderr)
        sys.exit(1)
    except DependencyError as exc:
        print(f"\n[ERROR] {exc}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n[ERROR] Installation cancelled.", file=sys.stderr)
        sys.exit(130)
