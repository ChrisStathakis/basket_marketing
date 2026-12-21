"""M9.7 local Audio Library API: asset listing/import/rename/delete/stream."""
from __future__ import annotations

import json
from pathlib import Path

from django.http import FileResponse, JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST

from analytics.services import m9_audio
from analytics.services.m9_audio import AudioError
from content.models import AudioAsset


def _json_body(request) -> dict:
    if not request.body:
        return {}
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AudioError("Request body must be valid JSON.", code="invalid_json", status=400) from exc
    if not isinstance(payload, dict):
        raise AudioError("Request body must be a JSON object.", code="invalid_json", status=400)
    return payload


def _error(message: str, status: int = 400, **extra) -> JsonResponse:
    return JsonResponse({"ok": False, "error": message, **extra}, status=status)


def _exception_response(exc: Exception) -> JsonResponse:
    if isinstance(exc, AudioError):
        return _error(exc.message, exc.status, code=exc.code, details=exc.details)
    return _error(f"Unexpected audio library error: {type(exc).__name__}: {exc}", 500, code="internal_error")


def _asset_or_404(asset_id: int) -> AudioAsset:
    asset = AudioAsset.objects.filter(pk=asset_id).first()
    if not asset:
        raise AudioError("Audio asset not found.", code="audio_asset_not_found", status=404)
    return asset


@require_GET
def assets_view(request):
    try:
        items = m9_audio.list_assets(
            category=(request.GET.get("category") or "").strip().lower() or None,
            q=(request.GET.get("q") or "").strip() or None,
            source=(request.GET.get("source") or "").strip().lower() or None,
        )
        all_items = m9_audio.list_assets()
        by_cat: dict[str, int] = {}
        for a in all_items:
            by_cat[a["category"]] = by_cat.get(a["category"], 0) + 1
        return JsonResponse({
            "ok": True, "assets": items,
            "summary": {
                "total": len(all_items), "filtered": len(items), "builtin": sum(1 for a in all_items if a["is_builtin"]),
                "uploads": sum(1 for a in all_items if not a["is_builtin"]), "by_category": by_cat,
                "categories": ["music", "sfx", "narration", "other"],
            },
            "contract": m9_audio.verification_contract(),
        })
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@require_GET
def asset_detail_view(request, asset_id: int):
    try:
        m9_audio.ensure_builtin_audio_library()
        asset = _asset_or_404(asset_id)
        refs = m9_audio._asset_references(asset.id)
        return JsonResponse({"ok": True, "asset": m9_audio.public_asset(asset), "references": refs})
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@csrf_protect
@require_POST
def asset_upload_view(request):
    try:
        uploaded = request.FILES.get("file")
        asset = m9_audio.import_audio_file(
            uploaded,
            name=str(request.POST.get("name") or ""),
            category=str(request.POST.get("category") or "music"),
            credit=str(request.POST.get("credit") or ""),
            license=str(request.POST.get("license") or ""),
            source_url=str(request.POST.get("source_url") or ""),
            notes=str(request.POST.get("notes") or ""),
        )
        return JsonResponse({"ok": True, "asset": m9_audio.public_asset(asset), "message": f"Imported “{asset.name}” ({asset.duration_seconds:.2f}s, {asset.format_name}) into the local Audio Library. Original file preserved."}, status=201)
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@require_GET
def asset_file_view(request, asset_id: int):
    try:
        asset = _asset_or_404(asset_id)
        path = m9_audio.resolve_asset_path(asset)
        if not path.is_file():
            raise AudioError(f"Audio file for “{asset.name}” is missing from local storage.", code="audio_file_missing", status=404)
        response = FileResponse(open(path, "rb"), as_attachment=False, filename=path.name, content_type=asset.mime_type or "application/octet-stream")
        response["Content-Length"] = str(path.stat().st_size)
        response["Cache-Control"] = "no-store"
        return response
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@csrf_protect
@require_POST
def asset_rename_view(request, asset_id: int):
    try:
        payload = _json_body(request)
        asset = m9_audio.update_asset_metadata(asset_id, payload)
        return JsonResponse({"ok": True, "asset": m9_audio.public_asset(asset), "message": f"Updated metadata for “{asset.name}”. Existing composition references stay valid."})
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)


@csrf_protect
@require_POST
def asset_delete_view(request, asset_id: int):
    try:
        result = m9_audio.delete_asset(asset_id)
        return JsonResponse({"ok": True, **result, "message": "Audio asset deleted from the local library; no composition references it."})
    except Exception as exc:  # noqa: BLE001
        return _exception_response(exc)
