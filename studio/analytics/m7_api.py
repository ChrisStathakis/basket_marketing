"""M7 local Studio API: on-demand Wednesday/Sunday generation, progress jobs,
cancellation/retry and idempotent Draft creation. No publishing or scheduling."""
from __future__ import annotations

import json

from django.http import Http404, JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST

from analytics.services import m7_generate
from content.models import GenerationJob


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


def _parse_bool(value) -> bool:
    return str(value or "").strip().lower() in ("1", "true", "yes", "on")


def _job_or_404(job_id: int) -> GenerationJob:
    job = GenerationJob.objects.filter(pk=job_id).first()
    if not job:
        raise Http404("Generation job not found.")
    return job


@require_GET
def data_status_view(request):
    try:
        bundle, mode, warnings = m7_generate.load_validated_bundle(refresh=_parse_bool(request.GET.get("refresh")))
    except m7_generate.M7Error as exc:
        return _error(str(exc), exc.status, **exc.extra)
    return JsonResponse({"ok": True, **m7_generate.data_status(bundle, mode, warnings)})


@require_GET
def wednesday_candidates_view(request):
    try:
        bundle, mode, warnings = m7_generate.load_validated_bundle(refresh=_parse_bool(request.GET.get("refresh")))
        payload = m7_generate.wednesday_candidates(
            bundle,
            target_date=request.GET.get("target_date") or None,
            data_mode=mode,
            data_warnings=warnings,
        )
    except m7_generate.M7Error as exc:
        return _error(str(exc), exc.status, **exc.extra)
    return JsonResponse(payload)


@csrf_protect
@require_POST
def preview_view(request):
    try:
        payload = _json_body(request)
        idea_id = int(payload.get("idea_id"))
    except (TypeError, ValueError, ValueError):
        return _error("idea_id is required.", 400)
    try:
        bundle, _mode, _warnings = m7_generate.load_validated_bundle()
        result = m7_generate.preview_concept(bundle, idea_id, payload.get("config") if isinstance(payload.get("config"), dict) else None)
    except m7_generate.M7Error as exc:
        return _error(str(exc), exc.status, **exc.extra)
    except Exception as exc:  # noqa: BLE001
        return _error(f"Preview failed: {exc}", 422)
    return JsonResponse(result)


@require_GET
def sunday_workbench_view(request):
    try:
        bundle, mode, warnings = m7_generate.load_validated_bundle(refresh=_parse_bool(request.GET.get("refresh")))
        payload = m7_generate.sunday_workbench(
            bundle,
            publication_sunday=request.GET.get("publication_sunday") or None,
            data_mode=mode,
            data_warnings=warnings,
        )
    except m7_generate.M7Error as exc:
        return _error(str(exc), exc.status, **exc.extra)
    return JsonResponse(payload)


@csrf_protect
@require_POST
def sunday_angles_view(request):
    try:
        payload = _json_body(request)
        bundle, mode, warnings = m7_generate.load_validated_bundle(refresh=bool(payload.get("refresh")))
        result = m7_generate.sunday_angles(
            bundle,
            publication_sunday=payload.get("publication_sunday"),
            game_ids=payload.get("game_ids") or [],
            data_mode=mode,
            data_warnings=warnings,
        )
    except ValueError as exc:
        return _error(str(exc), 400)
    except m7_generate.M7Error as exc:
        return _error(str(exc), exc.status, **exc.extra)
    return JsonResponse(result)


@csrf_protect
@require_POST
def jobs_create(request):
    try:
        payload = _json_body(request)
        request_payload = payload.get("request") if isinstance(payload.get("request"), dict) else {}
        job, created = m7_generate.create_job(
            payload.get("series"),
            payload.get("idempotency_key"),
            request_payload,
        )
    except ValueError as exc:
        return _error(str(exc), 400)
    except m7_generate.M7Error as exc:
        return _error(str(exc), exc.status, **exc.extra)
    return JsonResponse({"ok": True, "created": created, "job": m7_generate.serialize_job(job)}, status=201 if created else 200)


@require_GET
def jobs_list(request):
    rows = GenerationJob.objects.all()
    series = str(request.GET.get("series") or "").strip().lower()
    if series:
        rows = rows.filter(series=series)
    return JsonResponse({"ok": True, "results": [m7_generate.serialize_job(job) for job in rows[:20]]})


@require_GET
def job_detail(request, job_id: int):
    job = _job_or_404(job_id)
    return JsonResponse({"ok": True, "job": m7_generate.serialize_job(job)})


@csrf_protect
@require_POST
def job_run(request, job_id: int):
    job = _job_or_404(job_id)
    try:
        job = m7_generate.run_job(job.id)
    except m7_generate.M7Error as exc:
        return _error(str(exc), exc.status, **exc.extra)
    body = {"ok": job.status == "completed", "job": m7_generate.serialize_job(job)}
    if job.status != "completed":
        body["error"] = job.error or ("Generation cancelled." if job.status == "cancelled" else "Generation failed.")
    return JsonResponse(body, status=201 if job.status == "completed" else 200)


@csrf_protect
@require_POST
def job_cancel(request, job_id: int):
    job = _job_or_404(job_id)
    job = m7_generate.cancel_job(job)
    return JsonResponse({"ok": True, "job": m7_generate.serialize_job(job)})


@csrf_protect
@require_POST
def job_retry(request, job_id: int):
    job = _job_or_404(job_id)
    if job.status == "completed":
        return JsonResponse({"ok": True, "job": m7_generate.serialize_job(job), "already_completed": True})
    if job.status not in ("failed", "cancelled"):
        return _error("Only failed or cancelled jobs can be retried. Use run for queued jobs.", 409, job=m7_generate.serialize_job(job))
    job = m7_generate.retry_job(job)
    return JsonResponse({"ok": True, "job": m7_generate.serialize_job(job)})
