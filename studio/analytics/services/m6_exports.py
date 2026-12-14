"""M6 export packages: responsive formats, validated PNG slides, public text files,
provenance/data files, ZIP archive, history, safe retry and re-download.

Exports are written under data/exports/m6/<Athens date>/<sequence_id>/ with a
sibling <sequence_id>.zip. Earlier versions are never overwritten.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import shutil
import threading
import zipfile
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.utils import timezone
from PIL import Image
from playwright.sync_api import sync_playwright

from analytics.services import m3, m5_projects, m5_render, m6_copy, m6_render
from exports.models import ExportVersion

M6_EXPORT_ROOT_NAME = "exports/m6"

M6_OVERFLOW_JS = """
({W, H}) => {
  const footer = document.querySelector('.footer');
  const footerTop = footer ? footer.getBoundingClientRect().top : H;
  const bad = [];
  for (const el of document.querySelectorAll('.top *, .kicker, .headline, .subhead, .body *, .footer *')) {
    const r = el.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) continue;
    if (r.bottom > H + 1 || r.right > W + 1 || r.left < -1 || r.top < -1) {
      bad.push({cls: (el.className || '').toString(), reason: 'canvas', top: r.top, bottom: r.bottom, left: r.left, right: r.right});
    } else if (r.bottom > footerTop - 1 && !el.closest('.footer')) {
      bad.push({cls: (el.className || '').toString(), reason: 'footer-overlap', top: r.top, bottom: r.bottom, footerTop});
    }
  }
  const clipped = [];
  for (const el of document.querySelectorAll('.body *, .headline, .subhead')) {
    if (el.children.length > 0) continue;
    const style = getComputedStyle(el);
    if (!el.textContent.trim()) continue;
    const hidden = style.overflow !== 'visible' || style.overflowX !== 'visible' || style.overflowY !== 'visible';
    if (hidden && (el.scrollWidth > el.clientWidth + 4 || el.scrollHeight > el.clientHeight + 4)) {
      clipped.push({cls: (el.className || '').toString(), sw: el.scrollWidth, cw: el.clientWidth, sh: el.scrollHeight, ch: el.clientHeight});
    }
  }
  return {
    scrollWidth: document.documentElement.scrollWidth,
    scrollHeight: document.documentElement.scrollHeight,
    footerTop,
    bad: bad.slice(0, 20),
    clipped: clipped.slice(0, 20),
    fonts: document.fonts.status,
    fontCount: document.fonts.size,
    imagesOk: Array.from(document.images).every(img => img.complete && img.naturalWidth > 0),
    textLength: (document.querySelector('.slide')?.innerText || '').trim().length,
  };
}
"""


class M6ExportError(RuntimeError):
    pass


def _export_root() -> Path:
    return Path(settings.DATA_ROOT) / M6_EXPORT_ROOT_NAME


def _safe_name(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", value or "project").strip("_") or "project"


def _relative_url(path_value: str) -> str:
    path = Path(path_value).resolve()
    root = _export_root().resolve()
    try:
        rel = path.relative_to(root).as_posix()
    except ValueError:
        return ""
    return "/studio-exports/m6/" + rel


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_public_source(evidence: dict) -> dict:
    source = evidence.get("source") or {}
    return {
        "label": source.get("label") or "Catch & Stats",
        "data_date": source.get("data_date") or "",
        "season_label": source.get("season_label") or "",
        "snapshot_id": source.get("snapshot_id"),
    }


def _source_data(project, effective: dict) -> dict:
    bundle = project.data_bundle if isinstance(project.data_bundle, dict) else {}
    source = bundle.get("source") or {}
    public_source = {
        "label": source.get("label") or "Catch & Stats",
        "data_date": source.get("data_date") or "",
        "season_label": source.get("season_label") or (bundle.get("season") or {}).get("label") or "",
        "snapshot_id": project.snapshot_id,
        "snapshot_status": project.snapshot.status if project.snapshot_id and project.snapshot else None,
        "season": (bundle.get("season") or {}).get("title") or (bundle.get("season") or {}).get("label") or "",
    }
    evidence_rows = []
    if project.kind == "carousel":
        for index, slide in enumerate(project.slides or [], start=1):
            if slide.get("kind") == "reveal":
                evidence_rows.append({
                    "slide": index,
                    "slide_id": slide.get("id"),
                    "kind": "reveal",
                    "template_key": slide.get("template_key") or "",
                    "headline": "The Answer",
                    "note": "Answer content appears on the reveal slide only.",
                })
                continue
            evidence = slide.get("evidence") or {}
            if not evidence:
                continue
            public = m3.public_evidence(evidence)
            evidence_rows.append({
                "slide": index,
                "slide_id": slide.get("id"),
                "kind": slide.get("kind"),
                "template_key": slide.get("template_key") or "",
                "headline": public.get("headline") or slide.get("headline") or "",
                "subtitle": public.get("subtitle") or slide.get("subtitle") or "",
                "findings": public.get("findings") or [],
                "sample": public.get("sample"),
                "sample_text": public.get("sample_text"),
                "units": public.get("units") or "",
                "qualifications": public.get("qualifications") or [],
                "filters": public.get("filters") or {},
                "source": _safe_public_source(evidence),
            })
    else:
        evidence = m5_projects._evidence_for(project.template_key, project.data_bundle, project.config)
        if m5_projects._is_quiz_template(project.template_key):
            evidence, _ = m5_render.strip_quiz_answer(evidence)
        public = m3.public_evidence(evidence)
        evidence_rows.append({
            "slide": 1,
            "slide_id": "single",
            "kind": "single",
            "template_key": project.template_key,
            "headline": public.get("headline") or project.headline or "",
            "subtitle": public.get("subtitle") or project.subtitle or "",
            "findings": public.get("findings") or [],
            "sample": public.get("sample"),
            "sample_text": public.get("sample_text"),
            "units": public.get("units") or "",
            "qualifications": public.get("qualifications") or [],
            "filters": public.get("filters") or {},
            "source": _safe_public_source(evidence),
        })
    return {
        "schema": "catch-stats-m6-source-data-v1",
        "project_id": project.id,
        "project_name": project.name,
        "project_kind": project.kind,
        "series": project.series,
        "headline": project.headline,
        "subtitle": project.subtitle,
        "source": public_source,
        "public_attribution": effective["copy_data"].get("source_attribution") or "",
        "evidence": evidence_rows,
        "qualification_notes": [
            "Only completed games/seasons are used; sample filters are shown in each evidence item."
        ],
    }


def _evidence_csv(project) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([
        "slide_number", "slide_id", "slide_kind", "template_key", "headline", "subtitle",
        "finding", "sample", "units", "source_label", "data_date", "season_label",
    ])
    rows = []
    if project.kind == "carousel":
        for index, slide in enumerate(project.slides or [], start=1):
            if slide.get("kind") == "reveal":
                writer.writerow([index, slide.get("id") or "", "reveal", slide.get("template_key") or "", "The Answer", "", "", "", "", "", "", ""])
                continue
            evidence = slide.get("evidence") or {}
            if not evidence:
                continue
            public = m3.public_evidence(evidence)
            findings = public.get("findings") or [""]
            source = _safe_public_source(evidence)
            for finding in findings:
                writer.writerow([
                    index, slide.get("id") or "", slide.get("kind") or "", slide.get("template_key") or "",
                    public.get("headline") or slide.get("headline") or "",
                    public.get("subtitle") or slide.get("subtitle") or "",
                    finding, public.get("sample_text") or m5_render._plain(str(public.get("sample") or "")),
                    public.get("units") or "", source["label"], source["data_date"], source["season_label"],
                ])
    else:
        evidence = m5_projects._evidence_for(project.template_key, project.data_bundle, project.config)
        if m5_projects._is_quiz_template(project.template_key):
            evidence, _ = m5_render.strip_quiz_answer(evidence)
        public = m3.public_evidence(evidence)
        findings = public.get("findings") or [""]
        source = _safe_public_source(evidence)
        for finding in findings:
            writer.writerow([
                1, "single", "single", project.template_key,
                public.get("headline") or project.headline or "",
                public.get("subtitle") or project.subtitle or "",
                finding, public.get("sample_text") or m5_render._plain(str(public.get("sample") or "")),
                public.get("units") or "", source["label"], source["data_date"], source["season_label"],
            ])
    return buffer.getvalue()


def _render_jobs(project, canvas_format: str) -> list[dict]:
    if project.kind == "carousel":
        rows = m6_render.render_sequence(project, project.slides or [], project.design, canvas_format)
        for row in rows:
            if not row.get("html") or row.get("error"):
                raise M6ExportError(f"Slide {row.get('index')} could not render: {row.get('error') or 'empty HTML'}")
        return rows
    evidence = m5_projects._evidence_for(project.template_key, project.data_bundle, project.config)
    if m5_projects._is_quiz_template(project.template_key):
        evidence, _ = m5_render.strip_quiz_answer(evidence)
    html_text = m6_render.render_single(
        project,
        evidence,
        project.headline,
        project.subtitle,
        project.design,
        canvas_format,
    )
    return [{"id": "single", "index": 1, "kind": "single", "headline": project.headline, "html": html_text, "error": ""}]


def _text_file(value: str) -> str:
    return (value or "").strip() + "\n"


def _build_metadata(project, version: ExportVersion, effective: dict, files: list[dict], source_data: dict, include_csv: bool, validation: dict, stale_warning: str) -> dict:
    latest_revision = project.revisions.order_by("-created_at").first()
    copy_data = effective["copy_data"]
    return {
        "schema": "catch-stats-m6-export-v1",
        "sequence_id": version.sequence_id,
        "format": version.format,
        "width": version.width,
        "height": version.height,
        "slide_count": version.slide_count,
        "created_at": version.created_at.isoformat() if version.created_at else None,
        "project": {
            "id": project.id,
            "name": project.name,
            "series": project.series,
            "kind": project.kind,
            "status": project.status,
            "template_key": project.template_key,
            "snapshot_id": project.snapshot_id,
            "source_revision_id": latest_revision.id if latest_revision else None,
            "project_updated_at": project.updated_at.isoformat() if project.updated_at else None,
        },
        "files": [
            {"path": item["path"], "bytes": item["bytes"], "sha256": item["sha256"], **({"width": item["width"], "height": item["height"]} if "width" in item else {})}
            for item in files
        ],
        "public_copy": {
            "manual_fields": copy_data.get("manual") or {},
            "stale_warning": stale_warning,
            "validation": validation,
            "provider": copy_data.get("provider") or {"provider": "offline", "mode": "deterministic"},
            "headline_alternatives": effective.get("headline_alternatives") or [],
        },
        "source_snapshot": {
            "id": project.snapshot_id,
            "season": source_data["source"].get("season"),
            "season_label": source_data["source"].get("season_label"),
            "data_date": source_data["source"].get("data_date"),
            "status": source_data["source"].get("snapshot_status"),
        },
        "included_evidence_csv": bool(include_csv),
        "archive": {
            "zip_filename": f"{version.sequence_id}.zip",
            "contains_html": False,
        },
    }


def _package_files(project, version: ExportVersion, rendered: list[dict], effective: dict, out_dir: Path, include_csv: bool, validation: dict, stale_warning: str) -> list[dict]:
    width, height = version.width, version.height
    files: list[dict] = []
    slides_dir = out_dir / "slides"
    slides_dir.mkdir(parents=True, exist_ok=True)
    # Playwright rendering writes slides/01.png..; verify dimensions/order and collect checksums.
    for index in range(1, len(rendered) + 1):
        path = slides_dir / f"{index:02d}.png"
        if not path.exists() or path.stat().st_size <= 5000:
            raise M6ExportError(f"Slide {index:02d} PNG is missing or empty.")
        with Image.open(path) as image:
            actual = image.size
            extrema = image.convert("RGB").getextrema()
        if actual != (width, height):
            raise M6ExportError(f"Slide {index:02d} dimensions {actual[0]}x{actual[1]} do not match {width}x{height}.")
        if not any(low != high for low, high in extrema):
            raise M6ExportError(f"Slide {index:02d} is blank.")
        files.append({"path": f"slides/{index:02d}.png", "bytes": path.stat().st_size, "sha256": _sha256(path), "width": width, "height": height})

    source_data = _source_data(project, effective)
    copy_data = effective["copy_data"]
    captions = effective["captions"]
    alt_texts = copy_data.get("alt_texts") or {}
    if project.kind == "carousel":
        alt_lines = []
        for index, slide in enumerate(project.slides or [], start=1):
            alt_lines.append(f"{index:02d}: {alt_texts.get(str(slide.get('id')), '')}")
        alt_text = "\n".join(alt_lines).strip() + "\n"
    else:
        alt_text = _text_file(alt_texts.get("single") or "")
    public_files = {
        "instagram_caption.txt": _text_file(captions.get("instagram") or ""),
        "facebook_caption.txt": _text_file(captions.get("facebook") or ""),
        "alt_texts.txt": alt_text,
        "hashtags.txt": _text_file(copy_data.get("hashtags_text") or " ".join(copy_data.get("hashtags") or [])),
        "engagement_question.txt": _text_file(copy_data.get("engagement_question") or ""),
        "source_attribution.txt": _text_file(copy_data.get("source_attribution") or ""),
    }
    if not (captions.get("instagram") or "").strip() or not (captions.get("facebook") or "").strip():
        raise M6ExportError("Instagram and Facebook captions must be present before export.")
    for filename, content in public_files.items():
        if not content.strip():
            raise M6ExportError(f"Public text file {filename} would be empty.")
        path = out_dir / filename
        path.write_text(content, encoding="utf-8")
        files.append({"path": filename, "bytes": path.stat().st_size, "sha256": _sha256(path)})

    source_path = out_dir / "source_data.json"
    source_path.write_text(json.dumps(source_data, indent=2, ensure_ascii=False), encoding="utf-8")
    files.append({"path": "source_data.json", "bytes": source_path.stat().st_size, "sha256": _sha256(source_path)})

    if include_csv:
        csv_path = out_dir / "evidence.csv"
        csv_path.write_text(_evidence_csv(project), encoding="utf-8", newline="")
        if csv_path.stat().st_size <= 20:
            raise M6ExportError("evidence.csv is empty.")
        files.append({"path": "evidence.csv", "bytes": csv_path.stat().st_size, "sha256": _sha256(csv_path)})

    # metadata.json lists the payload files; its own bytes/checksum are recorded in version.manifest and the ZIP.
    metadata = _build_metadata(project, version, effective, files, source_data, include_csv, validation, stale_warning)
    metadata_path = out_dir / "metadata.json"
    metadata_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")
    files.append({
        "path": "metadata.json",
        "bytes": metadata_path.stat().st_size,
        "sha256": _sha256(metadata_path),
    })
    version.manifest = {
        "files": [item["path"] for item in files],
        "slide_count": len(rendered),
        "format": version.format,
        "width": width,
        "height": height,
    }
    return files


def _verify_zip(zip_path: Path, out_dir: Path, files: list[dict], version: ExportVersion) -> dict:
    if not zip_path.exists() or zip_path.stat().st_size <= 5000:
        raise M6ExportError("ZIP archive is missing or empty.")
    expected = sorted(item["path"] for item in files)
    with zipfile.ZipFile(zip_path, "r") as archive:
        bad = archive.testzip()
        if bad:
            raise M6ExportError(f"ZIP CRC check failed for {bad}.")
        names = archive.namelist()
        if sorted(names) != expected:
            raise M6ExportError("ZIP contents do not match the validated file list.")
        if any(".." in name or name.startswith("/") or "\\" in name for name in names):
            raise M6ExportError("ZIP contains an unsafe path.")
        slide_names = sorted(name for name in names if name.startswith("slides/") and name.endswith(".png"))
        if len(slide_names) != version.slide_count:
            raise M6ExportError("ZIP slide count does not match the sequence.")
        expected_slides = [f"slides/{index:02d}.png" for index in range(1, version.slide_count + 1)]
        if slide_names != expected_slides:
            raise M6ExportError("ZIP slide order is not contiguous 01..NN.")
        with archive.open("metadata.json") as fh:
            metadata = json.loads(fh.read().decode("utf-8"))
        if metadata.get("slide_count") != version.slide_count or metadata.get("format") != version.format:
            raise M6ExportError("metadata.json does not match the export version.")
    with Image.open(out_dir / "slides" / "01.png") as image:
        if image.size != (version.width, version.height):
            raise M6ExportError("Slide dimensions changed after packaging.")
    return {"verified": True, "files": len(files), "slides": version.slide_count}


def _persist_progress(version_id: int, progress: int) -> None:
    """Update progress from outside the Playwright event-loop thread."""
    def worker():
        from django.db import connections
        try:
            ExportVersion.objects.filter(pk=version_id).update(progress=progress)
        except Exception:  # noqa: BLE001
            pass
        finally:
            connections.close_all()
    thread = threading.Thread(target=worker, daemon=True)
    thread.start()
    thread.join(timeout=2)


def _render_pngs(project, rendered: list[dict], out_dir: Path, width: int, height: int, version: ExportVersion) -> None:
    slides_dir = out_dir / "slides"
    slides_dir.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=bool(settings.PLAYWRIGHT_HEADLESS))
        context = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1, color_scheme="dark")
        page = context.new_page()
        page.set_default_timeout(30000)
        total = len(rendered)
        for index, row in enumerate(rendered, start=1):
            html_text = row.get("html") or ""
            if not html_text:
                raise M6ExportError(f"Slide {index:02d} has empty HTML.")
            page.set_content(html_text, wait_until="load")
            page.evaluate("document.fonts.ready")
            page.evaluate("""() => Promise.all(Array.from(document.images).map(img => img.complete ? Promise.resolve() : new Promise(resolve => { img.onload = resolve; img.onerror = resolve; })))""")
            page.wait_for_timeout(180)
            report = page.evaluate(M6_OVERFLOW_JS, {"W": width, "H": height})
            if report.get("fonts") != "loaded":
                raise M6ExportError(f"Slide {index:02d}: fonts were not ready (status {report.get('fonts')}).")
            if not report.get("imagesOk", True):
                raise M6ExportError(f"Slide {index:02d}: one or more assets failed to load.")
            if report.get("scrollWidth", 0) > width or report.get("scrollHeight", 0) > height:
                raise M6ExportError(f"Slide {index:02d}: canvas scrolls beyond {width}x{height}.")
            if report.get("bad"):
                raise M6ExportError(f"Slide {index:02d}: clipping/overlap detected ({report['bad'][0].get('reason')}).")
            if report.get("clipped"):
                raise M6ExportError(f"Slide {index:02d}: text clipping detected in {report['clipped'][0].get('cls') or 'element'}.")
            if report.get("textLength", 0) < 12:
                raise M6ExportError(f"Slide {index:02d}: rendered slide appears empty.")
            png_path = slides_dir / f"{index:02d}.png"
            tmp_path = slides_dir / f".{index:02d}.tmp.png"
            page.screenshot(path=str(tmp_path), type="png", full_page=False)
            if not tmp_path.exists() or tmp_path.stat().st_size <= 5000:
                raise M6ExportError(f"Slide {index:02d}: screenshot is empty.")
            with Image.open(tmp_path) as image:
                if image.size != (width, height):
                    raise M6ExportError(f"Slide {index:02d}: screenshot dimensions {image.size} do not match {width}x{height}.")
            tmp_path.replace(png_path)
            version.progress = max(1, int(index / max(1, total) * 75))
            _persist_progress(version.pk, version.progress)
        browser.close()


def create_export_version(
    project,
    *,
    canvas_format: str = "native",
    include_evidence_csv: bool = False,
    retry_of: int | None = None,
) -> ExportVersion:
    fmt = str(canvas_format or "native").lower()
    if fmt not in m6_render.FORMATS:
        raise M6ExportError(f"Unsupported export format: {canvas_format}")
    if fmt not in m6_render.FORMATS:
        fmt = "native"
    spec = m6_render.FORMATS[fmt]
    width, height = spec["width"], spec["height"]
    now = datetime.now(m3.TZ)
    date_dir = _export_root() / f"{now:%Y-%m-%d}"
    date_dir.mkdir(parents=True, exist_ok=True)
    base = f"m6_{project.pk:03d}_{_safe_name(project.kind)}_{fmt}_{now:%Y%m%d_%H%M%S}"
    sequence_id = base
    suffix = 1
    while ExportVersion.objects.filter(sequence_id=sequence_id).exists() or (date_dir / sequence_id).exists() or (date_dir / f"{sequence_id}.zip").exists():
        suffix += 1
        sequence_id = f"{base}_v{suffix}"
    slide_count = len(project.slides or []) if project.kind == "carousel" else 1
    out_dir = date_dir / sequence_id
    zip_path = date_dir / f"{sequence_id}.zip"
    version = ExportVersion.objects.create(
        project=project,
        sequence_id=sequence_id,
        format=fmt,
        status="running",
        progress=0,
        out_dir=str(out_dir),
        zip_path="",
        width=width,
        height=height,
        slide_count=slide_count,
        metadata={
            "snapshot_id": project.snapshot_id,
            "source_revision_id": project.revisions.order_by("-created_at").first().id if project.revisions.exists() else None,
            "project_updated_at": project.updated_at.isoformat() if project.updated_at else None,
            "include_evidence_csv": bool(include_evidence_csv),
            "retry_of": retry_of,
            "format": fmt,
        },
    )
    try:
        effective = m6_copy.effective_copy(project)
        validation = effective["validation"]
        if validation.get("issues"):
            raise M6ExportError("Public copy validation failed: " + " ".join(validation["issues"]))
        stale_warning = effective["stale_reason"] if effective.get("stale") else ""
        rendered = _render_jobs(project, fmt)
        if len(rendered) != slide_count:
            raise M6ExportError("Rendered slide count does not match the project sequence.")
        out_dir.mkdir(parents=True, exist_ok=True)
        _render_pngs(project, rendered, out_dir, width, height, version)
        version.progress = 80
        ExportVersion.objects.filter(pk=version.pk).update(progress=80)
        files = _package_files(project, version, rendered, effective, out_dir, include_evidence_csv, validation, stale_warning)
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for item in files:
                archive.write(out_dir / item["path"], arcname=item["path"])
        verification = _verify_zip(zip_path, out_dir, files, version)
        version.zip_path = str(zip_path)
        version.status = "completed"
        version.progress = 100
        version.completed_at = timezone.now()
        version.error = ""
        version.manifest = {**(version.manifest or {}), **verification, "files": [item["path"] for item in files]}
        version.metadata = {
            **(version.metadata or {}),
            "validation": validation,
            "stale_warning": stale_warning,
            "copy_manual": effective["manual"],
            "source_snapshot_id": project.snapshot_id,
            "manifest_summary": {
                "sequence_id": sequence_id,
                "format": fmt,
                "width": width,
                "height": height,
                "slide_count": slide_count,
                "file_count": len(files),
            },
        }
        version.save()
        return version
    except Exception as exc:  # noqa: BLE001
        # Remove partial artifacts so a failed version never looks downloadable.
        try:
            zip_path.unlink(missing_ok=True)
        except OSError:
            pass
        if out_dir.exists():
            shutil.rmtree(out_dir, ignore_errors=True)
        version.status = "failed"
        version.error = str(exc)[:1500]
        version.zip_path = ""
        version.completed_at = timezone.now()
        version.save()
        return version


def retry_export_version(version: ExportVersion) -> ExportVersion:
    metadata = version.metadata or {}
    return create_export_version(
        version.project,
        canvas_format=version.format,
        include_evidence_csv=bool(metadata.get("include_evidence_csv")),
        retry_of=version.id,
    )


def serialize_version(version: ExportVersion) -> dict:
    metadata = version.metadata or {}
    out_dir = Path(version.out_dir) if version.out_dir else None
    slides = []
    if out_dir and out_dir.exists():
        slide_dir = out_dir / "slides"
        if slide_dir.exists():
            for index in range(1, version.slide_count + 1):
                png = slide_dir / f"{index:02d}.png"
                if png.exists():
                    slides.append({
                        "index": index,
                        "url": _relative_url(str(png)),
                        "width": version.width,
                        "height": version.height,
                    })
    return {
        "id": version.id,
        "sequence_id": version.sequence_id,
        "project_id": version.project_id,
        "project_name": version.project.name if version.project_id else "",
        "series": version.project.series if version.project_id else "",
        "project_kind": version.project.kind if version.project_id else "",
        "format": version.format,
        "format_label": dict(ExportVersion.FORMATS).get(version.format, version.format),
        "width": version.width,
        "height": version.height,
        "slide_count": version.slide_count,
        "status": version.status,
        "status_label": dict(ExportVersion.STATUSES).get(version.status, version.status),
        "progress": version.progress,
        "error": version.error,
        "created_at": version.created_at.isoformat() if version.created_at else None,
        "completed_at": version.completed_at.isoformat() if version.completed_at else None,
        "zip_url": _relative_url(version.zip_path) if version.zip_path else "",
        "download_url": f"/studio-api/v1/m6/exports/{version.id}/download/" if version.zip_path else "",
        "slides": slides,
        "file_count": len((version.manifest or {}).get("files") or []),
        "files": (version.manifest or {}).get("files") or [],
        "snapshot_id": metadata.get("snapshot_id", version.project.snapshot_id if version.project_id else None),
        "source_revision_id": metadata.get("source_revision_id"),
        "retry_of": metadata.get("retry_of"),
        "stale_warning": metadata.get("stale_warning") or "",
        "validation": metadata.get("validation") or {},
        "include_evidence_csv": bool(metadata.get("include_evidence_csv")),
    }
