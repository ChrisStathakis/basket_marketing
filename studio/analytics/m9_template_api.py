"""M9.6 Video Template Library API (library/filter/detail/preview/create/for-idea)."""
from __future__ import annotations

import csv
import io
import json
from pathlib import Path

from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST

from analytics.services import m3, m4_catalog, m9_studio, m9_template_audit, m9_video_templates
from analytics.services.m9_video_templates import TemplateError

GALLERY_VERSION = "M9_2026-12-21_library_v1"


def _json_body(request) -> dict:
    if not request.body:
        return {}
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise TemplateError("Request body must be valid JSON.", code="invalid_json", status=400) from exc
    if not isinstance(payload, dict):
        raise TemplateError("Request body must be a JSON object.", code="invalid_json", status=400)
    return payload


def _error(message: str, status: int = 400, **extra) -> JsonResponse:
    return JsonResponse({"ok": False, "error": message, **extra}, status=status)


def _exception_response(exc: Exception) -> JsonResponse:
    if isinstance(exc, TemplateError):
        return _error(exc.message, exc.status, code=exc.code, details=exc.details)
    if isinstance(exc, m9_video_templates.TemplateError):
        return _error(exc.message, exc.status, code=exc.code, details=exc.details)
    if isinstance(exc, m9_studio.StudioError):
        return _error(exc.message, exc.status, code=exc.code, details=exc.details)
    return _error(f"Unexpected template library error: {type(exc).__name__}: {exc}", 500, code="internal_error")


def matrix_path() -> Path:
    return Path(settings.DATA_ROOT) / "exports" / "m9" / "templates" / GALLERY_VERSION / "matrix" / "m9_6_idea_template_matrix.json"


def _load_matrix() -> dict | None:
    path = matrix_path()
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def _template_row_from_matrix(matrix: dict | None, tid: str) -> dict:
    spec = m9_video_templates.TEMPLATE_SPECS[tid]
    meta = m9_video_templates.public_meta_from_spec(tid)
    base = {
        "template_id": tid, "title": spec["title"], "series_scope": spec["series_scope"], "default_seconds": spec["default_seconds"], "durations": spec["durations"],
        "components": spec["components"], "scene_order": spec["scene_order"], "default_idea_id": spec["default_idea_id"],
        "preview_video_url": meta["preview_video_url"], "poster_url": meta["poster_url"], "adaptation": spec["adaptation"],
        "supported_idea_count": len([r for r in (m4_catalog.load_registry()) if tid in m9_video_templates.candidate_template_ids(r)]) if matrix is None else 0,
        "recommended_idea_count": 0, "supported_idea_ids": [], "recommended_idea_ids": [], "full_production_render": None, "idea_sample_count": 0,
    }
    if matrix:
        cov = next((c for c in matrix.get("template_coverage") or [] if c["template_id"] == tid), None)
        if cov:
            base.update({k: cov.get(k) for k in ("supported_idea_count", "recommended_idea_count", "supported_idea_ids", "recommended_idea_ids", "full_production_render", "idea_sample_count", "supported_ideas_by_duration")})
    return base


@require_GET
def library_view(request):
    try:
        matrix = _load_matrix()
        catalog = m9_video_templates.template_catalog()
        entries = []
        for meta in catalog:
            tid = meta["key"]
            entry = {**meta, **_template_row_from_matrix(matrix, tid)}
            entries.append(entry)
        q = str(request.GET.get("q") or "").strip().lower()
        series = str(request.GET.get("series") or "").strip().lower()
        tag = str(request.GET.get("tag") or "").strip().lower()
        duration = request.GET.get("duration") or ""
        adaptation = str(request.GET.get("adaptation") or "").strip().lower()
        idea_raw = request.GET.get("idea_id") or ""
        idea_id = int(idea_raw) if str(idea_raw).isdigit() else None
        idea_row = None
        if idea_id and matrix:
            idea_row = next((r for r in matrix.get("rows") or [] if int(r["id"]) == idea_id), None)
        elif idea_id:
            try:
                comp = m9_video_templates.idea_compatibility(idea_id, m3.get_current_bundle())
                avail = comp.get("availability") or {}
                idea_row = {"id": idea_id, "title": comp["row"].get("title"), "series": comp["row"].get("series"), "supported_templates": comp.get("supported_ids") or [], "recommended_templates": comp.get("recommended") or [], "actual_availability": avail, "templates": comp.get("supported") or {}, "blocker_reason": "" if avail.get("available") else avail.get("reason")}
            except Exception:  # noqa: BLE001
                idea_row = None

        def matches(e):
            etid = e["key"]
            if series and e["series_scope"] not in (series, "both"):
                return False
            if tag and tag not in [t.lower() for t in e.get("tags") or []]:
                return False
            if adaptation and adaptation not in str(e.get("adaptation") or "").lower():
                return False
            if duration:
                try:
                    if int(duration) not in [int(d) for d in e.get("durations") or []]:
                        return False
                except ValueError:
                    return False
            if idea_id:
                if idea_row is None or etid not in (idea_row.get("supported_templates") or []):
                    return False
            if q:
                blob = " ".join([e["id"], e["title"], e["short_title"], e["description"], " ".join(e.get("tags") or []), " ".join(e.get("components") or []), str(e.get("adaptation") or "")]).lower()
                if q not in blob:
                    return False
            return True

        filtered = []
        for e in entries:
            if not matches(e):
                continue
            item = {**e, "variant": "template"}
            if idea_id and idea_row:
                etid = e["key"]
                item["recommended_for_idea"] = etid in (idea_row.get("recommended_templates") or [])
                item["compatible_with_idea"] = etid in (idea_row.get("supported_templates") or [])
                if etid in (idea_row.get("templates") or {}):
                    item["idea_durations"] = idea_row["templates"][etid].get("durations")
            filtered.append(item)
        all_tags = sorted({t for e in entries for t in e.get("tags") or []})
        summary = {
            "template_count": len(entries), "filtered_count": len(filtered), "all_tags": all_tags,
            "duration_options": sorted({d for e in entries for d in e.get("durations") or []}),
            "series_options": ["wednesday", "sunday"],
            "matrix_loaded": bool(matrix), "matrix_counts": (matrix or {}).get("counts"),
            "variants": ["all", "wednesday", "sunday"],
        }
        return JsonResponse({
            "ok": True, "library_version": "M9.6", "gallery_version": GALLERY_VERSION, "templates": filtered, "summary": summary,
            "idea_context": ({"id": idea_row.get("id"), "title": idea_row.get("title"), "series": idea_row.get("series"), "actual_availability": idea_row.get("actual_availability"), "blocker_reason": idea_row.get("blocker_reason"), "supported_templates": idea_row.get("supported_templates"), "recommended_templates": idea_row.get("recommended_templates")} if idea_row else None),
            "gallery_url": f"/studio-exports/m9/templates/{GALLERY_VERSION}/gallery.html",
            "matrix_urls": {"json": f"/studio-exports/m9/templates/{GALLERY_VERSION}/matrix/m9_6_idea_template_matrix.json", "csv": f"/studio-exports/m9/templates/{GALLERY_VERSION}/matrix/m9_6_idea_template_matrix.csv"},
        })
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@require_GET
def template_detail_view(request, template_id: str):
    try:
        spec = m9_video_templates.get_spec(template_id); tid = spec["id"]
        matrix = _load_matrix()
        meta = m9_video_templates.public_meta_from_spec(tid)
        row = _template_row_from_matrix(matrix, tid)
        compatible = []
        if matrix:
            for r in matrix.get("rows") or []:
                if tid in r.get("supported_templates") or []:
                    compatible.append({
                        "id": r["id"], "title": r["title"], "series": r["series"], "chart_type": r["chart_type"], "entity_type": r["entity_type"],
                        "recommended": tid in (r.get("recommended_templates") or []), "durations": (r.get("templates") or {}).get(tid, {}).get("durations") or [],
                        "available": r.get("available"), "blocker_reason": r.get("blocker_reason") or "", "sample_video": (r.get("sample_paths") or {}).get("video"),
                    })
        return JsonResponse({"ok": True, "template": {**meta, **row}, "compatible_ideas": compatible, "default_controls": {"idea_id": spec["default_idea_id"], "duration_seconds": spec["default_seconds"], "style": "editorial"}})
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@csrf_protect
@require_POST
def template_preview_view(request):
    try:
        payload = _json_body(request)
        return JsonResponse(m9_video_templates.template_preview(payload))
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@csrf_protect
@require_POST
def template_create_view(request):
    try:
        payload = _json_body(request)
        comp, compiled = m9_video_templates.create_template_composition(payload)
        return JsonResponse({
            "ok": True, "composition": m9_studio.serialize_composition(comp, include_detail=True),
            "editor_url": f"/video/{comp.id}", "message": f"Created editable composition #{comp.id} from {comp.template_key} {compiled['template']['title']} · {compiled['fit']['scene_count']} scenes · {compiled['target_frames']} frames.",
            "source_meta": compiled["source_meta"],
        }, status=201)
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@require_GET
def for_idea_view(request, idea_id: int):
    try:
        matrix = _load_matrix()
        if matrix:
            row = next((r for r in matrix.get("rows") or [] if int(r["id"]) == int(idea_id)), None)
            if not row:
                raise TemplateError(f"Canonical idea #{idea_id} was not found.", code="unknown_idea", status=404)
            return JsonResponse({"ok": True, "idea": row, "templates": row.get("templates") or {}, "recommended_templates": row.get("recommended_templates") or [], "supported_templates": row.get("supported_templates") or [], "source": "precomputed_matrix"})
        bundle = m3.get_current_bundle(); comp = m9_video_templates.idea_compatibility(idea_id, bundle)
        row = comp["row"]
        return JsonResponse({"ok": True, "idea": {"id": int(idea_id), "title": row.get("title"), "series": row.get("series"), "chart_type": row.get("chart_type"), "actual_availability": comp["availability"], "blocker_reason": "" if comp["availability"]["available"] else comp["availability"]["reason"], "supported_templates": comp["supported_ids"], "recommended_templates": comp["recommended"]}, "templates": comp["supported"], "recommended_templates": comp["recommended"], "supported_templates": comp["supported_ids"], "source": "live_compile_check"})
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)
