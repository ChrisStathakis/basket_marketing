"""M9.4 local Video Studio API.

All endpoints are local Studio-only. No publishing, external calls, credentials
or queue infrastructure are involved. Multi-scene preview/export uses the shared
deterministic M9.4 composition document.
"""
from __future__ import annotations

import json
from pathlib import Path

from django.http import FileResponse, HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from analytics.services import m9_convert, m9_studio, m9_studio_data
from analytics.services.m9_studio_data import StudioConfigError, StudioDataError


def _json_body(request) -> dict:
    if not request.body:
        return {}
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise StudioError("Request body must be valid JSON.", code="invalid_json", status=400) from exc
    if not isinstance(payload, dict):
        raise StudioError("Request body must be a JSON object.", code="invalid_json", status=400)
    return payload


StudioError = m9_studio.StudioError


def _ensure_queue() -> None:
    """Start the local render queue worker lazily when Studio is used."""
    try:
        from analytics.services import m9_queue
        m9_queue.ensure_worker()
    except Exception:  # noqa: BLE001
        pass


def _error(message: str, status: int = 400, **extra) -> JsonResponse:
    return JsonResponse({"ok": False, "error": message, **extra}, status=status)


def _exception_response(exc: Exception) -> JsonResponse:
    from analytics.services import m9_audio, m9_video_templates
    if isinstance(exc, m9_audio.AudioError):
        return _error(exc.message, exc.status, code=exc.code, details=exc.details)
    if isinstance(exc, m9_video_templates.TemplateError):
        return _error(exc.message, exc.status, code=exc.code, details=exc.details)
    if isinstance(exc, m9_convert.ConversionError):
        return _error(exc.message, exc.status, code=exc.code, details=exc.details)
    if isinstance(exc, StudioConfigError):
        return _error(exc.message, 422, code=exc.code, field=exc.field, details=exc.details)
    if isinstance(exc, StudioDataError):
        return _error(exc.message, 422, code=getattr(exc, "code", "insufficient_data"), details=getattr(exc, "details", {}))
    if isinstance(exc, m9_studio.StudioError):
        return _error(exc.message, exc.status, code=exc.code, details=exc.details)
    return _error(f"Unexpected Studio error: {type(exc).__name__}: {exc}", 500, code="internal_error")


@require_GET
def templates_view(request):
    _ensure_queue()
    from analytics.services import m9_queue
    templates = []
    for key in m9_studio_data.TEMPLATE_ORDER:
        meta = m9_studio_data.template_public_meta(key)
        templates.append(meta)
    return JsonResponse({
        "ok": True,
        "templates": templates,
        "approved_gallery_url": m9_studio.APPROVED_GALLERY_URL,
        "approved_gallery_label": "Approved M9.3 v2 examples",
        "export_profiles": m9_queue.profiles_payload(),
        "default_profile": m9_queue.DEFAULT_PROFILE,
        "crf_range": list(m9_queue.ALLOWED_CRF),
        "queue": {"persistent": True, "concurrency": m9_queue.CONCURRENCY, "states": m9_queue.STATUS_ORDER},
        "export_spec": {"width": 1080, "height": 1920, "fps": 30, "codec": "H.264 High yuv420p", "crf": 19, "faststart": True, "audio": False, "audio_default": "silent (no audio stream)", "audio_enabled": "AAC stereo 48 kHz, peak protected, trimmed/mixed to planned video duration", "profiles": m9_queue.PROFILE_ORDER, "crf_range": list(m9_queue.ALLOWED_CRF)},
    })


@csrf_protect
@require_http_methods(["GET", "POST"])
def compositions_view(request):
    _ensure_queue()
    if request.method == "GET":
        return JsonResponse({"ok": True, "compositions": m9_studio.list_compositions()})
    try:
        payload = _json_body(request)
        template_key = str(payload.get("template_key") or "").strip().upper()
        if not template_key:
            raise StudioError("template_key is required (V01-V06).", code="invalid_template", status=400)
        comp = m9_studio.create_composition(template_key, payload.get("name"))
        return JsonResponse({"ok": True, "composition": m9_studio.serialize_composition(comp, include_detail=True), "editor_url": f"/video/{comp.id}"}, status=201)
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@require_GET
def composition_detail_view(request, composition_id: int):
    _ensure_queue()
    try:
        comp = m9_studio.get_composition(composition_id)
        return JsonResponse({"ok": True, "composition": m9_studio.serialize_composition(comp, include_detail=True)})
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@csrf_protect
@require_POST
def composition_rename_view(request, composition_id: int):
    try:
        comp = m9_studio.get_composition(composition_id)
        payload = _json_body(request)
        comp = m9_studio.rename_composition(comp, payload.get("name"))
        return JsonResponse({"ok": True, "composition": m9_studio.serialize_composition(comp, include_detail=True)})
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@csrf_protect
@require_POST
def composition_duplicate_view(request, composition_id: int):
    try:
        comp = m9_studio.get_composition(composition_id)
        clone = m9_studio.duplicate_composition(comp)
        return JsonResponse({"ok": True, "composition": m9_studio.serialize_composition(clone, include_detail=True), "editor_url": f"/video/{clone.id}"}, status=201)
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


def _save(request, composition_id: int, *, autosave: bool):
    try:
        comp = m9_studio.get_composition(composition_id)
        payload = _json_body(request)
        note = str(payload.get("note") or ("Autosaved edits" if autosave else "Manual save"))
        comp = m9_studio.save_composition(comp, payload, autosave=autosave, note=note)
        return JsonResponse({
            "ok": True, "autosaved": autosave,
            "composition": m9_studio.serialize_composition(comp, include_detail=True),
            "saved_at": comp.updated_at.isoformat() if comp.updated_at else None,
        })
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@csrf_protect
@require_POST
def composition_save_view(request, composition_id: int):
    return _save(request, composition_id, autosave=False)


@csrf_protect
@require_POST
def composition_autosave_view(request, composition_id: int):
    return _save(request, composition_id, autosave=True)


@require_GET
def composition_revisions_view(request, composition_id: int):
    try:
        comp = m9_studio.get_composition(composition_id)
        return JsonResponse({"ok": True, "results": [m9_studio._revision_summary(r) for r in comp.revisions.all()[:100]]})
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@csrf_protect
@require_POST
def composition_restore_revision_view(request, composition_id: int, revision_id: int):
    try:
        comp = m9_studio.get_composition(composition_id)
        rev = m9_studio.get_revision(comp, revision_id)
        comp = m9_studio.restore_revision(comp, rev)
        return JsonResponse({"ok": True, "composition": m9_studio.serialize_composition(comp, include_detail=True), "restored_revision_id": revision_id})
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@csrf_protect
@require_POST
def composition_refresh_diff_view(request, composition_id: int):
    try:
        comp = m9_studio.get_composition(composition_id)
        return JsonResponse(m9_studio.refresh_diff(comp))
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@csrf_protect
@require_POST
def composition_refresh_apply_view(request, composition_id: int):
    try:
        comp = m9_studio.get_composition(composition_id)
        payload = _json_body(request)
        result = m9_studio.apply_refresh(comp, payload.get("expected_fingerprint"))
        return JsonResponse(result)
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@csrf_protect
@require_POST
def composition_preview_view(request, composition_id: int):
    try:
        comp = m9_studio.get_composition(composition_id)
        payload = _json_body(request)
        result = m9_studio.preview_document(comp, payload)
        return JsonResponse({"ok": True, "html": result["html"], "meta": result["meta"], "scenes": result["scenes"], "controls": result["controls"], "manual_fields": result["manual_fields"], "scene_defaults": result["scene_defaults"], "control_options": result["control_options"], "audio_plan": result.get("audio_plan"), "audio_resolved": result.get("audio_resolved"), "audio_warnings": result.get("audio_warnings"), "audio_mode": result.get("audio_mode")})
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@require_GET
def composition_document_view(request, composition_id: int):
    try:
        comp = m9_studio.get_composition(composition_id)
        doc, meta = m9_studio.saved_document(comp)
        return HttpResponse(doc, content_type="text/html; charset=utf-8")
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@csrf_protect
@require_POST
def composition_export_view(request, composition_id: int):
    try:
        _ensure_queue()
        comp = m9_studio.get_composition(composition_id)
        payload = _json_body(request)
        profile = payload.get("profile") or payload.get("output_profile")
        priority = payload.get("priority", 0)
        crf = payload.get("crf")
        row = m9_studio.create_render(comp, profile=profile, crf=crf, priority=priority or 0)
        return JsonResponse({"ok": True, "render": m9_studio._render_summary(row), "poll_url": f"/studio-api/v1/m9/studio/compositions/{comp.id}/renders/{row.id}/", "export_center_url": "/exports#render-queue", "queue_position": m9_studio._render_summary(row).get("queue_position")}, status=202)
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@require_GET
def composition_renders_view(request, composition_id: int):
    _ensure_queue()
    try:
        comp = m9_studio.get_composition(composition_id)
        return JsonResponse({"ok": True, "renders": [m9_studio._render_summary(r) for r in comp.renders.all()[:50]]})
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@csrf_protect
@require_POST
def composition_render_cancel_view(request, composition_id: int, render_id: int):
    try:
        comp = m9_studio.get_composition(composition_id)
        result = m9_studio.cancel_render(comp, render_id)
        return JsonResponse(result, status=202)
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@require_GET
def composition_render_detail_view(request, composition_id: int, render_id: int):
    _ensure_queue()
    try:
        comp = m9_studio.get_composition(composition_id)
        row = m9_studio.get_render(comp, render_id)
        return JsonResponse({"ok": True, "render": m9_studio._render_summary(row)})
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@csrf_protect
@require_POST
def composition_render_retry_view(request, composition_id: int, render_id: int):
    try:
        _ensure_queue()
        comp = m9_studio.get_composition(composition_id)
        payload = _json_body(request)
        row = m9_studio.retry_render(comp, render_id, profile=payload.get("profile"), crf=payload.get("crf"))
        return JsonResponse({"ok": True, "render": m9_studio._render_summary(row), "retry_of": render_id, "poll_url": f"/studio-api/v1/m9/studio/compositions/{comp.id}/renders/{row.id}/"}, status=202)
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@require_GET
def composition_render_download_view(request, composition_id: int, render_id: int):
    try:
        comp = m9_studio.get_composition(composition_id)
        row = m9_studio.get_render(comp, render_id)
        if row.status != "completed":
            return _error("This export is not completed, so there is no MP4 to download.", 409, code="render_not_completed")
        path = Path(row.mp4_path or "")
        if not path.exists() or not path.is_file():
            return _error("The completed export file is missing from local disk. Re-export the composition.", 404, code="render_file_missing")
        response = FileResponse(open(path, "rb"), as_attachment=True, filename=path.name, content_type="video/mp4")
        response["Content-Length"] = str(path.stat().st_size)
        return response
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)
