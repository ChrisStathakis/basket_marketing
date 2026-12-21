"""M9.3: render six silent portrait MP4 prototypes + gallery/metadata/validation."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from analytics.services import m3, m9_prototypes

TZ = ZoneInfo("Europe/Athens")


class Command(BaseCommand):
    help = "Render M9.3 six silent portrait prototypes (20-30s, 1080x1920, 30fps H.264) and validate output."

    def add_arguments(self, parser):
        parser.add_argument("--out-dir", default="", help="Optional new output directory; default is a new versioned dir under data/exports/m9/prototypes/.")
        parser.add_argument("--skip-playback", action="store_true", help="Skip browser playback in validation (not recommended).")

    def handle(self, *args, **options):
        try:
            bundle = m3.get_current_bundle()
        except Exception as exc:  # noqa: BLE001
            raise CommandError(f"Could not load validated bundle: {exc}") from exc
        now = datetime.now(TZ)
        if options.get("out_dir"):
            out_dir = Path(options["out_dir"])
        else:
            base = Path(settings.DATA_ROOT) / "exports" / "m9" / "prototypes" / f"M9_{now:%Y-%m-%d}_prototypes"
            out_dir = base
            suffix = 2
            while out_dir.exists():
                out_dir = base.with_name(f"{base.name}_v{suffix}")
                suffix += 1
        progress = lambda text: self.stderr.write(f"[m9] {text}")
        try:
            result = m9_prototypes.export_prototypes(
                bundle, out_dir, progress=progress, run_playback=not bool(options.get("skip_playback")),
            )
        except Exception as exc:  # noqa: BLE001
            raise CommandError(f"M9.3 prototype export failed: {exc}") from exc
        report = result["validation"]
        summary = {
            "ok": result["ok"],
            "out_dir": result["out_dir"],
            "gallery": str(Path(result["out_dir"]) / "gallery.html"),
            "validation_report": str(Path(result["out_dir"]) / "validation_report.json"),
            "metadata": str(Path(result["out_dir"]) / "metadata.json"),
            "passed": (report.get("checks") or {}).get("passed_count"),
            "failed": (report.get("checks") or {}).get("failed_count"),
            "videos": {vid: {"passed": v.get("passed"), "path": str(Path(result["out_dir"]) / v.get("relative_path", ""))} for vid, v in (report.get("videos") or {}).items()},
            "errors": report.get("errors") or [],
            "performance": report.get("performance") or {},
        }
        self.stdout.write(json.dumps(summary, indent=2, ensure_ascii=True))
        if not result["ok"]:
            raise CommandError("M9.3 output rendered but validation reported failures; see validation_report.json.")
