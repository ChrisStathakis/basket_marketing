"""M9.10 release QA tests: launcher dependency/port/shutdown helpers, release
packaging manifest/checksum/exclusions and health PID metadata.

These tests do not launch real servers, download packages, touch the real
workspace data tree or run real generation/export jobs.
"""
from __future__ import annotations

import hashlib
import importlib.util
import io
import json
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"


def _load_tool(name: str):
    if str(TOOLS) not in sys.path:
        sys.path.insert(0, str(TOOLS))
    spec = importlib.util.spec_from_file_location(f"m910_{name}", TOOLS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


def test_ffmpeg_dependency_check_includes_libx264_and_actionable_errors(monkeypatch):
    checks = _load_tool("runtime_checks")
    info = checks.check_ffmpeg()
    assert info["ok"] is True and info["libx264"] is True
    assert info["ffmpeg"].lower().endswith("ffmpeg.exe") or "ffmpeg" in Path(info["ffmpeg"]).name.lower()
    assert info["ffprobe"].lower().endswith("ffprobe.exe") or "ffprobe" in Path(info["ffprobe"]).name.lower()

    monkeypatch.setenv("M9_FFMPEG", str(Path("Z:/definitely-missing/ffmpeg.exe")))
    with pytest.raises(checks.DependencyError) as exc:
        checks.check_ffmpeg()
    assert "M9_FFMPEG" in str(exc.value)

    monkeypatch.delenv("M9_FFMPEG", raising=False)
    monkeypatch.setattr(checks, "_has_libx264", lambda _binary: False)
    with pytest.raises(checks.DependencyError) as exc2:
        checks.check_ffmpeg()
    assert "libx264" in str(exc2.value)


def test_start_port_fallback_never_touches_other_apps(monkeypatch):
    start = _load_tool("start_studio")
    monkeypatch.setattr(start, "_runtime_entries", lambda: [])
    monkeypatch.setattr(start, "probe_health", lambda port, timeout=1.5: (
        ("occupied", None, "HTTP 200 non-JSON response") if port == 8000 else ("free", None, "connection refused")
    ))
    monkeypatch.setattr(start, "port_accepts_connections", lambda port, timeout=0.5: port == 8000)
    monkeypatch.setattr(start, "port_is_available", lambda port: port != 8000)
    port, mode, payload, detail = start.find_port_or_reuse(8000, strict_port=False, max_tries=5)
    assert (port, mode, payload) == (8001, "start", None)
    assert "non-JSON" in detail

    with pytest.raises(start.StartError) as exc:
        start.find_port_or_reuse(8000, strict_port=True, max_tries=5)
    assert "already in use by another application" in str(exc.value)
    assert "start_studio.bat 8001" in str(exc.value)


def test_start_reuses_running_studio_and_verifies_recorded_pid(monkeypatch):
    start = _load_tool("start_studio")
    ready_payload = {
        "ok": True, "service": "catch-stats-studio", "pid": 4242,
        "ready": True, "database": {"ok": True, "pending_migrations": 0}, "snapshot": {"id": 5},
    }
    entry = {"port": 8001, "pid": 4242, "server_pid": 4242, "url": "http://127.0.0.1:8001/"}
    monkeypatch.setattr(start, "_runtime_entries", lambda: [entry])
    monkeypatch.setattr(start, "probe_health", lambda port, timeout=1.5: (
        ("free", None, "refused") if port == 8000 else ("studio", ready_payload, "")
    ))
    monkeypatch.setattr(start, "port_accepts_connections", lambda port, timeout=0.5: False)
    monkeypatch.setattr(start, "port_is_available", lambda port: True)
    port, mode, payload, _ = start.find_port_or_reuse(8000, strict_port=False, max_tries=5)
    assert port == 8001 and mode == "reuse" and payload["pid"] == 4242

    # A stale runtime entry whose PID does not match live health must not be reused or killed.
    stale = {"port": 8001, "pid": 1111, "server_pid": 1111}
    monkeypatch.setattr(start, "_runtime_entries", lambda: [stale])
    monkeypatch.setattr(start, "probe_health", lambda port, timeout=1.5: (
        ("free", None, "refused") if port == 8000 else ("studio", ready_payload, "")
    ))
    port2, mode2, payload2, _ = start.find_port_or_reuse(8000, strict_port=False, max_tries=5)
    assert port2 == 8000 and mode2 == "start" and payload2 is None


def test_serve_shutdown_middleware_requires_token_and_sets_event():
    import threading

    serve = _load_tool("serve_studio")
    stop_event = threading.Event()

    def app(environ, start_response):
        start_response("200 OK", [("Content-Type", "text/plain")])
        return [b"app"]

    wrapped = serve.ShutdownMiddleware(app, "secret-token", stop_event)

    def call(method, token=None):
        statuses = []
        environ = {"PATH_INFO": "/__studio_shutdown__", "REQUEST_METHOD": method}
        if token is not None:
            environ["HTTP_X_STUDIO_STOP_TOKEN"] = token
        body = b"".join(wrapped(environ, lambda status, headers: statuses.append((status, headers))))
        return statuses[0][0], body, stop_event.is_set()

    status, body, stopped = call("GET", "secret-token")
    assert status.startswith("405") and not stopped
    status, body, stopped = call("POST", "wrong")
    assert status.startswith("403") and not stopped
    status, body, stopped = call("POST", "secret-token")
    assert status.startswith("202") and stopped and b"stopping" in body
    assert wrapped({"PATH_INFO": "/", "REQUEST_METHOD": "GET"}, lambda s, h: None) == [b"app"]


def test_stop_refuses_pid_mismatch_and_stops_only_verified_studio(monkeypatch, tmp_path):
    stop = _load_tool("stop_studio")
    calls = {"terminate": 0, "force": 0, "graceful": 0}
    monkeypatch.setattr(stop, "pid_alive", lambda pid: int(pid) == 4242)
    monkeypatch.setattr(stop, "probe_health", lambda port, timeout=1.5: (
        "studio", {"ok": True, "service": "catch-stats-studio", "pid": 4242}, ""
    ))
    monkeypatch.setattr(stop, "_terminate_verified_pid", lambda pid: calls.__setitem__("terminate", calls["terminate"] + 1))
    monkeypatch.setattr(stop, "_force_kill_pid", lambda pid: calls.__setitem__("force", calls["force"] + 1))
    monkeypatch.setattr(stop, "_wait_stopped", lambda port, pid, timeout: True)
    monkeypatch.setattr(stop, "_request_graceful_stop", lambda port, token, timeout=3.0: (calls.__setitem__("graceful", calls["graceful"] + 1) or True, "HTTP 202"))

    with pytest.raises(stop.StopError) as exc:
        stop.stop_verified(8001, {"port": 8001, "pid": 9999, "server_pid": 9999, "stop_token": "t"}, tmp_path / "runtime.json", 2)
    assert "does not match" in str(exc.value)
    assert calls == {"terminate": 0, "force": 0, "graceful": 0}

    message = stop.stop_verified(8001, {"port": 8001, "pid": 4242, "server_pid": 4242, "stop_token": "t"}, tmp_path / "runtime.json", 2)
    assert "graceful" in message and calls == {"terminate": 0, "force": 0, "graceful": 1}
    data = json.loads((tmp_path / "runtime.json").read_text(encoding="utf-8"))
    assert data["state"] == "stopped"


def test_release_package_manifest_checksum_and_exclusions(tmp_path):
    pkg = _load_tool("package_release")
    out_dir = tmp_path / "release"
    name = "CatchStatsStudio_M9.10_Test"
    assert pkg.main(["--name", name, "--out-dir", str(out_dir)]) == 0
    zip_path = out_dir / f"{name}.zip"
    sha_path = out_dir / f"{name}.zip.sha256"
    manifest_path = out_dir / f"{name}.manifest.json"
    assert zip_path.is_file() and sha_path.is_file() and manifest_path.is_file()
    digest = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    assert sha_path.read_text(encoding="utf-8").strip() == f"{digest}  {zip_path.name}"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["package"]["sha256"] == digest and manifest["package"]["bytes"] == zip_path.stat().st_size
    files = {entry["path"]: entry for entry in manifest["files"]}
    for required in [
        "install_studio.bat", "start_studio.bat", "stop_studio.bat", "tools/start_studio.py",
        "tools/stop_studio.py", "tools/runtime_checks.py", "tools/package_release.py",
        "docs/INSTALLATION.md", "docs/BACKUP_RESTORE.md", "studio/static/studio/index.html",
        "studio/static/studio/assets/app.js", "studio/tests/fixtures/m4_bundle.json.gz",
        "data/assets/branding/logo.png",
    ]:
        assert required in files, required
    forbidden_fragments = (
        "local_settings.py", ".env", ".sqlite3", "data/exports/", "data/runtime/",
        "data/snapshots/", "data/history/", "data/audio/", "node_modules/", ".venv/",
        "__pycache__", ".pytest_cache", "archive/", "release/", "docs/M9.10_REVIEW.md",
        "docs/IMPLEMENTATION_PROGRESS.md",
    )
    assert not [path for path in files if any(fragment in path for fragment in forbidden_fragments)]
    with zipfile.ZipFile(zip_path, "r") as archive:
        names = set(archive.namelist())
        assert f"{name}/RELEASE_MANIFEST.json" in names
        assert len(names) == len(files) + 1
        for path, entry in files.items():
            data = archive.read(f"{name}/{path}")
            assert len(data) == entry["size"]
            assert hashlib.sha256(data).hexdigest() == entry["sha256"]
        inside = json.loads(archive.read(f"{name}/RELEASE_MANIFEST.json"))
        assert {e["path"] for e in inside["files"]} == set(files)


@pytest.mark.django_db
def test_health_exposes_pid_for_safe_launcher_stop(client):
    import os
    response = client.get("/health/")
    assert response.status_code == 200
    payload = response.json()
    assert payload["service"] == "catch-stats-studio"
    assert payload["pid"] == os.getpid()
