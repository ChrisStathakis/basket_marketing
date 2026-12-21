"""Re-run independent M9.3 validation on an existing prototype output directory."""
from __future__ import annotations

import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from analytics.services import m3, m9_validate


class Command(BaseCommand):
    help = "Validate M9.3 prototype videos/gallery/evidence (ffprobe, decode, playback, sampled mobile frames, parity)."

    def add_arguments(self, parser):
        parser.add_argument("--dir", dest="directory", required=True, help="Prototype output directory (contains metadata.json).")
        parser.add_argument("--skip-playback", action="store_true", help="Skip actual Chrome playback check.")

    def handle(self, *args, **options):
        out_dir = Path(options["directory"])
        if not out_dir.is_absolute() and not out_dir.exists():
            rooted = Path(settings.VIDEOS_ROOT) / out_dir
            if rooted.exists():
                out_dir = rooted
        if not out_dir.exists():
            raise CommandError(f"Output directory does not exist: {out_dir}")
        try:
            bundle = m3.get_current_bundle()
            report = m9_validate.validate_output_dir(out_dir, bundle=bundle, run_playback=not bool(options.get("skip_playback")))
        except Exception as exc:  # noqa: BLE001
            raise CommandError(f"M9.3 validation failed to run: {exc}") from exc
        summary = {
            "ok": report.get("ok"),
            "output_dir": report.get("output_dir"),
            "passed": (report.get("checks") or {}).get("passed_count"),
            "failed": (report.get("checks") or {}).get("failed_count"),
            "errors": report.get("errors") or [],
            "warnings": report.get("warnings") or [],
            "videos": {vid: {"passed": v.get("passed"), "errors": v.get("errors") or []} for vid, v in (report.get("videos") or {}).items()},
        }
        self.stdout.write(json.dumps(summary, indent=2, ensure_ascii=True))
        if not report.get("ok"):
            raise CommandError("M9.3 validation reported failures; see validation_report.json.")
