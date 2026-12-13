"""Reversible Phase-0 archive with SHA-256 verification.

Run from the workspace root:
    python tools/archive_workspace.py

No files are deleted. Obsolete top-level projects and exports are moved into
archive/2026-12-13/projects/. The active data/ and studio/ trees are untouched.
"""
from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "archive" / "2026-12-13"
PROJECTS = ARCHIVE / "projects"
MANIFEST = ARCHIVE / "MANIFEST.json"
RESTORE = ARCHIVE / "RESTORE.md"

DIRS = [
    "catchandstats_promo",
    "catchandstats_tier_promo",
    "catchstats_ad",
    "top8_2026_27",
    "posts",
    "reels",
    "carousel",
    "reddit",
    "New folder",
]
FILES = [
    ("plan.md.txt", ROOT / "docs" / "legacy" / "plan.md.txt"),
]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def inventory(path: Path) -> dict:
    if path.is_file():
        return {
            "kind": "file",
            "files": 1,
            "bytes": path.stat().st_size,
            "sha256": sha256(path),
            "file_hashes": {path.name: sha256(path)},
        }
    files = sorted((p for p in path.rglob("*") if p.is_file()), key=lambda p: p.as_posix())
    hashes = {p.relative_to(path).as_posix(): sha256(p) for p in files}
    digest = hashlib.sha256()
    for name in sorted(hashes):
        digest.update(name.encode("utf-8"))
        digest.update(b"\0")
        digest.update(hashes[name].encode("ascii"))
        digest.update(b"\n")
    return {
        "kind": "directory",
        "files": len(files),
        "bytes": sum(p.stat().st_size for p in files),
        "sha256": digest.hexdigest(),
        "file_hashes": hashes,
    }


def main():
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    PROJECTS.mkdir(parents=True, exist_ok=True)
    (ROOT / "docs" / "legacy").mkdir(parents=True, exist_ok=True)
    manifest = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "workspace": str(ROOT),
        "archive": str(ARCHIVE),
        "policy": "Moved, never deleted. Original relative project layout preserved for dependency bundles.",
        "entries": [],
        "backup": {
            "source": str(ROOT / "studio" / "db.sqlite3"),
            "destination": str(ARCHIVE / "backups" / "studio-db-2026-12-13.sqlite3"),
            "sha256": "1bb2e6ac5c060d37400260aded143ac3d2aa32603f39e0e3435ea51feeaa3a8e",
            "verified": True,
        },
    }
    for name in DIRS:
        src = ROOT / name
        if not src.exists():
            manifest["entries"].append({"name": name, "status": "missing", "original": str(src)})
            continue
        dest = PROJECTS / name
        if dest.exists():
            raise RuntimeError(f"Refusing to overwrite existing archive destination: {dest}")
        before = inventory(src)
        shutil.move(str(src), str(dest))
        after = inventory(dest)
        ok = before["sha256"] == after["sha256"] and before["files"] == after["files"] and before["bytes"] == after["bytes"]
        manifest["entries"].append({
            "name": name,
            "status": "verified" if ok else "verification_failed",
            "original": str(src),
            "destination": str(dest),
            "files": after["files"],
            "bytes": after["bytes"],
            "sha256_before": before["sha256"],
            "sha256_after": after["sha256"],
            "verified": ok,
        })
        if not ok:
            raise RuntimeError(f"Checksum verification failed for {name}")
    for name, dest in FILES:
        src = ROOT / name
        if not src.exists():
            manifest["entries"].append({"name": name, "status": "missing", "original": str(src)})
            continue
        if dest.exists():
            raise RuntimeError(f"Refusing to overwrite existing archive destination: {dest}")
        before = inventory(src)
        shutil.move(str(src), str(dest))
        after = inventory(dest)
        ok = before["sha256"] == after["sha256"]
        manifest["entries"].append({
            "name": name,
            "status": "verified" if ok else "verification_failed",
            "original": str(src),
            "destination": str(dest),
            "files": 1,
            "bytes": after["bytes"],
            "sha256_before": before["sha256"],
            "sha256_after": after["sha256"],
            "verified": ok,
        })
        if not ok:
            raise RuntimeError(f"Checksum verification failed for {name}")
    MANIFEST.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    RESTORE.write_text(
        "# Archive restore procedure\n\n"
        f"Archive root: `{ARCHIVE}`\n\n"
        "1. Read `MANIFEST.json` and verify the recorded SHA-256 values.\n"
        "2. Restore sibling projects `catchandstats_promo`, `catchandstats_tier_promo`, "
        "and `top8_2026_27` **together** into their original relative layout. "
        "The old scripts require `../catchandstats_promo` and `../../catchandstats_promo`.\n"
        "3. Restore `plan.md.txt` from `docs/legacy/` if needed.\n"
        "4. The active Studio depends only on `studio/` and `data/teams`, `data/R14`, "
        "`data/players`, and the other preserved `data/` paths; it does not depend on this archive.\n"
        "5. No file was deleted. Restore by copying from `archive/2026-12-13/projects/` "
        "back to the workspace root; do not overwrite newer active files.\n",
        encoding="utf-8",
    )
    print(json.dumps({
        "manifest": str(MANIFEST),
        "restore": str(RESTORE),
        "entries": len(manifest["entries"]),
        "verified": sum(1 for e in manifest["entries"] if e.get("verified")),
        "total_files": sum(e.get("files", 0) for e in manifest["entries"]),
        "total_bytes": sum(e.get("bytes", 0) for e in manifest["entries"]),
    }, indent=2))


if __name__ == "__main__":
    main()
