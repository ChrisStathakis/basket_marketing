"""M9.5 local Convert Post/Carousel to Reel API (preview, coverage, explicit create)."""
from __future__ import annotations

import json

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST

from analytics.services import m9_convert, m9_studio
from analytics.services.m9_studio_data import StudioConfigError, StudioDataError


def _json_body(request) -> dict:
    if not request.body:
        return {}
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise m9_convert.ConversionError("Request body must be valid JSON.", code="invalid_json", status=400) from exc
    if not isinstance(payload, dict):
        raise m9_convert.ConversionError("Request body must be a JSON object.", code="invalid_json", status=400)
    return payload


def _error(message: str, status: int = 400, **extra) -> JsonResponse:
    return JsonResponse({"ok": False, "error": message, **extra}, status=status)


def _exception_response(exc: Exception) -> JsonResponse:
    from analytics.services import m9_video_templates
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
    return _error(f"Unexpected conversion error: {type(exc).__name__}: {exc}", 500, code="internal_error")


@require_GET
def coverage_view(request):
    return JsonResponse({"ok": True, **m9_convert.coverage_info()})


@csrf_protect
@require_POST
def preview_view(request):
    try:
        payload = _json_body(request)
        return JsonResponse(m9_convert.conversion_preview(payload))
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@csrf_protect
@require_POST
def create_view(request):
    try:
        payload = _json_body(request)
        comp, created = m9_convert.create_converted_composition(payload)
        return JsonResponse(
            {
                "ok": True,
                "created": created,
                "composition": m9_studio.serialize_composition(comp, include_detail=True),
                "editor_url": f"/video/{comp.id}",
                "message": (
                    f"Converted reel #{comp.id} created. Source project/revisions were not changed."
                    if created else
                    f"This exact storyboard is already converted as reel #{comp.id}; opened the existing reel instead of creating a duplicate."
                ),
            },
            status=201 if created else 200,
        )
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)
