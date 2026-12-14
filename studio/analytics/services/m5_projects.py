"""M5 project lifecycle: carousel creation, designed single posts, revisions,
autosave and explicit data updates.

All evidence is built on the server from the project's frozen bundle. The client
never supplies trusted statistics, and locked/approved slides are retained.
"""
from __future__ import annotations

import copy
import hashlib
import json
import uuid
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.cache import cache

from analytics.models import DataSnapshot
from analytics.services import m3, m4_ideas, m5_render
from content.models import Project, ProjectRevision

CHART_KINDS = {"main", "supporting", "comparison", "matchup", "quiz", "reveal"}
TEXT_KINDS = {"cover", "highlight", "takeaway", "closing", "custom"}
SLIDE_KINDS = CHART_KINDS | TEXT_KINDS
MAX_SLIDES = 20
REVISION_LIMIT = 24


class M5Error(RuntimeError):
    pass


def new_slide_id() -> str:
    return uuid.uuid4().hex[:12]


def _text(value, limit=220, default=""):
    text = str(value if value is not None else default).strip()
    return text[:limit]


def _json_hash(value) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()


def _snapshot_for_bundle(bundle: dict) -> DataSnapshot | None:
    snapshot_id = (bundle.get("snapshot") or {}).get("id")
    return DataSnapshot.objects.filter(pk=snapshot_id).first() if snapshot_id else None


def _is_quiz_template(template_key: str) -> bool:
    if not template_key.startswith("idea:"):
        return False
    try:
        spec = m4_ideas.get_spec(int(template_key.split(":", 1)[1]))
    except Exception:  # noqa: BLE001
        return False
    return spec.get("chart_type") in ("quiz_reveal", "clue_reveal")


def _evidence_for(template_key: str, bundle: dict, config: dict | None) -> dict:
    if template_key.startswith("idea:"):
        try:
            idea_id = int(template_key.split(":", 1)[1])
        except (TypeError, ValueError) as exc:
            raise M5Error(f"Invalid idea template: {template_key}") from exc
        return m4_ideas.build_evidence(idea_id, bundle, config)
    if template_key not in m3.TEMPLATE_ORDER:
        raise M5Error(f"Unknown template: {template_key}")
    return m3.build_evidence(template_key, bundle, config)


def _normalize_template_config(template_key: str, bundle: dict, config: dict | None) -> dict:
    if template_key.startswith("idea:"):
        try:
            idea_id = int(template_key.split(":", 1)[1])
        except (TypeError, ValueError) as exc:
            raise M5Error(f"Invalid idea template: {template_key}") from exc
        return m4_ideas.normalize_config(idea_id, bundle, config)
    return m3.normalize_config(template_key, bundle, config)


def _default_template_config(template_key: str, bundle: dict) -> dict:
    if template_key.startswith("idea:"):
        try:
            idea_id = int(template_key.split(":", 1)[1])
        except (TypeError, ValueError) as exc:
            raise M5Error(f"Invalid idea template: {template_key}") from exc
        return m4_ideas.default_config(idea_id, bundle)
    return m3.default_config(template_key, bundle)


def _public(evidence: dict) -> dict:
    return m3.public_evidence(evidence)


def _chart_slide(
    template_key: str,
    bundle: dict,
    *,
    kind: str = "main",
    config: dict | None = None,
    headline: str | None = None,
    subtitle: str | None = None,
    headline_custom: bool = False,
    subtitle_custom: bool = False,
    design: dict | None = None,
    locked: bool = False,
    slide_id: str | None = None,
    pair_id: str | None = None,
    issue: str | None = None,
    kicker: str | None = None,
    explanation: str | None = None,
) -> dict:
    config = _normalize_template_config(template_key, bundle, config) if config is not None else _default_template_config(template_key, bundle)
    evidence = _evidence_for(template_key, bundle, config)
    if template_key == "positional_matchup" and evidence.get("available"):
        from analytics.services import m5_editorial
        positional_takeaway = m5_editorial.positional_takeaway_for_evidence(evidence)
        if positional_takeaway:
            evidence.setdefault("body_data", {})["takeaway"] = positional_takeaway
    answer = m5_render.answer_from_evidence(evidence) if _is_quiz_template(template_key) else ""
    if kind == "quiz" or (_is_quiz_template(template_key) and kind in ("main", "supporting")):
        kind = "quiz"
        question, answer = m5_render.strip_quiz_answer(evidence)
        evidence = question
        if (evidence.get("body_data") or {}).get("chart_type") == "clue_reveal":
            from analytics.services import m5_editorial
            m5_editorial.polish_clue_evidence(evidence)
        headline_value = headline if headline_custom and headline else evidence.get("headline")
        subtitle_value = subtitle if subtitle_custom and subtitle else evidence.get("subtitle")
    elif kind == "reveal":
        evidence = copy.deepcopy(evidence)
        chart = (evidence.setdefault("body_data", {})).setdefault("chart_data", {})
        chart["reveal"] = True
        if (evidence.get("body_data") or {}).get("chart_type") == "clue_reveal":
            from analytics.services import m5_editorial
            m5_editorial.polish_clue_evidence(evidence)
        headline_value = headline if headline_custom and headline else (headline or "The Reveal")
        subtitle_value = subtitle if subtitle_custom and subtitle else "The identities behind the comparison."
    else:
        headline_value = headline if headline_custom and headline else (headline or evidence.get("headline"))
        subtitle_value = subtitle if subtitle_custom and subtitle else (subtitle or evidence.get("subtitle"))
    slide = {
        "id": slide_id or new_slide_id(),
        "kind": kind,
        "template_key": template_key,
        "config": config,
        "headline": _text(headline_value, 220),
        "subtitle": _text(subtitle_value, 420),
        "issue": _text(issue, 60),
        "kicker": _text(kicker, 60),
        "explanation": _text(explanation, 700),
        "headline_custom": bool(headline_custom),
        "subtitle_custom": bool(subtitle_custom),
        "design": m5_render.normalize_design_override(design, evidence.get("series") or "wednesday"),
        "locked": bool(locked),
        "evidence": evidence,
        "signature": evidence.get("signature"),
        "available": bool(evidence.get("available")),
        "status": evidence.get("status") or ("available" if evidence.get("available") else "blocked"),
        "pair_id": pair_id,
    }
    if kind == "reveal":
        slide["answer"] = answer
        slide["evidence_signature"] = evidence.get("signature")
    return slide


def quiz_pair(template_key: str, bundle: dict, *, config: dict | None = None, design: dict | None = None, locked: bool = False) -> list[dict]:
    question = _chart_slide(
        template_key,
        bundle,
        kind="quiz",
        config=config,
        design=design,
        locked=locked,
    )
    reveal = _chart_slide(
        template_key,
        bundle,
        kind="reveal",
        config=config,
        headline="The Reveal",
        subtitle="The identities behind the comparison.",
        design=design,
        locked=locked,
        pair_id=question["id"],
    )
    question["pair_id"] = reveal["id"]
    return [question, reveal]


def text_slide(
    kind: str,
    *,
    headline: str = "",
    subtitle: str = "",
    kicker: str = "",
    issue: str = "",
    items: list | None = None,
    bullets: list | None = None,
    paragraphs: list | None = None,
    stats: list | None = None,
    question: str = "",
    sample: str = "",
    design: dict | None = None,
    locked: bool = True,
    slide_id: str | None = None,
) -> dict:
    kind = kind if kind in TEXT_KINDS else "custom"
    return {
        "id": slide_id or new_slide_id(),
        "kind": kind,
        "template_key": "",
        "config": {},
        "headline": _text(headline, 220),
        "subtitle": _text(subtitle, 420),
        "headline_custom": True,
        "subtitle_custom": True,
        "kicker": _text(kicker, 60),
        "issue": _text(issue, 60),
        "items": copy.deepcopy(items or []),
        "bullets": copy.deepcopy(bullets or []),
        "paragraphs": copy.deepcopy(paragraphs or []),
        "stats": copy.deepcopy(stats or []),
        "question": _text(question, 500),
        "sample": _text(sample, 200),
        "design": m5_render.normalize_design_override(design, "wednesday"),
        "locked": bool(locked),
        "evidence": {},
        "available": True,
        "status": "available",
    }


def prepare_slide(raw: dict, bundle: dict, series: str) -> dict:
    if not isinstance(raw, dict):
        raise M5Error("Each slide must be an object.")
    kind = str(raw.get("kind") or "main")
    if kind not in SLIDE_KINDS:
        raise M5Error(f"Unsupported slide kind: {kind}")
    template_key = str(raw.get("template_key") or "")
    if kind in CHART_KINDS and template_key:
        return _chart_slide(
            template_key,
            bundle,
            kind=kind,
            config=raw.get("config") if isinstance(raw.get("config"), dict) else None,
            headline=raw.get("headline"),
            subtitle=raw.get("subtitle"),
            headline_custom=bool(raw.get("headline_custom")),
            subtitle_custom=bool(raw.get("subtitle_custom")),
            design=raw.get("design") if isinstance(raw.get("design"), dict) else None,
            locked=bool(raw.get("locked")),
            slide_id=str(raw.get("id") or "") or None,
            pair_id=raw.get("pair_id"),
            issue=raw.get("issue"),
            kicker=raw.get("kicker"),
            explanation=raw.get("explanation"),
        )
    if kind == "reveal":
        if not template_key:
            # A stored reveal without a template is a plain text reveal.
            answer = m5_render.safe_inline(raw.get("answer") or "")
            return {
                **text_slide(
                    "custom",
                    headline=raw.get("headline") or "The Reveal",
                    subtitle=raw.get("subtitle") or "",
                    bullets=raw.get("bullets") or [],
                    design=raw.get("design"),
                    locked=bool(raw.get("locked", True)),
                    slide_id=raw.get("id"),
                ),
                "kind": "reveal",
                "answer": answer,
                "evidence": {},
            }
        return _chart_slide(
            template_key,
            bundle,
            kind="reveal",
            config=raw.get("config") if isinstance(raw.get("config"), dict) else None,
            headline=raw.get("headline"),
            subtitle=raw.get("subtitle"),
            headline_custom=bool(raw.get("headline_custom")),
            subtitle_custom=bool(raw.get("subtitle_custom")),
            design=raw.get("design") if isinstance(raw.get("design"), dict) else None,
            locked=bool(raw.get("locked")),
            slide_id=str(raw.get("id") or "") or None,
            pair_id=raw.get("pair_id"),
            issue=raw.get("issue"),
            kicker=raw.get("kicker"),
            explanation=raw.get("explanation"),
        )
    slide = text_slide(
        kind,
        headline=raw.get("headline") or "",
        subtitle=raw.get("subtitle") or "",
        kicker=raw.get("kicker") or "",
        issue=raw.get("issue") or "",
        items=raw.get("items") or [],
        bullets=raw.get("bullets") or [],
        paragraphs=raw.get("paragraphs") or [],
        stats=raw.get("stats") or [],
        question=raw.get("question") or "",
        sample=raw.get("sample") or "",
        design=raw.get("design") if isinstance(raw.get("design"), dict) else None,
        locked=bool(raw.get("locked", True)),
        slide_id=str(raw.get("id") or "") or None,
    )
    slide["design"] = m5_render.normalize_design_override(raw.get("design"), series)
    return slide


def _state(project: Project, *, include_bundle: bool = False) -> dict:
    payload = {
        "name": project.name,
        "template_key": project.template_key,
        "series": project.series,
        "kind": project.kind,
        "snapshot_id": project.snapshot_id,
        "config": project.config,
        "design": project.design,
        "slides": project.slides,
        "evidence": project.evidence,
        "headline": project.headline,
        "subtitle": project.subtitle,
        "captions": project.captions,
        "claims_stale": project.claims_stale,
        "status": project.status,
        "planned_date": project.planned_date.isoformat() if project.planned_date else None,
        "archived_at": project.archived_at.isoformat() if project.archived_at else None,
        "previous_status": project.previous_status,
        "headline_alternatives": project.headline_alternatives,
        "copy_data": project.copy_data,
        "dismissed_warnings": project.dismissed_warnings,
    }
    if include_bundle:
        payload["data_bundle"] = project.data_bundle
    return payload


def create_revision(project: Project, kind: str = "save", *, note: str = "", include_bundle: bool = False) -> ProjectRevision | None:
    payload = _state(project, include_bundle=include_bundle)
    digest = _json_hash(payload)
    latest = project.revisions.first()
    if kind in ("autosave", "save") and latest and _json_hash(latest.payload) == digest and latest.kind == kind:
        return latest
    revision = ProjectRevision.objects.create(
        project=project,
        kind=kind if kind in dict(ProjectRevision.KINDS) else "save",
        payload=payload,
        note=note[:240],
    )
    old_ids = list(project.revisions.values_list("id", flat=True)[REVISION_LIMIT:])
    if old_ids:
        ProjectRevision.objects.filter(id__in=old_ids).delete()
    return revision


def _stale(project: Project, evidence: dict | None = None) -> dict:
    current = DataSnapshot.objects.filter(is_current=True).first()
    reasons = []
    snapshot_changed = bool(project.snapshot_id and current and project.snapshot_id != current.id)
    if snapshot_changed:
        reasons.append(
            f"Global data uses snapshot #{current.id}; this project remains frozen to snapshot #{project.snapshot_id}."
        )
    if project.claims_stale:
        reasons.append("Saved manual copy was preserved after evidence inputs changed. Review it before export.")
    stored = project.evidence if isinstance(project.evidence, dict) else {}
    if evidence and stored.get("signature") and stored.get("signature") != evidence.get("signature"):
        reasons.append("The stored evidence summary differs from the current calculation for this frozen bundle.")
    return {
        "is_stale": bool(reasons),
        "reasons": reasons,
        "snapshot_changed": snapshot_changed,
        "claims_flagged": bool(project.claims_stale),
        "project_snapshot_id": project.snapshot_id,
        "current_snapshot_id": current.id if current else None,
    }


def _revision_summary(row: ProjectRevision) -> dict:
    payload = row.payload or {}
    slides = payload.get("slides") or []
    return {
        "id": row.id,
        "kind": row.kind,
        "kind_label": dict(ProjectRevision.KINDS).get(row.kind, row.kind),
        "note": row.note,
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "headline": payload.get("headline") or (slides[0].get("headline") if slides else "") or "",
        "slide_count": len(slides),
    }


def _exports(project: Project) -> list[dict]:
    root = Path(settings.DATA_ROOT) / "exports" / "m5"
    out = []
    for row in project.exports.order_by("-created_at", "-id"):
        metadata = row.metadata or {}
        if not metadata.get("m5"):
            continue
        path = Path(row.path).resolve()
        try:
            rel = path.relative_to(root.resolve()).as_posix()
        except ValueError:
            url = None
        else:
            url = f"/studio-exports/m5/{rel}"
        out.append({
            "id": row.id,
            "url": url,
            "path": str(path),
            "slide_index": metadata.get("slide_index"),
            "slide_id": metadata.get("slide_id"),
            "sequence_id": metadata.get("sequence_id"),
            "width": row.width,
            "height": row.height,
            "created_at": row.created_at.isoformat() if row.created_at else None,
            "metadata": metadata,
        })
    return out


def serialize_project(project: Project, *, include_options: bool = True, include_previews: bool = True) -> dict:
    bundle = project.data_bundle if isinstance(project.data_bundle, dict) else {}
    evidence = None
    render_error = ""
    design = m5_render.normalize_design(project.design, project.series)
    previews = {}
    slides_payload = []
    if project.kind == "carousel":
        slides = project.slides if isinstance(project.slides, list) else []
        if include_previews:
            previews = {row["id"]: row for row in m5_render.render_sequence(project, slides, design)}
        for index, slide in enumerate(slides, start=1):
            row = dict(slide)
            row["index"] = index
            row["preview"] = previews.get(row.get("id"))
            slides_payload.append(row)
        cover = next((slide for slide in slides if slide.get("kind") == "cover"), None)
        first_chart = next((slide for slide in slides if slide.get("evidence")), None)
        evidence = _public(first_chart["evidence"]) if first_chart else (project.evidence or {})
        headline = project.headline or (cover or {}).get("headline") or (evidence or {}).get("headline") or ""
        subtitle = project.subtitle or (cover or {}).get("subtitle") or (evidence or {}).get("subtitle") or ""
        available = any(slide.get("available", True) for slide in slides)
        warnings = list((evidence or {}).get("warnings") or [])
        suggestions = {
            "headline": headline,
            "subtitle": subtitle,
            "captions": project.captions or {},
        }
        custom = {"headline": bool(project.headline), "subtitle": bool(project.subtitle)}
        captions = dict(project.captions or {})
        captions_edited = {"instagram": False, "facebook": False}
        template = {
            "key": "carousel",
            "name": "Carousel",
            "series": project.series,
            "issue": "CAROUSEL",
            "kicker": "MULTI-SLIDE STORY",
            "description": "Ordered M5 carousel sequence.",
            "controls": [],
        }
    else:
        try:
            evidence = m3.build_evidence(project.template_key, bundle, project.config)
        except Exception as exc:  # noqa: BLE001
            render_error = str(exc)
        stored = project.evidence if isinstance(project.evidence, dict) else {}
        if evidence:
            effective_headline = (project.headline or "").strip() or evidence["headline"]
            effective_subtitle = (project.subtitle or "").strip() or evidence["subtitle"]
            current_captions = m3.generate_captions(
                evidence, effective_headline, effective_subtitle, include_filters=False
            )
            captions = dict(project.captions or {})
            for key in ("instagram", "facebook"):
                if not (captions.get(key) or "").strip():
                    captions[key] = current_captions[key]
            captions_edited = {
                key: (captions.get(key) or "").strip() != (current_captions.get(key) or "").strip()
                for key in ("instagram", "facebook")
            }
            suggestions = {
                "headline": evidence["headline"],
                "subtitle": evidence["subtitle"],
                "captions": current_captions,
            }
            evidence_payload = _public(evidence)
            warnings = list(evidence.get("warnings") or [])
            available = bool(evidence.get("available"))
            custom = {
                "headline": effective_headline.strip() != evidence["headline"].strip(),
                "subtitle": effective_subtitle.strip() != evidence["subtitle"].strip(),
            }
            if include_previews:
                try:
                    previews = {"single": m5_render.render_single(project, evidence, effective_headline, effective_subtitle, design)}
                except Exception as exc:  # noqa: BLE001
                    render_error = str(exc)
            headline = effective_headline
            subtitle = effective_subtitle
        else:
            evidence_payload = stored
            headline = project.headline or stored.get("headline") or ""
            subtitle = project.subtitle or stored.get("subtitle") or ""
            captions = dict(project.captions or stored.get("captions") or {"instagram": "", "facebook": ""})
            captions_edited = {"instagram": False, "facebook": False}
            suggestions = {"headline": stored.get("headline") or "", "subtitle": stored.get("subtitle") or "", "captions": captions}
            warnings = list(stored.get("warnings") or [])
            available = bool(stored.get("available"))
            custom = {"headline": False, "subtitle": False}
        template = m3.template_def(project.template_key)
    stale = _stale(project, evidence)
    from analytics.services import m6_copy, m6_exports
    effective_copy_data = m6_copy.effective_copy(project)
    payload = {
        "id": project.id,
        "name": project.name,
        "kind": project.kind,
        "is_carousel": project.kind == "carousel",
        "template_key": project.template_key,
        "template": template,
        "series": project.series,
        "snapshot_id": project.snapshot_id,
        "snapshot_date": m3._athens_date(project.snapshot.created_at) if project.snapshot_id and project.snapshot else None,
        "config": project.config,
        "design": design,
        "headline": headline,
        "subtitle": subtitle,
        "captions": effective_copy_data["captions"],
        "copy_data": effective_copy_data["copy_data"],
        "copy_meta": {
            "manual": effective_copy_data["manual"],
            "validation": effective_copy_data["validation"],
            "stale": effective_copy_data["stale"],
            "stale_reason": effective_copy_data["stale_reason"],
            "warnings": effective_copy_data["warnings"],
            "generated_for_signature": effective_copy_data["generated_for_signature"],
            "current_signature": effective_copy_data["current_signature"],
            "suggestions": effective_copy_data["generated"] if not project.headline_alternatives else None,
        },
        "headline_alternatives": effective_copy_data["headline_alternatives"],
        "status": project.status,
        "status_label": dict(Project.STATUSES).get(project.status, project.status),
        "planned_date": project.planned_date.isoformat() if project.planned_date else None,
        "archived_at": project.archived_at.isoformat() if project.archived_at else None,
        "previous_status": project.previous_status,
        "is_archived": project.status == "archived",
        "suggestions": suggestions,
        "captions_edited": captions_edited,
        "custom": custom,
        "evidence": evidence if project.kind == "carousel" and isinstance(evidence, dict) else _public(evidence) if evidence else {},
        "evidence_signature": (evidence or {}).get("signature") if isinstance(evidence, dict) else None,
        "warnings": warnings,
        "available": available,
        "claims_stale": project.claims_stale,
        "stale": stale,
        "render_error": render_error,
        "preview_url": f"/studio/render/{project.id}/",
        "created_at": project.created_at.isoformat() if project.created_at else None,
        "updated_at": project.updated_at.isoformat() if project.updated_at else None,
        "slides": slides_payload,
        "slide_count": len(slides_payload) if project.kind == "carousel" else 1,
        "previews": previews,
        "revisions": [_revision_summary(row) for row in project.revisions.all()[:12]],
        "exports": _exports(project),
        "export_versions": [
            m6_exports.serialize_version(version)
            for version in project.export_versions.all()[:16]
        ],
    }
    if include_options:
        try:
            payload["options"] = m3.build_options(bundle)
        except Exception:  # noqa: BLE001
            payload["options"] = {"teams": [], "players": [], "weeks": [], "metrics": [], "data": {}}
    return payload


def _apply_m6_copy_fields(project: Project, payload: dict, *, evidence: dict | None = None) -> None:
    from analytics.services import m6_copy

    if "headline_alternatives" in payload and isinstance(payload.get("headline_alternatives"), list):
        project.headline_alternatives = [
            str(item).strip()[:220] for item in payload["headline_alternatives"] if str(item).strip()
        ][:3]
    if isinstance(payload.get("copy_data"), dict):
        old = dict(project.copy_data or {})
        incoming = payload["copy_data"]
        merged = {**old, **incoming}
        if isinstance(incoming.get("manual"), dict):
            manual_old = old.get("manual") if isinstance(old.get("manual"), dict) else {}
            merged["manual"] = {**manual_old, **incoming["manual"]}
        if isinstance(merged.get("hashtags"), list):
            merged["hashtags"] = [str(tag).strip() for tag in merged["hashtags"] if str(tag).strip()]
            merged["hashtags_text"] = " ".join(merged["hashtags"])
        if isinstance(merged.get("alt_texts"), dict):
            merged["alt_texts"] = {str(key): str(value or "").strip()[:500] for key, value in merged["alt_texts"].items()}
        project.copy_data = merged
    if project.copy_data or "copy_data" in payload or "headline_alternatives" in payload or isinstance(payload.get("captions"), dict):
        data = dict(project.copy_data or {})
        if not data.get("generated_for_signature"):
            data["generated_for_signature"] = m6_copy.copy_signature(project)
        validation = m6_copy.validate_copy_fields(project)
        if validation["answer_leaks"]:
            raise M5Error("Quiz answer cannot appear in public copy before the reveal: " + "; ".join(validation["answer_leaks"]))
        data["validation"] = validation
        project.copy_data = data


def _apply_single_payload(project: Project, payload: dict) -> dict:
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
    current_captions = m3.generate_captions(evidence, headline, subtitle, include_filters=False)
    captions = dict(project.captions or {})
    if payload.get("regenerate_captions") or payload.get("auto_captions"):
        captions = dict(current_captions)
    elif isinstance(payload.get("captions"), dict):
        for key, limit in (("instagram", 2200), ("facebook", 5000)):
            value = payload["captions"].get(key)
            if isinstance(value, str) and value.strip():
                captions[key] = value.strip()[:limit]
    for key, limit in (("instagram", 2200), ("facebook", 5000)):
        if not (captions.get(key) or "").strip():
            captions[key] = current_captions[key][:limit]
        else:
            captions[key] = str(captions[key]).strip()[:limit]
    custom_headline = headline != evidence["headline"]
    custom_subtitle = subtitle != evidence["subtitle"]
    custom_captions = any(
        (captions.get(key) or "").strip() != (current_captions.get(key) or "").strip()
        for key in ("instagram", "facebook")
    )
    old_signature = (project.evidence or {}).get("signature") if isinstance(project.evidence, dict) else None
    project.claims_stale = bool(
        old_signature
        and old_signature != evidence["signature"]
        and (custom_headline or custom_subtitle or custom_captions)
    )
    project.config = config
    project.headline = headline
    project.subtitle = subtitle
    project.captions = captions
    _apply_m6_copy_fields(project, payload, evidence=evidence)
    project.evidence = _public(evidence)
    if isinstance(payload.get("name"), str) and payload["name"].strip():
        project.name = payload["name"].strip()[:200]
    if isinstance(payload.get("design"), dict):
        project.design = m5_render.normalize_design(payload["design"], project.series)
    return evidence


def _apply_carousel_payload(project: Project, payload: dict) -> list[dict]:
    raw_slides = payload.get("slides")
    if not isinstance(raw_slides, list):
        raise M5Error("A carousel save requires a slides list.")
    if not raw_slides:
        raise M5Error("A carousel needs at least one slide.")
    if len(raw_slides) > MAX_SLIDES:
        raise M5Error(f"A carousel can contain at most {MAX_SLIDES} slides.")
    prepared = []
    seen = set()
    for raw in raw_slides:
        slide = prepare_slide(raw, project.data_bundle, project.series)
        if slide["id"] in seen:
            raise M5Error("Slide ids must be unique.")
        seen.add(slide["id"])
        prepared.append(slide)
    project.kind = "carousel"
    project.template_key = "carousel"
    project.slides = prepared
    if isinstance(payload.get("design"), dict):
        project.design = m5_render.normalize_design(payload["design"], project.series)
    if isinstance(payload.get("name"), str) and payload["name"].strip():
        project.name = payload["name"].strip()[:200]
    cover = next((slide for slide in prepared if slide.get("kind") == "cover"), None)
    first_chart = next((slide for slide in prepared if slide.get("evidence")), None)
    project.headline = _text(payload.get("headline") or (cover or {}).get("headline") or "", 220)
    project.subtitle = _text(payload.get("subtitle") or (cover or {}).get("subtitle") or "", 420)
    project.evidence = _public(first_chart["evidence"]) if first_chart else {}
    evidence_for_captions = first_chart["evidence"] if first_chart else None
    if evidence_for_captions:
        current_captions = m3.generate_captions(
            evidence_for_captions,
            project.headline or evidence_for_captions["headline"],
            project.subtitle or evidence_for_captions["subtitle"],
            include_filters=False,
        )
    else:
        current_captions = {"instagram": "", "facebook": ""}
    captions = dict(project.captions or {})
    if isinstance(payload.get("captions"), dict):
        for key, limit in (("instagram", 2200), ("facebook", 5000)):
            value = payload["captions"].get(key)
            if isinstance(value, str) and value.strip():
                captions[key] = value.strip()[:limit]
    for key in ("instagram", "facebook"):
        if not (captions.get(key) or "").strip():
            captions[key] = current_captions.get(key) or ""
    project.captions = captions
    project.config = payload.get("config") if isinstance(payload.get("config"), dict) else project.config
    project.claims_stale = bool(payload.get("claims_stale", project.claims_stale))
    _apply_m6_copy_fields(project, payload, evidence=evidence_for_captions)
    return prepared


def save_project(project: Project, payload: dict, *, autosave: bool = False) -> Project:
    if project.kind == "carousel":
        _apply_carousel_payload(project, payload)
    else:
        _apply_single_payload(project, payload)
    if project.snapshot_id is None and (project.data_bundle.get("snapshot") or {}).get("id"):
        project.snapshot = _snapshot_for_bundle(project.data_bundle)
    project.save()
    cache.clear()
    create_revision(project, "autosave" if autosave else "save")
    return project


def duplicate_project(project: Project) -> Project:
    slides = copy.deepcopy(project.slides or [])
    id_map = {slide.get("id"): new_slide_id() for slide in slides if slide.get("id")}
    for slide in slides:
        old_id = slide.get("id")
        slide["id"] = id_map.get(old_id, new_slide_id())
        if slide.get("pair_id") in id_map:
            slide["pair_id"] = id_map[slide["pair_id"]]
    copy_data = copy.deepcopy(project.copy_data or {})
    if isinstance(copy_data.get("alt_texts"), dict):
        copy_data["alt_texts"] = {
            id_map.get(old_id, old_id): value for old_id, value in copy_data["alt_texts"].items()
        }
    if isinstance((copy_data.get("manual") or {}).get("alt_texts"), dict):
        copy_data["manual"]["alt_texts"] = {
            id_map.get(old_id, old_id): value for old_id, value in copy_data["manual"]["alt_texts"].items()
        }
    clone = Project.objects.create(
        name=f"Copy of {project.name}"[:240],
        template_key=project.template_key,
        series=project.series,
        kind=project.kind,
        snapshot=project.snapshot,
        data_bundle=copy.deepcopy(project.data_bundle),
        config=copy.deepcopy(project.config),
        design=copy.deepcopy(project.design),
        slides=slides,
        evidence=copy.deepcopy(project.evidence),
        headline=project.headline,
        subtitle=project.subtitle,
        captions=copy.deepcopy(project.captions),
        claims_stale=project.claims_stale,
        status="draft",
        planned_date=None,
        archived_at=None,
        previous_status="",
        headline_alternatives=copy.deepcopy(project.headline_alternatives or []),
        copy_data=copy_data,
        dismissed_warnings=[],
    )
    from analytics.services import m6_copy
    if clone.copy_data:
        fixed = dict(clone.copy_data)
        fixed["generated_for_signature"] = m6_copy.copy_signature(clone)
        validation = m6_copy.validate_copy_fields(clone, captions=clone.captions, copy_data=fixed, headline_alternatives=clone.headline_alternatives)
        fixed["validation"] = validation
        clone.copy_data = fixed
        clone.save(update_fields=["copy_data"])
    create_revision(clone, "save", note="Duplicated project")
    return clone


def restore_revision(project: Project, revision: ProjectRevision) -> Project:
    payload = revision.payload or {}
    revision_snapshot_id = payload.get("snapshot_id")
    if isinstance(payload.get("data_bundle"), dict):
        project.data_bundle = payload["data_bundle"]
        project.snapshot = _snapshot_for_bundle(payload["data_bundle"])
    elif revision_snapshot_id and project.snapshot_id and str(revision_snapshot_id) != str(project.snapshot_id):
        raise M5Error(
            "This revision predates a data update. Restore the saved pre-update revision instead so the frozen bundle and evidence stay together."
        )
    project.name = payload.get("name") or project.name
    project.template_key = payload.get("template_key") or project.template_key
    project.series = payload.get("series") or project.series
    project.kind = payload.get("kind") or project.kind
    project.config = payload.get("config") or {}
    project.design = payload.get("design") or {}
    project.slides = payload.get("slides") or []
    project.evidence = payload.get("evidence") or {}
    project.headline = payload.get("headline") or ""
    project.subtitle = payload.get("subtitle") or ""
    project.captions = payload.get("captions") or {}
    project.claims_stale = bool(payload.get("claims_stale"))
    project.status = payload.get("status") if payload.get("status") in dict(Project.STATUSES) else "draft"
    planned = payload.get("planned_date")
    if isinstance(planned, str) and planned:
        from datetime import date
        try:
            planned = date.fromisoformat(planned[:10])
        except ValueError:
            planned = None
    elif not planned:
        planned = None
    project.planned_date = planned
    archived_at = payload.get("archived_at")
    if isinstance(archived_at, str) and archived_at:
        from django.utils.dateparse import parse_datetime
        archived_at = parse_datetime(archived_at)
    project.archived_at = archived_at or None
    project.previous_status = str(payload.get("previous_status") or "")
    project.headline_alternatives = payload.get("headline_alternatives") if isinstance(payload.get("headline_alternatives"), list) else []
    project.copy_data = payload.get("copy_data") if isinstance(payload.get("copy_data"), dict) else {}
    project.dismissed_warnings = payload.get("dismissed_warnings") if isinstance(payload.get("dismissed_warnings"), list) else []
    project.save()
    create_revision(project, "restore", note=f"Restored revision #{revision.id}")
    cache.clear()
    return project


def project_diff(project: Project, bundle: dict, current_snapshot: DataSnapshot | None) -> dict:
    project_bundle = project.data_bundle if isinstance(project.data_bundle, dict) else {}
    changes = []
    warnings = []
    if project.kind == "carousel":
        for index, slide in enumerate(project.slides or [], start=1):
            if not slide.get("evidence") or not slide.get("template_key"):
                continue
            try:
                config = _normalize_template_config(slide["template_key"], bundle, slide.get("config"))
                fresh = _evidence_for(slide["template_key"], bundle, config)
                if slide.get("kind") == "quiz":
                    fresh, _ = m5_render.strip_quiz_answer(fresh)
            except Exception as exc:  # noqa: BLE001
                warnings.append(f"Slide {index:02d} cannot be recalculated: {exc}")
                changes.append({
                    "slide_id": slide.get("id"),
                    "index": index,
                    "headline": slide.get("headline"),
                    "status": "unsupported",
                    "message": str(exc),
                })
                continue
            old_sig = slide.get("signature") or (slide.get("evidence") or {}).get("signature")
            new_sig = fresh.get("signature")
            changed = old_sig != new_sig
            changes.append({
                "slide_id": slide.get("id"),
                "index": index,
                "kind": slide.get("kind"),
                "headline_before": slide.get("headline") or (slide.get("evidence") or {}).get("headline"),
                "headline_after": (slide.get("headline") if slide.get("headline_custom") else fresh.get("headline")),
                "subtitle_before": slide.get("subtitle") or (slide.get("evidence") or {}).get("subtitle"),
                "subtitle_after": (slide.get("subtitle") if slide.get("subtitle_custom") else fresh.get("subtitle")),
                "sample_before": (slide.get("evidence") or {}).get("sample"),
                "sample_after": fresh.get("sample"),
                "changed": changed,
                "locked": bool(slide.get("locked")),
                "status": "locked" if slide.get("locked") else ("changed" if changed else "unchanged"),
            })
    else:
        try:
            config = m3.normalize_config(project.template_key, bundle, project.config)
            fresh = m3.build_evidence(project.template_key, bundle, config)
        except Exception as exc:  # noqa: BLE001
            return {
                "ok": True,
                "project_snapshot_id": project.snapshot_id,
                "current_snapshot_id": current_snapshot.id if current_snapshot else None,
                "current_snapshot_date": m3._athens_date(current_snapshot.created_at) if current_snapshot else None,
                "changes": [],
                "unsupported": [str(exc)],
                "warnings": [str(exc)],
                "config_changed": False,
            }
        stored = project.evidence if isinstance(project.evidence, dict) else {}
        old_sig = stored.get("signature")
        new_sig = fresh.get("signature")
        config_changed = config != project.config
        changes.append({
            "slide_id": None,
            "index": 1,
            "kind": "single",
            "headline_before": project.headline or stored.get("headline"),
            "headline_after": project.headline or fresh.get("headline"),
            "subtitle_before": project.subtitle or stored.get("subtitle"),
            "subtitle_after": project.subtitle or fresh.get("subtitle"),
            "sample_before": stored.get("sample"),
            "sample_after": fresh.get("sample"),
            "changed": old_sig != new_sig,
            "locked": False,
            "status": "changed" if old_sig != new_sig else "unchanged",
            "config_changed": config_changed,
        })
        if config_changed:
            warnings.append("Some controls are not available in the new data and will fall back to their nearest supported value.")
    return {
        "ok": True,
        "project_snapshot_id": project.snapshot_id,
        "current_snapshot_id": current_snapshot.id if current_snapshot else None,
        "current_snapshot_date": m3._athens_date(current_snapshot.created_at) if current_snapshot else None,
        "changes": changes,
        "warnings": warnings,
        "config_changed": any(change.get("config_changed") for change in changes),
        "data_changed": project_bundle.get("snapshot", {}).get("id") != bundle.get("snapshot", {}).get("id"),
    }


def apply_data_update(project: Project, bundle: dict, current_snapshot: DataSnapshot | None, *, expected_snapshot_id=None) -> tuple[Project, list[str]]:
    if expected_snapshot_id is not None:
        actual = (bundle.get("snapshot") or {}).get("id")
        if str(expected_snapshot_id) != str(actual):
            raise M5Error("The global snapshot changed while the diff was open. Reopen the data update and review the new diff.")
    warnings = []
    create_revision(project, "pre-update", note="Snapshot before Update Project Data", include_bundle=True)
    old_bundle = project.data_bundle
    project.data_bundle = bundle
    project.snapshot = current_snapshot or _snapshot_for_bundle(bundle)
    project.claims_stale = False
    if project.kind == "carousel":
        updated = []
        for index, slide in enumerate(project.slides or [], start=1):
            if not slide.get("evidence") or not slide.get("template_key"):
                updated.append(slide)
                continue
            if slide.get("locked"):
                updated.append(slide)
                warnings.append(f"Slide {index:02d} is locked and kept its approved evidence.")
                continue
            try:
                fresh = prepare_slide(
                    {
                        **slide,
                        "headline": slide.get("headline") if slide.get("headline_custom") else None,
                        "subtitle": slide.get("subtitle") if slide.get("subtitle_custom") else None,
                        "headline_custom": bool(slide.get("headline_custom")),
                        "subtitle_custom": bool(slide.get("subtitle_custom")),
                    },
                    bundle,
                    project.series,
                )
                if not fresh.get("available"):
                    warnings.append(f"Slide {index:02d} is unsupported on the new data; it keeps a labelled blocked state.")
                if slide.get("evidence", {}).get("signature") != fresh.get("signature") and (
                    slide.get("headline_custom") or slide.get("subtitle_custom")
                ):
                    project.claims_stale = True
                    warnings.append(f"Slide {index:02d} has manual copy; review it against the updated evidence.")
                updated.append(fresh)
            except Exception as exc:  # noqa: BLE001
                updated.append(slide)
                warnings.append(f"Slide {index:02d} could not be updated and keeps its previous evidence: {exc}")
        project.slides = updated
        first_chart = next((slide for slide in updated if slide.get("evidence")), None)
        project.evidence = _public(first_chart["evidence"]) if first_chart else {}
    else:
        old_config = project.config
        try:
            config = m3.normalize_config(project.template_key, bundle, project.config)
            if config != old_config:
                warnings.append("Data controls were re-normalized for the new snapshot; review the selected teams, players or fixture.")
            evidence = m3.build_evidence(project.template_key, bundle, config)
        except Exception as exc:  # noqa: BLE001
            project.data_bundle = old_bundle
            raise M5Error(f"The project could not be rebuilt on the new data: {exc}") from exc
        if not evidence.get("available"):
            warnings.append("This project is unsupported on the new data; its previous copy is preserved and the evidence is marked unavailable.")
        old_signature = (project.evidence or {}).get("signature")
        old_evidence = None
        try:
            old_evidence = m3.build_evidence(project.template_key, old_bundle, old_config)
        except Exception:  # noqa: BLE001
            pass
        old_suggestions = _public(old_evidence) if old_evidence else (project.evidence or {})
        old_headline = (old_suggestions.get("headline") or "").strip()
        old_subtitle = (old_suggestions.get("subtitle") or "").strip()
        custom_headline = bool((project.headline or "").strip() and old_headline and project.headline.strip() != old_headline)
        custom_subtitle = bool((project.subtitle or "").strip() and old_subtitle and project.subtitle.strip() != old_subtitle)
        old_captions = old_suggestions.get("captions") or {}
        custom_captions = any(
            (project.captions.get(key) or "").strip()
            and (project.captions.get(key) or "").strip() != (old_captions.get(key) or "").strip()
            for key in ("instagram", "facebook")
        )
        if old_signature and old_signature != evidence.get("signature") and (custom_headline or custom_subtitle or custom_captions):
            project.claims_stale = True
            warnings.append("Manual headline, subtitle or captions were preserved after the evidence changed. Review the copy.")
        project.config = config
        project.evidence = _public(evidence)
        project.headline = project.headline.strip() if custom_headline else (evidence.get("headline") or "")
        project.subtitle = project.subtitle.strip() if custom_subtitle else (evidence.get("subtitle") or "")
        if not custom_captions:
            project.captions = m3.generate_captions(
                evidence, project.headline, project.subtitle, include_filters=False
            )
        elif evidence.get("warnings"):
            warnings.extend(evidence.get("warnings") or [])
    from analytics.services import m6_copy
    warnings.extend(m6_copy.sync_copy_after_evidence_change(project))
    validation = m6_copy.validate_copy_fields(project)
    if project.copy_data:
        data = dict(project.copy_data)
        data["validation"] = validation
        project.copy_data = data
    project.save()
    create_revision(project, "update-data", note="Applied Update Project Data")
    cache.clear()
    return project, warnings


def regenerate_slides(project: Project, slide_ids: list[str] | None = None, *, force: bool = False) -> tuple[Project, list[str]]:
    if project.kind != "carousel":
        raise M5Error("Only carousels have regeneratable slides.")
    selected = set(slide_ids or [])
    warnings = []
    slides = project.slides or []
    by_id = {slide.get("id"): slide for slide in slides}
    targets = []
    for slide in slides:
        if selected and slide.get("id") not in selected:
            continue
        if not slide.get("template_key") or not slide.get("evidence"):
            continue
        if slide.get("locked") and not force:
            warnings.append(f"{slide.get('headline') or slide.get('id')} is locked and was retained.")
            continue
        targets.append(slide)
    target_ids = set()
    for slide in targets:
        target_ids.add(slide.get("id"))
        pair_id = slide.get("pair_id")
        if pair_id in by_id:
            target_ids.add(pair_id)
    for index, slide in enumerate(slides, start=1):
        if slide.get("id") not in target_ids:
            continue
        if not slide.get("template_key"):
            continue
        if slide.get("kind") == "reveal" and slide.get("pair_id") in by_id and slide.get("id") not in selected:
            # The pair was selected through the question slide.
            pass
        try:
            fresh = prepare_slide(
                {
                    **slide,
                    "headline": slide.get("headline") if slide.get("headline_custom") else None,
                    "subtitle": slide.get("subtitle") if slide.get("subtitle_custom") else None,
                },
                project.data_bundle,
                project.series,
            )
            slides[index - 1] = fresh
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"Slide {index:02d} could not be regenerated: {exc}")
    project.slides = slides
    _refresh_project_meta(project)
    from analytics.services import m6_copy
    warnings.extend(m6_copy.sync_copy_after_evidence_change(project))
    if project.copy_data:
        data = dict(project.copy_data)
        data["validation"] = m6_copy.validate_copy_fields(project)
        project.copy_data = data
    project.save()
    cache.clear()
    if not warnings:
        warnings.append(f"Regenerated {len(target_ids)} slide(s) from the frozen bundle.")
    return project, warnings


def _refresh_project_meta(project: Project) -> None:
    slides = project.slides or []
    cover = next((slide for slide in slides if slide.get("kind") == "cover"), None)
    first_chart = next((slide for slide in slides if slide.get("evidence")), None)
    if cover:
        project.headline = cover.get("headline") or project.headline
        project.subtitle = cover.get("subtitle") or project.subtitle
    if first_chart:
        project.evidence = _public(first_chart["evidence"])
        if not (project.captions.get("instagram") or "").strip() and not (project.captions.get("facebook") or "").strip():
            project.captions = m3.generate_captions(
                first_chart["evidence"],
                project.headline or first_chart["evidence"].get("headline") or "",
                project.subtitle or first_chart["evidence"].get("subtitle") or "",
                include_filters=False,
            )


def add_slide(project: Project, payload: dict) -> list[dict]:
    if project.kind != "carousel":
        raise M5Error("Slides can only be added to a carousel.")
    slides = list(project.slides or [])
    if len(slides) >= MAX_SLIDES:
        raise M5Error(f"A carousel can contain at most {MAX_SLIDES} slides.")
    position = payload.get("position")
    try:
        position = max(0, min(len(slides), int(position))) if position is not None else len(slides)
    except (TypeError, ValueError):
        position = len(slides)
    kind = str(payload.get("kind") or "custom")
    template_key = str(payload.get("template_key") or "")
    if not template_key and payload.get("idea_id"):
        template_key = f"idea:{int(payload['idea_id'])}"
    if template_key and (not payload.get("kind") or kind in TEXT_KINDS):
        kind = "main"
    created: list[dict] = []
    if kind in TEXT_KINDS or (kind == "reveal" and not template_key):
        slide = prepare_slide({**payload, "kind": kind}, project.data_bundle, project.series)
        created = [slide]
    else:
        if not template_key:
            raise M5Error("A chart slide needs a template or idea.")
        config = payload.get("config")
        if _is_quiz_template(template_key):
            config = _normalize_template_config(template_key, project.data_bundle, config)
            created = quiz_pair(template_key, project.data_bundle, config=config, design=payload.get("design"), locked=bool(payload.get("locked")))
        else:
            created = [
                _chart_slide(
                    template_key,
                    project.data_bundle,
                    kind=kind if kind in CHART_KINDS else "main",
                    config=config,
                    design=payload.get("design"),
                    locked=bool(payload.get("locked")),
                )
            ]
    for offset, slide in enumerate(created):
        slides.insert(position + offset, slide)
    project.slides = slides
    _refresh_project_meta(project)
    project.save()
    create_revision(project, "save", note="Added slide")
    cache.clear()
    return created


def apply_template(project: Project, slide_id: str, payload: dict) -> dict:
    slides = list(project.slides or [])
    index = next((i for i, slide in enumerate(slides) if slide.get("id") == slide_id), None)
    if index is None:
        raise M5Error("Slide not found.")
    current = slides[index]
    kind = str(payload.get("kind") or current.get("kind") or "main")
    template_key = str(payload.get("template_key") or "")
    if not template_key and payload.get("idea_id"):
        template_key = f"idea:{int(payload['idea_id'])}"
    if template_key and _is_quiz_template(template_key):
        raise M5Error("Use Add slide for a quiz/reveal pair; a quiz cannot replace one slide without its reveal.")
    if template_key:
        replacement = _chart_slide(
            template_key,
            project.data_bundle,
            kind=kind if kind in CHART_KINDS else "main",
            config=payload.get("config"),
            design=current.get("design"),
            locked=bool(current.get("locked")),
            slide_id=current.get("id"),
        )
    else:
        replacement = prepare_slide({**current, **payload, "kind": kind, "id": slide_id}, project.data_bundle, project.series)
    slides[index] = replacement
    project.slides = slides
    _refresh_project_meta(project)
    project.save()
    create_revision(project, "save", note="Changed slide template")
    cache.clear()
    return replacement


# ---------------------------------------------------------------------------
# Creation
# ---------------------------------------------------------------------------

def _registry_items():
    return [m4_ideas.get_spec(permanent_id) for permanent_id in range(1, 91)]


def _available_idea(spec: dict) -> bool:
    return spec.get("data_status") in ("available", "partial")


def _pick_default_idea(series: str) -> dict:
    for spec in _registry_items():
        if spec.get("series") != series or not _available_idea(spec):
            continue
        if spec.get("chart_type") in ("quiz_reveal", "clue_reveal", "histogram"):
            continue
        return spec
    raise M5Error(f"No available {series} idea is registered.")


def _related_ideas(main: dict, bundle: dict, limit: int = 2) -> list[dict]:
    candidates = []
    for spec in _registry_items():
        if spec["id"] == main["id"] or spec.get("series") != main.get("series"):
            continue
        if not _available_idea(spec):
            continue
        if spec.get("chart_type") in ("quiz_reveal", "clue_reveal", "histogram"):
            continue
        if spec.get("entity_type") != main.get("entity_type"):
            continue
        try:
            config = m4_ideas.default_config(spec["id"], bundle)
            evidence = m4_ideas.build_evidence(spec["id"], bundle, config)
        except Exception:  # noqa: BLE001
            continue
        if not evidence.get("available"):
            continue
        candidates.append((spec, config, evidence))
    candidates.sort(key=lambda item: item[0].get("visual_clarity", 0), reverse=True)
    chosen = []
    seen_types = {main.get("chart_type")}
    for spec, config, evidence in candidates:
        if spec.get("chart_type") in seen_types and len(candidates) > 2:
            continue
        chosen.append(spec)
        seen_types.add(spec.get("chart_type"))
        if len(chosen) >= limit:
            break
    if len(chosen) < limit:
        for spec, config, evidence in candidates:
            if spec not in chosen:
                chosen.append(spec)
            if len(chosen) >= limit:
                break
    return chosen


def _idea_slide(spec: dict, bundle: dict, kind: str, *, design: dict | None = None):
    config = m4_ideas.default_config(spec["id"], bundle)
    if _is_quiz_template(f"idea:{spec['id']}"):
        return quiz_pair(f"idea:{spec['id']}", bundle, config=config, design=design)
    return [
        _chart_slide(
            f"idea:{spec['id']}",
            bundle,
            kind=kind,
            config=config,
            design=design,
        )
    ]


def _cover_for_series(series: str, bundle: dict, *, headline: str, subtitle: str, items: list | None = None, issue: str = "") -> dict:
    source = bundle.get("source") or {}
    return text_slide(
        "cover",
        headline=headline,
        subtitle=subtitle,
        kicker="THE STORY",
        issue=issue or ("STAT DROP" if series == "wednesday" else "MATCHUP WATCH"),
        items=items or [],
        sample=f"{source.get('season_label') or ''} · snapshot #{source.get('snapshot_id') or '—'}",
        locked=False,
    )


def _closing_for_series(series: str, bundle: dict, *, headline: str, subtitle: str, items: list | None = None) -> dict:
    return text_slide(
        "closing",
        headline=headline,
        subtitle=subtitle,
        kicker="THE QUESTION",
        issue="CLOSING",
        question=subtitle,
        items=items or [],
        locked=False,
    )


def _find_fixture(bundle: dict, game_id: int) -> dict:
    fixture = next((row for row in bundle.get("fixtures") or [] if row.get("id") == int(game_id)), None)
    if not fixture:
        raise M5Error(f"Fixture {game_id} is not in the frozen upcoming fixture list.")
    return fixture


def _game_config(template_key: str, bundle: dict, fixture: dict) -> dict:
    config = m3.default_config(template_key, bundle)
    week = m3._fixture_week(bundle, fixture["id"])
    config["week_start"] = week["start"] if week else config.get("week_start", "")
    config["game_id"] = fixture["id"]
    return config


def _sunday_slides(bundle: dict, game_ids: list[int], design: dict | None = None) -> tuple[list[dict], list[dict]]:
    from analytics.services import m5_editorial
    return m5_editorial.sunday_slides(bundle, game_ids, design=design)


def _wednesday_slides(
    bundle: dict,
    main_spec: dict,
    design: dict | None = None,
    *,
    config: dict | None = None,
) -> list[dict]:
    from analytics.services import m5_editorial
    return m5_editorial.wednesday_slides(bundle, main_spec, design=design, config=config)


def create_carousel(payload: dict, bundle: dict | None = None) -> Project:
    bundle = bundle or m3.get_current_bundle()
    series = str(payload.get("series") or "wednesday")
    if series not in ("wednesday", "sunday"):
        raise M5Error("Series must be wednesday or sunday.")
    design = m5_render.normalize_design(payload.get("design") or {}, series)
    snapshot = _snapshot_for_bundle(bundle)
    idea_id = payload.get("idea_id")
    main_spec = None
    if idea_id:
        try:
            main_spec = m4_ideas.get_spec(int(idea_id))
        except Exception as exc:  # noqa: BLE001
            raise M5Error(f"Unknown idea: {idea_id}") from exc
        if main_spec.get("series") != series:
            raise M5Error("The selected idea and carousel series do not match.")
        if not _available_idea(main_spec):
            raise M5Error("The selected idea is blocked in the current registry.")
    single = bool(payload.get("single"))
    if single:
        if series == "sunday":
            game_ids = payload.get("game_ids") or []
            if not game_ids:
                raise M5Error("Select a fixture for a Sunday single image.")
            fixture = _find_fixture(bundle, int(game_ids[0]))
            template_key = "team_matchup"
            config = _game_config(template_key, bundle, fixture)
            evidence = _evidence_for(template_key, bundle, config)
            template_key_used = template_key
        else:
            spec = main_spec or _pick_default_idea("wednesday")
            config = m4_ideas.normalize_config(spec["id"], bundle, payload.get("config"))
            evidence = _evidence_for(f"idea:{spec['id']}", bundle, config)
            if _is_quiz_template(f"idea:{spec['id']}"):
                # A single image is question-only: remove the answer from the
                # evidence and DOM rather than leaking it in a details element.
                evidence, _ = m5_render.strip_quiz_answer(evidence)
            template_key_used = f"idea:{spec['id']}"
        headline = evidence.get("headline") or "Catch & Stats"
        if not design.get("issue"):
            design = {
                **design,
                "issue": "STAT DROP" if series == "wednesday" else "MATCHUP WATCH",
            }
        project = Project.objects.create(
            name=_text(payload.get("name") or f"{headline} \u00b7 single", 240),
            template_key=template_key_used,
            series=series,
            kind="single",
            snapshot=snapshot,
            data_bundle=bundle,
            config=config,
            design=design,
            slides=[],
            evidence=_public(evidence),
            headline=headline,
            subtitle=evidence.get("subtitle") or "",
            captions=m3.generate_captions(
                evidence,
                headline,
                evidence.get("subtitle") or "",
                include_filters=False,
            ),
        )
        try:
            from analytics.services import m6_copy
            m6_copy.generate_copy_for_project(project, overwrite_manual=True)
        except Exception:  # noqa: BLE001
            pass
        create_revision(project, "save", note="Created single image")
        return project
    if series == "wednesday":
        spec = main_spec or _pick_default_idea("wednesday")
        idea_config = payload.get("config") if isinstance(payload.get("config"), dict) else None
        slides = _wednesday_slides(bundle, spec, design=design, config=idea_config)
        name = payload.get("name") or f"{spec.get('title') or 'Wednesday Stat Drop'} \u00b7 carousel"
    else:
        game_ids = payload.get("game_ids") or []
        slides, fixtures = _sunday_slides(bundle, game_ids, design=design)
        if main_spec is not None:
            extra = _idea_slide(main_spec, bundle, "main", design=design)
            slides = [slides[0]] + extra + slides[1:]
        name = payload.get("name") or f"Sunday Matchup Watch \u00b7 {len(fixtures)} game{'s' if len(fixtures) != 1 else ''}"
    first_chart = next((slide for slide in slides if slide.get("evidence")), None)
    cover = next((slide for slide in slides if slide.get("kind") == "cover"), None)
    evidence = first_chart.get("evidence") if first_chart else {}
    headline = (cover or {}).get("headline") or (evidence or {}).get("headline") or "Carousel"
    subtitle = (cover or {}).get("subtitle") or ""
    if series == "sunday" and fixtures:
        from analytics.services import m5_editorial
        captions = m5_editorial.sunday_captions(bundle, fixtures, headline, subtitle)
    else:
        captions = (
            m3.generate_captions(evidence, headline, subtitle, include_filters=False)
            if evidence
            else {"instagram": "", "facebook": ""}
        )
    project = Project.objects.create(
        name=_text(payload.get("name") or name, 240),
        template_key="carousel",
        series=series,
        kind="carousel",
        snapshot=snapshot,
        data_bundle=bundle,
        config={},
        design=design,
        slides=slides,
        evidence=_public(evidence) if evidence else {},
        headline=headline,
        subtitle=subtitle,
        captions=captions,
    )
    try:
        from analytics.services import m6_copy
        m6_copy.generate_copy_for_project(project, overwrite_manual=True)
    except Exception:  # noqa: BLE001
        pass
    create_revision(project, "save", note="Created carousel")
    cache.clear()
    return project


def create_sunday_single(game_id: int) -> Project:
    return create_carousel({"series": "sunday", "game_ids": [game_id], "single": True})

def create_sunday_template_single(game_id: int, template_key: str = "team_matchup", design: dict | None = None) -> Project:
    bundle = m3.get_current_bundle()
    if template_key not in m3.TEMPLATE_ORDER:
        raise M5Error(f"Unknown Sunday template: {template_key}")
    fixture = _find_fixture(bundle, int(game_id))
    config = _game_config(template_key, bundle, fixture)
    evidence = _evidence_for(template_key, bundle, config)
    project = Project.objects.create(
        name=_text(f"{fixture.get('home_short')} vs {fixture.get('away_short')} ? {m3.template_def(template_key)['name']}", 240),
        template_key=template_key,
        series="sunday",
        kind="single",
        snapshot=_snapshot_for_bundle(bundle),
        data_bundle=bundle,
        config=config,
        design=m5_render.normalize_design(design or {}, "sunday"),
        slides=[],
        evidence=_public(evidence),
        headline=evidence.get("headline") or "",
        subtitle=evidence.get("subtitle") or "",
        captions=evidence.get("captions") or {},
    )
    create_revision(project, "save", note="Opened selected matchup in the editor")
    cache.clear()
    return project

