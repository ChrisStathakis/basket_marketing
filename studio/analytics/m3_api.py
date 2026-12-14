"""JSON API and server-rendered preview/export endpoints for M3 projects."""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.http import Http404, HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_http_methods, require_POST
from PIL import Image
from playwright.sync_api import sync_playwright

from analytics.api import _api_connected
from analytics.models import DataSnapshot, SyncRun
from analytics.services import m3
from content.models import Project
from exports.models import ProjectExport

OVERFLOW_JS = """
() => {
  const H = 1350, W = 1080;
  const footer = document.querySelector('.footer');
  const footerTop = footer ? footer.getBoundingClientRect().top : H;
  const bad = [];
  for (const el of document.querySelectorAll('.top *, .kicker, .headline, .subhead, .fixture-band, .body *')) {
    const r = el.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) continue;
    if (r.bottom > H + 1 || r.right > W + 1 || r.left < -1 || r.top < -1) {
      bad.push({tag: el.tagName, cls: (el.className || '').toString(), reason: 'canvas', top: r.top, bottom: r.bottom, left: r.left, right: r.right});
    } else if (r.bottom > footerTop - 1) {
      bad.push({tag: el.tagName, cls: (el.className || '').toString(), reason: 'footer-overlap', top: r.top, bottom: r.bottom, left: r.left, right: r.right});
    }
  }
  return {
    scrollWidth: document.documentElement.scrollWidth,
    scrollHeight: document.documentElement.scrollHeight,
    footerTop,
    bad: bad.slice(0, 24),
  };
}
"""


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


def _snapshot_date(snapshot: DataSnapshot | None) -> str | None:
    if not snapshot or not snapshot.created_at:
        return None
    return m3._athens_date(snapshot.created_at)


def _stale_state(project: Project, evidence: dict | None = None) -> dict:
    current = DataSnapshot.objects.filter(is_current=True).first()
    reasons = []
    snapshot_changed = bool(project.snapshot_id and current and project.snapshot_id != current.id)
    if snapshot_changed:
        reasons.append(
            f"Global data has moved to snapshot #{current.id} ({_snapshot_date(current)}); "
            f"this project is frozen to snapshot #{project.snapshot_id} ({_snapshot_date(project.snapshot)})."
        )
    if project.claims_stale:
        reasons.append("Custom copy was saved after the evidence inputs changed. Review the headline, subtitle and captions.")
    stored = project.evidence if isinstance(project.evidence, dict) else {}
    signature_changed = bool(evidence and stored.get("signature") and stored.get("signature") != evidence.get("signature"))
    if signature_changed:
        reasons.append("The saved evidence summary differs from the current template computation. Check the frozen preview before exporting.")
    return {
        "is_stale": bool(reasons),
        "reasons": reasons,
        "snapshot_changed": snapshot_changed,
        "claims_flagged": bool(project.claims_stale),
        "signature_changed": signature_changed,
        "project_snapshot_id": project.snapshot_id,
        "current_snapshot_id": current.id if current else None,
    }


def _m3_root() -> Path:
    return (Path(settings.DATA_ROOT) / "exports" / "m3").resolve()


def _export_url(path_value: str | None) -> str | None:
    if not path_value:
        return None
    path = Path(path_value).resolve()
    try:
        rel = path.relative_to(_m3_root()).as_posix()
    except ValueError:
        return None
    return f"/studio-exports/m3/{rel}"


def _serialize_export(row: ProjectExport) -> dict:
    metadata = row.metadata or {}
    return {
        "id": row.id,
        "url": _export_url(row.path),
        "path": row.path,
        "phone_url": _export_url(metadata.get("phone_path")),
        "phone_path": metadata.get("phone_path"),
        "html_path": metadata.get("html_path"),
        "width": row.width,
        "height": row.height,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "metadata": metadata,
    }


def _project_exports(project: Project) -> list[dict]:
    return [_serialize_export(row) for row in project.exports.order_by("-created_at", "-id")]


def _serialize_project(project: Project, *, include_options: bool = False) -> dict:
    definition = m3.template_def(project.template_key)
    bundle = project.data_bundle if isinstance(project.data_bundle, dict) else {}
    evidence = None
    render_error = ""
    try:
        evidence = m3.build_evidence(project.template_key, bundle, project.config)
    except m3.BundleError as exc:
        render_error = str(exc)
    stored = project.evidence if isinstance(project.evidence, dict) else {}
    if evidence:
        suggestions = {
            "headline": evidence["headline"],
            "subtitle": evidence["subtitle"],
            "captions": evidence["captions"],
        }
        effective_headline = (project.headline or "").strip() or evidence["headline"]
        effective_subtitle = (project.subtitle or "").strip() or evidence["subtitle"]
        current_captions = m3.generate_captions(evidence, effective_headline, effective_subtitle)
        captions = dict(project.captions or {})
        for key in ("instagram", "facebook"):
            if not (captions.get(key) or "").strip():
                captions[key] = current_captions[key]
        captions_edited = {
            key: (captions.get(key) or "").strip() != (current_captions.get(key) or "").strip()
            for key in ("instagram", "facebook")
        }
        evidence_payload = m3.public_evidence(evidence)
        warnings = list(evidence.get("warnings") or [])
        available = bool(evidence.get("available"))
        custom = {
            "headline": effective_headline.strip() != evidence["headline"].strip(),
            "subtitle": effective_subtitle.strip() != evidence["subtitle"].strip(),
        }
    else:
        suggestions = {
            "headline": stored.get("headline") or "",
            "subtitle": stored.get("subtitle") or "",
            "captions": stored.get("captions") or {"instagram": "", "facebook": ""},
        }
        captions = dict(project.captions or suggestions["captions"])
        captions_edited = {"instagram": False, "facebook": False}
        evidence_payload = stored
        warnings = list(stored.get("warnings") or [])
        available = bool(stored.get("available"))
        custom = {"headline": False, "subtitle": False}
    stale = _stale_state(project, evidence)
    payload = {
        "id": project.id,
        "name": project.name,
        "template_key": project.template_key,
        "template": definition,
        "series": project.series,
        "snapshot_id": project.snapshot_id,
        "config": project.config,
        "headline": project.headline,
        "subtitle": project.subtitle,
        "captions": captions,
        "suggestions": suggestions,
        "captions_edited": captions_edited,
        "custom": custom,
        "evidence": evidence_payload,
        "evidence_signature": (evidence or stored).get("signature"),
        "warnings": warnings,
        "available": available,
        "claims_stale": project.claims_stale,
        "stale": stale,
        "render_error": render_error,
        "preview_url": f"/studio/render/{project.id}/",
        "created_at": project.created_at.isoformat() if project.created_at else None,
        "updated_at": project.updated_at.isoformat() if project.updated_at else None,
        "exports": _project_exports(project),
    }
    if include_options:
        try:
            payload["options"] = m3.build_options(bundle)
        except (m3.BundleError, KeyError, TypeError):
            payload["options"] = {"teams": [], "players": [], "weeks": [], "metrics": [], "data": {}}
    return payload


def _project_summary(project: Project) -> dict:
    stored = project.evidence if isinstance(project.evidence, dict) else {}
    stale = _stale_state(project, None)
    return {
        "id": project.id,
        "name": project.name,
        "kind": project.kind,
        "slide_count": len(project.slides or []) if project.kind == "carousel" else 1,
        "template_key": project.template_key,
        "template_name": m3.template_def(project.template_key)["name"],
        "series": project.series,
        "headline": project.headline or (stored.get("headline") or ""),
        "snapshot_id": project.snapshot_id,
        "snapshot_date": _snapshot_date(project.snapshot),
        "updated_at": project.updated_at.isoformat() if project.updated_at else None,
        "claims_stale": project.claims_stale,
        "stale": stale,
        "export_count": project.exports.count(),
        "preview_url": f"/studio/render/{project.id}/",
    }


def _default_name(template_key: str, evidence: dict) -> str:
    definition = m3.template_def(template_key)
    if template_key in ("team_matchup", "positional_matchup", "recent_form"):
        game = (evidence.get("body_data") or {}).get("fixture") or {}
        if game:
            return f"{game.get('home_short') or game.get('home')} vs {game.get('away_short') or game.get('away')} · {definition['name']}"
    return f"{definition['name']} · {evidence['source'].get('data_date') or 'Draft'}"


def _apply_payload(project: Project, payload: dict) -> tuple[Project, dict]:
    config = m3.normalize_config(
        project.template_key,
        project.data_bundle,
        payload.get("config") if "config" in payload else project.config,
    )
    evidence = m3.build_evidence(project.template_key, project.data_bundle, config)
    if "headline" in payload:
        headline = payload.get("headline")
    else:
        headline = project.headline
    if not isinstance(headline, str) or not headline.strip():
        headline = evidence["headline"]
    headline = headline.strip()[:220]
    if "subtitle" in payload:
        subtitle = payload.get("subtitle")
    else:
        subtitle = project.subtitle
    if not isinstance(subtitle, str) or not subtitle.strip():
        subtitle = evidence["subtitle"]
    subtitle = subtitle.strip()[:420]

    current_captions = m3.generate_captions(evidence, headline, subtitle)
    captions = dict(project.captions or {})
    captions_payload = payload.get("captions")
    if payload.get("regenerate_captions") or payload.get("auto_captions"):
        captions = dict(current_captions)
    elif isinstance(captions_payload, dict):
        for key, limit in (("instagram", 2200), ("facebook", 5000)):
            value = captions_payload.get(key)
            if isinstance(value, str) and value.strip():
                captions[key] = value.strip()[:limit]
    for key, limit in (("instagram", 2200), ("facebook", 5000)):
        if not (captions.get(key) or "").strip():
            captions[key] = current_captions[key][:limit]
        else:
            captions[key] = str(captions[key]).strip()[:limit]

    custom_headline = headline.strip() != evidence["headline"].strip()
    custom_subtitle = subtitle.strip() != evidence["subtitle"].strip()
    custom_captions = any(
        (captions.get(key) or "").strip() != (current_captions.get(key) or "").strip()
        for key in ("instagram", "facebook")
    )
    old_signature = (project.evidence or {}).get("signature") if isinstance(project.evidence, dict) else None
    new_signature = evidence["signature"]
    project.claims_stale = bool(
        old_signature
        and old_signature != new_signature
        and (custom_headline or custom_subtitle or custom_captions)
    )

    if isinstance(payload.get("name"), str) and payload["name"].strip():
        project.name = payload["name"].strip()[:200]
    project.config = config
    project.headline = headline
    project.subtitle = subtitle
    project.captions = captions
    project.evidence = m3.public_evidence(evidence)
    if project.snapshot_id is None and (project.data_bundle.get("snapshot") or {}).get("id"):
        project.snapshot = DataSnapshot.objects.filter(pk=project.data_bundle["snapshot"]["id"]).first()
    project.save()
    return project, evidence


def _filename_segment(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", value or "project").strip("_") or "project"


def _export_filename_base(project: Project, now: datetime) -> str:
    return f"m3_{project.pk:03d}_{_filename_segment(project.template_key)}_{now:%H%M%S}"


def _export_png(project: Project, evidence: dict, html: str) -> dict:
    now = datetime.now(m3.TZ)
    out_dir = Path(settings.DATA_ROOT) / "exports" / "m3" / f"{now:%Y-%m-%d}"
    out_dir.mkdir(parents=True, exist_ok=True)
    base = _export_filename_base(project, now)
    suffix = 1
    while True:
        name = base if suffix == 1 else f"{base}_v{suffix}"
        png_path = out_dir / f"{name}.png"
        html_path = out_dir / f"{name}.html"
        phone_path = out_dir / f"{name}_390.png"
        if not png_path.exists() and not html_path.exists() and not phone_path.exists():
            break
        suffix += 1
    tmp_png = out_dir / f".{name}.tmp.png"
    html_path.write_text(html, encoding="utf-8")
    overflow = None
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
            page.set_content(html, wait_until="load")
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(250)
            overflow = page.evaluate(OVERFLOW_JS)
            page.screenshot(path=str(tmp_png), type="png", full_page=False)
            browser.close()
        with Image.open(tmp_png) as image:
            width, height = image.size
            extrema = image.convert("RGB").getextrema()
        errors = []
        if (width, height) != (1080, 1350):
            errors.append(f"Unexpected screenshot dimensions {width}x{height}.")
        if tmp_png.stat().st_size <= 10_000:
            errors.append("Screenshot file is unexpectedly small.")
        if not any(low != high for low, high in extrema):
            errors.append("Screenshot appears blank.")
        if overflow and (overflow.get("scrollWidth", 0) > 1080 or overflow.get("scrollHeight", 0) > 1350):
            errors.append("The page scrolls beyond the 1080x1350 canvas.")
        if overflow and overflow.get("bad"):
            errors.append("Layout elements overlap the footer or leave the canvas.")
        if errors:
            tmp_png.unlink(missing_ok=True)
            html_path.unlink(missing_ok=True)
            return {"ok": False, "error": " ".join(errors), "overflow": overflow, "errors": errors}
        tmp_png.replace(png_path)
        with Image.open(png_path) as image:
            image.convert("RGB").resize((390, 488), Image.Resampling.LANCZOS).save(phone_path)
        metadata = {
            "template_key": project.template_key,
            "series": project.series,
            "snapshot_id": project.snapshot_id,
            "evidence_signature": evidence.get("signature"),
            "config": project.config,
            "headline": project.headline,
            "subtitle": project.subtitle,
            "captions": project.captions,
            "source": evidence.get("source"),
            "filters": evidence.get("filters"),
            "sample_text": evidence.get("sample_text"),
            "units": evidence.get("units"),
            "html_path": str(html_path.resolve()),
            "phone_path": str(phone_path.resolve()),
            "bytes": png_path.stat().st_size,
            "width": 1080,
            "height": 1350,
            "exported_at": now.isoformat(),
        }
        row = ProjectExport.objects.create(
            project=project,
            path=str(png_path.resolve()),
            width=1080,
            height=1350,
            metadata=metadata,
        )
        return {
            "ok": True,
            "export": _serialize_export(row),
            "overflow": overflow,
        }
    except Exception as exc:  # noqa: BLE001
        tmp_png.unlink(missing_ok=True)
        html_path.unlink(missing_ok=True)
        phone_path.unlink(missing_ok=True)
        return {"ok": False, "error": f"Export failed: {exc}", "overflow": overflow}


# ---------------------------------------------------------------------------
# Views
# ---------------------------------------------------------------------------

@require_GET
def templates(request):
    return JsonResponse({"results": m3.template_catalog()})


@require_GET
def options(request):
    try:
        bundle = m3.get_current_bundle()
    except m3.BundleError as exc:
        return _error(str(exc), 503)
    payload = m3.build_options(bundle)
    payload["templates"] = m3.template_catalog()
    connected, message = _api_connected()
    last_run = SyncRun.objects.first()
    snapshot = bundle.get("snapshot") or {}
    payload["status"] = {
        "api": {"connected": connected, "message": message},
        "snapshot": snapshot,
        "season": bundle.get("season"),
        "last_run": {
            "started_at": last_run.started_at.isoformat() if last_run and last_run.started_at else None,
            "finished_at": last_run.finished_at.isoformat() if last_run and last_run.finished_at else None,
            "status": last_run.status if last_run else "never",
            "message": last_run.message if last_run else "",
        },
        "cached": True,
        "data_date": (bundle.get("source") or {}).get("data_date"),
        "message": "New projects use this validated snapshot. Saved projects remain frozen to their own snapshot.",
    }
    return JsonResponse(payload)


@csrf_protect
@require_http_methods(["GET", "POST"])
def projects(request):
    if request.method == "GET":
        rows = Project.objects.select_related("snapshot").all()
        return JsonResponse({"results": [_project_summary(project) for project in rows]})
    try:
        payload = _json_body(request)
    except ValueError as exc:
        return _error(str(exc), 400)
    template_key = payload.get("template_key")
    try:
        m3.template_def(template_key)
        bundle = m3.get_current_bundle()
        config = m3.default_config(template_key, bundle)
        evidence = m3.build_evidence(template_key, bundle, config)
    except m3.BundleError as exc:
        return _error(str(exc), 422)
    if not evidence.get("available"):
        return _error(
            evidence.get("unavailable_message") or "The selected template has no usable evidence in the current snapshot.",
            422,
            warnings=evidence.get("warnings") or [],
        )
    snapshot_id = (bundle.get("snapshot") or {}).get("id")
    snapshot = DataSnapshot.objects.filter(pk=snapshot_id).first() if snapshot_id else None
    name = payload.get("name")
    if not isinstance(name, str) or not name.strip():
        name = _default_name(template_key, evidence)
    project = Project.objects.create(
        name=name.strip()[:200],
        template_key=template_key,
        series=evidence["series"],
        snapshot=snapshot,
        data_bundle=bundle,
        config=config,
        evidence=m3.public_evidence(evidence),
        headline=evidence["headline"],
        subtitle=evidence["subtitle"],
        captions=evidence["captions"],
        claims_stale=False,
    )
    return JsonResponse({"project": _serialize_project(project, include_options=True)}, status=201)


@require_GET
def project_detail(request, project_id):
    project = _project_or_404(project_id)
    return JsonResponse({"project": _serialize_project(project, include_options=True)})


@csrf_protect
@require_POST
def project_save(request, project_id):
    project = _project_or_404(project_id)
    try:
        payload = _json_body(request)
    except ValueError as exc:
        return _error(str(exc), 400)
    try:
        project, _ = _apply_payload(project, payload)
    except m3.BundleError as exc:
        return _error(str(exc), 422)
    return JsonResponse({"project": _serialize_project(project, include_options=True)})


@csrf_protect
@require_POST
def project_preview(request, project_id):
    project = _project_or_404(project_id)
    try:
        payload = _json_body(request)
    except ValueError as exc:
        return _error(str(exc), 400)
    try:
        config = m3.normalize_config(
            project.template_key,
            project.data_bundle,
            payload.get("config") if "config" in payload else project.config,
        )
        evidence = m3.build_evidence(project.template_key, project.data_bundle, config)
    except m3.BundleError as exc:
        return _error(str(exc), 422)
    if "headline" in payload:
        headline = payload.get("headline")
    else:
        headline = project.headline
    if not isinstance(headline, str) or not headline.strip():
        headline = evidence["headline"]
    if "subtitle" in payload:
        subtitle = payload.get("subtitle")
    else:
        subtitle = project.subtitle
    if not isinstance(subtitle, str) or not subtitle.strip():
        subtitle = evidence["subtitle"]
    headline = headline.strip()[:220]
    subtitle = subtitle.strip()[:420]
    current_captions = m3.generate_captions(evidence, headline, subtitle)
    captions = dict(project.captions or {})
    captions_payload = payload.get("captions")
    if payload.get("regenerate_captions") or payload.get("auto_captions"):
        captions = dict(current_captions)
    elif isinstance(captions_payload, dict):
        for key, limit in (("instagram", 2200), ("facebook", 5000)):
            value = captions_payload.get(key)
            if isinstance(value, str) and value.strip():
                captions[key] = value.strip()[:limit]
    for key in ("instagram", "facebook"):
        if not (captions.get(key) or "").strip():
            captions[key] = current_captions[key]
    html = m3.render_evidence_html(evidence, headline, subtitle)
    stored = project.evidence if isinstance(project.evidence, dict) else {}
    return JsonResponse({
        "html": html,
        "config": config,
        "evidence": m3.public_evidence(evidence),
        "suggestions": {
            "headline": evidence["headline"],
            "subtitle": evidence["subtitle"],
            "captions": evidence["captions"],
        },
        "captions": captions,
        "captions_current": current_captions,
        "custom": {
            "headline": headline.strip() != evidence["headline"].strip(),
            "subtitle": subtitle.strip() != evidence["subtitle"].strip(),
            "captions": {
                key: (captions.get(key) or "").strip() != (current_captions.get(key) or "").strip()
                for key in ("instagram", "facebook")
            },
        },
        "warnings": evidence.get("warnings") or [],
        "available": bool(evidence.get("available")),
        "stale": _stale_state(project, evidence),
        "signature": evidence["signature"],
        "draft_signature_changed": bool(stored.get("signature") and stored.get("signature") != evidence["signature"]),
    })


@csrf_protect
@require_POST
def project_export(request, project_id):
    project = _project_or_404(project_id)
    try:
        payload = _json_body(request)
    except ValueError as exc:
        return _error(str(exc), 400)
    try:
        project, evidence = _apply_payload(project, payload)
    except m3.BundleError as exc:
        return _error(str(exc), 422)
    if not evidence.get("available"):
        return _error(
            evidence.get("unavailable_message") or "This project has no usable evidence to export.",
            422,
            warnings=evidence.get("warnings") or [],
        )
    html = m3.render_evidence_html(evidence, project.headline, project.subtitle)
    result = _export_png(project, evidence, html)
    if not result.get("ok"):
        return _error(result.get("error") or "Export failed.", 422, details=result)
    return JsonResponse({
        "ok": True,
        "export": result["export"],
        "project": _serialize_project(project, include_options=True),
    })


@require_GET
def render_page(request, project_id):
    project = _project_or_404(project_id)
    try:
        html = m3.render_project_html(project)
    except m3.BundleError as exc:
        return HttpResponse(
            f"<!doctype html><html><body style='background:#070d18;color:#f8fafc;font-family:sans-serif;padding:40px'>"
            f"<h1>Preview unavailable</h1><p>{m3.esc(str(exc))}</p></body></html>",
            content_type="text/html; charset=utf-8",
            status=422,
        )
    return HttpResponse(html, content_type="text/html; charset=utf-8")


@require_GET
def exports(request):
    rows = ProjectExport.objects.select_related("project").order_by("-created_at", "-id")
    return JsonResponse({
        "results": [
            {
                "id": row.id,
                "project_id": row.project_id,
                "project_name": row.project.name,
                "template_key": row.project.template_key,
                "series": row.project.series,
                "snapshot_id": row.project.snapshot_id,
                "created_at": row.created_at.isoformat() if row.created_at else None,
                **_serialize_export(row),
            }
            for row in rows
        ],
        "count": rows.count(),
    })
