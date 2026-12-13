import hashlib
import json
import sqlite3
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.test import Client
from PIL import Image

from analytics.models import DataSnapshot, Game, PlayerTeamSeason, TeamSeason
from exports.models import PrototypeExport
from library.models import Asset, Credentials, Team, TextDoc


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(8 * 1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


class Command(BaseCommand):
    help = "Verify the local workspace, archive, backup, legacy data and M2 exports."

    def handle(self, *args, **options):
        root = Path(settings.VIDEOS_ROOT)
        errors = []
        checks = {}

        # Database and backup
        db_path = Path(settings.BASE_DIR) / "db.sqlite3"
        con = sqlite3.connect(f"file:{db_path.as_posix()}?mode=ro", uri=True)
        integrity = con.execute("pragma integrity_check").fetchone()[0]
        con.close()
        backup = root / "archive" / "2026-12-13" / "backups" / "studio-db-2026-12-13.sqlite3"
        manifest_path = root / "archive" / "2026-12-13" / "MANIFEST.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
        expected_backup_hash = (manifest.get("backup") or {}).get("sha256")
        backup_ok = bool(backup.exists() and expected_backup_hash and sha256(backup) == expected_backup_hash)
        checks["database"] = {
            "integrity": integrity,
            "path": str(db_path),
            "backup_path": str(backup),
            "backup_hash_matches_manifest": backup_ok,
        }
        if integrity != "ok" or not backup_ok:
            errors.append("Database integrity or backup hash mismatch")
        archive_entries = manifest.get("entries", [])
        archived_ok = bool(archive_entries) and all(
            entry.get("verified") for entry in archive_entries if entry.get("status") != "missing"
        )
        obsolete = ["catchandstats_promo", "catchandstats_tier_promo", "catchstats_ad",
                    "top8_2026_27", "posts", "reels", "carousel", "reddit", "New folder"]
        still_active = [name for name in obsolete if (root / name).exists()]
        checks["archive"] = {
            "manifest": str(manifest_path),
            "entries": len(archive_entries),
            "verified": archived_ok,
            "obsolete_still_active": still_active,
        }
        if not archived_ok or still_active:
            errors.append("Archive verification failed or an obsolete directory is still active")

        # Legacy data and preserved asset paths
        missing_assets = []
        for asset in Asset.objects.all():
            path = Path(settings.ASSETS_ROOT) / asset.relpath
            if not path.exists():
                missing_assets.append(asset.relpath)
        missing_docs = [doc.path for doc in TextDoc.objects.all() if doc.path and not Path(doc.path).exists()]
        pre_existing_r14_assets = [p for p in missing_assets if p.startswith("R14/")]
        unexpected_missing_assets = [p for p in missing_assets if not p.startswith("R14/")]
        unexpected_missing_docs = [p for p in missing_docs if "\\R14\\" not in p and "/R14/" not in p]
        checks["legacy"] = {
            "teams": Team.objects.count(),
            "assets": Asset.objects.count(),
            "missing_assets": missing_assets[:20],
            "missing_asset_count": len(missing_assets),
            "pre_existing_missing_r14_assets": len(pre_existing_r14_assets),
            "unexpected_missing_assets": unexpected_missing_assets,
            "documents": TextDoc.objects.count(),
            "missing_document_count": len(missing_docs),
            "pre_existing_missing_r14_documents": len([p for p in missing_docs if "\\R14\\" in p or "/R14/" in p]),
            "unexpected_missing_documents": unexpected_missing_docs,
            "credentials_rows": Credentials.objects.count(),
        }
        # The R14 files were already absent before M1; all non-R14 legacy paths
        # must still resolve. This distinction is recorded, not hidden.
        if unexpected_missing_assets or unexpected_missing_docs:
            errors.append("Non-R14 legacy asset or document paths are broken")

        # Current normalized snapshot
        snapshot = DataSnapshot.objects.filter(is_current=True).first()
        checks["snapshot"] = {
            "id": snapshot.id if snapshot else None,
            "season": snapshot.season_title if snapshot else None,
            "counts": snapshot.counts if snapshot else {},
            "quality_issues": snapshot.quality.get("issues", []) if snapshot else [],
            "team_seasons": TeamSeason.objects.filter(season__is_active=True).count(),
            "player_seasons": PlayerTeamSeason.objects.filter(season__is_active=True).count(),
            "completed_games": Game.objects.filter(season__is_active=True, is_played=True).count(),
            "upcoming_games": Game.objects.filter(season__is_active=True, is_played=False).count(),
        }
        if not snapshot or not snapshot.is_current:
            errors.append("No current validated snapshot")

        # M2 exports
        exports = []
        for row in PrototypeExport.objects.order_by("id"):
            path = Path(row.path)
            entry = {"slug": row.slug, "path": str(path), "exists": path.exists(), "width": None, "height": None}
            if path.exists():
                with Image.open(path) as im:
                    entry["width"], entry["height"] = im.size
                entry["bytes"] = path.stat().st_size
            else:
                errors.append(f"Missing prototype: {row.slug}")
            if entry["width"] != 1080 or entry["height"] != 1350:
                errors.append(f"Wrong prototype dimensions: {row.slug}")
            exports.append(entry)
        checks["prototypes"] = exports
        if len(exports) != 6:
            errors.append(f"Expected 6 registered prototypes, found {len(exports)}")

        # Frontend build
        build_js = Path(settings.BASE_DIR) / "static" / "studio" / "assets" / "app.js"
        build_css = Path(settings.BASE_DIR) / "static" / "studio" / "assets" / "app.css"
        checks["frontend"] = {
            "app_js": build_js.exists(),
            "app_css": build_css.exists(),
            "bytes": build_js.stat().st_size if build_js.exists() else 0,
        }
        if not build_js.exists() or not build_css.exists():
            errors.append("Frontend production build missing")

        # HTTP route smoke tests against the real local DB
        client = Client()
        routes = ["/", "/asset-library/", "/legacy/", "/legacy/calendar/",
                  "/studio-api/v1/health/", "/studio-api/v1/dashboard/",
                  "/static/studio/assets/app.js", "/studio-assets/branding/logo.png",
                  "/assets/teams/olympiacos-piraeus/posts/01_feed_4x5.png"]
        http = {}
        for route in routes:
            response = client.get(route)
            http[route] = response.status_code
            if response.status_code != 200:
                errors.append(f"HTTP {route} returned {response.status_code}")
        checks["http"] = http

        result = {
            "ok": not errors,
            "errors": errors,
            "checks": checks,
        }
        self.stdout.write(json.dumps(result, indent=2))
        if errors:
            raise SystemExit(1)
