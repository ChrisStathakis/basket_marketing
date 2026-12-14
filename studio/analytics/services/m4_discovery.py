"""Evidence-based M4 discovery ranking.

Weights: distinctiveness 30, reliability 20, novelty 20, timeliness 15,
visual clarity 15. Recent dismissals/creations suppress repeats; previews and
saves reduce novelty instead of hiding the idea.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from analytics.services import m4_ideas
from content.models import IdeaActivity, IdeaFavorite

TZ = ZoneInfo("Europe/Athens")
WEIGHTS = {
    "distinctiveness": 0.30,
    "reliability": 0.20,
    "novelty": 0.20,
    "timeliness": 0.15,
    "visual_clarity": 0.15,
}


def _days_since(value) -> float | None:
    if not value:
        return None
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return max(0.0, (datetime.now(TZ) - value.astimezone(TZ)).total_seconds() / 86400)


def _data_timeliness(bundle: dict) -> tuple[int, str]:
    snapshot = bundle.get("snapshot") or {}
    age = _days_since(snapshot.get("created_at"))
    if age is None:
        return 40, "Data date unavailable"
    if age <= 2:
        return 100, f"Data is {age:.1f} days old"
    if age <= 7:
        return 85, f"Data is {age:.1f} days old"
    if age <= 30:
        return 65, f"Data is {age:.0f} days old"
    return 40, f"Data is {age:.0f} days old"


def _days_until(value) -> float | None:
    if not value:
        return None
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=TZ)
    return (value.astimezone(TZ) - datetime.now(TZ)).total_seconds() / 86400


def _fixture_timeliness(row: dict) -> tuple[int | None, str]:
    fixture = row.get("selected_fixture")
    if not fixture or not fixture.get("date"):
        return None, ""
    days = _days_until(fixture["date"])
    if days is None:
        return None, ""
    fixture_label = f"{fixture.get('home_short') or fixture.get('home')} vs {fixture.get('away_short') or fixture.get('away')}"
    if days < -1:
        return 40, f"Fixture {fixture_label} is in the past"
    label = f"Fixture {fixture_label} in {max(0, round(days))} days"
    if days <= 7:
        return 100, label
    if days <= 14:
        return 85, label
    return 70, label


def _timeliness(row: dict, bundle: dict) -> tuple[int, str]:
    data_score, data_note = _data_timeliness(bundle)
    scope = row.get("temporal_scope", "current")
    scope_score = {"current": 100, "recent": 95, "historical": 65}.get(scope, 80)
    score = min(data_score, scope_score)
    note = data_note
    if scope == "historical":
        note += "; historical scope"
        score = min(score, 65)
    fixture_score, fixture_note = _fixture_timeliness(row)
    if fixture_score is not None:
        score = min(score, fixture_score)
        note = fixture_note
    return int(score), note


def _activities_for(rows: list[dict]) -> dict[int, list[IdeaActivity]]:
    ids = [row["db_id"] for row in rows if row.get("db_id")]
    if not ids:
        return {}
    cutoff = datetime.now(timezone.utc)
    activities = IdeaActivity.objects.filter(
        idea_id__in=ids,
        created_at__gte=cutoff - timedelta(days=14),
    ).order_by("-created_at", "-id")
    grouped: dict[int, list[IdeaActivity]] = {}
    for activity in activities:
        grouped.setdefault(activity.idea_id, []).append(activity)
    return grouped


def _novelty(row: dict, activities: list[IdeaActivity]) -> tuple[int, str, str | None]:
    now = datetime.now(timezone.utc)
    favorite = any(item.kind in ("favorite", "saved_candidate") for item in activities)
    novelty = 100
    notes = []
    for activity in activities:
        age_days = (now - activity.created_at).total_seconds() / 86400
        if activity.kind == "dismiss" and age_days <= 14:
            return 0, f"Dismissed {age_days:.1f} days ago; suppressed for 14 days.", "dismissed"
        if activity.kind == "create" and age_days <= 7:
            return 0, f"Project created {age_days:.1f} days ago; suppressed for 7 days.", "created"
        if activity.kind in ("favorite", "saved_candidate") and age_days <= 7:
            novelty = min(novelty, 60)
            notes.append(f"Saved {age_days:.1f} days ago")
        if activity.kind in ("preview", "open", "view") and age_days <= 3:
            novelty = min(novelty, 65)
            notes.append(f"Viewed {age_days:.1f} days ago")
    if favorite:
        notes.append("Favorite")
    return int(novelty), "; ".join(notes) or "No recent repeat activity", None


def _score_row(row: dict, bundle: dict, activities: list[IdeaActivity]):
    novelty, novelty_note, suppression = _novelty(row, activities)
    timeliness, timeliness_note = _timeliness(row, bundle)
    components = {
        "distinctiveness": int(row.get("distinctiveness") or 0),
        "reliability": int(row.get("reliability") or 0),
        "novelty": novelty,
        "timeliness": timeliness,
        "visual_clarity": int(row.get("visual_clarity") or 80),
    }
    total = round(sum(components[key] * WEIGHTS[key] for key in WEIGHTS), 1)
    explanations = {
        "distinctiveness": f"{components['distinctiveness']}/100 · {row.get('headline') or row.get('title')}",
        "reliability": f"{components['reliability']}/100 · {row.get('sample_text') or 'Sample not stated'}",
        "novelty": f"{components['novelty']}/100 · {novelty_note}",
        "timeliness": f"{components['timeliness']}/100 · {timeliness_note}",
        "visual_clarity": f"{components['visual_clarity']}/100 · {row.get('chart_name')}",
    }
    driver = max(components, key=lambda key: components[key] * WEIGHTS[key])
    summary = f"Top driver: {driver.replace('_', ' ')}. "
    if suppression:
        summary += f"Suppressed: {suppression}."
    else:
        summary += f"Novelty {components['novelty']}/100; timeliness {components['timeliness']}/100."
    return components, total, explanations, summary, suppression


def rank(bundle: dict, *, series: str | None = None, limit: int = 20,
         include_saved: bool = False, relax_diversity: bool = True) -> dict:
    rows = m4_ideas.matrix_rows(bundle)
    registered = len(rows)
    active = [row for row in rows if row.get("available") and (not series or row["series"] == series)]
    activities = _activities_for(active)
    scored = []
    suppressed = []
    for row in active:
        row_activities = activities.get(row.get("db_id") or 0, [])
        components, total, explanations, summary, suppression = _score_row(row, bundle, row_activities)
        saved = any(item.kind in ("favorite", "saved_candidate") for item in row_activities)
        if saved and not include_saved:
            suppression = suppression or "saved"
        candidate = {
            "id": row["id"],
            "db_id": row.get("db_id"),
            "title": row["title"],
            "series": row["series"],
            "metric": row["metric"],
            "chart_type": row["chart_type"],
            "chart_name": row["chart_name"],
            "entity_type": row["entity_type"],
            "status": row["status"],
            "status_note": row.get("status_note") or "",
            "headline": row.get("headline"),
            "subtitle": row.get("subtitle"),
            "findings": row.get("findings") or [],
            "sample_text": row.get("sample_text"),
            "units": row.get("units"),
            "config": row.get("config") or {},
            "selected_fixture": row.get("selected_fixture"),
            "scores": components,
            "weights": WEIGHTS,
            "total": total,
            "explanations": explanations,
            "summary": summary,
            "saved": saved,
            "suppressed": suppression,
            "open_url": f"/ideas/{row['id']}",
        }
        if suppression:
            suppressed.append(candidate)
        else:
            scored.append(candidate)
    scored.sort(key=lambda item: (item["total"], -item["id"]), reverse=True)
    # Diversity: at most 3 per visualization and 5 per entity type.
    chosen = []
    if relax_diversity:
        chart_counts = {}
        entity_counts = {}
        for candidate in scored:
            chart_count = chart_counts.get(candidate["chart_type"], 0)
            entity_count = entity_counts.get(candidate["entity_type"], 0)
            if chart_count >= 3 or entity_count >= 5:
                continue
            chosen.append(candidate)
            chart_counts[candidate["chart_type"]] = chart_count + 1
            entity_counts[candidate["entity_type"]] = entity_count + 1
            if len(chosen) >= limit:
                break
        if len(chosen) < limit:
            for candidate in scored:
                if candidate in chosen:
                    continue
                chosen.append(candidate)
                if len(chosen) >= limit:
                    break
    else:
        chosen = scored[:limit]
    counts = {
        "registered": registered,
        "active": len(active),
        "ranked": len(scored),
        "suppressed": len(suppressed),
        "returned": len(chosen),
    }
    return {
        "weights": WEIGHTS,
        "counts": counts,
        "candidates": chosen,
        "suppressed": suppressed[:20],
        "series": series,
    }
