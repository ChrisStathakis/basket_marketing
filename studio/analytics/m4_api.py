"""M4 API: 90-idea library, evidence preview, discovery and project creation."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.db.models import Max
from django.http import Http404, JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST

from analytics.models import DataSnapshot
from analytics.services import m3, m4_catalog, m4_discovery, m4_ideas
from content.models import ContentIdea, IdeaActivity, IdeaFavorite
from content.models import Project

TZ = timezone.utc


def _json_body(request) -> dict:
    if not request.body:
        return {}
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Request body must be valid JSON.") from exc
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object.")
    return payload


def _error(message: str, status: int = 400, **extra) -> JsonResponse:
    return JsonResponse({"error": message, **extra}, status=status)


def _ensure_registry_rows() -> None:
    if ContentIdea.objects.filter(is_custom=False).count() >= 90:
        return
    rows = m4_catalog.load_registry()
    for item in rows:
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


def _idea_row(permanent_id: int) -> ContentIdea:
    _ensure_registry_rows()
    row = ContentIdea.objects.filter(permanent_id=permanent_id).first()
    if not row:
        raise Http404("Idea not found")
    return row


def _record(idea: ContentIdea, kind: str, *, snapshot_id=None, metadata=None, dedupe_minutes: int = 0):
    if dedupe_minutes:
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=dedupe_minutes)
        existing = IdeaActivity.objects.filter(idea=idea, kind=kind, created_at__gte=cutoff).first()
        if existing:
            return existing
    return IdeaActivity.objects.create(
        idea=idea,
        kind=kind,
        snapshot_id=snapshot_id,
        metadata=metadata or {},
    )


def _favorite_ids() -> set[int]:
    return set(IdeaFavorite.objects.values_list("idea__permanent_id", flat=True))


def _history(idea: ContentIdea, limit: int = 10) -> list[dict]:
    return [
        {
            "kind": row.kind,
            "created_at": row.created_at.isoformat() if row.created_at else None,
            "metadata": row.metadata or {},
        }
        for row in idea.activities.order_by("-created_at", "-id")[:limit]
    ]


def _status_label(status: str) -> str:
    return {
        "available": "Available",
        "partial": "Partial data",
        "blocked_missing_data": "Blocked: missing dataset",
        "blocked_missing_source": "Blocked: missing source field",
        "blocked_missing_ingestion": "Blocked: missing ingestion",
        "blocked_implementation_gap": "Blocked: implementation gap",
    }.get(status, status.replace("_", " ").title())


def _serialize_idea(row: dict, favorite: bool, render: dict | None = None) -> dict:
    payload = {
        "id": row["id"],
        "db_id": row.get("db_id"),
        "title": row["title"],
        "series": row["series"],
        "metric": row["metric"],
        "chart_type": row["chart_type"],
        "chart_name": row.get("chart_name") or row["chart_type"],
        "entity_type": row["entity_type"],
        "required_data": row.get("required_data") or [],
        "filters": row.get("filters") or [],
        "data_status": row.get("data_status"),
        "status": row.get("status"),
        "status_label": _status_label(row.get("status", "")),
        "status_note": row.get("status_note") or "",
        "blocked_reason": row.get("blocked_reason") or "",
        "visual_clarity": row.get("visual_clarity", 80),
        "temporal_scope": row.get("temporal_scope", "current"),
        "is_custom": bool(row.get("is_custom")),
        "base_id": row.get("base_id"),
        "favorite": favorite,
        "headline": row.get("headline"),
        "subtitle": row.get("subtitle"),
        "findings": row.get("findings") or [],
        "sample_text": row.get("sample_text"),
        "units": row.get("units"),
        "config": row.get("config") or {},
        "selected_fixture": row.get("selected_fixture"),
        "distinctiveness": row.get("distinctiveness", 0),
        "reliability": row.get("reliability", 0),
        "preview_url": f"/studio-api/v1/m4/ideas/{row['id']}/preview/",
        "open_url": f"/ideas/{row['id']}",
        "can_preview": bool(row.get("available")),
        "can_create": bool(row.get("available")),
    }
    if render:
        payload["render"] = render
    return payload


def _counts(rows: list[dict], favorites: set[int]) -> dict:
    return {
        "registered": len(rows),
        "canonical": sum(1 for row in rows if not row.get("is_custom")),
        "custom": sum(1 for row in rows if row.get("is_custom")),
        "available": sum(1 for row in rows if row.get("status") == "available"),
        "partial": sum(1 for row in rows if row.get("status") == "partial"),
        "blocked": sum(1 for row in rows if str(row.get("status", "")).startswith("blocked")),
        "missing_source": sum(1 for row in rows if row.get("status") == "blocked_missing_source"),
        "missing_ingestion": sum(1 for row in rows if row.get("status") == "blocked_missing_ingestion"),
        "implementation_gaps": sum(1 for row in rows if row.get("status") == "blocked_implementation_gap"),
        "favorites": len(favorites),
    }


def _latest_render_matrix() -> tuple[dict[int, dict], str | None]:
    roots = [
        Path(settings.DATA_ROOT) / "exports" / "m8",
        Path(settings.DATA_ROOT) / "exports" / "m4",
    ]
    files = []
    for root in roots:
        if root.exists():
            files.extend(root.glob("*/matrix.json"))
    if not files:
        return {}, None
    files = sorted(files, key=lambda path: path.stat().st_mtime, reverse=True)
    try:
        payload = json.loads(files[0].read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}, str(files[0])
    rows = {item["id"]: item for item in payload.get("rows", [])}
    return rows, str(files[0].resolve())


@require_GET
def ideas(request):
    _ensure_registry_rows()
    try:
        bundle = m3.get_current_bundle()
    except m3.BundleError as exc:
        return _error(str(exc), 503)
    rows = m4_ideas.matrix_rows(bundle)
    favorites = _favorite_ids()
    query = (request.GET.get("q") or "").strip().lower()
    series = (request.GET.get("series") or "").strip().lower()
    chart_type = (request.GET.get("chart_type") or "").strip()
    entity = (request.GET.get("entity") or "").strip().lower()
    status = (request.GET.get("status") or "").strip().lower()
    favorites_only = request.GET.get("favorite") in ("1", "true", "yes")
    custom_only = request.GET.get("custom") in ("1", "true", "yes")

    filtered = []
    for row in rows:
        if series and row["series"] != series:
            continue
        if chart_type and row["chart_type"] != chart_type:
            continue
        if entity and row["entity_type"] != entity:
            continue
        if favorites_only and row["id"] not in favorites:
            continue
        if custom_only and not row.get("is_custom"):
            continue
        if status == "available" and row.get("status") != "available":
            continue
        if status == "partial" and row.get("status") != "partial":
            continue
        if status == "blocked" and not str(row.get("status", "")).startswith("blocked"):
            continue
        if status == "implementation_gap" and row.get("status") != "blocked_implementation_gap":
            continue
        if status == "missing_source" and row.get("status") != "blocked_missing_source":
            continue
        if status == "missing_ingestion" and row.get("status") != "blocked_missing_ingestion":
            continue
        if query:
            haystack = " ".join(str(row.get(key) or "") for key in (
                "title", "metric", "chart_name", "entity_type", "headline", "subtitle",
            )).lower() + " " + " ".join(str(item) for item in row.get("required_data") or []).lower()
            if query not in haystack:
                continue
        filtered.append(row)
    filtered.sort(key=lambda row: row["id"])
    total = len(filtered)
    try:
        offset = max(0, int(request.GET.get("offset", 0)))
    except ValueError:
        offset = 0
    try:
        limit = max(1, min(500, int(request.GET.get("limit", 200))))
    except ValueError:
        limit = 200
    page = filtered[offset: offset + limit]
    render_rows, render_path = _latest_render_matrix()
    return JsonResponse({
        "count": total,
        "returned": len(page),
        "counts": _counts(rows, favorites),
        "filters": {
            "q": query, "series": series, "chart_type": chart_type,
            "entity": entity, "status": status,
            "favorite": favorites_only, "custom": custom_only,
        },
        "data": {
            "season": bundle.get("season"),
            "snapshot": bundle.get("snapshot"),
            "source": bundle.get("source"),
            "league": bundle.get("league_summary"),
        },
        "chart_types": [{"key": key, **(value or {})} for key, value in m4_catalog.CHART_TYPES.items()],
        "render_matrix": render_path,
        "results": [_serialize_idea(row, row["id"] in favorites, render_rows.get(row["id"])) for row in page],
    })


@require_GET
def idea_detail(request, permanent_id: int):
    idea = _idea_row(permanent_id)
    try:
        bundle = m3.get_current_bundle()
        spec = m4_ideas.get_spec(permanent_id)
        config = m4_ideas.default_config(permanent_id, bundle)
        evidence = m4_ideas.build_evidence(permanent_id, bundle, config)
    except m3.BundleError as exc:
        return _error(str(exc), 503)
    except Exception as exc:  # noqa: BLE001
        return _error(f"Calculation error: {exc}", 422)
    _record(idea, "view", snapshot_id=(bundle.get("snapshot") or {}).get("id"), dedupe_minutes=30)
    favorite = IdeaFavorite.objects.filter(idea=idea).exists()
    return JsonResponse({
        "idea": _serialize_idea(
            {
                "id": spec["id"], "db_id": idea.id, "title": spec["title"], "series": spec["series"],
                "metric": spec["metric"], "chart_type": spec["chart_type"],
                "chart_name": spec.get("chart_name") or spec["chart_type"],
                "entity_type": spec["entity_type"], "required_data": spec.get("required_data") or [],
                "filters": spec.get("filters") or [], "data_status": spec.get("data_status"),
                "status": evidence.get("status", spec.get("data_status")),
                "available": bool(evidence.get("available")),
                "status_note": spec.get("status_note") or "", "blocked_reason": spec.get("blocked_reason") or "",
                "visual_clarity": spec.get("visual_clarity", 80), "temporal_scope": spec.get("temporal_scope"),
                "is_custom": bool(spec.get("is_custom")), "base_id": spec.get("base_id"),
                "headline": evidence.get("headline"), "subtitle": evidence.get("subtitle"),
                "findings": evidence.get("findings") or [], "sample_text": evidence.get("sample_text"),
                "units": evidence.get("units"), "config": config,
                "selected_fixture": (evidence.get("resolved") or {}).get("selected_fixture"),
                "distinctiveness": evidence.get("distinctiveness", 0),
                "reliability": evidence.get("reliability", 0),
            },
            favorite,
        ),
        "evidence": m3.public_evidence(evidence),
        "config": config,
        "history": _history(idea),
        "favorite": favorite,
        "can_preview": bool(evidence.get("available")),
        "can_create": bool(evidence.get("available")),
        "data": {
            "season": bundle.get("season"),
            "snapshot": bundle.get("snapshot"),
            "source": bundle.get("source"),
        },
    })


@csrf_protect
@require_POST
def idea_preview(request, permanent_id: int):
    idea = _idea_row(permanent_id)
    try:
        payload = _json_body(request)
        bundle = m3.get_current_bundle()
        config = m4_ideas.normalize_config(permanent_id, bundle, payload.get("config"))
        evidence = m4_ideas.build_evidence(permanent_id, bundle, config)
    except ValueError as exc:
        return _error(str(exc), 400)
    except m3.BundleError as exc:
        return _error(str(exc), 503)
    except Exception as exc:  # noqa: BLE001
        return _error(f"Calculation error: {exc}", 422)
    html = m3.render_evidence_html(evidence, evidence.get("headline"), evidence.get("subtitle"))
    if evidence.get("available"):
        _record(idea, "preview", snapshot_id=(bundle.get("snapshot") or {}).get("id"), dedupe_minutes=5)
    return JsonResponse({
        "html": html,
        "evidence": m3.public_evidence(evidence),
        "status": evidence.get("status"),
        "available": bool(evidence.get("available")),
        "reason": evidence.get("unavailable_message") or "",
        "config": config,
        "headline": evidence.get("headline"),
        "subtitle": evidence.get("subtitle"),
        "captions": evidence.get("captions"),
        "warnings": evidence.get("warnings") or [],
    })


@csrf_protect
@require_POST
def idea_favorite(request, permanent_id: int):
    idea = _idea_row(permanent_id)
    existing = IdeaFavorite.objects.filter(idea=idea).first()
    if existing:
        existing.delete()
        _record(idea, "unfavorite")
        favorite = False
    else:
        IdeaFavorite.objects.create(idea=idea)
        _record(idea, "favorite")
        favorite = True
    return JsonResponse({"favorite": favorite, "id": permanent_id})


@csrf_protect
@require_POST
def idea_duplicate(request, permanent_id: int):
    idea = _idea_row(permanent_id)
    spec = m4_ideas.get_spec(permanent_id)
    try:
        payload = _json_body(request)
    except ValueError as exc:
        return _error(str(exc), 400)
    title = str(payload.get("title") or f"{spec['title']} (custom)").strip()[:240]
    base_permanent = spec.get("base_id") or spec["id"]
    base_row = ContentIdea.objects.filter(permanent_id=base_permanent).first() or idea
    highest = ContentIdea.objects.filter(is_custom=True).aggregate(value=Max("permanent_id"))["value"] or 1000
    custom = ContentIdea.objects.create(
        permanent_id=highest + 1,
        title=title,
        series=spec["series"],
        is_custom=True,
        base_idea=base_row,
        metric=spec["metric"],
        description=payload.get("description") or spec["metric"],
        chart_type=spec["chart_type"],
        entity_type=spec["entity_type"],
        calculation_key=spec["calculation"],
        required_data=spec.get("required_data") or [],
        filters=spec.get("filters") or [],
        data_status=spec.get("data_status") or "available",
        status_note=spec.get("status_note") or "",
        blocked_reason=spec.get("blocked_reason") or "",
        visual_clarity=spec.get("visual_clarity", 80),
        temporal_scope=spec.get("temporal_scope") or "current",
    )
    _record(base_row, "duplicate", metadata={"custom_id": custom.permanent_id})
    return JsonResponse({
        "ok": True,
        "idea": {
            "id": custom.permanent_id,
            "title": custom.title,
            "base_id": base_permanent,
            "series": custom.series,
            "open_url": f"/ideas/{custom.permanent_id}",
        },
    }, status=201)


@csrf_protect
@require_POST
def idea_create(request, permanent_id: int):
    idea = _idea_row(permanent_id)
    try:
        payload = _json_body(request)
        bundle = m3.get_current_bundle()
        config = m4_ideas.normalize_config(permanent_id, bundle, payload.get("config"))
        evidence = m4_ideas.build_evidence(permanent_id, bundle, config)
    except ValueError as exc:
        return _error(str(exc), 400)
    except m3.BundleError as exc:
        return _error(str(exc), 503)
    except Exception as exc:  # noqa: BLE001
        return _error(f"Calculation error: {exc}", 422)
    if not evidence.get("available"):
        return _error(
            evidence.get("unavailable_message") or "This idea has no usable evidence in the current bundle.",
            422,
            warnings=evidence.get("warnings") or [],
        )
    snapshot_id = (bundle.get("snapshot") or {}).get("id")
    snapshot = DataSnapshot.objects.filter(pk=snapshot_id).first() if snapshot_id else None
    spec = m4_ideas.get_spec(permanent_id)
    fixture = (evidence.get("resolved") or {}).get("selected_fixture")
    default_name = (
        f"{spec['title']} · {fixture.get('home_short')} vs {fixture.get('away_short')}"
        if fixture else f"{spec['title']} · {bundle['source'].get('data_date') or 'Draft'}"
    )
    name = str(payload.get("name") or default_name).strip()[:200]
    project = Project.objects.create(
        name=name,
        template_key=m4_ideas.template_key(permanent_id),
        series=spec["series"],
        snapshot=snapshot,
        data_bundle=bundle,
        config=config,
        evidence=m3.public_evidence(evidence),
        headline=evidence.get("headline") or spec["title"],
        subtitle=evidence.get("subtitle") or "",
        captions=evidence.get("captions") or {},
        claims_stale=False,
    )
    _record(idea, "create", snapshot_id=snapshot_id, metadata={"project_id": project.id})
    return JsonResponse({
        "ok": True,
        "project": {
            "id": project.id,
            "name": project.name,
            "template_key": project.template_key,
            "series": project.series,
            "headline": project.headline,
            "preview_url": f"/studio/render/{project.id}/",
            "editor_url": f"/projects/{project.id}",
        },
    }, status=201)


@require_GET
def discovery(request):
    try:
        bundle = m3.get_current_bundle()
    except m3.BundleError as exc:
        return _error(str(exc), 503)
    series = (request.GET.get("series") or "").strip().lower() or None
    try:
        limit = max(1, min(50, int(request.GET.get("limit", 20))))
    except ValueError:
        limit = 20
    include_saved = request.GET.get("include_saved") in ("1", "true", "yes")
    result = m4_discovery.rank(bundle, series=series, limit=limit, include_saved=include_saved)
    favorites = _favorite_ids()
    for candidate in result.get("candidates", []):
        candidate["favorite"] = candidate["id"] in favorites
    return JsonResponse(result)


@csrf_protect
@require_POST
def discovery_save(request, permanent_id: int):
    idea = _idea_row(permanent_id)
    IdeaFavorite.objects.get_or_create(idea=idea)
    _record(idea, "saved_candidate", metadata={"source": "discovery"})
    return JsonResponse({"ok": True, "saved": True, "favorite": True, "id": permanent_id})


@csrf_protect
@require_POST
def discovery_dismiss(request, permanent_id: int):
    idea = _idea_row(permanent_id)
    _record(idea, "dismiss", metadata={"source": "discovery"})
    return JsonResponse({"ok": True, "dismissed": True, "id": permanent_id})


@csrf_protect
@require_POST
def idea_open(request, permanent_id: int):
    idea = _idea_row(permanent_id)
    _record(idea, "open", dedupe_minutes=30)
    return JsonResponse({"ok": True, "id": permanent_id})


@require_GET
def matrix(request):
    _ensure_registry_rows()
    try:
        bundle = m3.get_current_bundle()
    except m3.BundleError as exc:
        return _error(str(exc), 503)
    rows = m4_ideas.matrix_rows(bundle)
    favorites = _favorite_ids()
    render_rows, render_path = _latest_render_matrix()
    counts = _counts(rows, favorites)
    if render_rows:
        counts["rendered"] = sum(1 for row in render_rows.values() if row.get("rendered"))
        counts["rendered_ok"] = sum(1 for row in render_rows.values() if row.get("overflow_ok"))
        counts["render_failures"] = sum(
            1
            for row in render_rows.values()
            if row.get("status") in ("available", "partial")
            and (not row.get("rendered") or not row.get("overflow_ok") or (row.get("chart_nodes") or 0) <= 0)
        )
    else:
        counts["rendered"] = 0
        counts["rendered_ok"] = 0
        counts["render_failures"] = 0
    return JsonResponse({
        "weights": m4_discovery.WEIGHTS,
        "counts": counts,
        "render_matrix": render_path,
        "rows": [_serialize_idea(row, row["id"] in favorites, render_rows.get(row["id"])) for row in rows],
    })
