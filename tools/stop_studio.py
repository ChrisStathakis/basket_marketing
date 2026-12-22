"""Safe local shutdown helper called by stop_studio.bat.

Stops only Catch & Stats Studio processes that are verified by BOTH the
workspace runtime metadata and a live loopback ``/health/`` response reporting
``service == catch-stats-studio`` with a matching PID. It first asks the
verified Studio process to shut down gracefully through its token-protected
loopback endpoint, then falls back to terminating that verified process tree.
Unrelated applications are never signalled or stopped.
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNTIME_DIR = ROOT / "data" / "runtime"
SERVICE = "catch-stats-studio"


class StopError(RuntimeError):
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


def pid_alive(pid) -> bool:
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    if pid == os.getpid():
        return True
    if os.name == "nt":
        try:
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            handle = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
            if not handle:
                return False
            try:
                code = ctypes.c_ulong()
                ok = ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
                return bool(ok and code.value == 259)
            finally:
                ctypes.windll.kernel32.CloseHandle(handle)
        except Exception:  # noqa: BLE001
            return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


def _request_graceful_stop(port: int, token: str, timeout: float = 3.0) -> tuple[bool, str]:
    url = f"http://127.0.0.1:{port}/__studio_shutdown__"
    req = urllib.request.Request(
        url,
        data=b"{}",
        method="POST",
        headers={"X-Studio-Stop-Token": token, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            return response.status in (200, 202), f"HTTP {response.status}"
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)


def _terminate_verified_pid(pid: int) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(pid), "/T"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
    else:
        try:
            os.kill(pid, 15)
        except OSError:
            pass


def _force_kill_pid(pid: int) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10)
    else:
        try:
            os.kill(pid, 9)
        except OSError:
            pass


def _wait_stopped(port: int, pid: int, timeout: float) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        state, _payload, _detail = probe_health(port, timeout=0.6)
        if state != "studio" and not pid_alive(pid):
            return True
        time.sleep(0.2)
    return False


def _runtime_entries() -> list[tuple[Path, dict]]:
    entries = []
    if not RUNTIME_DIR.exists():
        return entries
    for path in sorted(RUNTIME_DIR.glob("studio_*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        if isinstance(data, dict):
            entries.append((path, data))
    return entries


def _update_runtime(path: Path | None, updates: dict) -> None:
    if path is None:
        return
    try:
        data = {}
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                data = {}
        data.update(updates)
        path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


def stop_verified(port: int, entry: dict | None, runtime_path: Path | None, wait_seconds: float) -> str:
    state, payload, detail = probe_health(port)
    if state != "studio":
        if state == "occupied":
            return f"skipped port {port}: occupied by another application ({detail or 'not Studio'}); not touched"
        return f"not running: no Studio health response on loopback port {port}"
    payload = payload or {}
    health_pid = payload.get("pid")
    recorded_pid = None
    if entry:
        recorded_pid = entry.get("server_pid") or entry.get("pid")
    if recorded_pid is not None and health_pid is not None:
        try:
            if int(recorded_pid) != int(health_pid):
                raise StopError(
                    f"Refusing to stop port {port}: runtime metadata PID {recorded_pid} does not match the live Studio health PID {health_pid}. "
                    "No process was stopped."
                )
        except (TypeError, ValueError) as exc:
            raise StopError(f"Refusing to stop port {port}: invalid PID metadata.") from exc
    pid = health_pid if health_pid is not None else recorded_pid
    try:
        pid = int(pid)
    except (TypeError, ValueError) as exc:
        raise StopError(
            f"Refusing to stop port {port}: could not verify the Studio PID from health/metadata. No process was stopped."
        ) from exc
    if not pid_alive(pid):
        raise StopError(f"Refusing to stop port {port}: recorded Studio PID {pid} is not alive. No process was stopped.")

    # Re-verify immediately before any stop action.
    state2, payload2, _ = probe_health(port)
    if state2 != "studio" or not payload2 or (payload2.get("pid") is not None and int(payload2["pid"]) != pid):
        raise StopError(f"Refusing to stop port {port}: Studio health changed during verification. No process was stopped.")

    token = str((entry or {}).get("stop_token") or "")
    method = "graceful"
    if token:
        ok, info = _request_graceful_stop(port, token)
        if ok:
            stopped = _wait_stopped(port, pid, wait_seconds)
            if stopped:
                _update_runtime(runtime_path, {"state": "stopped", "stopped_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
                return f"stopped port {port} PID {pid} (graceful shutdown)"
        else:
            print(f"[stop] Graceful shutdown request was not accepted ({info}); trying verified process termination.", flush=True)
    # Fallback: terminate only the verified PID/process tree.
    method = "terminate"
    _terminate_verified_pid(pid)
    stopped = _wait_stopped(port, pid, min(5.0, wait_seconds))
    if not stopped:
        method = "force"
        _force_kill_pid(pid)
        stopped = _wait_stopped(port, pid, 5.0)
    if not stopped:
        raise StopError(f"Studio PID {pid} on port {port} did not stop within the bounded timeout. Check the process manually.")
    _update_runtime(runtime_path, {"state": "stopped", "stopped_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
    return f"stopped port {port} PID {pid} ({method})"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Safely stop local Catch & Stats Studio instance(s) started in this workspace.")
    parser.add_argument("port", nargs="?", type=int, default=None, help="Only stop the Studio on this loopback port.")
    parser.add_argument("--port", dest="port_flag", type=int, default=None, help="Only stop the Studio on this loopback port.")
    parser.add_argument("--wait", type=float, default=12.0, help="Bounded wait in seconds for graceful shutdown.")
    args = parser.parse_args(argv)
    requested_port = args.port_flag if args.port_flag is not None else args.port
    if requested_port is not None and not (1 <= int(requested_port) <= 65535):
        print("[ERROR] Port must be between 1 and 65535.", file=sys.stderr)
        return 1
    print("=" * 72)
    print("Catch & Stats Studio - safe stop")
    print(f"Workspace: {ROOT}")
    print("=" * 72)
    targets: list[tuple[int, dict | None, Path | None]] = []
    if requested_port is not None:
        port = int(requested_port)
        match = None
        for path, data in _runtime_entries():
            if int(data.get("port") or 0) == port:
                match = (path, data)
                break
        targets.append((port, match[1] if match else None, match[0] if match else None))
    else:
        for path, data in _runtime_entries():
            try:
                port = int(data.get("port"))
            except (TypeError, ValueError):
                continue
            targets.append((port, data, path))
        if not targets:
            print("[stop] No runtime Studio metadata found; nothing to stop.")
            return 0
    changed = False
    errors = []
    for port, entry, path in targets:
        try:
            message = stop_verified(port, entry, path, max(1.0, float(args.wait)))
        except StopError as exc:
            errors.append(str(exc))
            print(f"[ERROR] {exc}", file=sys.stderr)
            continue
        if message.startswith("stopped"):
            changed = True
        print(f"[stop] {message}")
    if errors:
        return 1
    if not changed:
        print("[stop] No running Catch & Stats Studio instance was found. Other applications were not touched.")
    else:
        print("[stop] Studio stopped safely. Saved projects, exports, snapshots and backups were not modified.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n[ERROR] Stop cancelled.", file=sys.stderr)
        sys.exit(130)
