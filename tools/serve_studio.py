"""Loopback-only local waitress server for Catch & Stats Studio."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNTIME_DIR = ROOT / "data" / "runtime"


def _record_runtime(port: int, updates: dict) -> None:
    try:
        RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
        path = RUNTIME_DIR / f"studio_{port}.json"
        existing = {}
        if path.exists():
            try:
                existing = json.loads(path.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                existing = {}
        existing.update(updates)
        existing["port"] = port
        existing["url"] = f"http://127.0.0.1:{port}/"
        path.write_text(json.dumps(existing, indent=2), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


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
    import waitress
    app = get_wsgi_application()
    _record_runtime(args.port, {
        "server_pid": os.getpid(),
        "state": "running",
        "started_at": __import__("time").strftime("%Y-%m-%dT%H:%M:%S%z"),
        "host": "127.0.0.1",
    })
    print(f"Catch & Stats Studio listening on http://127.0.0.1:{args.port}/", flush=True)
    try:
        waitress.serve(
            app,
            host="127.0.0.1",
            port=args.port,
            threads=8,
            ident="CatchStatsStudio",
        )
    except OSError as exc:
        _record_runtime(args.port, {"state": "failed", "error": str(exc)})
        print(f"[ERROR] Could not bind http://127.0.0.1:{args.port}/: {exc}", file=sys.stderr, flush=True)
        return 1
    finally:
        _record_runtime(args.port, {"state": "stopped"})
    return 0


if __name__ == "__main__":
    sys.exit(main())
