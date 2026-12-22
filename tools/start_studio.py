"""One-click local startup helper called by start_studio.bat.

Checks prerequisites (including FFmpeg/ffprobe with libx264), database
readiness and loopback-only runtime settings, reuses an already-running Studio
for this workspace, automatically falls back to the next free loopback port
when the preferred port is occupied by another application (without touching
that application), launches a detached loopback-only waitress server, waits
for a bounded health check and opens the correct Studio URL in the default
browser. Normal startup never reinstalls packages or changes data.
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

from runtime_checks import DependencyError, check_ffmpeg

ROOT = Path(__file__).resolve().parent.parent
STUDIO_DIR = ROOT / "studio"
RUNTIME_DIR = ROOT / "data" / "runtime"
SERVICE = "catch-stats-studio"
DEFAULT_MAX_PORT_TRIES = 25


class StartError(RuntimeError):
    pass


def _can_bind_loopback(port: int) -> bool:
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind(("127.0.0.1", port))
        return True
    except OSError:
        return False
    finally:
        sock.close()


def probe_health(port: int, timeout: float = 1.5) -> tuple[str, dict | None, str]:
    # A successful exclusive loopback bind means nothing is listening on this
    # port. This avoids relying on connect-refused timing (some Windows setups
    # silently drop connects to closed loopback ports until timeout).
    if _can_bind_loopback(port):
        return "free", None, "port is free"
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
    except urllib.error.URLError as exc:
        return "occupied", None, f"non-Studio listener or connection error: {exc.reason}"
    except (TimeoutError, socket.timeout):
        return "occupied", None, "port is in use by a listener that did not answer HTTP"
    except (ConnectionError, OSError) as exc:
        return "occupied", None, f"connection error: {exc}"


def port_accepts_connections(port: int, timeout: float = 0.5) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except OSError:
        return False


def port_is_available(port: int) -> bool:
    """Return True only when nothing is bound to this loopback port."""
    return _can_bind_loopback(port)


def check_prerequisites() -> dict:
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
    try:
        ffmpeg_info = check_ffmpeg()
    except DependencyError as exc:
        raise StartError(str(exc)) from exc
    return ffmpeg_info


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


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Start Catch & Stats Studio locally on loopback.")
    parser.add_argument("port", nargs="?", type=int, default=None, help="Preferred loopback port (default 8000 or STUDIO_PORT).")
    parser.add_argument("--port", dest="port_flag", type=int, default=None, help="Preferred loopback port.")
    parser.add_argument("--no-browser", action="store_true", help="Do not open the default browser.")
    parser.add_argument("--wait", type=int, default=35, help="Bounded health-check wait in seconds.")
    parser.add_argument("--strict-port", action="store_true", help="Fail instead of falling back when the preferred port is occupied.")
    parser.add_argument("--max-port-tries", type=int, default=DEFAULT_MAX_PORT_TRIES, help="How many consecutive loopback ports to try.")
    args = parser.parse_args(argv)
    raw = args.port_flag if args.port_flag is not None else (args.port if args.port is not None else os.environ.get("STUDIO_PORT", "8000"))
    try:
        port = int(raw)
    except (TypeError, ValueError) as exc:
        raise StartError("Port must be an integer between 1 and 65535.") from exc
    if not (1 <= port <= 65535):
        raise StartError("Port must be between 1 and 65535.")
    args.preferred_port = port
    args.wait = max(3, int(args.wait))
    args.max_port_tries = max(1, min(int(args.max_port_tries), 200))
    args.strict_port = bool(args.strict_port or os.environ.get("STUDIO_STRICT_PORT", "").strip() in ("1", "true", "yes"))
    return args


def _runtime_entries() -> list[dict]:
    entries = []
    if not RUNTIME_DIR.exists():
        return entries
    for path in sorted(RUNTIME_DIR.glob("studio_*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        if not isinstance(data, dict):
            continue
        port = data.get("port")
        try:
            port = int(port)
        except (TypeError, ValueError):
            continue
        if 1 <= port <= 65535:
            entries.append({**data, "port": port})
    return entries


def _verified_live_studio(port: int, entry: dict | None = None) -> tuple[dict | None, str]:
    """Return a ready Studio health payload only when it matches recorded PID metadata."""
    state, payload, detail = probe_health(port)
    if state != "studio":
        return None, detail
    if not payload or not payload.get("ok"):
        return None, "Studio health check is not ok"
    db = payload.get("database") or {}
    if not db.get("ok") or db.get("pending_migrations"):
        raise StartError(
            f"A Catch & Stats Studio process is listening at http://127.0.0.1:{port}/ but is not ready "
            f"(database ok={db.get('ok')}, pending migrations={db.get('pending_migrations')}). "
            "Stop it (stop_studio.bat) or run install_studio.bat to repair the database, then retry."
        )
    if entry:
        recorded = entry.get("server_pid") or entry.get("pid")
        health_pid = payload.get("pid")
        if recorded and health_pid and int(recorded) != int(health_pid):
            return None, f"recorded PID {recorded} does not match health PID {health_pid}"
    return payload, ""


def find_running_studio(preferred_port: int) -> tuple[int, dict] | None:
    # First check the preferred port (including an older runtime entry not yet updated).
    state, payload, _ = probe_health(preferred_port)
    if state == "studio":
        if payload and payload.get("ok"):
            db = payload.get("database") or {}
            if db.get("ok") and not db.get("pending_migrations"):
                return preferred_port, payload
            raise StartError(
                f"A Catch & Stats Studio process is listening at http://127.0.0.1:{preferred_port}/ but is not ready "
                f"(database ok={db.get('ok')}, pending migrations={db.get('pending_migrations')}). "
                "Stop it (stop_studio.bat) or run install_studio.bat to repair the database, then retry."
            )
    # Check recorded runtime entries (for example a Studio started on a fallback port).
    for entry in _runtime_entries():
        port = int(entry["port"])
        try:
            payload, _detail = _verified_live_studio(port, entry)
        except StartError:
            raise
        if payload is not None:
            return port, payload
    return None


def find_port_or_reuse(preferred_port: int, *, strict_port: bool, max_tries: int) -> tuple[int, str, dict | None, str]:
    """Return (port, mode, payload, detail).

    mode is ``reuse`` when a ready Studio was found, or ``start`` when a free
    loopback port was found. Other applications are never signalled or stopped.
    """
    if strict_port:
        state, payload, detail = probe_health(preferred_port)
        occupied = state == "occupied" or not port_is_available(preferred_port)
        if state == "studio":
            if payload and payload.get("ok"):
                db = payload.get("database") or {}
                if db.get("ok") and not db.get("pending_migrations"):
                    return preferred_port, "reuse", payload, ""
            raise StartError(
                f"A Catch & Stats Studio process is listening at http://127.0.0.1:{preferred_port}/ but is not ready "
                f"(database ok={(payload or {}).get('database', {}).get('ok')}, pending migrations={(payload or {}).get('database', {}).get('pending_migrations')}). "
                "Stop it (stop_studio.bat) or run install_studio.bat to repair the database, then retry."
            )
        if occupied:
            raise StartError(
                f"Port {preferred_port} is already in use by another application ({detail or 'listener detected'}). "
                f"Close that application or run start_studio.bat with another loopback port, for example: start_studio.bat {preferred_port + 1}"
            )
    running = find_running_studio(preferred_port)
    if running is not None:
        return running[0], "reuse", running[1], ""
    last_detail = ""
    tried = 0
    for offset in range(max_tries):
        port = preferred_port + offset
        if port > 65535:
            break
        tried += 1
        state, payload, detail = probe_health(port)
        if state == "studio":
            if payload and payload.get("ok"):
                db = payload.get("database") or {}
                if db.get("ok") and not db.get("pending_migrations"):
                    return port, "reuse", payload, ""
            raise StartError(
                f"A Catch & Stats Studio process is listening at http://127.0.0.1:{port}/ but is not ready "
                f"(database ok={(payload or {}).get('database', {}).get('ok')}, pending migrations={(payload or {}).get('database', {}).get('pending_migrations')}). "
                "Stop it (stop_studio.bat) or run install_studio.bat to repair the database, then retry."
            )
        occupied = state == "occupied" or not port_is_available(port)
        if occupied:
            last_detail = detail or "listener detected"
            if offset == 0 and strict_port:
                raise StartError(
                    f"Port {port} is already in use by another application ({last_detail}). "
                    f"Close that application or run start_studio.bat with another loopback port, for example: start_studio.bat {port + 1}"
                )
            continue
        return port, "start", None, last_detail if offset else ""
    if tried == 0:
        raise StartError("No valid loopback port was available to try. Pass a port between 1 and 65535.")
    raise StartError(
        f"Could not find a free loopback port in {preferred_port}-{preferred_port + tried - 1}; all {tried} ports are in use by other applications "
        f"({last_detail or 'listeners detected'}). No other applications were touched. Close an application or pass a different port, e.g. start_studio.bat {preferred_port + tried}."
    )


def _write_runtime(path: Path, updates: dict) -> None:
    existing = {}
    if path.exists():
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(payload, dict):
                existing = payload
        except Exception:  # noqa: BLE001
            existing = {}
    existing.update(updates)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(existing, indent=2), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    preferred_port = args.preferred_port
    print("=" * 72)
    print("Catch & Stats Studio - local start")
    print(f"Workspace: {ROOT}")
    print("=" * 72)
    ffmpeg_info = check_prerequisites()
    print(
        f"[dependencies] FFmpeg {ffmpeg_info['ffmpeg_version']} (libx264) | "
        f"ffprobe {ffmpeg_info['ffprobe_version']} | Python {sys.version.split()[0]}"
    )
    check_database_and_migrations()

    port, mode, payload, occupied_detail = find_port_or_reuse(
        preferred_port, strict_port=args.strict_port, max_tries=args.max_port_tries,
    )
    url = f"http://127.0.0.1:{port}/"
    if mode == "reuse":
        snap = (payload or {}).get("snapshot") or {}
        db = (payload or {}).get("database") or {}
        print(f"[already-running] Catch & Stats Studio is already running and ready at {url}")
        print(f"[already-running] PID {(payload or {}).get('pid') or 'unknown'} | Snapshot: {snap.get('id') or 'none'} | database OK | migrations pending: {db.get('pending_migrations')}")
        if port != preferred_port:
            print(f"[port] Preferred port {preferred_port} was unavailable; reusing Studio on loopback port {port}.")
        open_browser(url, args.no_browser)
        return 0

    if port != preferred_port:
        print(
            f"[port] Preferred port {preferred_port} is in use by another application "
            f"({occupied_detail or 'listener detected'}). Using next free loopback port {port}; "
            "the other application was not touched."
        )

    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    log_path = RUNTIME_DIR / f"studio_{port}.log"
    info_path = RUNTIME_DIR / f"studio_{port}.json"
    stop_token = secrets.token_urlsafe(24)
    command = [sys.executable, str(ROOT / "tools" / "serve_studio.py"), "--port", str(port), "--host", "127.0.0.1"]
    started_at = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    initial_info = {
        "port": port,
        "preferred_port": preferred_port,
        "fallback_from": preferred_port if port != preferred_port else None,
        "url": url,
        "started_at": started_at,
        "log": str(log_path),
        "command": command,
        "host": "127.0.0.1",
        "stop_token": stop_token,
        "state": "starting",
        "ffmpeg": ffmpeg_info,
    }
    _write_runtime(info_path, initial_info)
    env = os.environ.copy()
    env["STUDIO_PORT"] = str(port)
    env["PYTHONUNBUFFERED"] = "1"
    creationflags = 0
    if os.name == "nt":
        creationflags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    log_handle = open(log_path, "w", encoding="utf-8", errors="replace")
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
    _write_runtime(info_path, {"pid": proc.pid, "server_pid": proc.pid})
    deadline = time.time() + args.wait
    healthy = False
    last_detail = ""
    while time.time() < deadline:
        if proc.poll() is not None:
            last_detail = f"server process exited with code {proc.returncode}"
            break
        state, health_payload, detail = probe_health(port, timeout=1.0)
        if state == "studio" and health_payload and health_payload.get("ok"):
            db = health_payload.get("database") or {}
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
        _write_runtime(info_path, {"state": "failed", "error": last_detail or "health check failed"})
        tail = ""
        try:
            tail = "\n".join(log_path.read_text(encoding="utf-8", errors="replace").splitlines()[-12:])
        except OSError:
            pass
        raise StartError(
            f"Studio did not pass the bounded health check within {args.wait}s on {url}"
            + (f" ({last_detail})" if last_detail else "")
            + f". Details: {log_path}" + (f"\n--- log tail ---\n{tail}" if tail else "")
        )
    _write_runtime(info_path, {
        "healthy_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "url": url,
        "state": "running",
    })
    payload = probe_health(port, timeout=1.0)[1] or {}
    snap = payload.get("snapshot") or {}
    print(f"[ready] Studio is ready at {url}")
    print(f"[ready] PID {payload.get('pid') or proc.pid} | log: {log_path}")
    if not snap:
        print("[notice] No validated snapshot is present in this workspace. Open Data Manager -> Sync data to fetch the public snapshot before creating content.")
    else:
        print(f"[ready] Snapshot #{snap.get('id')} | {snap.get('season') or 'season'} | data date ready")
    print("[stop] To stop safely later: stop_studio.bat (only this workspace's Studio is stopped).")
    open_browser(url, args.no_browser)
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
