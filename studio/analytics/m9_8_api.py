"""M9.8 local Studio API: format/reel options, reel preview, package list/detail,
complete package ZIP download and explicit regenerate. Local only; no publishing,
external scheduling, queue or external calls.
"""
from __future__ import annotations

import json
from pathlib import Path

from django.http import FileResponse, Http404, JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST

from analytics.services import m7_generate, m9_8_generate, m9_convert, m9_video_templates
from content.models import GenerationPackage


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
    return JsonResponse({"ok": False, "error": message, **extra}, status=status)


def _exception_response(exc: Exception) -> JsonResponse:
    if isinstance(exc, m7_generate.M7Error):
        return _error(str(exc), exc.status, code=(exc.extra or {}).get("code", "m7_error"), details=(exc.extra or {}).get("details") or {})
    if isinstance(exc, m9_video_templates.TemplateError):
        return _error(exc.message, exc.status, code=exc.code, details=exc.details or {})
    if isinstance(exc, m9_convert.ConversionError):
        return _error(exc.message, exc.status, code=exc.code, details=exc.details or {})
    if isinstance(exc, ValueError):
        return _error(str(exc), 400, code="invalid_json")
    return _error(f"Unexpected generation API error: {type(exc).__name__}: {exc}", 500, code="internal_error")


def _package_or_404(package_id: int) -> GenerationPackage:
    pkg = GenerationPackage.objects.filter(pk=package_id).first()
    if not pkg:
        raise Http404("Generation package not found.")
    return pkg


def _parse_ids(value) -> list[int]:
    if value in (None, ""):
        return []
    if isinstance(value, (list, tuple)):
        return [int(x) for x in value]
    out = []
    for part in str(value).split(","):
        part = part.strip()
        if part:
            out.append(int(part))
    return out


@require_GET
def formats_view(request):
    try:
        bundle, _mode, _warnings = m7_generate.load_validated_bundle(refresh=False)
        idea_id = request.GET.get("idea_id")
        fixture_id = request.GET.get("fixture_id")
        payload = m9_8_generate.format_options_payload(
            request.GET.get("series"),
            idea_id=int(idea_id) if idea_id not in (None, "") else None,
            fixture_id=int(fixture_id) if fixture_id not in (None, "") else None,
            fixture_ids=_parse_ids(request.GET.get("fixture_ids")),
            bundle=bundle,
        )
        return JsonResponse(payload)
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@csrf_protect
@require_POST
def reel_preview_view(request):
    try:
        payload = _json_body(request)
        bundle, _mode, _warnings = m7_generate.load_validated_bundle(refresh=False)
        result = m9_8_generate.reel_preview_payload(payload.get("series"), payload, bundle=bundle)
        return JsonResponse(result)
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@require_GET
def packages_view(request):
    try:
        series = str(request.GET.get("series") or "").strip().lower() or None
        if series and series not in (m7_generate.WEDNESDAY_SERIES, m7_generate.SUNDAY_SERIES):
            return _error("series must be wednesday or sunday.", 400, code="invalid_series")
        rows = m9_8_generate.list_packages(series)
        return JsonResponse({"ok": True, "count": len(rows), "results": rows, "formats": {"wednesday": m9_8_generate.WEDNESDAY_FORMATS, "sunday": m9_8_generate.SUNDAY_FORMATS}, "audio_presets": m9_8_generate.AUDIO_PRESETS})
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@require_GET
def package_detail_view(request, package_id: int):
    try:
        pkg = _package_or_404(package_id)
        return JsonResponse({"ok": True, "package": m9_8_generate.serialize_package(pkg, light=False)})
    except Http404:
        return _error("Generation package not found.", 404, code="package_not_found")
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@require_GET
def package_manifest_view(request, package_id: int):
    try:
        pkg = _package_or_404(package_id)
        return JsonResponse({"ok": True, "manifest": m9_8_generate.serialize_package(pkg, light=False)})
    except Http404:
        return _error("Generation package not found.", 404, code="package_not_found")
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@require_GET
def package_download_view(request, package_id: int):
    try:
        pkg = _package_or_404(package_id)
        info = m9_8_generate.package_zip(pkg)
        path = Path(info["path"])
        if not path.is_file():
            return _error("Complete package ZIP could not be built.", 500, code="package_zip_missing")
        response = FileResponse(open(path, "rb"), as_attachment=True, filename=info["filename"], content_type="application/zip")
        response["Content-Length"] = str(path.stat().st_size)
        response["Cache-Control"] = "no-store"
        return response
    except Http404:
        return _error("Generation package not found.", 404, code="package_not_found")
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@csrf_protect
@require_POST
def package_regenerate_view(request, package_id: int):
    try:
        pkg = _package_or_404(package_id)
        job = m9_8_generate.regenerate_package(pkg)
        return JsonResponse({"ok": True, "job": m7_generate.serialize_job(job), "source_package_id": pkg.id}, status=201)
    except Http404:
        return _error("Generation package not found.", 404, code="package_not_found")
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)
