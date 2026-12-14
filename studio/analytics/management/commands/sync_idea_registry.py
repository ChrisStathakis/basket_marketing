"""Generate the canonical 90-idea registry JSON and seed ContentIdea rows."""
from __future__ import annotations

import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from analytics.services import m4_catalog
from content.models import ContentIdea


class Command(BaseCommand):
    help = "Parse data/social-series.html, write the 90-idea registry JSON and seed canonical ContentIdea rows."

    def add_arguments(self, parser):
        parser.add_argument("--html", default="", help="Optional social-series.html path.")
        parser.add_argument("--json", default="", help="Optional output registry JSON path.")
        parser.add_argument("--no-db", action="store_true", help="Only write the JSON; do not seed rows.")

    def handle(self, *args, **options):
        html_path = Path(options["html"]) if options.get("html") else Path(settings.DATA_ROOT) / "social-series.html"
        if not html_path.exists():
            raise CommandError(f"Canonical mapping file not found: {html_path}")
        json_path = Path(options["json"]) if options.get("json") else Path(settings.BASE_DIR) / "content" / "idea_registry.json"
        try:
            registry = m4_catalog.build_registry(html_path)
        except ValueError as exc:
            raise CommandError(str(exc)) from exc
        m4_catalog.write_registry(json_path, registry)
        seeded = 0
        custom_kept = 0
        if not options.get("no_db"):
            for item in registry:
                ContentIdea.objects.update_or_create(
                    permanent_id=item["id"],
                    defaults={
                        "title": item["title"],
                        "series": item["series"],
                        "is_custom": False,
                        "metric": item["metric"],
                        "description": item["metric"],
                        "chart_type": item["chart_type"],
                        "entity_type": item["entity_type"],
                        "calculation_key": item["calculation"],
                        "required_data": item["required_data"],
                        "filters": item["filters"],
                        "data_status": item["data_status"],
                        "status_note": item["status_note"],
                        "blocked_reason": item["blocked_reason"],
                        "visual_clarity": item["visual_clarity"],
                        "temporal_scope": item["temporal_scope"],
                    },
                )
                seeded += 1
            custom_kept = ContentIdea.objects.filter(is_custom=True).count()
        summary = {
            "ok": True,
            "html": str(html_path.resolve()),
            "json": str(json_path.resolve()),
            "registered": len(registry),
            "wednesday": sum(1 for item in registry if item["series"] == "wednesday"),
            "sunday": sum(1 for item in registry if item["series"] == "sunday"),
            "available_baseline": sum(1 for item in registry if item["data_status"] == "available"),
            "partial_baseline": sum(1 for item in registry if item["data_status"] == "partial"),
            "blocked_baseline": sum(1 for item in registry if item["data_status"].startswith("blocked")),
            "seeded": seeded,
            "custom_kept": custom_kept,
        }
        self.stdout.write(json.dumps(summary, indent=2, ensure_ascii=False))
