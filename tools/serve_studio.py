"""Loopback-only local waitress server for Catch & Stats Studio.

Binds only to 127.0.0.1, records runtime metadata (PID, port, stop token) and
supports a token-protected local graceful shutdown request used by
``stop_studio.bat``. If the process is terminated abruptly, the M9.9 render
queue recovery still marks an interrupted active render failed on next start.
"""
from __future__ import annotations

import argparse
import hmac
import json
import os
import secrets
import signal
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNTIME_DIR = ROOT / "data" / "runtime"
SERVICE = "catch-stats-studio"


def _runtime_path(port: int) -> Path:
    return RUNTIME_DIR / f"studio_{port}.json"


def _read_runtime(port: int) -> dict:
    path = _runtime_path(port)
    if path.exists():
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(payload, dict):
                return payload
        except Exception:  # noqa: BLE001
            pass
    return {}


def _record_runtime(port: int, updates: dict) -> None:
    try:
        RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
        path = _runtime_path(port)
        existing = _read_runtime(port)
        existing.update(updates)
        existing["port"] = port
        existing["url"] = f"http://127.0.0.1:{port}/"
        path.write_text(json.dumps(existing, indent=2), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


class ShutdownMiddleware:
    """Token-protected loopback-only graceful stop endpoint."""

    def __init__(self, app, token: str, stop_event: threading.Event):
        self.app = app
        self.token = token
        self.stop_event = stop_event

    def __call__(self, environ, start_response):
        if environ.get("PATH_INFO") == "/__studio_shutdown__":
            if environ.get("REQUEST_METHOD", "").upper() != "POST":
                body = b'{"ok": false, "error": "POST required"}'
                start_response("405 Method Not Allowed", [
                    ("Content-Type", "application/json"),
                    ("Content-Length", str(len(body))),
                ])
                return [body]
            supplied = str(environ.get("HTTP_X_STUDIO_STOP_TOKEN") or "")
            if not self.token or not hmac.compare_digest(supplied, self.token):
                body = b'{"ok": false, "error": "forbidden"}'
                start_response("403 Forbidden", [
                    ("Content-Type", "application/json"),
                    ("Content-Length", str(len(body))),
                ])
                return [body]
            self.stop_event.set()
            body = json.dumps({"ok": True, "service": SERVICE, "stopping": True}).encode("utf-8")
            start_response("202 Accepted", [
                ("Content-Type", "application/json"),
                ("Content-Length", str(len(body))),
            ])
            return [body]
        return self.app(environ, start_response)


def main() -> int:
    parser = argparse.ArgumentParser(description="Serve Catch & Stats Studio on loopback only.")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()
    if args.host not in ("127.0.0.1", "localhost"):
        print("[ERROR] Studio only serves on loopback (127.0.0.1/localhost).", file=sys.stderr)
        return 2
    if not (1 <= args.port <= 65535):
        print("[ERROR] Port must be between 1 and 65535.", file=sys.stderr)
        return 2
    os.environ["DJANGO_SETTINGS_MODULE"] = "studio.settings"
    os.environ["STUDIO_PORT"] = str(args.port)
    studio_dir = ROOT / "studio"
    if str(studio_dir) not in sys.path:
        sys.path.insert(0, str(studio_dir))
    import django
    django.setup()
    from django.core.wsgi import get_wsgi_application
    import waitress.server

    runtime = _read_runtime(args.port)
    stop_token = str(runtime.get("stop_token") or "")
    if not stop_token:
        stop_token = secrets.token_urlsafe(24)
    app = get_wsgi_application()
    stop_event = threading.Event()
    wrapped_app = ShutdownMiddleware(app, stop_token, stop_event)

    def _handle_signal(signum, frame):  # noqa: ARG001
        stop_event.set()

    for sig_name in ("SIGINT", "SIGTERM", "SIGBREAK"):
        sig = getattr(signal, sig_name, None)
        if sig is not None:
            try:
                signal.signal(sig, _handle_signal)
            except Exception:  # noqa: BLE001
                pass

    try:
        server = waitress.server.create_server(
            wrapped_app,
            host="127.0.0.1",
            port=args.port,
            threads=8,
            ident="CatchStatsStudio",
        )
    except OSError as exc:
        _record_runtime(args.port, {"state": "failed", "error": str(exc)})
        print(f"[ERROR] Could not bind http://127.0.0.1:{args.port}/: {exc}", file=sys.stderr, flush=True)
        return 1

    _record_runtime(args.port, {
        "pid": os.getpid(),
        "server_pid": os.getpid(),
        "state": "running",
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "host": "127.0.0.1",
        "stop_token": stop_token,
    })

    def _watch_shutdown() -> None:
        while not stop_event.wait(0.25):
            pass
        # Give the accepted shutdown response time to flush and the channel to
        # finish, then close the listening socket so waitress' asyncore loop exits.
        time.sleep(0.5)
        try:
            server.close()
        except Exception:  # noqa: BLE001
            pass

    threading.Thread(target=_watch_shutdown, name="studio-shutdown-watch", daemon=True).start()
    print(f"Catch & Stats Studio listening on http://127.0.0.1:{args.port}/", flush=True)
    try:
        server.run()
    except KeyboardInterrupt:
        pass
    except Exception as exc:  # noqa: BLE001
        _record_runtime(args.port, {"state": "failed", "error": str(exc)})
        print(f"[ERROR] Studio server stopped unexpectedly: {exc}", file=sys.stderr, flush=True)
        return 1
    finally:
        _record_runtime(args.port, {
            "state": "stopped",
            "stopped_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        })
    return 0


if __name__ == "__main__":
    sys.exit(main())
