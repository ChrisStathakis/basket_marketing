"""M9.9 local Render Queue & Export Center API.

Local Studio only: persistent queue status, worker status/start, per-render
detail, cancel/retry, MP4 download and complete ZIP export bundles. No
publishing, external scheduling, network calls or M9.10 features.
"""
from __future__ import annotations

import json
from pathlib import Path

from django.http import FileResponse, JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST

from analytics import m9_studio_api
from analytics.services import m9_queue, m9_studio
from content.models import VideoRenderVersion


def _json_body(request) -> dict:
    if not request.body:
        return {}
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise m9_studio.StudioError("Request body must be valid JSON.", code="invalid_json", status=400) from exc
    if not isinstance(payload, dict):
        raise m9_studio.StudioError("Request body must be a JSON object.", code="invalid_json", status=400)
    return payload


def _error(message: str, status: int = 400, **extra) -> JsonResponse:
    return JsonResponse({"ok": False, "error": message, **extra}, status=status)


def _row_or_404(render_id: int) -> VideoRenderVersion:
    row = VideoRenderVersion.objects.select_related("composition").filter(pk=render_id).first()
    if row is None:
        raise m9_studio.StudioError("Render version not found.", code="not_found", status=404)
    return row


def _ordered_rows(rows: list[VideoRenderVersion], qmap: dict[int, int]) -> list[VideoRenderVersion]:
    active = {"preparing": 0, "rendering": 1, "encoding": 2, "validating": 3}
    def key(row):
        if row.status in active:
            return (0, active[row.status], row.started_at or row.created_at, row.id)
        if row.status == "queued":
            return (1, qmap.get(row.id, 999999), row.id)
        return (2, -int(row.created_at.timestamp()) if row.created_at else 0, -row.id)
    return sorted(rows, key=key)


@require_GET
def export_center_view(request):
    try:
        m9_queue.ensure_worker()
        m9_queue.recover_stale(current_row_id=m9_queue.worker_status().get("current_render_id"))
        qs = VideoRenderVersion.objects.select_related("composition").all()
        status_filter = str(request.GET.get("status") or "").strip().lower()
        profile_filter = str(request.GET.get("profile") or "").strip()
        comp_filter = request.GET.get("composition_id")
        if status_filter:
            if status_filter not in m9_queue.STATUS_ORDER:
                raise m9_studio.StudioError(f"Unknown render status filter: {status_filter}.", code="invalid_status", status=422)
            qs = qs.filter(status=status_filter)
        if profile_filter:
            qs = qs.filter(profile=m9_queue.normalize_profile(profile_filter))
        if comp_filter not in (None, ""):
            try:
                qs = qs.filter(composition_id=int(comp_filter))
            except (TypeError, ValueError) as exc:
                raise m9_studio.StudioError("composition_id must be an integer.", code="invalid_composition", status=422) from exc
        rows = list(qs.order_by("-created_at", "-id")[:200])
        qmap = m9_queue.queue_positions()
        ordered = _ordered_rows(rows, qmap)
        renders = [m9_studio._render_summary(r, queue_positions_map=qmap, light=True) for r in ordered]
        counts = m9_queue.queue_counts()
        worker = m9_queue.worker_status()
        return JsonResponse({
            "ok": True,
            "worker": worker,
            "queue": {"concurrency": m9_queue.CONCURRENCY, "persistent": True, "states": m9_queue.STATUS_ORDER, "counts": counts, "queue_depth": counts.get("queued", 0), "active_render_id": worker.get("current_render_id")},
            "profiles": m9_queue.profiles_payload(),
            "default_profile": m9_queue.DEFAULT_PROFILE,
            "crf_range": list(m9_queue.ALLOWED_CRF),
            "counts": counts,
            "filters": {"status": status_filter, "profile": profile_filter, "composition_id": comp_filter},
            "count": len(renders),
            "renders": renders,
            "export_center_url": "/exports#render-queue",
        })
    except Exception as exc:  # noqa: BLE001
        return m9_studio_api._exception_response(exc)


@require_GET
def render_detail_view(request, render_id: int):
    try:
        row = _row_or_404(render_id)
        return JsonResponse({"ok": True, "render": m9_studio._render_summary(row)})
    except Exception as exc:  # noqa: BLE001
        return m9_studio_api._exception_response(exc)


@csrf_protect
@require_POST
def render_cancel_view(request, render_id: int):
    try:
        row = _row_or_404(render_id)
        result = m9_queue.cancel_render_row(row)
        row.refresh_from_db()
        return JsonResponse({**result, "render": m9_studio._render_summary(row)}, status=202)
    except Exception as exc:  # noqa: BLE001
        return m9_studio_api._exception_response(exc)


@csrf_protect
@require_POST
def render_retry_view(request, render_id: int):
    try:
        m9_queue.ensure_worker()
        row = _row_or_404(render_id)
        payload = _json_body(request)
        new_row = m9_queue.retry_render_row(row, profile=payload.get("profile"), crf=payload.get("crf"))
        return JsonResponse({"ok": True, "render": m9_studio._render_summary(new_row), "retry_of": row.id}, status=202)
    except Exception as exc:  # noqa: BLE001
        return m9_studio_api._exception_response(exc)


@require_GET
def render_download_view(request, render_id: int):
    try:
        row = _row_or_404(render_id)
        if row.status != "completed":
            return _error("This export is not completed, so there is no MP4 to download.", 409, code="render_not_completed")
        path = Path(row.mp4_path or "")
        if not path.is_file():
            return _error("The completed export file is missing from local disk. Re-export the composition.", 404, code="render_file_missing")
        response = FileResponse(open(path, "rb"), as_attachment=True, filename=path.name, content_type="video/mp4")
        response["Content-Length"] = str(path.stat().st_size)
        response["Cache-Control"] = "no-store"
        return response
    except Exception as exc:  # noqa: BLE001
        return m9_studio_api._exception_response(exc)


@require_GET
def render_zip_view(request, render_id: int):
    try:
        row = _row_or_404(render_id)
        info = m9_queue.build_render_bundle(row)
        path = Path(info["path"])
        response = FileResponse(open(path, "rb"), as_attachment=True, filename=info["filename"], content_type="application/zip")
        response["Content-Length"] = str(path.stat().st_size)
        response["Cache-Control"] = "no-store"
        return response
    except Exception as exc:  # noqa: BLE001
        return m9_studio_api._exception_response(exc)


@csrf_protect
@require_POST
def worker_start_view(request):
    try:
        worker = m9_queue.ensure_worker()
        return JsonResponse({"ok": True, "worker": worker, "counts": m9_queue.queue_counts()})
    except Exception as exc:  # noqa: BLE001
        return m9_studio_api._exception_response(exc)
