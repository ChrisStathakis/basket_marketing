"""M9.1: export clean static Wednesday/Sunday design system storyboards."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from analytics.services import m3
from analytics.services.m9_storyboards import build_design_system_artifacts

TZ = ZoneInfo("Europe/Athens")


class Command(BaseCommand):
    help = "Render M9.1 static design-system storyboards for Wednesday Stat Drop and Sunday Matchup Watch."

    def add_arguments(self, parser):
        parser.add_argument("--out-dir", default="", help="Optional output directory; default is a new versioned dir under data/exports/m9/design_system/.")

    def handle(self, *args, **options):
        try:
            bundle = m3.get_current_bundle()
        except Exception as exc:  # noqa: BLE001
            raise CommandError(f"Could not load validated bundle: {exc}") from exc
        now = datetime.now(TZ)
        if options.get("out_dir"):
            out_dir = Path(options["out_dir"])
        else:
            base = Path(settings.DATA_ROOT) / "exports" / "m9" / "design_system" / f"M9_{now:%Y-%m-%d}_storyboards"
            out_dir = base
            suffix = 2
            while out_dir.exists():
                out_dir = base.with_name(f"{base.name}_v{suffix}")
                suffix += 1
        try:
            result = build_design_system_artifacts(bundle, out_dir)
        except Exception as exc:  # noqa: BLE001
            raise CommandError(f"M9.1 storyboard export failed: {exc}") from exc
        self.stdout.write(json.dumps({
            "ok": all(not v["layout_issues"] and v["guides_in_scene_document"] == 0 for v in result["series"].values()),
            "out_dir": result["out_dir"],
            "wednesday": {
                "storyboard_png": result["series"]["wednesday"]["storyboard_png"],
                "mobile_review_png": result["series"]["wednesday"]["mobile_review_png"],
                "layout_issues": result["series"]["wednesday"]["layout_issues"],
            },
            "sunday": {
                "storyboard_png": result["series"]["sunday"]["storyboard_png"],
                "mobile_review_png": result["series"]["sunday"]["mobile_review_png"],
                "layout_issues": result["series"]["sunday"]["layout_issues"],
            },
            "timing": result["timing"],
        }, indent=2, ensure_ascii=True))
