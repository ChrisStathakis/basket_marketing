"""M5 local Studio API: dashboard, Matchup Center, post/carousel lifecycle and
ordered PNG export. All calculations read the existing frozen bundle; no external
publishing, calendar or backend mutation is performed.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.http import Http404, HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST

from PIL import Image
from playwright.sync_api import sync_playwright

from analytics.api import _api_connected
from analytics import m4_api
from analytics.models import DataSnapshot, SyncRun
from analytics.services import m3, m4_discovery, m5_matchups, m5_projects, m5_render
from analytics.services.schedule import next_week_range
from content.models import ContentIdea, IdeaFavorite, Project, ProjectRevision
from exports.models import ProjectExport

from analytics.m3_api import OVERFLOW_JS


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


def _revision_or_404(project: Project, revision_id: int) -> ProjectRevision:
    revision = project.revisions.filter(pk=revision_id).first()
    if not revision:
        raise Http404("Revision not found")
    return revision


def _source(bundle: dict) -> dict:
    return {
        "season": bundle.get("season"),
        "snapshot": bundle.get("snapshot"),
        "source": bundle.get("source"),
    }


@require_GET
def dashboard(request):
    m4_api._ensure_registry_rows()
    try:
        bundle = m3.get_current_bundle()
    except m3.BundleError as exc:
        return _error(str(exc), 503)
    snapshot = DataSnapshot.objects.filter(is_current=True).first()
    connected, api_message = _api_connected()
    last_success = DataSnapshot.objects.filter(status="success").order_by("-created_at").first()
    last_run = SyncRun.objects.first()
    warnings = []
    if not snapshot:
        warnings.append("No validated snapshot. Run a data sync before creating content.")
    else:
        if snapshot.quality.get("issues"):
            warnings.append(f"Data quality: {len(snapshot.quality['issues'])} issue(s) recorded.")
        if snapshot.created_at:
            from django.utils import timezone
            age = (timezone.now() - snapshot.created_at).total_seconds() / 3600
            if age > 24:
                warnings.append(f"Snapshot is {age:.1f} hours old; sync before using current-season claims.")
    if not connected:
        warnings.append(f"API unreachable; the last validated snapshot remains available ({api_message}).")
    if last_run and last_run.status not in ("success", "completed", "never"):
        warnings.append(f"Last sync status: {last_run.status}. The previous validated snapshot is still in use.")
    start, end = next_week_range()
    fixtures = m5_matchups.fixtures_for_week(bundle, start.isoformat())
    briefs = [m5_matchups.fixture_brief(fixture, bundle) for fixture in fixtures]
    if not briefs:
        warnings.append("No confirmed upcoming fixtures in the upcoming Monday–Sunday window.")
    try:
        discovery = m4_discovery.rank(bundle, limit=4)
    except Exception as exc:  # noqa: BLE001
        discovery = {"weights": {}, "counts": {}, "candidates": [], "error": str(exc)}
        warnings.append(f"Discovery engine unavailable: {exc}")
    for candidate in discovery.get("candidates", []):
        candidate["preview_url"] = f"/studio-api/v1/m4/ideas/{candidate['id']}/preview/"
        candidate["open_url"] = candidate.get("open_url") or f"/ideas/{candidate['id']}"
    favorites = []
    for favorite in IdeaFavorite.objects.select_related("idea").order_by("-created_at")[:6]:
        idea = favorite.idea
        favorites.append({
            "id": idea.permanent_id,
            "db_id": idea.id,
            "title": idea.title,
            "series": idea.series,
            "status": idea.data_status,
            "headline": idea.title,
            "open_url": f"/ideas/{idea.permanent_id}",
        })
    recent_projects = []
    for project in Project.objects.exclude(status="archived").order_by("-updated_at")[:6]:
        recent_projects.append({
            "id": project.id,
            "name": project.name,
            "kind": project.kind,
            "series": project.series,
            "slide_count": len(project.slides or []) if project.kind == "carousel" else 1,
            "snapshot_id": project.snapshot_id,
            "updated_at": project.updated_at.isoformat() if project.updated_at else None,
            "stale": bool(project.claims_stale),
            "status": project.status,
            "status_label": dict(Project.STATUSES).get(project.status, project.status),
            "planned_date": project.planned_date.isoformat() if project.planned_date else None,
            "resume_url": f"/projects/{project.id}",
        })
    league = bundle.get("league_summary") or {}
    counts = {
        "teams": league.get("teams", len(bundle.get("teams") or [])),
        "players": league.get("players", len(bundle.get("players") or [])),
        "qualified_players": league.get("qualified_players", 0),
        "completed_games": league.get("completed_games", 0),
        "upcoming_games": league.get("upcoming_games", len(bundle.get("fixtures") or [])),
        "fixtures_next_week": len(briefs),
    }
    return JsonResponse({
        "season": (bundle.get("season") or {}).get("title"),
        "season_label": (bundle.get("season") or {}).get("label"),
        "api": {"connected": connected, "message": api_message},
        "snapshot": snapshot and {
            "id": snapshot.id,
            "created_at": snapshot.created_at.isoformat() if snapshot.created_at else None,
            "season": snapshot.season_title,
            "status": snapshot.status,
            "counts": snapshot.counts,
            "quality": snapshot.quality,
        },
        "counts": counts,
        "last_sync": last_success.created_at.isoformat() if last_success else (snapshot.created_at.isoformat() if snapshot else None),
        "last_run": {
            "status": last_run.status if last_run else "never",
            "message": last_run.message if last_run else "",
            "started_at": last_run.started_at.isoformat() if last_run and last_run.started_at else None,
            "finished_at": last_run.finished_at.isoformat() if last_run and last_run.finished_at else None,
        },
        "today": m5_matchups.today_athens().isoformat(),
        "next_week": {
            "start": start.isoformat(),
            "end": end.isoformat(),
            "games": briefs,
        },
        "warnings": warnings,
        "stale_notices": warnings,
        "discoveries": discovery,
        "favorites": favorites,
        "recent_projects": recent_projects,
        "actions": {
            "wednesday_carousel": "/create#carousel-wednesday",
            "sunday_matchups": "/matchups",
            "ideas": "/ideas",
            "discover": "/discover",
            "create": "/create",
            "projects": "/projects",
            "calendar": "/calendar",
            "exports": "/exports",
            "data": "/data",
        },
        "content_calendar": _m6_dashboard_summary(),
        "data": _source(bundle),
    })


def _m6_dashboard_summary() -> dict:
    try:
        from analytics.services import m6_calendar
        return m6_calendar.dashboard_calendar_summary()
    except Exception as exc:  # noqa: BLE001
        return {
            "today": None,
            "timezone": "Europe/Athens",
            "upcoming_projects": [],
            "upcoming_slots": [],
            "unscheduled_count": 0,
            "conflicts_count": 0,
            "conflicts": [],
            "status_counts": {},
            "recent_topics": [],
            "error": str(exc),
        }


@require_GET
def matchups(request):
    try:
        bundle = m3.get_current_bundle()
    except m3.BundleError as exc:
        return _error(str(exc), 503)
    weeks = m5_matchups.available_weeks(bundle)
    default = next((week for week in weeks if week.get("default")), weeks[0] if weeks else None)
    week_start = (request.GET.get("week_start") or (default or {}).get("start") or "").strip()
    if not week_start:
        week_start = next_week_range()[0].isoformat()
    payload = m5_matchups.rank_week(bundle, week_start)
    payload["data"] = _source(bundle)
    payload["generated_at"] = datetime.now(m3.TZ).isoformat()
    return JsonResponse(payload)


@require_GET
def matchup_analysis(request, game_id: int):
    try:
        bundle = m3.get_current_bundle()
    except m3.BundleError as exc:
        return _error(str(exc), 503)
    payload = m5_matchups.analysis(bundle, game_id)
    if not payload.get("ok"):
        return _error(payload.get("error") or "Fixture not found.", 404)
    payload["data"] = _source(bundle)
    return JsonResponse(payload)


@csrf_protect
@require_POST
def matchup_open(request, game_id: int):
    try:
        payload = _json_body(request)
        template_key = str(payload.get("template_key") or "team_matchup")
        project = m5_projects.create_sunday_template_single(game_id, template_key)
    except m5_projects.M5Error as exc:
        return _error(str(exc), 422)
    except m3.BundleError as exc:
        return _error(str(exc), 503)
    return JsonResponse({
        "ok": True,
        "project": m5_projects.serialize_project(project, include_options=False, include_previews=False),
        "editor_url": f"/projects/{project.id}",
    }, status=201)


@csrf_protect
@require_POST
def carousel_create(request):
    try:
        payload = _json_body(request)
        project = m5_projects.create_carousel(payload)
    except m5_projects.M5Error as exc:
        return _error(str(exc), 422)
    except m3.BundleError as exc:
        return _error(str(exc), 503)
    return JsonResponse({
        "ok": True,
        "project": m5_projects.serialize_project(project, include_options=False, include_previews=False),
        "editor_url": f"/projects/{project.id}",
    }, status=201)


@require_GET
def project_detail(request, project_id: int):
    project = _project_or_404(project_id)
    return JsonResponse({"project": m5_projects.serialize_project(project)})


@csrf_protect
@require_POST
def project_save(request, project_id: int):
    project = _project_or_404(project_id)
    try:
        payload = _json_body(request)
        autosave = bool(payload.get("autosave"))
        m5_projects.save_project(project, payload, autosave=autosave)
    except ValueError as exc:
        return _error(str(exc), 400)
    except m5_projects.M5Error as exc:
        return _error(str(exc), 422)
    except m3.BundleError as exc:
        return _error(str(exc), 422)
    return JsonResponse({
        "ok": True,
        "autosaved": autosave,
        "project": m5_projects.serialize_project(project, include_options=False, include_previews=not autosave),
    })


@csrf_protect
@require_POST
def project_preview(request, project_id: int):
    project = _project_or_404(project_id)
    if project.kind == "carousel":
        return _error("Use the slide preview endpoint for a carousel.", 400)
    try:
        payload = _json_body(request)
        config = m3.normalize_config(
            project.template_key,
            project.data_bundle,
            payload.get("config") if "config" in payload else project.config,
        )
        evidence = m3.build_evidence(project.template_key, project.data_bundle, config)
        headline = payload.get("headline", project.headline)
        if not isinstance(headline, str) or not headline.strip():
            headline = evidence["headline"]
        subtitle = payload.get("subtitle", project.subtitle)
        if not isinstance(subtitle, str) or not subtitle.strip():
            subtitle = evidence["subtitle"]
        headline = headline.strip()[:220]
        subtitle = subtitle.strip()[:420]
        design = m5_render.normalize_design(payload.get("design") if isinstance(payload.get("design"), dict) else project.design, project.series)
        html_text = m5_render.render_single(project, evidence, headline, subtitle, design)
    except ValueError as exc:
        return _error(str(exc), 400)
    except m3.BundleError as exc:
        return _error(str(exc), 422)
    except Exception as exc:  # noqa: BLE001
        return _error(f"Preview failed: {exc}", 422)
    current_captions = m3.generate_captions(evidence, headline, subtitle, include_filters=False)
    stored = project.evidence if isinstance(project.evidence, dict) else {}
    return JsonResponse({
        "html": html_text,
        "config": config,
        "design": design,
        "evidence": m3.public_evidence(evidence),
        "suggestions": {
            "headline": evidence["headline"],
            "subtitle": evidence["subtitle"],
            "captions": current_captions,
        },
        "captions_current": current_captions,
        "custom": {
            "headline": headline.strip() != evidence["headline"].strip(),
            "subtitle": subtitle.strip() != evidence["subtitle"].strip(),
        },
        "warnings": evidence.get("warnings") or [],
        "available": bool(evidence.get("available")),
        "draft_signature_changed": bool(stored.get("signature") and stored.get("signature") != evidence["signature"]),
    })


@csrf_protect
@require_POST
def project_preview_slide(request, project_id: int):
    project = _project_or_404(project_id)
    if project.kind != "carousel":
        return _error("Slide preview is only available for carousels.", 400)
    try:
        payload = _json_body(request)
        raw = payload.get("slide")
        if not isinstance(raw, dict):
            raise ValueError("A slide object is required.")
        index = max(1, min(20, int(payload.get("index") or 1)))
        total = max(1, min(20, int(payload.get("total") or 1)))
        design = payload.get("design") if isinstance(payload.get("design"), dict) else project.design
        slide = m5_projects.prepare_slide(raw, project.data_bundle, project.series)
        html_text = m5_render.render_slide(
            slide,
            project,
            slide_number=index,
            slide_total=total,
            global_design=design,
        )
    except ValueError as exc:
        return _error(str(exc), 400)
    except m5_projects.M5Error as exc:
        return _error(str(exc), 422)
    except Exception as exc:  # noqa: BLE001
        return _error(f"Slide preview failed: {exc}", 422)
    return JsonResponse({
        "html": html_text,
        "slide": {
            "id": slide.get("id"),
            "kind": slide.get("kind"),
            "template_key": slide.get("template_key"),
            "headline": slide.get("headline"),
            "subtitle": slide.get("subtitle"),
            "status": slide.get("status"),
            "available": slide.get("available"),
            "evidence": m3.public_evidence(slide["evidence"]) if slide.get("evidence") else {},
        },
        "available": bool(slide.get("available", True)),
        "warnings": (slide.get("evidence") or {}).get("warnings") or [],
    })


@csrf_protect
@require_POST
def project_preview_sequence(request, project_id: int):
    project = _project_or_404(project_id)
    if project.kind != "carousel":
        return _error("Sequence preview is only available for carousels.", 400)
    try:
        payload = _json_body(request)
        raw_slides = payload.get("slides")
        design = payload.get("design") if isinstance(payload.get("design"), dict) else project.design
        if isinstance(raw_slides, list) and raw_slides:
            slides = [m5_projects.prepare_slide(raw, project.data_bundle, project.series) for raw in raw_slides]
        else:
            slides = project.slides or []
        previews = m5_render.render_sequence(project, slides, design)
    except ValueError as exc:
        return _error(str(exc), 400)
    except m5_projects.M5Error as exc:
        return _error(str(exc), 422)
    except Exception as exc:  # noqa: BLE001
        return _error(f"Sequence preview failed: {exc}", 422)
    return JsonResponse({"previews": previews, "slides": [m5_render.slide_meta(slide) for slide in slides], "design": design})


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


@csrf_protect
@require_POST
def project_rename(request, project_id: int):
    project = _project_or_404(project_id)
    try:
        payload = _json_body(request)
    except ValueError as exc:
        return _error(str(exc), 400)
    name = str(payload.get("name") or "").strip()
    if not name:
        return _error("A project name is required.", 400)
    project.name = name[:240]
    project.save()
    m5_projects.create_revision(project, "save", note="Renamed project")
    return JsonResponse({"ok": True, "project": m5_projects.serialize_project(project, include_options=False, include_previews=False)})


@require_GET
def project_revisions(request, project_id: int):
    project = _project_or_404(project_id)
    return JsonResponse({"results": [
        {
            "id": revision.id,
            "kind": revision.kind,
            "kind_label": dict(ProjectRevision.KINDS).get(revision.kind, revision.kind),
            "note": revision.note,
            "created_at": revision.created_at.isoformat() if revision.created_at else None,
            "headline": (revision.payload or {}).get("headline") or "",
            "slide_count": len((revision.payload or {}).get("slides") or []),
        }
        for revision in project.revisions.all()
    ]})


@csrf_protect
@require_POST
def project_restore_revision(request, project_id: int, revision_id: int):
    project = _project_or_404(project_id)
    revision = _revision_or_404(project, revision_id)
    try:
        m5_projects.restore_revision(project, revision)
    except m5_projects.M5Error as exc:
        return _error(str(exc), 422)
    return JsonResponse({"ok": True, "project": m5_projects.serialize_project(project)})


@require_GET
def project_update_diff(request, project_id: int):
    project = _project_or_404(project_id)
    try:
        bundle = m3.get_current_bundle()
    except m3.BundleError as exc:
        return _error(str(exc), 503)
    current = DataSnapshot.objects.filter(is_current=True).first()
    return JsonResponse({"ok": True, "diff": m5_projects.project_diff(project, bundle, current)})


@csrf_protect
@require_POST
def project_update_apply(request, project_id: int):
    project = _project_or_404(project_id)
    try:
        payload = _json_body(request)
        bundle = m3.get_current_bundle()
        current = DataSnapshot.objects.filter(is_current=True).first()
        project, warnings = m5_projects.apply_data_update(
            project,
            bundle,
            current,
            expected_snapshot_id=payload.get("expected_snapshot_id"),
        )
    except ValueError as exc:
        return _error(str(exc), 400)
    except m5_projects.M5Error as exc:
        return _error(str(exc), 422 if "snapshot changed" not in str(exc).lower() else 409)
    except m3.BundleError as exc:
        return _error(str(exc), 503)
    return JsonResponse({
        "ok": True,
        "warnings": warnings,
        "project": m5_projects.serialize_project(project, include_options=False),
    })


@csrf_protect
@require_POST
def project_regenerate(request, project_id: int):
    project = _project_or_404(project_id)
    try:
        payload = _json_body(request)
        slide_ids = payload.get("slide_ids") if isinstance(payload.get("slide_ids"), list) else None
        project, warnings = m5_projects.regenerate_slides(project, slide_ids, force=bool(payload.get("force")))
    except ValueError as exc:
        return _error(str(exc), 400)
    except m5_projects.M5Error as exc:
        return _error(str(exc), 422)
    return JsonResponse({
        "ok": True,
        "warnings": warnings,
        "project": m5_projects.serialize_project(project, include_options=False),
    })


@csrf_protect
@require_POST
def project_add_slide(request, project_id: int):
    project = _project_or_404(project_id)
    try:
        payload = _json_body(request)
        created = m5_projects.add_slide(project, payload)
    except ValueError as exc:
        return _error(str(exc), 400)
    except m5_projects.M5Error as exc:
        return _error(str(exc), 422)
    except m3.BundleError as exc:
        return _error(str(exc), 422)
    return JsonResponse({
        "ok": True,
        "slides": [m5_render.slide_meta(slide) for slide in created],
        "project": m5_projects.serialize_project(project, include_options=False, include_previews=False),
    }, status=201)


@csrf_protect
@require_POST
def project_apply_template(request, project_id: int, slide_id: str):
    project = _project_or_404(project_id)
    try:
        payload = _json_body(request)
        slide = m5_projects.apply_template(project, slide_id, payload)
    except ValueError as exc:
        return _error(str(exc), 400)
    except m5_projects.M5Error as exc:
        return _error(str(exc), 422)
    except m3.BundleError as exc:
        return _error(str(exc), 422)
    return JsonResponse({
        "ok": True,
        "slide": m5_render.slide_meta(slide),
        "project": m5_projects.serialize_project(project, include_options=False, include_previews=False),
    })


def _export_root() -> Path:
    return Path(settings.DATA_ROOT) / "exports" / "m5"


def _safe_name(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", value or "project").strip("_") or "project"


def _export_html(project: Project, slides: list[dict], design: dict) -> list[dict]:
    now = datetime.now(m3.TZ)
    out_dir = _export_root() / f"{now:%Y-%m-%d}"
    out_dir.mkdir(parents=True, exist_ok=True)
    base = f"m5_{project.pk:03d}_{_safe_name(project.kind)}_{now:%Y%m%d_%H%M%S}"
    suffix = 1
    while any(out_dir.glob(f"{base if suffix == 1 else base + '_v' + str(suffix)}_slide_*.png")):
        suffix += 1
    sequence_id = base if suffix == 1 else f"{base}_v{suffix}"
    rendered = m5_render.render_sequence(project, slides, design)
    results = []
    import os

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=bool(settings.PLAYWRIGHT_HEADLESS))
            context = browser.new_context(
                viewport={"width": 1080, "height": 1350},
                device_scale_factor=1,
                color_scheme="dark",
            )
            page = context.new_page()
            page.set_default_timeout(30000)
            for index, row in enumerate(rendered, start=1):
                if row.get("error") or not row.get("html"):
                    return {"ok": False, "error": f"Slide {index:02d} could not render: {row.get('error') or 'empty HTML'}", "sequence_id": sequence_id}
                name = f"{sequence_id}_slide_{index:02d}"
                png_path = out_dir / f"{name}.png"
                html_path = out_dir / f"{name}.html"
                phone_path = out_dir / f"{name}_390.png"
                tmp_png = out_dir / f".{name}.tmp.png"
                html_path.write_text(row["html"], encoding="utf-8")
                page.set_content(row["html"], wait_until="load")
                page.evaluate("document.fonts.ready")
                page.wait_for_timeout(200)
                overflow = page.evaluate(OVERFLOW_JS)
                page.screenshot(path=str(tmp_png), type="png", full_page=False)
                with Image.open(tmp_png) as image:
                    width, height = image.size
                    extrema = image.convert("RGB").getextrema()
                errors = []
                if (width, height) != (1080, 1350):
                    errors.append(f"dimensions {width}x{height}")
                if tmp_png.stat().st_size <= 10_000:
                    errors.append("empty screenshot")
                if not any(low != high for low, high in extrema):
                    errors.append("blank screenshot")
                if overflow and (overflow.get("scrollWidth", 0) > 1080 or overflow.get("scrollHeight", 0) > 1350):
                    errors.append("page scrolls beyond the canvas")
                if overflow and overflow.get("bad"):
                    errors.append("layout overlap")
                if errors:
                    tmp_png.unlink(missing_ok=True)
                    return {"ok": False, "error": f"Slide {index:02d}: " + ", ".join(errors), "sequence_id": sequence_id, "details": overflow}
                tmp_png.replace(png_path)
                with Image.open(png_path) as image:
                    image.convert("RGB").resize((390, 488), Image.Resampling.LANCZOS).save(phone_path)
                results.append({
                    "index": index,
                    "slide_id": row.get("id"),
                    "kind": row.get("kind"),
                    "png": str(png_path),
                    "html": str(html_path),
                    "phone": str(phone_path),
                    "width": 1080,
                    "height": 1350,
                })
            browser.close()
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": f"Export failed: {exc}", "sequence_id": sequence_id}
    # Record only after every slide passed.
    exports = []
    for row in results:
        export = ProjectExport.objects.create(
            project=project,
            path=row["png"],
            width=1080,
            height=1350,
            metadata={
                "m5": True,
                "sequence_id": sequence_id,
                "slide_index": row["index"],
                "slide_id": row["slide_id"],
                "kind": row["kind"],
                "html_path": row["html"],
                "phone_path": row["phone"],
                "snapshot_id": project.snapshot_id,
                "headline": project.headline,
            },
        )
        exports.append({
            "id": export.id,
            "slide_index": row["index"],
            "slide_id": row["slide_id"],
            "png": row["png"],
            "html": row["html"],
            "phone": row["phone"],
            "width": 1080,
            "height": 1350,
        })
    return {
        "ok": True,
        "sequence_id": sequence_id,
        "out_dir": str(out_dir),
        "exports": exports,
    }


@csrf_protect
@require_POST
def project_export(request, project_id: int):
    project = _project_or_404(project_id)
    try:
        payload = _json_body(request)
        m5_projects.save_project(project, payload)
    except ValueError as exc:
        return _error(str(exc), 400)
    except m5_projects.M5Error as exc:
        return _error(str(exc), 422)
    design = m5_render.normalize_design(project.design, project.series)
    if project.kind == "carousel":
        slides = project.slides or []
        if not slides:
            return _error("The carousel has no slides to export.", 422)
    else:
        evidence = m3.build_evidence(project.template_key, project.data_bundle, project.config)
        if not evidence.get("available"):
            return _error(evidence.get("unavailable_message") or "The project has no usable evidence to export.", 422)
        html_text = m5_render.render_single(project, evidence, project.headline, project.subtitle, design)
        slides = [{
            "id": "single",
            "kind": "single",
            "template_key": project.template_key,
            "headline": project.headline,
            "evidence": evidence,
            "_single_html": html_text,
        }]
    if project.kind != "carousel":
        # Single-project export uses a one-slide sequence but its own HTML.
        result = _export_html(project, slides, design)
    else:
        result = _export_html(project, slides, design)
    if not result.get("ok"):
        return _error(result.get("error") or "Export failed.", 422, details=result)
    root = _export_root()
    for row in result["exports"]:
        for key in ("png", "html", "phone"):
            path = Path(row[key]).resolve()
            try:
                rel = path.relative_to(root.resolve()).as_posix()
            except ValueError:
                row[key + "_url"] = None
            else:
                row[key + "_url"] = f"/studio-exports/m5/{rel}"
    return JsonResponse({
        "ok": True,
        "sequence_id": result["sequence_id"],
        "out_dir": result["out_dir"],
        "exports": result["exports"],
        "project": m5_projects.serialize_project(project, include_options=False, include_previews=False),
    })


@require_GET
def slide_page(request, project_id: int):
    project = _project_or_404(project_id)
    design = m5_render.normalize_design(project.design, project.series)
    if project.kind == "carousel":
        slide_id = request.GET.get("slide_id") or (project.slides[0].get("id") if project.slides else "")
        slide = next((row for row in project.slides or [] if row.get("id") == slide_id), None)
        if not slide:
            raise Http404("Slide not found")
        index = next((i for i, row in enumerate(project.slides, start=1) if row.get("id") == slide_id), 1)
        html_text = m5_render.render_slide(slide, project, slide_number=index, slide_total=len(project.slides or []), global_design=design)
    else:
        evidence = m3.build_evidence(project.template_key, project.data_bundle, project.config)
        html_text = m5_render.render_single(project, evidence, project.headline, project.subtitle, design)
    return HttpResponse(html_text, content_type="text/html; charset=utf-8")


@require_GET
def render_page(request, project_id: int):
    """Compatibility full-size preview URL used by the M5 editor."""
    return slide_page(request, project_id)
