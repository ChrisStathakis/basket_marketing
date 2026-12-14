"""One-click local startup helper called by start_studio.bat.

Checks prerequisites and database readiness, reuses an already-running Studio
on the target loopback port, reports actionable errors (missing dependencies,
pending migrations, port conflicts), launches a detached loopback-only waitress
server, waits for a bounded health check and opens the correct Studio URL in the
default browser. Normal startup never reinstalls packages or changes data.
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STUDIO_DIR = ROOT / "studio"
RUNTIME_DIR = ROOT / "data" / "runtime"
SERVICE = "catch-stats-studio"


class StartError(RuntimeError):
    pass


def probe_health(port: int, timeout: float = 1.5) -> tuple[str, dict | None, str]:
    url = f"http://127.0.0.1:{port}/health/"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            raw = response.read().decode("utf-8", "replace")
            try:
                payload = json.loads(raw)
            except Exception:  # noqa: BLE001
                return "occupied", None, f"HTTP {response.status} non-JSON response"
            if isinstance(payload, dict) and payload.get("service") == SERVICE:
                return "studio", payload, ""
            return "occupied", payload if isinstance(payload, dict) else None, "port responds but is not Catch & Stats Studio"
    except urllib.error.HTTPError as exc:
        return "occupied", None, f"HTTP {exc.code}"
    except (urllib.error.URLError, TimeoutError, ConnectionError, socket.timeout) as exc:
        return "free", None, str(exc)


def port_accepts_connections(port: int, timeout: float = 0.5) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except OSError:
        return False


def check_prerequisites() -> None:
    missing = []
    if not (ROOT / "studio" / "manage.py").exists():
        missing.append("studio/manage.py")
    if not (ROOT / "tools" / "serve_studio.py").exists():
        missing.append("tools/serve_studio.py")
    index = ROOT / "studio" / "static" / "studio" / "index.html"
    if not index.exists() or index.stat().st_size == 0:
        missing.append("studio/static/studio/index.html (frontend build)")
    assets = index.parent / "assets"
    if not assets.exists() or not any(p.name.startswith("app.") for p in assets.glob("*")):
        missing.append("studio/static/studio/assets/app.* (frontend build)")
    if missing:
        raise StartError(
            "Studio installation is incomplete: missing " + ", ".join(missing) + ". "
            "Run install_studio.bat first (no packages are installed during normal startup)."
        )
    try:
        import django  # noqa: F401
        import waitress  # noqa: F401
        import playwright  # noqa: F401
    except Exception as exc:  # noqa: BLE001
        raise StartError(
            f"Python dependencies are missing or broken in the isolated environment ({exc}). "
            "Run install_studio.bat to restore pinned dependencies."
        ) from exc


def check_database_and_migrations() -> None:
    if not (ROOT / ".venv").exists():
        raise StartError("Python virtual environment .venv is missing. Run install_studio.bat first.")
    db_path = ROOT / "studio" / "db.sqlite3"
    if not db_path.exists() or db_path.stat().st_size == 0:
        raise StartError(
            "Database is not initialized (studio/db.sqlite3 is missing). "
            "Run install_studio.bat to create/backup and migrate the local database; existing data is not deleted."
        )
    os.environ["DJANGO_SETTINGS_MODULE"] = "studio.settings"
    if str(STUDIO_DIR) not in sys.path:
        sys.path.insert(0, str(STUDIO_DIR))
    try:
        import django
        django.setup()
        from django.db import connection
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()
        from django.db.migrations.executor import MigrationExecutor
        executor = MigrationExecutor(connection)
        pending = executor.migration_plan(executor.loader.graph.leaf_nodes())
    except Exception as exc:  # noqa: BLE001
        raise StartError(
            f"Database readiness check failed: {exc}. "
            "Run install_studio.bat to create a safe backup and apply migrations; your existing data is not deleted."
        ) from exc
    if pending:
        names = ", ".join(f"{migration.app_label}.{migration.name}" for migration, _backwards in pending[:5])
        raise StartError(
            f"Database has {len(pending)} pending migration(s) ({names}). "
            "Run install_studio.bat to apply a safe backup + migration before starting Studio."
        )


def open_browser(url: str, no_browser: bool) -> bool:
    if no_browser or os.environ.get("STUDIO_NO_BROWSER", "").strip() in ("1", "true", "yes"):
        print(f"[browser] Skipped opening browser (test/non-interactive mode). Open manually: {url}")
        return False
    try:
        opened = webbrowser.open(url)
        if opened:
            print(f"[browser] Opened default browser: {url}")
        else:
            print(f"[browser] Could not confirm default browser launch. Open manually: {url}")
        return bool(opened)
    except Exception as exc:  # noqa: BLE001
        print(f"[browser] Could not open default browser ({exc}). Open manually: {url}")
        return False


def parse_port(argv: list[str] | None = None) -> tuple[int, bool, int, bool]:
    parser = argparse.ArgumentParser(description="Start Catch & Stats Studio locally on loopback.")
    parser.add_argument("port", nargs="?", type=int, default=None, help="Loopback port (default 8000 or STUDIO_PORT).")
    parser.add_argument("--port", dest="port_flag", type=int, default=None, help="Loopback port.")
    parser.add_argument("--no-browser", action="store_true", help="Do not open the default browser.")
    parser.add_argument("--wait", type=int, default=35, help="Bounded health-check wait in seconds.")
    args = parser.parse_args(argv)
    raw = args.port_flag if args.port_flag is not None else (args.port if args.port is not None else os.environ.get("STUDIO_PORT", "8000"))
    try:
        port = int(raw)
    except (TypeError, ValueError) as exc:
        raise StartError("Port must be an integer between 1 and 65535.") from exc
    if not (1 <= port <= 65535):
        raise StartError("Port must be between 1 and 65535.")
    return port, args.no_browser, max(3, int(args.wait)), args.no_browser


def main(argv: list[str] | None = None) -> int:
    port, no_browser, wait_seconds, _ = parse_port(argv)
    url = f"http://127.0.0.1:{port}/"
    print("=" * 72)
    print("Catch & Stats Studio - local start")
    print(f"Workspace: {ROOT}")
    print("=" * 72)
    check_prerequisites()
    check_database_and_migrations()

    # Already-running Studio on the target port: reuse it, do not start a duplicate.
    state, payload, detail = probe_health(port)
    if state == "studio":
        ready = bool(payload.get("ready")) if payload else False
        db = (payload or {}).get("database") or {}
        if payload and payload.get("ok") and db.get("ok") and not db.get("pending_migrations"):
            print(f"[already-running] Catch & Stats Studio is already running and ready at {url}")
            print(f"[already-running] Snapshot: {(payload.get('snapshot') or {}).get('id') or 'none'} | database OK | migrations pending: {db.get('pending_migrations')}")
            open_browser(url, no_browser)
            return 0
        raise StartError(
            f"A Catch & Stats Studio process is listening at {url} but is not ready (database ok={db.get('ok')}, pending migrations={db.get('pending_migrations')}). "
            "Stop it or run install_studio.bat to repair the database, then retry."
        )
    if state == "occupied" or port_accepts_connections(port):
        raise StartError(
            f"Port {port} is already in use by another application ({detail or 'listener detected'}). "
            f"Close that application or run start_studio.bat with another loopback port, for example: start_studio.bat {port + 1}"
        )

    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    log_path = RUNTIME_DIR / f"studio_{port}.log"
    info_path = RUNTIME_DIR / f"studio_{port}.json"
    log_handle = open(log_path, "w", encoding="utf-8", errors="replace")
    command = [sys.executable, str(ROOT / "tools" / "serve_studio.py"), "--port", str(port), "--host", "127.0.0.1"]
    env = os.environ.copy()
    env["STUDIO_PORT"] = str(port)
    env["PYTHONUNBUFFERED"] = "1"
    creationflags = 0
    if os.name == "nt":
        creationflags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    print(f"[start] Launching loopback-only server on 127.0.0.1:{port} ...")
    proc = subprocess.Popen(
        command,
        cwd=str(ROOT),
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=log_handle,
        stderr=subprocess.STDOUT,
        creationflags=creationflags,
        close_fds=True,
    )
    started_at = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    info_path.write_text(json.dumps({
        "pid": proc.pid,
        "port": port,
        "url": url,
        "started_at": started_at,
        "log": str(log_path),
        "command": command,
    }, indent=2), encoding="utf-8")
    deadline = time.time() + wait_seconds
    healthy = False
    last_detail = ""
    while time.time() < deadline:
        if proc.poll() is not None:
            last_detail = f"server process exited with code {proc.returncode}"
            break
        state, payload, detail = probe_health(port, timeout=1.0)
        if state == "studio" and payload and payload.get("ok"):
            db = payload.get("database") or {}
            if db.get("ok") and not db.get("pending_migrations"):
                healthy = True
                break
            last_detail = f"database not ready: {db}"
        elif state == "occupied":
            last_detail = detail or "port became occupied"
        time.sleep(0.25)
    log_handle.close()
    if not healthy:
        try:
            if proc.poll() is None:
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
                else:
                    proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
        except Exception:  # noqa: BLE001
            pass
        tail = ""
        try:
            tail = "\n".join(log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-12:])
        except OSError:
            pass
        raise StartError(
            f"Studio did not pass the bounded health check within {wait_seconds}s on {url}"
            + (f" ({last_detail})" if last_detail else "")
            + f". Details: {log_path}" + (f"\n--- log tail ---\n{tail}" if tail else "")
        )
    try:
        info = json.loads(info_path.read_text(encoding="utf-8"))
        info["healthy_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        info["url"] = url
        info_path.write_text(json.dumps(info, indent=2), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    payload = probe_health(port, timeout=1.0)[1] or {}
    snap = payload.get("snapshot") or {}
    print(f"[ready] Studio is ready at {url}")
    print(f"[ready] PID {proc.pid} | log: {log_path}")
    if not snap:
        print("[notice] No validated snapshot is present in this workspace. Open Data Manager -> Sync data to fetch the public snapshot before creating content.")
    else:
        print(f"[ready] Snapshot #{snap.get('id')} | {snap.get('season') or 'season'} | data date ready")
    open_browser(url, no_browser)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except StartError as exc:
        print(f"\n[ERROR] {exc}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n[ERROR] Startup cancelled.", file=sys.stderr)
        sys.exit(130)
