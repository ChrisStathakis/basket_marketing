"""Build a clean local release package for Catch & Stats Studio (M9.10).

The package is an explicit whitelist of source, operational docs, tests,
launchers, built frontend assets and the official branding logo. It excludes
secrets/local overrides, databases, runtime exports/media, snapshots/history,
caches, virtualenvs, node_modules, archives and private workspace data.

Outputs under ``release/`` by default:
  <name>.zip
  <name>.zip.sha256
  <name>.manifest.json

Run from the workspace root:
  .\\.venv\\Scripts\\python.exe tools\\package_release.py
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

INCLUDE_FILES = [
    ".gitignore",
    "README.md",
    "pytest.ini",
    "requirements.txt",
    "install_studio.bat",
    "start_studio.bat",
    "stop_studio.bat",
    "studio/manage.py",
    "data/assets/branding/logo.png",
    "data/assets/branding/logo.svg",
]

INCLUDE_DIRS = [
    "tools",
    "docs",
    "studio/analytics",
    "studio/content",
    "studio/exports",
    "studio/library",
    "studio/studio",
    "studio/templates",
    "studio/tests",
    "studio/frontend",
    "studio/static/studio",
]

# Operational docs only; milestone reviews/progress/test logs contain local
# workspace evidence paths and are intentionally not shipped in the package.
DOCS_INCLUDED = {
    "docs/INSTALLATION.md",
    "docs/BACKUP_RESTORE.md",
    "docs/USER_GUIDE.md",
    "docs/ARCHITECTURE.md",
    "docs/API_REFERENCE.md",
    "docs/AUDIO_GUIDE.md",
    "docs/CONTENT_LIBRARY.md",
    "docs/DESIGN_SYSTEM.md",
    "docs/TEMPLATE_GUIDE.md",
    "docs/VIDEO_TEMPLATE_LIBRARY.md",
    "docs/METRIC_DICTIONARY.md",
    "docs/KNOWN_LIMITATIONS.md",
}

DENY_PARTS = {
    ".git", ".venv", "node_modules", "__pycache__", ".pytest_cache", ".mypy_cache",
    ".ruff_cache", "release", "dist", "archive", "backups", "runtime",
    "local_settings.py", ".env",
}
DENY_SUFFIXES = (".pyc", ".pyo", ".sqlite3", ".sqlite3-wal", ".sqlite3-shm", ".sqlite3-journal", ".db", ".log", ".tsbuildinfo")
DENY_PREFIXES = (
    "data/exports/", "data/audio/", "data/snapshots/", "data/history/", "data/runtime/",
    "data/backups/", "data/teams/", "data/players/", "data/images/", "data/videos/",
    "data/carousels/", "data/reports/", "data/research/", "data/scripts/",
)
SECRET_PATTERNS = [
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"),
    re.compile(r"AKIA[0-9A-Z]{16}"),
]
PRIVATE_PATH_PATTERNS = [
    re.compile(r"C:[\\/]+Users[\\/]+lirag", re.I),
    re.compile(r"D:[\\/]+projects[\\/]+potential_projects[\\/]+videos", re.I),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _allowed(rel: str) -> bool:
    rel_posix = rel.replace("\\", "/")
    parts = rel_posix.split("/")
    if any(part in DENY_PARTS for part in parts):
        return False
    if rel_posix.endswith(DENY_SUFFIXES):
        return False
    if any(rel_posix.startswith(prefix) for prefix in DENY_PREFIXES):
        return False
    if rel_posix.startswith("docs/") and rel_posix not in DOCS_INCLUDED:
        return False
    if rel_posix.startswith("studio/frontend/") and "/src/" not in rel_posix and rel_posix not in {
        "studio/frontend/index.html", "studio/frontend/package.json",
        "studio/frontend/package-lock.json", "studio/frontend/tsconfig.json",
        "studio/frontend/vite.config.ts",
    }:
        return False
    if rel_posix.startswith("studio/static/studio/"):
        return True
    if rel_posix.startswith("studio/tests/"):
        return True
    if rel_posix.startswith("tools/"):
        return True
    if rel_posix in INCLUDE_FILES:
        return True
    if any(rel_posix.startswith(d + "/") for d in INCLUDE_DIRS):
        return True
    return False


def collect_files() -> list[Path]:
    files: list[Path] = []
    for rel in INCLUDE_FILES:
        p = ROOT / rel
        if p.is_file():
            files.append(p)
    for dirname in INCLUDE_DIRS:
        base = ROOT / dirname
        if not base.exists():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(ROOT).as_posix()
            if _allowed(rel):
                files.append(p)
    unique = sorted(set(files), key=lambda p: p.relative_to(ROOT).as_posix())
    return unique


def verify_no_forbidden(paths: list[Path]) -> None:
    for p in paths:
        rel = p.relative_to(ROOT).as_posix()
        if not _allowed(rel):
            raise RuntimeError(f"Release whitelist rejected forbidden path: {rel}")
        for rx in SECRET_PATTERNS:
            if rx.search(rel):
                raise RuntimeError(f"Release path looks secret/private: {rel}")
    for p in paths:
        rel = p.relative_to(ROOT).as_posix()
        try:
            text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for rx in SECRET_PATTERNS:
            if rx.search(text):
                raise RuntimeError(f"Release file contains secret-like content: {rel}")
        for rx in PRIVATE_PATH_PATTERNS:
            if rx.search(text):
                raise RuntimeError(f"Release file contains a private workspace/user path: {rel}")


def build_manifest(paths: list[Path], *, name: str, version: str, commit: str) -> dict:
    entries = []
    for p in paths:
        rel = p.relative_to(ROOT).as_posix()
        data = p.read_bytes()
        entries.append({"path": rel, "size": len(data), "sha256": sha256_bytes(data)})
    return {
        "schema": "catch-stats-studio-release-manifest-v1",
        "name": name,
        "version": version,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "source_commit": commit,
        "file_count": len(entries),
        "total_bytes": sum(e["size"] for e in entries),
        "policy": {
            "included": "source, launchers, tools, operational docs, tests + official fixture, pinned dependency manifests, built frontend assets, official branding logo",
            "excluded": "secrets/local_settings.py/.env, databases, runtime exports/media/audio, snapshots, history caches, backups, runtime logs/PIDs/locks, node_modules, .venv, __pycache__/.pytest_cache, archives, private workspace data, milestone review/progress logs",
        },
        "files": entries,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the local Catch & Stats Studio release package.")
    parser.add_argument("--name", default="CatchStatsStudio_M9.10_2026-12-22")
    parser.add_argument("--version", default="M9.10")
    parser.add_argument("--out-dir", default=str(ROOT / "release"))
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", args.name):
        raise SystemExit("Release name may contain only letters, digits, dot, underscore and hyphen.")
    required = [
        "studio/static/studio/index.html",
        "studio/static/studio/assets/app.js",
        "studio/static/studio/assets/app.css",
        "studio/tests/fixtures/m4_bundle.json.gz",
        "data/assets/branding/logo.png",
        "stop_studio.bat",
    ]
    missing = [rel for rel in required if not (ROOT / rel).is_file()]
    if missing:
        raise SystemExit("Cannot build release package; missing required files: " + ", ".join(missing))
    paths = collect_files()
    verify_no_forbidden(paths)
    commit = "unknown"
    if (ROOT / ".git").exists():
        try:
            commit = subprocess.run(
                ["git", "rev-parse", "--short=12", "HEAD"], cwd=str(ROOT),
                capture_output=True, text=True, check=True,
            ).stdout.strip() or "unknown"
        except Exception:  # noqa: BLE001
            commit = "unknown"
    manifest = build_manifest(paths, name=args.name, version=args.version, commit=commit)
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    zip_path = out_dir / f"{args.name}.zip"
    if zip_path.exists():
        zip_path.unlink()
    root_folder = args.name
    manifest_bytes = json.dumps(manifest, indent=2, ensure_ascii=False).encode("utf-8")
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        zi = zipfile.ZipInfo(f"{root_folder}/RELEASE_MANIFEST.json", date_time=(2026, 12, 22, 0, 0, 0))
        zi.compress_type = zipfile.ZIP_DEFLATED
        zi.external_attr = 0o644 << 16
        archive.writestr(zi, manifest_bytes)
        for p in paths:
            rel = p.relative_to(ROOT).as_posix()
            arcname = f"{root_folder}/{rel}"
            zi = zipfile.ZipInfo(arcname, date_time=(2026, 12, 22, 0, 0, 0))
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            archive.writestr(zi, p.read_bytes())
    zip_sha = sha256_file(zip_path)
    zip_size = zip_path.stat().st_size
    sha_path = out_dir / f"{args.name}.zip.sha256"
    sha_path.write_text(f"{zip_sha}  {zip_path.name}\n", encoding="utf-8")
    sidecar = {**manifest, "package": {"filename": zip_path.name, "bytes": zip_size, "sha256": zip_sha}}
    manifest_path = out_dir / f"{args.name}.manifest.json"
    manifest_path.write_text(json.dumps(sidecar, indent=2, ensure_ascii=False), encoding="utf-8")
    summary = {
        "ok": True,
        "zip": str(zip_path),
        "sha256_file": str(sha_path),
        "manifest": str(manifest_path),
        "sha256": zip_sha,
        "zip_bytes": zip_size,
        "file_count": manifest["file_count"],
        "total_bytes": manifest["total_bytes"],
        "source_commit": commit,
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
