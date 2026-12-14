"""Seed the canonical 90-idea registry from the committed generated JSON."""
from __future__ import annotations

import json
from pathlib import Path

from django.db import migrations


def seed(apps, schema_editor):
    ContentIdea = apps.get_model("content", "ContentIdea")
    path = Path(__file__).resolve().parent.parent / "idea_registry.json"
    if not path.exists():
        return
    registry = json.loads(path.read_text(encoding="utf-8"))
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


def unseed(apps, schema_editor):
    ContentIdea = apps.get_model("content", "ContentIdea")
    ContentIdea.objects.filter(permanent_id__in=range(1, 91), is_custom=False).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("content", "0003_contentidea_base_idea_contentidea_blocked_reason_and_more"),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]
