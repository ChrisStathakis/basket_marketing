"""M6 local Studio API: public copy studio, export center/packages, project
workflow/calendar and export history. No external publishing or scheduling.
"""
from __future__ import annotations

import json
from pathlib import Path

from django.conf import settings
from django.core.files.utils import validate_file_name
from django.http import FileResponse, Http404, JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST, require_http_methods

from analytics.services import m3, m5_projects, m5_render, m6_calendar, m6_copy, m6_exports, m6_render
from content.models import Project
from exports.models import ExportVersion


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


def _project_or_404(project_id: int) -> Project:
    project = Project.objects.filter(pk=project_id).first()
    if not project:
        raise Http404("Project not found")
    return project


def _version_or_404(version_id: int) -> ExportVersion:
    version = ExportVersion.objects.filter(pk=version_id).first()
    if not version:
        raise Http404("Export version not found")
    return version


@require_GET
def projects_list(request):
    try:
        payload = m6_calendar.list_projects(request.GET.dict())
    except Exception as exc:  # noqa: BLE001
        return _error(f"Could not list projects: {exc}", 500)
    return JsonResponse(payload)


@csrf_protect
@require_POST
def project_status(request, project_id: int):
    project = _project_or_404(project_id)
    try:
        payload = _json_body(request)
        project = m6_calendar.set_status(project, payload.get("status"))
    except ValueError as exc:
        return _error(str(exc), 400)
    except m6_calendar.M6CalendarError as exc:
        return _error(str(exc), 422)
    return JsonResponse({"ok": True, "project": m5_projects.serialize_project(project, include_options=False, include_previews=False)})


@csrf_protect
@require_POST
def project_schedule(request, project_id: int):
    project = _project_or_404(project_id)
    try:
        payload = _json_body(request)
        project = m6_calendar.schedule_project(project, payload.get("planned_date"))
    except ValueError as exc:
        return _error(str(exc), 400)
    except m6_calendar.M6CalendarError as exc:
        return _error(str(exc), 422)
    conflicts = [
        row for row in m6_calendar.visible_conflicts(
            list(
                Project.objects.exclude(status="archived")
                .exclude(planned_date__isnull=True)
                .defer("data_bundle")
            ),
            {},
        )
        if project.id in row.get("project_ids", [])
    ]
    return JsonResponse({
        "ok": True,
        "project": m5_projects.serialize_project(project, include_options=False, include_previews=False),
        "conflicts": conflicts,
    })


@csrf_protect
@require_POST
def project_archive(request, project_id: int):
    project = m6_calendar.archive_project(_project_or_404(project_id))
    return JsonResponse({"ok": True, "project": m5_projects.serialize_project(project, include_options=False, include_previews=False)})


@csrf_protect
@require_POST
def project_restore(request, project_id: int):
    project = m6_calendar.restore_project(_project_or_404(project_id))
    return JsonResponse({"ok": True, "project": m5_projects.serialize_project(project, include_options=False, include_previews=False)})


@csrf_protect
@require_POST
def project_duplicate(request, project_id: int):
    project = _project_or_404(project_id)
    clone = m5_projects.duplicate_project(project)
    return JsonResponse({
        "ok": True,
        "project": m5_projects.serialize_project(clone, include_options=False, include_previews=False),
        "editor_url": f"/projects/{clone.id}",
    }, status=201)


@require_GET
def project_history(request, project_id: int):
    project = _project_or_404(project_id)
    try:
        return JsonResponse({"ok": True, **m6_calendar.project_history(project)})
    except Exception as exc:  # noqa: BLE001
        return _error(f"Could not load project history: {exc}", 500)


def _copy_payload(project: Project) -> dict:
    effective = m6_copy.effective_copy(project)
    generated = effective["generated"]
    copy_data = effective["copy_data"]
    changed = []
    current_values = {
        "instagram": effective["captions"].get("instagram") or "",
        "facebook": effective["captions"].get("facebook") or "",
        "engagement_question": copy_data.get("engagement_question") or "",
        "hashtags": copy_data.get("hashtags_text") or "",
        "source_attribution": copy_data.get("source_attribution") or "",
    }
    suggested_values = {
        "instagram": generated["captions"]["instagram"],
        "facebook": generated["captions"]["facebook"],
        "engagement_question": generated["engagement_question"],
        "hashtags": generated["hashtags_text"],
        "source_attribution": generated["source_attribution"],
    }
    for key in current_values:
        if current_values[key].strip() != suggested_values[key].strip():
            changed.append(key)
    if effective["headline_alternatives"] != generated["headline_alternatives"]:
        changed.append("headline_alternatives")
    alt_current = copy_data.get("alt_texts") or {}
    for slide in (project.slides or [] if project.kind == "carousel" else []):
        slide_id = str(slide.get("id") or "")
        if slide_id and str(alt_current.get(slide_id) or "") != str(generated["alt_texts"].get(slide_id) or ""):
            changed.append(f"alt_text:{slide_id}")
    if project.kind != "carousel":
        if str(alt_current.get("single") or "") != str(generated["alt_texts"].get("single") or ""):
            changed.append("alt_text:single")
    return {
        "project_id": project.id,
        "captions": effective["captions"],
        "copy_data": copy_data,
        "headline_alternatives": effective["headline_alternatives"],
        "suggestions": generated,
        "manual": effective["manual"],
        "validation": effective["validation"],
        "stale": effective["stale"],
        "stale_reason": effective["stale_reason"],
        "warnings": effective["warnings"],
        "review": {
            "stale": effective["stale"],
            "stale_reason": effective["stale_reason"],
            "current": current_values,
            "suggested": suggested_values,
            "changed_fields": changed,
        },
        "provider_options": {
            "default": "offline",
            "external_enabled": False,
            "mock_enabled": bool(getattr(settings, "M6_ALLOW_MOCK_PROVIDER", False)),
            "note": "Deterministic offline templates are used; optional provider interface is opt-in and mock-only in local tests.",
        },
    }


@require_GET
def project_copy(request, project_id: int):
    project = _project_or_404(project_id)
    return JsonResponse(_copy_payload(project))


@csrf_protect
@require_POST
def project_copy_generate(request, project_id: int):
    project = _project_or_404(project_id)
    try:
        payload = _json_body(request)
        result = m6_copy.generate_copy_for_project(
            project,
            overwrite_manual=bool(payload.get("overwrite_manual")),
            provider=payload.get("provider") or "offline",
            opt_in=bool(payload.get("opt_in")),
        )
        m5_projects.create_revision(project, "copy", note="Generated public copy from frozen evidence")
    except ValueError as exc:
        return _error(str(exc), 400)
    except m6_copy.CopyError as exc:
        return _error(str(exc), 422)
    response = _copy_payload(project)
    response.update({"ok": True, "provider": result.get("provider")})
    return JsonResponse(response)


@csrf_protect
@require_POST
def project_copy_save(request, project_id: int):
    project = _project_or_404(project_id)
    try:
        payload = _json_body(request)
        result = m6_copy.save_copy_fields(project, payload)
        if not payload.get("autosave"):
            m5_projects.create_revision(project, "copy", note="Saved hand-edited public copy")
        else:
            m5_projects.create_revision(project, "autosave", note="Autosaved public copy")
    except ValueError as exc:
        return _error(str(exc), 400)
    except m6_copy.CopyError as exc:
        return _error(str(exc), 422)
    response = _copy_payload(project)
    response.update({"ok": True, "autosaved": bool(payload.get("autosave"))})
    return JsonResponse(response)


@csrf_protect
@require_http_methods(["GET", "POST"])
def project_preview(request, project_id: int):
    project = _project_or_404(project_id)
    try:
        payload = _json_body(request) if request.method == "POST" else request.GET.dict()
        canvas_format = str(payload.get("format") or request.GET.get("format") or "native").lower()
        if canvas_format not in m6_render.FORMATS:
            return _error("format must be native, square or story.", 400)
        design = payload.get("design") if isinstance(payload.get("design"), dict) else project.design
        if project.kind == "carousel":
            raw_slides = payload.get("slides")
            if isinstance(raw_slides, list) and raw_slides:
                slides = [m5_projects.prepare_slide(raw, project.data_bundle, project.series) for raw in raw_slides]
            else:
                slides = project.slides or []
            rows = m6_render.render_sequence(project, slides, design, canvas_format)
            previews = [
                {
                    "id": row.get("id"),
                    "index": row.get("index"),
                    "kind": row.get("kind"),
                    "headline": row.get("headline") or "",
                    "html": row.get("html") or "",
                    "error": row.get("error") or "",
                }
                for row in rows
            ]
            return JsonResponse({
                "ok": True,
                "format": canvas_format,
                "width": m6_render.FORMATS[canvas_format]["width"],
                "height": m6_render.FORMATS[canvas_format]["height"],
                "previews": previews,
            })
        config = m3.normalize_config(
            project.template_key,
            project.data_bundle,
            payload.get("config") if "config" in payload else project.config,
        )
        evidence = m3.build_evidence(project.template_key, project.data_bundle, config)
        if m5_projects._is_quiz_template(project.template_key):
            evidence, _ = m5_render.strip_quiz_answer(evidence)
        headline = payload.get("headline", project.headline)
        if not isinstance(headline, str) or not headline.strip():
            headline = evidence["headline"]
        subtitle = payload.get("subtitle", project.subtitle)
        if not isinstance(subtitle, str) or not subtitle.strip():
            subtitle = evidence["subtitle"]
        html_text = m6_render.render_single(project, evidence, headline[:220], subtitle[:420], design, canvas_format)
        return JsonResponse({
            "ok": True,
            "format": canvas_format,
            "width": m6_render.FORMATS[canvas_format]["width"],
            "height": m6_render.FORMATS[canvas_format]["height"],
            "previews": [{
                "id": "single",
                "index": 1,
                "kind": "single",
                "headline": headline[:220],
                "html": html_text,
                "error": "",
            }],
        })
    except ValueError as exc:
        return _error(str(exc), 400)
    except m5_projects.M5Error as exc:
        return _error(str(exc), 422)
    except NotImplementedError as exc:
        return _error(str(exc), 400)
    except Exception as exc:  # noqa: BLE001
        return _error(f"Preview failed: {exc}", 422)


@csrf_protect
@require_POST
def project_export(request, project_id: int):
    project = _project_or_404(project_id)
    try:
        payload = _json_body(request)
        save_payload = payload.get("save_payload") if isinstance(payload.get("save_payload"), dict) else None
        if save_payload:
            m5_projects.save_project(project, save_payload, autosave=bool(save_payload.get("autosave")))
        canvas_format = str(payload.get("format") or "native").lower()
        version = m6_exports.create_export_version(
            project,
            canvas_format=canvas_format,
            include_evidence_csv=bool(payload.get("include_evidence_csv")),
            retry_of=int(payload["retry_of"]) if payload.get("retry_of") else None,
        )
    except ValueError as exc:
        return _error(str(exc), 400)
    except m5_projects.M5Error as exc:
        return _error(str(exc), 422)
    except m6_exports.M6ExportError as exc:
        return _error(str(exc), 422)
    payload = {"ok": version.status == "completed", "version": m6_exports.serialize_version(version)}
    if version.status != "completed":
        return JsonResponse({**payload, "error": version.error or "Export failed."}, status=422)
    return JsonResponse(payload, status=201)


@require_GET
def exports_list(request):
    rows = ExportVersion.objects.select_related("project").all()
    project_id = request.GET.get("project_id")
    if project_id:
        try:
            rows = rows.filter(project_id=int(project_id))
        except (TypeError, ValueError):
            return _error("project_id must be an integer.", 400)
    series = str(request.GET.get("series") or "").strip().lower()
    if series:
        rows = rows.filter(project__series=series)
    fmt = str(request.GET.get("format") or "").strip().lower()
    if fmt:
        rows = rows.filter(format=fmt)
    status = str(request.GET.get("status") or "").strip().lower()
    if status:
        rows = rows.filter(status=status)
    results = [m6_exports.serialize_version(version) for version in rows[:200]]
    return JsonResponse({
        "count": len(results),
        "results": results,
        "formats": [{"key": key, **value} for key, value in m6_render.FORMATS.items()],
    })


@require_GET
def export_detail(request, version_id: int):
    version = _version_or_404(version_id)
    return JsonResponse({"ok": True, "version": m6_exports.serialize_version(version)})


@csrf_protect
@require_POST
def export_retry(request, version_id: int):
    version = _version_or_404(version_id)
    new_version = m6_exports.retry_export_version(version)
    payload = {"ok": new_version.status == "completed", "version": m6_exports.serialize_version(new_version), "retry_of": version.id}
    if new_version.status != "completed":
        return JsonResponse({**payload, "error": new_version.error or "Retry failed."}, status=422)
    return JsonResponse(payload, status=201)


@require_GET
def export_download(request, version_id: int):
    version = _version_or_404(version_id)
    if not version.zip_path or version.status != "completed":
        raise Http404("Export archive is not available.")
    path = Path(version.zip_path).resolve()
    root = m6_exports._export_root().resolve()
    try:
        path.relative_to(root)
        validate_file_name(path.name)
    except Exception as exc:  # noqa: BLE001
        raise Http404("Export archive path is invalid.") from exc
    if not path.exists():
        raise Http404("Export archive is missing.")
    return FileResponse(path.open("rb"), as_attachment=True, filename=f"{version.sequence_id}.zip", content_type="application/zip")


@require_GET
def calendar(request):
    try:
        payload = m6_calendar.calendar_payload(
            view=request.GET.get("view") or "week",
            anchor_value=request.GET.get("date") or None,
            series=request.GET.get("series") or None,
        )
    except ValueError as exc:
        return _error(str(exc), 400)
    except m6_calendar.M6CalendarError as exc:
        return _error(str(exc), 400)
    except m3.BundleError as exc:
        return _error(str(exc), 503)
    return JsonResponse(payload)


@csrf_protect
@require_POST
def conflict_dismiss(request):
    try:
        payload = _json_body(request)
        result = m6_calendar.dismiss_conflict(payload.get("key"))
    except ValueError as exc:
        return _error(str(exc), 400)
    except m6_calendar.M6CalendarError as exc:
        return _error(str(exc), 422)
    return JsonResponse(result)
