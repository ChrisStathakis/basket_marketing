"""M9.5 Convert Post or Carousel to Reel.

Reads a saved single-post or carousel project (or an explicit saved revision)
from its frozen evidence bundle, compiles ordered slides/evidence into native
editable storyboard scenes, checks duration/readability conflicts explicitly,
and creates an independent M9.4 VideoComposition pinned to the source project,
source revision and frozen snapshot. The source project/revisions/exports are
never mutated or refreshed.
"""
from __future__ import annotations

import copy
import hashlib
import html
import json
import math
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from analytics.models import DataSnapshot
from analytics.services import (
    m3,
    m4_catalog,
    m4_charts,
    m4_ideas,
    m5_render,
    m9_components,
    m9_convert_charts as chart_stage,
    m9_design,
    m9_studio_data,
    m9_studio_scenes,
)
from analytics.services.m9_components import esc
from content.models import Project, ProjectRevision, VideoComposition, VideoCompositionRevision

TZ = ZoneInfo("Europe/Athens")
CONVERT_TEMPLATE_KEY = "CV"
CONVERSION_VERSION = 1
_TEMPLATE_KEY_RE = re.compile(r"^T(?:0[1-9]|1[0-9]|20)$")


def is_stage_template_key(key: str | None) -> bool:
    """True for M9.5 CV and M9.6 T01..T20 native stage-driven compositions."""
    return bool(key) and (key == CONVERT_TEMPLATE_KEY or bool(_TEMPLATE_KEY_RE.match(str(key))))
COPY_LIMITS = m9_studio_scenes.COPY_LIMITS
FPS = 30
MIN_SCENE_FRAMES = 60
MAX_SCENE_FRAMES = 600

PRESETS = [
    {"key": "15", "seconds": 15, "label": "15s Quick Stat", "description": "One sharp number or a tightly selected story. Best for a single chart or explicit scene selection.", "default": False},
    {"key": "30", "seconds": 30, "label": "30s Standard Reel", "description": "The default balanced reel: hook, evidence scenes with readable reveals, takeaway and closing question.", "default": True},
    {"key": "45", "seconds": 45, "label": "45s Extended Reel", "description": "More reading time and room for multi-game or multi-chart stories.", "default": False},
    {"key": "60", "seconds": 60, "label": "60s Weekly Preview", "description": "Longest preset for dense, ordered carousel stories split across multiple read-friendly scenes.", "default": False},
]
STYLES = [
    {"key": "editorial", "label": "Editorial Classic", "description": "Balanced ease-out reveals, staggered rows and calm fades (default).", "default": True},
    {"key": "punchy", "label": "Punchy Social", "description": "Faster ease-out-quint motion, compact stagger and slide transitions.", "default": False},
    {"key": "cinematic", "label": "Cinematic Calm", "description": "Slower ease-in-out reveals, longer holds and soft fades.", "default": False},
]

SUPPORTED_CHART_TYPES = {
    "paired_bar", "ranked_bar", "scatter", "quadrant", "record_table", "line_series", "timeline",
    "rolling_lines", "stacked_share", "slope", "range_bar", "split_bars", "profile_card",
    "similarity", "radar", "quiz_reveal", "clue_reveal", "category_combo", "small_multiple", "histogram",
}
SUPPORTED_M3_TEMPLATES = {"pace_vs_ppp", "usage_vs_ts", "three_point_snipers", "team_matchup", "positional_matchup", "recent_form"}
CHART_SLIDE_KINDS = {"main", "supporting", "comparison", "matchup", "quiz", "reveal"}
TEXT_SLIDE_KINDS = {"cover", "highlight", "takeaway", "closing", "custom"}
GENERIC_TEXT_HEADLINES = {"the takeaway", "the numbers that matter", "takeaway", "key takeaways", "the answer", "the reveal"}
GENERATED_COVER_SUBTITLE_PATTERNS = ("built from the frozen snapshot", "every chart is editable")
GENERIC_ITEM_DETAILS = {"evidence from the main chart", "evidence from the main chart.", "three evidence facts from the main chart."}
IMAGE_KEYS = ("hero_image", "image_url", "image", "photo", "thumbnail", "logo_url", "subject_image", "mark_image", "photo_url")
BANNED_PUBLIC_TERMS = m9_design.PUBLIC_BANNED_TERMS


class ConversionError(ValueError):
    code = "conversion_error"

    def __init__(self, message: str, *, code: str = "conversion_error", status: int = 422, details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status
        self.details = details or {}


def _now():
    return datetime.now(TZ)


def coverage_info() -> dict:
    """Honest, registry-derived coverage statement (not a blanket 90/90 claim)."""
    try:
        registry = m4_catalog.load_registry()
    except Exception:  # noqa: BLE001
        registry = []
    by_type: dict[str, list[int]] = {}
    status: dict[str, int] = {}
    for row in registry:
        ct = str(row.get("chart_type") or "unknown")
        by_type.setdefault(ct, []).append(int(row.get("id") or 0))
        st = str(row.get("data_status") or "unknown")
        status[st] = status.get(st, 0) + 1
    supported_types = sorted(t for t in by_type if t in SUPPORTED_CHART_TYPES)
    unsupported_types = sorted(t for t in by_type if t not in SUPPORTED_CHART_TYPES)
    supported_idea_ids = sorted(i for t in supported_types for i in by_type.get(t, []))
    blocked_examples = [{"id": row.get("id"), "title": row.get("title"), "chart_type": row.get("chart_type"), "data_status": row.get("data_status"), "status_note": row.get("status_note") or row.get("blocked_reason") or ""} for row in registry if row.get("data_status") not in ("available", None)]
    return {
        "m9_version": "M9.5",
        "supported_chart_types": supported_types,
        "unsupported_chart_types": unsupported_types,
        "supported_m3_templates": sorted(SUPPORTED_M3_TEMPLATES),
        "registry_total_ideas": len(registry),
        "registry_data_status_counts": status,
        "registry_ideas_with_supported_chart_type": len(supported_idea_ids),
        "blocked_or_unavailable_examples": blocked_examples[:8],
        "note": "Coverage is derived from the current canonical registry. Supported chart types have native animated scene builders (including histogram when exact game logs are present in the bundle/snapshot); legacy snapshots without player game logs return an explicit blocked_missing_ingestion reason and never infer scoring CV. Conversion never mutates or refreshes a source project; unsupported or unavailable sources return an explicit reason. End-to-end full-production browser/MP4 acceptance covers the eight planned M9.5 scenarios plus the M9.6 template library samples, not every idea/template pair individually.",
    }


# ---------------------------------------------------------------------------
# Text / copy helpers
# ---------------------------------------------------------------------------

def _strip_html(value) -> str:
    text = re.sub(r"<[^>]+>", " ", str(value or ""))
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def _one_line(value) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _clean_generated_subtitle(text: str, slide: dict) -> str:
    value = _one_line(text)
    low = value.lower()
    if value and any(p in low for p in GENERATED_COVER_SUBTITLE_PATTERNS):
        # M5's generated boilerplate describes the editor/process, not basketball.
        return ""
    if low in ("three evidence facts from the main chart.", "the identities behind the comparison.", "how the clues connect."):
        return ""
    return value


def _split_long_headline(headline: str, subhead: str, label: str) -> tuple[str, str, bool]:
    h = _one_line(headline)
    s = _one_line(subhead)
    if len(h) <= COPY_LIMITS["headline"]:
        return h, s, False
    limit = COPY_LIMITS["headline"]
    cut = h.rfind(" ", 0, limit + 1)
    if cut < limit * 0.55:
        cut = limit
    head = h[:cut].rstrip(" ,;:-")
    rest = h[cut:].strip()
    new_sub = (rest + (" — " + s if s else "")).strip()
    if len(new_sub) > COPY_LIMITS["subhead"]:
        raise ConversionError(
            f"The headline “{h[:60]}…” on {label} is {len(h)} characters and cannot be wrapped into the 92-character headline / 190-character subtitle layout without truncation. Shorten that copy in the source project before converting (the source was not changed).",
            code="copy_too_long", details={"label": label, "field": "headline", "length": len(h), "limit": limit},
        )
    return head, new_sub, True


def _validate_copy(copy_data: dict, label: str) -> dict:
    out = {}
    for field, limit in COPY_LIMITS.items():
        value = _one_line(copy_data.get(field, ""))
        if len(value) > limit:
            raise ConversionError(
                f"{field.replace('_', ' ').title()} on {label} is {len(value)} characters; the video scene limit is {limit} to keep mobile text readable. Shorten that copy or annotation in the source project before converting (the source was not changed).",
                code="copy_too_long", details={"label": label, "field": field, "length": len(value), "limit": limit},
            )
        out[field] = value
    if not out["headline"]:
        raise ConversionError(f"{label} needs a non-empty headline.", code="invalid_copy", details={"label": label, "field": "headline"})
    return out


def _source_from_evidence(evidence: dict, bundle: dict) -> dict:
    src = (evidence or {}).get("source") if isinstance(evidence, dict) else None
    if not isinstance(src, dict) or not src:
        src = (bundle.get("source") or {})
    return {
        "label": str(src.get("label") or "Catch & Stats"),
        "data_date": str(src.get("data_date") or "Date TBC"),
        "season_label": str(src.get("season_label") or (bundle.get("source") or {}).get("season_label") or ""),
        "snapshot_id": src.get("snapshot_id") or (bundle.get("snapshot") or {}).get("id"),
    }


def _footer_source(evidence: dict, bundle: dict) -> str:
    src = _source_from_evidence(evidence, bundle)
    parts = [f"Source: {src['label']}", src["data_date"]]
    if src["season_label"]:
        parts.append(src["season_label"])
    text = " · ".join(parts)
    if len(text) > COPY_LIMITS["footer_source"]:
        text = f"Source: {src['label']} · {src['data_date']}"
    return text[:COPY_LIMITS["footer_source"]]


def _footer_meta(evidence: dict, annotation: str, label: str) -> str:
    ev = evidence or {}
    ann = _one_line(annotation)
    sample = _one_line(ev.get("sample_text"))
    units = _one_line(ev.get("units"))

    def joined(parts):
        seen = []
        for part in parts:
            if part and part not in seen:
                seen.append(part)
        return " · ".join(seen)

    text = joined([ann, sample, units])
    if len(text) <= COPY_LIMITS["footer_meta"]:
        return text
    if ann:
        text2 = joined([ann, sample])
        if len(text2) <= COPY_LIMITS["footer_meta"]:
            return text2
        raise ConversionError(
            f"The annotation and sample line on {label} need {len(text2)} characters; the video footer limit is {COPY_LIMITS['footer_meta']}. Shorten the manual annotation in the source project before converting (nothing was truncated or changed).",
            code="copy_too_long", details={"label": label, "field": "footer_meta", "length": len(text2), "limit": COPY_LIMITS["footer_meta"]},
        )
    text2 = joined([sample, units])
    if len(text2) <= COPY_LIMITS["footer_meta"]:
        return text2
    if len(sample) <= COPY_LIMITS["footer_meta"]:
        return sample
    raise ConversionError(
        f"Sample/source metadata on {label} is {len(sample)} characters; the video footer limit is {COPY_LIMITS['footer_meta']}. Shorten the source filter/sample label before converting (nothing was truncated).",
        code="copy_too_long", details={"label": label, "field": "footer_meta", "length": len(sample), "limit": COPY_LIMITS["footer_meta"]},
    )


def _kicker_from(slide: dict, design: dict, series: str, context_label: str) -> str:
    default = "Wednesday · Stat Drop" if series == "wednesday" else "Sunday · Matchup Watch"
    kicker = _one_line(slide.get("kicker") or design.get("kicker") or "")
    if not kicker:
        return default
    if len(kicker) > COPY_LIMITS["kicker"]:
        # Manual/design kicker is preserved only if it fits; do not silently truncate.
        raise ConversionError(
            f"Kicker “{kicker}” on {context_label} is {len(kicker)} characters; the video scene limit is {COPY_LIMITS['kicker']}. Shorten the kicker in the source project before converting.",
            code="copy_too_long", details={"label": context_label, "field": "kicker", "length": len(kicker), "limit": COPY_LIMITS["kicker"]},
        )
    return kicker


def _closing_question(evidence: dict, series: str, chart_type: str = "") -> str:
    ct = chart_type or ""
    questions = {
        "paired_bar": "Which side of the ball decides the next game?",
        "ranked_bar": "Who is your most trusted pick from this list?",
        "scatter": "Which side of the line matters most for the next game?",
        "quadrant": "Which quadrant tells the truest story?",
        "line_series": "What does this trend tell us about what comes next?",
        "timeline": "What does the long-run trend tell us about today?",
        "rolling_lines": "Which recent trend is more sustainable?",
        "record_table": "Which profile holds up best under pressure?",
        "stacked_share": "Where should this offense live?",
        "slope": "Which jump is most sustainable?",
        "range_bar": "How much does the range change your read?",
        "split_bars": "Which half tells the real story?",
        "profile_card": "Which skill would you build around?",
        "similarity": "Which era fits your game best?",
        "radar": "Which trait matters most in the next matchup?",
        "category_combo": "Which skill completes the profile?",
        "small_multiple": "Which team's standout stat surprises you most?",
    }
    if ct in questions:
        return questions[ct]
    return "Which number changes your read of the next game?" if series == "wednesday" else "Which edge matters most in the next matchup?"


def _dedupe_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", _one_line(value).lower()).strip()


# ---------------------------------------------------------------------------
# Source loading (read-only, pinned to saved revision / frozen bundle)
# ---------------------------------------------------------------------------

def _state_from_project(project: Project) -> dict:
    return {
        "name": project.name,
        "template_key": project.template_key,
        "series": project.series,
        "kind": project.kind,
        "snapshot_id": project.snapshot_id,
        "config": copy.deepcopy(project.config or {}),
        "design": copy.deepcopy(project.design or {}),
        "slides": copy.deepcopy(project.slides or []),
        "evidence": copy.deepcopy(project.evidence or {}),
        "headline": project.headline or "",
        "subtitle": project.subtitle or "",
        "captions": copy.deepcopy(project.captions or {}),
    }


def _state_from_revision(project: Project, revision: ProjectRevision) -> dict:
    payload = revision.payload or {}
    if not isinstance(payload, dict) or not payload:
        raise ConversionError(f"Revision #{revision.id} of project #{project.id} has no restorable payload.", code="invalid_revision", status=422)
    base = _state_from_project(project)
    for key in ("name", "template_key", "series", "kind", "snapshot_id", "config", "design", "slides", "evidence", "headline", "subtitle", "captions"):
        if key in payload:
            base[key] = copy.deepcopy(payload[key])
    return base


def _state_fingerprint(state: dict) -> str:
    fields = {k: state.get(k) for k in ("template_key", "series", "kind", "snapshot_id", "config", "design", "slides", "evidence", "headline", "subtitle")}
    return hashlib.sha256(json.dumps(fields, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()


def _load_source(project_id: int, revision_id: int | None = None, explicit_revision: bool = False) -> dict:
    project = Project.objects.filter(pk=project_id).first()
    if not project:
        raise ConversionError(f"Source project #{project_id} was not found.", code="not_found", status=404)
    if project.kind not in ("single", "carousel"):
        raise ConversionError(f"Source project #{project.id} is a {project.kind}; only single-image posts and carousels can be converted to a Reel.", code="unsupported_source", status=422)
    if not isinstance(project.data_bundle, dict) or not project.data_bundle:
        raise ConversionError(f"Source project #{project.id} has no frozen validated bundle, so its evidence cannot be converted safely.", code="missing_frozen_evidence", status=422)
    matched = True
    if revision_id:
        revision = project.revisions.filter(pk=int(revision_id)).first()
        if not revision:
            raise ConversionError(f"Revision #{revision_id} does not belong to source project #{project.id}.", code="invalid_revision", status=404)
        state = _state_from_revision(project, revision)
        explicit = True
    else:
        revision = None
        state = _state_from_project(project)
        state_hash = _state_fingerprint(state)
        for rev in project.revisions.all()[:30]:
            if _state_fingerprint(_state_from_revision(project, rev)) == state_hash:
                revision = rev
                break
        if revision is None:
            latest = project.revisions.first()
            if latest:
                revision = latest
                matched = False
        explicit = False
    state_hash = _state_fingerprint(state)
    if revision is not None and not explicit_revision:
        matched = _state_fingerprint(_state_from_revision(project, revision)) == state_hash
    if revision is not None and explicit:
        matched = True
    bundle = copy.deepcopy(project.data_bundle)
    current_snap = DataSnapshot.objects.filter(is_current=True).first()
    frozen_snap_id = (bundle.get("snapshot") or {}).get("id") or state.get("snapshot_id") or project.snapshot_id
    snapshot = DataSnapshot.objects.filter(pk=frozen_snap_id).first() if frozen_snap_id else None
    if snapshot is None and project.snapshot_id:
        snapshot = DataSnapshot.objects.filter(pk=project.snapshot_id).first()
    snapshot_meta = m9_studio_data.dataset_source(bundle)
    snapshot_meta["snapshot_id"] = frozen_snap_id or snapshot_meta.get("snapshot_id")
    snapshot_stale = bool(current_snap and frozen_snap_id and int(frozen_snap_id) != int(current_snap.id))
    return {
        "project": project,
        "revision_obj": revision,
        "revision_id": revision.id if revision else None,
        "revision_kind": revision.kind if revision else "",
        "revision_kind_label": dict(ProjectRevision.KINDS).get(revision.kind, revision.kind) if revision else "saved project state",
        "revision_created_at": revision.created_at.isoformat() if revision and revision.created_at else None,
        "revision_matched": matched,
        "revision_explicit": bool(revision_id),
        "revision_label": (
            f"Saved revision #{revision.id} ({dict(ProjectRevision.KINDS).get(revision.kind, revision.kind)})"
            if revision and matched else
            (f"Saved project state (latest revision #{revision.id} differs)" if revision else "Saved project state (no revision row recorded)")
        ),
        "state": state,
        "state_hash": state_hash,
        "bundle": bundle,
        "snapshot_obj": snapshot,
        "frozen_snapshot_id": frozen_snap_id,
        "current_snapshot_id": current_snap.id if current_snap else None,
        "snapshot_meta": snapshot_meta,
        "snapshot_stale": snapshot_stale,
    }


def _source_public(source: dict) -> dict:
    p = source["project"]
    return {
        "project_id": p.id,
        "project_name": p.name,
        "kind": p.kind,
        "series": p.series,
        "template_key": p.template_key,
        "snapshot_id": source["frozen_snapshot_id"],
        "snapshot_data_date": source["snapshot_meta"].get("data_date"),
        "snapshot_season": source["snapshot_meta"].get("season_label") or source["snapshot_meta"].get("season_title"),
        "current_snapshot_id": source["current_snapshot_id"],
        "snapshot_stale": source["snapshot_stale"],
        "revision_id": source["revision_id"],
        "revision_kind": source["revision_kind"],
        "revision_kind_label": source["revision_kind_label"],
        "revision_created_at": source["revision_created_at"],
        "revision_matched": source["revision_matched"],
        "revision_explicit": source["revision_explicit"],
        "revision_label": source["revision_label"],
        "state_hash": source["state_hash"],
        "slide_count": len(source["state"].get("slides") or []) if source["state"].get("kind") == "carousel" else 1,
    }


# ---------------------------------------------------------------------------
# Evidence and image references
# ---------------------------------------------------------------------------

def _build_single_evidence(state: dict, bundle: dict) -> tuple[dict, list[str]]:
    key = str(state.get("template_key") or "")
    config = state.get("config") if isinstance(state.get("config"), dict) else {}
    warnings = []
    if key.startswith("idea:"):
        try:
            idea_id = int(key.split(":", 1)[1])
            spec = m4_ideas.get_spec(idea_id)
        except Exception as exc:  # noqa: BLE001
            raise ConversionError(f"Source project template “{key}” is not a valid idea template: {exc}", code="unsupported_source", status=422) from exc
        ev = m4_ideas.build_evidence(idea_id, bundle, config)
        if spec.get("chart_type") in ("quiz_reveal", "clue_reveal"):
            raise ConversionError(
                f"Single-image source #{state.get('id', '')} template “{key}” is a quiz and its single-image evidence has no separate reveal slide. Convert a quiz carousel containing both the question slide and its separate reveal slide so the answer stays hidden until the reveal.",
                code="unsupported_source", status=422,
            )
    elif key in m3.TEMPLATE_ORDER:
        ev = m3.build_evidence(key, bundle, config)
    else:
        raise ConversionError(f"Source template “{key or '(empty)'}” is not supported by M9.5 conversion. Supported single templates: M3 templates ({', '.join(sorted(SUPPORTED_M3_TEMPLATES))}) and idea templates. The source was not changed.", code="unsupported_source", status=422)
    if not ev.get("available"):
        reason = ev.get("unavailable_message") or ev.get("status_note") or ev.get("blocked_reason") or "Evidence is unavailable for the frozen bundle."
        raise ConversionError(f"Source project evidence is unavailable: {reason}", code="blocked_evidence", status=422, details={"template_key": key, "status": ev.get("status")})
    stored = state.get("evidence") if isinstance(state.get("evidence"), dict) else {}
    if stored.get("signature") and ev.get("signature") and stored.get("signature") != ev.get("signature"):
        warnings.append("The source project's stored evidence summary signature differs from the calculation on its frozen bundle; conversion uses the frozen project bundle data and never refreshes the source.")
    return ev, warnings


def _resolve_local_image(ref: str) -> bool:
    ref = str(ref or "").strip()
    if not ref:
        return True
    if ref.startswith("data:"):
        return True
    if ref.startswith(("http://", "https://", "//")):
        return False
    try:
        if ref.startswith("/assets/"):
            path = Path(settings.ASSETS_ROOT) / ref[len("/assets/"):]
        elif ref.startswith("/studio-assets/"):
            path = Path(settings.STUDIO_ASSETS_ROOT) / ref[len("/studio-assets/"):]
        elif ref.startswith("/static/") or ref.startswith("/studio-exports/"):
            return False
        else:
            clean = ref.lstrip("/\\")
            root = (Path(settings.STUDIO_ASSETS_ROOT)).resolve()
            path = (root / clean).resolve()
            if not str(path).startswith(str(root)):
                return False
        return path.is_file()
    except Exception:  # noqa: BLE001
        return False


def _collect_missing_imagery(state: dict) -> list[dict]:
    found = []
    seen = set()

    def scan(container, scope, slide_index=None):
        if not isinstance(container, dict):
            return
        for key in IMAGE_KEYS:
            ref = container.get(key)
            if isinstance(ref, dict):
                ref = ref.get("url") or ref.get("path") or ref.get("src")
            if ref is None or ref == "":
                continue
            if not isinstance(ref, str):
                continue
            if not _resolve_local_image(ref):
                token = (scope, slide_index, key, ref)
                if token not in seen:
                    seen.add(token)
                    found.append({"scope": scope, "slide_index": slide_index, "key": key, "reference": ref[:120], "reason": "Local image asset not found" if not ref.startswith(("http://", "https://")) else "External image is not used during local conversion"})

    scan(state.get("design"), "project design")
    for idx, slide in enumerate(state.get("slides") or [], start=1):
        if not isinstance(slide, dict):
            continue
        scan(slide, "slide", idx)
        scan(slide.get("design"), "slide design", idx)
        scan(slide.get("evidence"), "slide evidence", idx)
    return found


def _fallback_mark_from_evidence(evidence: dict, slide: dict | None = None) -> str:
    slide = slide or {}
    items = slide.get("items") or []
    for item in items:
        if isinstance(item, dict) and item.get("mark"):
            mark = re.sub(r"[^A-Za-z0-9]", "", str(item.get("mark")))
            if mark:
                return mark[:4].upper()
    cd = ((evidence or {}).get("body_data") or {}).get("chart_data") or {}
    for key in ("rows", "points", "cards", "groups", "profiles", "matches"):
        seq = cd.get(key) or []
        if seq and isinstance(seq[0], dict):
            first = seq[0]
            for field in ("mark", "team", "label", "name"):
                val = first.get(field)
                if isinstance(val, str) and val.strip():
                    token = re.sub(r"[^A-Za-z0-9]", "", val.split()[0])
                    if token:
                        return token[:4].upper()
    for side in ("home", "away"):
        side_data = ((evidence or {}).get("body_data") or {}).get(side) or {}
        for field in ("mark", "short"):
            if side_data.get(field):
                token = re.sub(r"[^A-Za-z0-9]", "", str(side_data[field]))
                if token:
                    return token[:4].upper()
    return "C&S"


# ---------------------------------------------------------------------------
# Chart compilation (native stage data, chunking and minimum reading time)
# ---------------------------------------------------------------------------

def _chunks(seq: list, size: int) -> list[list]:
    return [seq[i:i + size] for i in range(0, len(seq), size)] if seq else []


def _nice_ticks(lo, hi, count=4):
    return chart_stage.nice_domain([lo, hi], 0.0)[1] if hi != lo else [lo, hi]


def _fmt_ticks(domain, count=4):
    lo, hi = domain
    step = chart_stage._nice_step((hi - lo) / max(1, count))
    ticks = []
    cur = math.floor(lo / step) * step
    limit = math.ceil(hi / step) * step
    guard = 0
    while cur <= limit + 1e-9 and guard < 10:
        ticks.append(round(cur, 8))
        cur += step
        guard += 1
    return ticks, step


def _tick_decimals(step):
    if step >= 1:
        return 0
    if step >= 0.1:
        return 1
    if step >= 0.01:
        return 2
    return 3


def _scatter_stage_from_chart(chart_data: dict, evidence: dict, ctx: str) -> dict:
    raw_points = [p for p in chart_data.get("points") or [] if p.get("x") is not None and p.get("y") is not None]
    if not raw_points:
        raise ConversionError(f"{ctx} scatter chart has no qualifying points in its frozen evidence.", code="insufficient_evidence", status=422)
    x_kind = chart_data.get("x_fmt") or "dec1"
    y_kind = chart_data.get("y_fmt") or "dec1"
    x_scale, x_dec, x_suf, _ = chart_stage._display(0, x_kind)
    y_scale, y_dec, y_suf, _ = chart_stage._display(0, y_kind)
    x_scale = 100.0 if x_kind.startswith("pct") else 1.0
    y_scale = 100.0 if y_kind.startswith("pct") else 1.0
    pts = []
    for idx, p in enumerate(raw_points):
        pts.append({
            "id": str(p.get("id") or idx),
            "x": float(p["x"]) * x_scale,
            "y": float(p["y"]) * y_scale,
            "raw_x": float(p["x"]),
            "raw_y": float(p["y"]),
            "highlight": bool(p.get("highlight")),
            "label": p.get("label") or "",
            "order": idx,
        })
    x_domain, _ = chart_stage.nice_domain([p["x"] for p in pts], 0.06)
    y_domain, _ = chart_stage.nice_domain([p["y"] for p in pts], 0.08)
    x_ticks, x_step = _fmt_ticks(x_domain, 4)
    y_ticks, y_step = _fmt_ticks(y_domain, 4)
    # Keep every tick inside the plotted domain so axis labels never spill
    # outside the mobile safe box.
    x_domain = (min(x_domain[0], x_ticks[0]), max(x_domain[1], x_ticks[-1]))
    y_domain = (min(y_domain[0], y_ticks[0]), max(y_domain[1], y_ticks[-1]))
    ref_x = None
    ref_y = None
    for line in chart_data.get("reference_lines") or []:
        val = line.get("value")
        if val is None:
            continue
        axis = line.get("axis", "y")
        label = _one_line(line.get("label") or ("Reference" if axis == "y" else "Threshold"))
        if axis == "x" and ref_x is None:
            ref_x = {"value": float(val) * x_scale, "label": label[:34]}
        elif axis == "y" and ref_y is None:
            ref_y = {"value": float(val) * y_scale, "label": label[:34]}
    if chart_data.get("ref_x") and ref_x is None:
        ref_x = {"value": float(chart_data["ref_x"]["value"]) * x_scale, "label": _one_line(chart_data["ref_x"].get("label") or "Threshold")[:34]}
    if chart_data.get("ref_y") and ref_y is None:
        ref_y = {"value": float(chart_data["ref_y"]["value"]) * y_scale, "label": _one_line(chart_data["ref_y"].get("label") or "Reference")[:34]}
    highlights_source = [p for p in pts if p["highlight"]]
    # Prefer highlighted points with explicit labels, preserving deterministic source order.
    with_labels = [p for p in highlights_source if _one_line(p["label"])]
    callout_points = (with_labels or highlights_source)[:3]
    x_raw_label = _one_line(chart_data.get("x_label") or "X")
    y_raw_label = _one_line(chart_data.get("y_label") or "Y")
    axis_short_map = {
        "PACE (POSSESSIONS / 40 MIN)": "Pace",
        "USAGE %": "Usage%",
        "TRUE SHOOTING %": "TS%",
        "THREE-POINT ATTEMPTS": "3PA",
        "THREE-POINT %": "3P%",
        "PACE": "Pace",
        "3PA SHARE OF FGA": "3PA share",
        "POINTS PER POSSESSION DIFF. / 100": "PPP diff /100",
        "POINTS PER POSSESSION": "PPP",
        "3PT%": "3P%",
        "3PA": "3PA",
    }

    def short_axis(raw: str) -> str:
        key_up = raw.upper()
        if key_up in axis_short_map:
            return axis_short_map[key_up]
        base = raw.split("(")[0].strip() or raw
        if len(base) > 15:
            base = " ".join(base.split()[:2])[:15]
        return base[:15]

    x_callout_label = short_axis(x_raw_label)
    y_callout_label = short_axis(y_raw_label)
    callouts = []
    highlight_payload = []
    for p in callout_points:
        label = _one_line(p["label"])
        if label:
            name = label
            # Labels from M4 evidence look like "Olympiacos 1.168" or "Nunn 65.4%".
            tokens = label.split()
            if len(tokens) >= 2 and len(label) > 12:
                name = tokens[0]
                rest = " ".join(tokens[1:])
            if len(name) > 16:
                name = name[:16]
            line1 = f"{x_callout_label}: {m4_charts.fmt_value(p['raw_x'], x_kind)}"
            line2 = f"{y_callout_label}: {m4_charts.fmt_value(p['raw_y'], y_kind)}"
        else:
            name = f"Point {len(highlight_payload) + 1}"
            line1 = f"{x_callout_label}: {m4_charts.fmt_value(p['raw_x'], x_kind)}"
            line2 = f"{y_callout_label}: {m4_charts.fmt_value(p['raw_y'], y_kind)}"
        callouts.append({"id": p["id"], "title": "HIGHLIGHT", "name": name, "line1": line1, "line2": line2})
        highlight_payload.append({"id": p["id"], "x": round(p["x"], 4), "y": round(p["y"], 4)})
    points_payload = [
        {"id": p["id"], "x": round(p["x"], 4), "y": round(p["y"], 4), "r": 9.5 if p["highlight"] else 5.2, "highlight": p["highlight"], "team": "", "order": p["order"]}
        for p in pts
    ]
    qlabels = []
    for q in chart_data.get("quadrant_labels") or []:
        if isinstance(q, dict) and q.get("text"):
            qlabels.append({"text": str(q["text"])[:34], "side": q.get("side", "left"), "corner": q.get("corner", "top")})
    x_label = _one_line(chart_data.get("x_label") or "X")[:44]
    y_label = _one_line(chart_data.get("y_label") or "Y")[:44]
    n_highlights = len(highlight_payload)
    min_seconds = 5.6 + (0.35 * n_highlights) + (0.5 if len(pts) > 80 else 0.0)
    return {
        "stage": {
            "type": "scatter",
            "data": {
                "note": _one_line(chart_data.get("note") or "")[:70],
                "points": points_payload,
                "x_domain": [round(x_domain[0], 4), round(x_domain[1], 4)],
                "y_domain": [round(y_domain[0], 4), round(y_domain[1], 4)],
                "x_ticks": [round(t, 6) for t in x_ticks],
                "y_ticks": [round(t, 6) for t in y_ticks],
                "x_label": x_label, "x_suffix": x_suf, "x_tick_decimals": _tick_decimals(x_step),
                "y_label": y_label, "y_suffix": y_suf, "y_tick_decimals": _tick_decimals(y_step),
                "ref_x": ref_x, "ref_y": ref_y,
                "highlights": highlight_payload, "callouts": callouts,
                "quadrant_labels": qlabels,
            },
        },
        "min_seconds": min_seconds, "weight": 1.25, "context": f"{x_label} vs {y_label}",
        "highlights_count": n_highlights,
    }


def _m3_scatter_chart(template_key: str, body: dict) -> tuple[dict, str]:
    if template_key == "pace_vs_ppp":
        rows = body.get("rows") or []
        highlights = set(body.get("highlights") or [])
        labels = body.get("labels") or {}
        points = [
            {"x": r.get("pace"), "y": r.get("diff"), "highlight": r.get("id") in highlights, "label": labels.get(str(r.get("id"))) or labels.get(r.get("id")) or ""}
            for r in rows if r.get("pace") is not None and r.get("diff") is not None
        ]
        refs = []
        if body.get("show_median") and body.get("median_pace") is not None:
            refs.append({"axis": "x", "value": body["median_pace"], "label": f"Median pace {m4_charts.fmt_value(body['median_pace'], 'dec1')}"})
        return {"points": points, "x_label": "PACE (POSSESSIONS / 40 MIN)", "y_label": "POINTS PER POSSESSION DIFF. / 100", "x_fmt": "dec1", "y_fmt": "signed1", "reference_lines": refs, "note": ""}, "scatter"
    if template_key == "usage_vs_ts":
        rows = body.get("rows") or []
        highlights = set(body.get("highlights") or [])
        labels = body.get("labels") or {}
        points = [
            {"x": r.get("usage"), "y": r.get("ts"), "highlight": r.get("id") in highlights, "label": labels.get(str(r.get("id"))) or labels.get(r.get("id")) or ""}
            for r in rows if r.get("usage") is not None and r.get("ts") is not None
        ]
        refs = []
        if body.get("show_reference_lines"):
            if body.get("median_ts") is not None:
                refs.append({"axis": "y", "value": body["median_ts"], "label": f"Median TS {m4_charts.fmt_value(body['median_ts'], 'raw1')}"})
            if body.get("usage_threshold") is not None:
                refs.append({"axis": "x", "value": body["usage_threshold"], "label": f"High-usage {m4_charts.fmt_value(body['usage_threshold'], 'dec1')}%"})
        return {"points": points, "x_label": "USAGE %", "y_label": "TRUE SHOOTING %", "x_fmt": "dec1", "y_fmt": "raw1", "reference_lines": refs, "note": ""}, "scatter"
    if template_key == "three_point_snipers":
        rows = body.get("rows") or []
        highlights = set(body.get("highlights") or [])
        labels = body.get("labels") or {}
        points = [
            {"x": r.get("attempts"), "y": r.get("pct"), "highlight": r.get("id") in highlights, "label": labels.get(str(r.get("id"))) or labels.get(r.get("id")) or ""}
            for r in rows if r.get("attempts") is not None and r.get("pct") is not None
        ]
        refs = []
        if body.get("volume_threshold") is not None:
            refs.append({"axis": "y", "value": body["volume_threshold"], "label": f"{m4_charts.fmt_value(body['volume_threshold'], 'raw0')} accuracy"})
        if body.get("min_attempts") is not None:
            refs.append({"axis": "x", "value": body["min_attempts"], "label": f"{int(body['min_attempts'])} 3PA minimum"})
        return {"points": points, "x_label": "THREE-POINT ATTEMPTS", "y_label": "THREE-POINT %", "x_fmt": "int", "y_fmt": "raw1", "reference_lines": refs, "note": ""}, "scatter"
    raise ConversionError(f"Unsupported M3 scatter template: {template_key}", code="unsupported_source")


def _team_short_lookup(bundle: dict) -> dict[str, str]:
    lookup = {}
    for team in bundle.get("teams") or []:
        for key in ("name", "short", "alias", "mark"):
            if team.get(key):
                lookup[_dedupe_key(str(team[key]))] = str(team.get("short") or team.get("name") or "")
    return lookup


def _fixture_line_m3(fixture: dict) -> str:
    date_value = str(fixture.get("date") or "")
    try:
        date_label = datetime.fromisoformat(date_value).strftime("%a %d %b %Y")
    except ValueError:
        date_label = date_value or "Date TBC"
    parts = [date_label]
    if fixture.get("round"):
        parts.append(f"Round {fixture['round']}")
    parts.append("Time TBC")
    return " · ".join(parts)


def _m3_stage(template_key: str, body: dict, evidence: dict, bundle: dict | None = None) -> dict:
    ctx = f"“{evidence.get('template_name') or template_key}”"
    if template_key == "team_matchup":
        home, away = body.get("home") or {}, body.get("away") or {}
        fixture = body.get("fixture") or {}
        if not home or not away:
            raise ConversionError(f"{ctx} has no team matchup rows in its frozen evidence.", code="insufficient_evidence")
        def net(team):
            val = team.get("ppp_diff")
            if val is None:
                val = (float(team.get("ppp") or 0) - float(team.get("allowed_ppp") or 0)) * 100
            return float(val)
        rows = [
            {"label": "Points per possession", "home": float(home.get("ppp") or 0), "away": float(away.get("ppp") or 0), "domain": [0.90, 1.25], "ref": 1.00, "decimals": 3, "signed": False},
            {"label": "Allowed per possession", "home": float(home.get("allowed_ppp") or 0), "away": float(away.get("allowed_ppp") or 0), "domain": [0.90, 1.25], "ref": 1.00, "decimals": 3, "signed": False},
            {"label": "Net per 100", "home": round(net(home), 2), "away": round(net(away), 2), "domain": [-15, 15], "ref": 0.0, "decimals": 1, "signed": True},
        ]
        data = {
            "home": {"name": home.get("short") or home.get("name"), "short": home.get("short") or home.get("name"), "record": f"{home.get('wins', 0)}-{home.get('losses', 0)}"},
            "away": {"name": away.get("short") or away.get("name"), "short": away.get("short") or away.get("name"), "record": f"{away.get('wins', 0)}-{away.get('losses', 0)}"},
            "fixture_line": _fixture_line_m3(fixture),
            "pace": {"label": "Pace", "unit": "Possessions per 40 min", "home": float(home.get("pace") or 0), "away": float(away.get("pace") or 0), "domain": [0, 90], "decimals": 1},
            "rows": rows,
        }
        return {"stage": {"type": "head_to_head", "data": data}, "min_seconds": 5.9, "weight": 1.2, "context": f"{data['home']['short']} vs {data['away']['short']} · pace & per-possession"}
    if template_key == "positional_matchup":
        home, away = body.get("home") or {}, body.get("away") or {}
        rows = body.get("rows") or []
        if not rows or not home or not away:
            raise ConversionError(f"{ctx} has no positional matchup rows in its frozen evidence.", code="insufficient_evidence")
        panels = []
        for key, team, opponent, title in (("home_offense", home, away, f"{home.get('short')} offense vs {away.get('short')} allowance"), ("away_offense", away, home, f"{away.get('short')} offense vs {home.get('short')} allowance")):
            prow = []
            for r in rows:
                if key == "home_offense":
                    off, allow = r.get("home_offense"), r.get("away_allowed")
                else:
                    off, allow = r.get("away_offense"), r.get("home_allowed")
                if off is None or allow is None:
                    raise ConversionError(f"{ctx} is missing {r.get('label')} values for {team.get('short')}.", code="insufficient_evidence")
                prow.append({"position": r.get("label"), "offense": round(float(off), 4), "allowance": round(float(allow), 4), "gap": round(float(off) - float(allow), 4), "offense_team": team.get("short"), "defense_team": opponent.get("short"), "highlight": (r.get("key") == body.get("featured_key") and ((key == "home_offense" and body.get("featured_side") == "home") or (key == "away_offense" and body.get("featured_side") == "away")))})
            panels.append({"key": key, "title": title, "accent": "primary", "opp_accent": "highlight", "rows": prow, "offense_team": team.get("short"), "defense_team": opponent.get("short")})
        vals = [r["offense"] for p in panels for r in p["rows"]] + [r["allowance"] for p in panels for r in p["rows"]]
        dmax = max(0.7, math.ceil(max(vals) * 10) / 10.0)
        ticks = [0.0, 0.2, 0.4, 0.6] if dmax <= 0.7 else [round(0.2 * i, 1) for i in range(0, int(round(dmax / 0.2)) + 1)]
        ticks = [t for t in ticks if t <= dmax + 1e-9]
        data = {"panels": panels, "domain": [0, dmax], "ticks": ticks, "decimals": 3, "unit_label": "Points per team possession"}
        return {"stage": {"type": "positional_pairs", "data": data}, "min_seconds": 6.2, "weight": 1.25, "context": f"{home.get('short')} vs {away.get('short')} · positional scoring vs allowance"}
    if template_key == "recent_form":
        home, away = body.get("home") or {}, body.get("away") or {}
        alignment = body.get("alignment") or {}
        align_rows = alignment.get("rows") or []
        if not align_rows or not home or not away:
            raise ConversionError(f"{ctx} has no recent-form game rows in its frozen evidence.", code="insufficient_evidence")
        # Recent-form rows carry the two teams' own schedules; labels are shortened from the source bundle only.
        lookup = _team_short_lookup(bundle or {})
        def short_opp(name):
            return lookup.get(_dedupe_key(str(name or "")), str(name or "Opponent").split()[0][:12])
        series = []
        all_vals = []
        for sid, team, key, color in (("home", home, "home", "primary"), ("away", away, "away", "highlight")):
            games = []
            for idx, r in enumerate(align_rows, start=1):
                g = r.get(key) or {}
                val = g.get("value")
                if val is None:
                    continue
                val = float(val)
                all_vals.append(val)
                games.append({"game": idx, "date": g.get("date"), "opponent_short": short_opp(g.get("opponent")), "is_home": None, "value": round(val, 2)})
            if len(games) < 3:
                raise ConversionError(f"{ctx} needs at least 3 completed games for {team.get('short')}; found {len(games)}.", code="insufficient_evidence")
            avg = float(body.get(f"{sid}_avg") if body.get(f"{sid}_avg") is not None else sum(float(r.get(key, {}).get("value") or 0) for r in align_rows) / max(1, len(games)))
            series.append({"id": sid, "label": team.get("short") or team.get("name"), "color": color, "subtitle": f"Own last {len(games)} completed games", "average": round(avg, 2), "average_label": f"{len(games)}-GAME AVG", "highlight_index": len(games) - 1, "games": games})
        lo, hi = min(all_vals), max(all_vals)
        dmin = min(-10, math.floor((lo - 2) / 10.0) * 10)
        dmax = max(10, math.ceil((hi + 2) / 10.0) * 10)
        step = 20 if max(abs(dmin), abs(dmax)) >= 30 else 10
        yticks = []
        cur = math.ceil(dmin / step) * step
        while cur <= dmax + 1e-9:
            yticks.append(cur)
            cur += step
        data = {"series": series, "y_domain": [dmin, dmax], "y_ticks": yticks}
        return {"stage": {"type": "recent_form", "data": data}, "min_seconds": 6.1, "weight": 1.25, "context": f"{home.get('short')} vs {away.get('short')} · own last {len(align_rows)} games · averages separate"}
    raise ConversionError(f"Unsupported M3 template: {template_key}", code="unsupported_source")


def _chart_parts(chart_type: str, chart_data: dict, evidence: dict, template_key: str, ctx: str) -> list[dict]:
    """Convert one chart slide evidence into one or more native stage parts."""
    cd = chart_data or {}
    if chart_type in ("scatter", "quadrant"):
        return [_scatter_stage_from_chart(cd, evidence, ctx)]
    if chart_type == "paired_bar":
        rows = [r for r in cd.get("rows") or [] if r.get("left") is not None and r.get("right") is not None]
        if not rows:
            raise ConversionError(f"{ctx} paired-bar chart has no complete scorer/allowed pairs in its frozen evidence.", code="insufficient_evidence")
        fmt = cd.get("fmt", "dec3")
        chunks = _chunks(rows, 7)
        parts = []
        for i, chunk in enumerate(chunks):
            data = {"rows": chunk, "left_label": cd.get("left_label") or "Left", "right_label": cd.get("right_label") or "Right", "scale_label": cd.get("scale_label") or "", "fmt": fmt}
            parts.append({"stage": {"type": "paired_bars", "data": data}, "min_seconds": 4.6 + 0.24 * len(chunk), "weight": 1.15, "context": f"{data['scale_label']} · {data['left_label']} vs {data['right_label']}", "part": i + 1, "total_parts": len(chunks), "part_label": f"{chunk[0].get('label')}–{chunk[-1].get('label')}" if len(chunk) > 1 else str(chunk[0].get("label")), "source_rows": len(rows)})
        return parts
    if chart_type == "ranked_bar":
        rows = list(cd.get("rows") or [])
        if not rows:
            raise ConversionError(f"{ctx} ranked-bar chart has no qualifying rows in its frozen evidence.", code="insufficient_evidence")
        fmt = cd.get("fmt", "dec1")
        diverging = bool(cd.get("diverging")) or any((r.get("value") or 0) < 0 for r in rows)
        chunks = _chunks(rows, 7)
        parts = []
        for i, chunk in enumerate(chunks):
            data = {"rows": chunk, "fmt": fmt, "diverging": diverging}
            parts.append({"stage": {"type": "ranked_bars", "data": data}, "min_seconds": 4.6 + 0.24 * len(chunk), "weight": 1.15, "context": f"{len(rows)} qualifying rows · {fmt} · split into {len(chunks)} scene(s)", "part": i + 1, "total_parts": len(chunks), "part_label": f"Ranks {i * 7 + 1}–{i * 7 + len(chunk)} of {len(rows)}", "source_rows": len(rows)})
        return parts
    if chart_type == "record_table":
        columns = list(cd.get("columns") or [])
        rows = list(cd.get("rows") or [])
        if not columns or not rows:
            raise ConversionError(f"{ctx} table has no qualifying rows under the source filters.", code="insufficient_evidence")
        chunks = _chunks(rows, 5)
        parts = []
        for i, chunk in enumerate(chunks):
            data = {"columns": columns, "rows": chunk}
            parts.append({"stage": {"type": "record_table", "data": data}, "min_seconds": 4.6 + 0.32 * len(chunk), "weight": 1.1, "context": f"Table rows {i * 5 + 1}–{i * 5 + len(chunk)} of {len(rows)} · all qualifying columns retained", "part": i + 1, "total_parts": len(chunks), "part_label": f"Rows {i * 5 + 1}–{i * 5 + len(chunk)} of {len(rows)}", "source_rows": len(rows)})
        return parts
    if chart_type in ("line_series", "timeline", "rolling_lines"):
        series = [s for s in cd.get("series") or [] if s.get("points")]
        x_labels = list(cd.get("x_labels") or [])
        if not series or not x_labels:
            raise ConversionError(f"{ctx} line chart has no series or x-axis labels in its frozen evidence.", code="insufficient_evidence")
        data = {"x_labels": x_labels, "series": series, "references": cd.get("references") or [], "x_label": cd.get("x_label") or "", "y_label": cd.get("y_label") or "", "fmt": cd.get("fmt", "dec1"), "x_label_step": int(cd.get("x_label_step") or 1), "legend": bool(cd.get("legend")), "band": cd.get("band") if chart_type == "timeline" else None}
        context = f"{data['x_label']} {x_labels[0]}–{x_labels[-1]} · {data['y_label']}" if len(x_labels) > 1 else data["y_label"]
        return [{"stage": {"type": "line_chart", "data": data}, "min_seconds": 5.4 + 0.12 * len(series), "weight": 1.25, "context": context[:180]}]
    if chart_type == "histogram":
        bins = list(cd.get("bins") or [])
        if not bins:
            raise ConversionError(f"{ctx} histogram has no distribution bins in its frozen evidence. Exact completed-game player scoring logs are required; legacy bundles without logs cannot infer scoring CV.", code="insufficient_evidence", status=422)
        data = {"bins": bins, "x_label": cd.get("x_label") or "SCORING COEFFICIENT OF VARIATION (SD / MEAN)", "y_label": cd.get("y_label") or "PLAYERS", "note": _one_line(cd.get("note") or "")[:80]}
        return [{"stage": {"type": "histogram", "data": data}, "min_seconds": 5.6, "weight": 1.2, "context": f"{len(bins)} bins · {sum(int(b.get('count') or 0) for b in bins)} qualified players · exact scoring CV"}]
    if chart_type == "stacked_share":
        rows = list(cd.get("rows") or [])
        segments = list(cd.get("segments") or [])
        if not rows or not segments:
            raise ConversionError(f"{ctx} share chart has no rows/segments in its frozen evidence.", code="insufficient_evidence")
        chunks = _chunks(rows, 3)
        parts = []
        for i, chunk in enumerate(chunks):
            parts.append({"stage": {"type": "stacked_share", "data": {"rows": chunk, "segments": segments}}, "min_seconds": 4.6 + 0.45 * len(chunk), "weight": 1.1, "context": " · ".join(seg.get("label", "") for seg in segments) + f" share · rows {i * 3 + 1}–{i * 3 + len(chunk)} of {len(rows)}", "part": i + 1, "total_parts": len(chunks), "part_label": f"{chunk[0].get('label')}–{chunk[-1].get('label')}" if len(chunk) > 1 else str(chunk[0].get("label"))})
        return parts
    if chart_type == "slope":
        rows = [r for r in cd.get("rows") or [] if r.get("before") is not None and r.get("after") is not None]
        if not rows:
            raise ConversionError(f"{ctx} slope chart has no comparable before/after rows in its frozen evidence.", code="insufficient_evidence")
        data = {"rows": rows, "before_label": cd.get("before_label") or "Before", "after_label": cd.get("after_label") or "After", "fmt": cd.get("fmt", "dec1")}
        return [{"stage": {"type": "slope", "data": data}, "min_seconds": 5.3, "weight": 1.2, "context": f"{data['before_label']} → {data['after_label']} · highlighted jumps labelled"}]
    if chart_type == "range_bar":
        rows = list(cd.get("rows") or [])
        if not rows:
            raise ConversionError(f"{ctx} range chart has no qualifying rows in its frozen evidence.", code="insufficient_evidence")
        fmt = cd.get("fmt", "signed1")
        chunks = _chunks(rows, 7)
        parts = []
        for i, chunk in enumerate(chunks):
            parts.append({"stage": {"type": "range_bars", "data": {"rows": chunk, "fmt": fmt}}, "min_seconds": 4.6 + 0.32 * len(chunk), "weight": 1.1, "context": f"{cd.get('note') or 'Game range and mean'} · rows {i * 7 + 1}–{i * 7 + len(chunk)} of {len(rows)}", "part": i + 1, "total_parts": len(chunks), "part_label": f"{chunk[0].get('label')}–{chunk[-1].get('label')}" if len(chunk) > 1 else str(chunk[0].get("label"))})
        return parts
    if chart_type == "split_bars":
        groups = list(cd.get("groups") or [])
        if not groups:
            raise ConversionError(f"{ctx} split-bar chart has no groups in its frozen evidence.", code="insufficient_evidence")
        fmt = cd.get("fmt", "signed1")
        flat = []
        for g in groups:
            for b in g.get("bars") or []:
                label = str(b.get("label") or "")
                short = "1H" if "1st" in label.lower() else ("2H" if "2nd" in label.lower() else label[:5])
                flat.append({"group": str(g.get("label") or "")[:8], "label": f"{str(g.get('label') or '')[:7]} {short}", "value": float(b.get("value") or 0), "orig_label": f"{g.get('label')} · {label}"})
        if not flat:
            raise ConversionError(f"{ctx} split-bar chart has no bars in its frozen evidence.", code="insufficient_evidence")
        chunks = _chunks(flat, 4)
        vals_display = [chart_stage._display(r["value"], fmt)[0] for r in flat]
        maxabs = max(abs(v) for v in vals_display) * 1.15 or 1.0
        decimals = chart_stage._display(0, fmt)[1]
        parts = []
        for i, chunk in enumerate(chunks):
            rows = []
            for j, r in enumerate(chunk):
                dv, dec, suf, signed = chart_stage._display(r["value"], fmt)
                rows.append({"label": r["label"], "value": round(dv, 4), "color": "primary" if j % 2 == 0 else "highlight"})
            data = {"rows": rows, "domain": [-maxabs, maxabs], "decimals": decimals, "suffix": "", "note": "Average half margins (points) · regulation only"}
            parts.append({"stage": {"type": "vertical_bars", "data": data}, "min_seconds": 4.5 + 0.28 * len(rows), "weight": 1.1, "context": f"{cd.get('note') or 'Split scoring margins'} · bars {i * 4 + 1}–{i * 4 + len(chunk)} of {len(flat)}", "part": i + 1, "total_parts": len(chunks), "part_label": f"{chunk[0]['orig_label']} …" if len(chunk) > 1 else chunk[0]["orig_label"]})
        return parts
    if chart_type == "radar":
        axes = cd.get("axes") or []
        profiles = cd.get("profiles") or []
        if len(axes) < 3 or not profiles:
            raise ConversionError(f"{ctx} radar chart has no axes/profile values in its frozen evidence.", code="insufficient_evidence")
        data = {"axes": axes, "profiles": profiles, "max": 100}
        return [{"stage": {"type": "radar", "data": data}, "min_seconds": 5.6, "weight": 1.2, "context": " · ".join(str(p.get("label") or "") for p in profiles[:2]) + " · percentiles 0–100"}]
    if chart_type == "profile_card":
        profiles = cd.get("profiles") or ([cd] if cd.get("stats") else [])
        if not profiles:
            raise ConversionError(f"{ctx} profile card has no player profile values in its frozen evidence.", code="insufficient_evidence")
        data = {"profiles": profiles[:2]}
        return [{"stage": {"type": "profile_cards", "data": data}, "min_seconds": 5.8, "weight": 1.2, "context": " vs ".join(str(p.get("name") or "") for p in profiles[:2]) + " · percentile bars"}]
    if chart_type == "similarity":
        target = cd.get("target") or {}
        matches = cd.get("matches") or []
        if not target or not matches:
            raise ConversionError(f"{ctx} similarity chart has no target/matches in its frozen evidence.", code="insufficient_evidence")
        data = {"target": target, "matches": matches[:6]}
        return [{"stage": {"type": "similarity", "data": data}, "min_seconds": 5.4 + 0.12 * len(data["matches"]), "weight": 1.15, "context": f"{target.get('name')} · nearest {len(matches)} peer seasons"}]
    if chart_type == "category_combo":
        categories = cd.get("categories") or []
        if not categories:
            raise ConversionError(f"{ctx} category leader chart has no categories in its frozen evidence.", code="insufficient_evidence")
        data = {"categories": categories[:7]}
        return [{"stage": {"type": "category_combo", "data": data}, "min_seconds": 4.8 + 0.25 * len(data["categories"]), "weight": 1.1, "context": f"{len(categories)} category leaders · fictional composite from real leaders"}]
    if chart_type == "small_multiple":
        cards = list(cd.get("cards") or [])
        if not cards:
            raise ConversionError(f"{ctx} small-multiple chart has no team cards in its frozen evidence.", code="insufficient_evidence")
        chunks = _chunks(cards, 10)
        parts = []
        for i, chunk in enumerate(chunks):
            parts.append({"stage": {"type": "small_multiple", "data": {"cards": chunk}}, "min_seconds": 4.9 + 0.22 * len(chunk), "weight": 1.1, "context": f"Teams {i * 10 + 1}–{i * 10 + len(chunk)} of {len(cards)} · one real standout stat per team", "part": i + 1, "total_parts": len(chunks), "part_label": f"Teams {i * 10 + 1}–{i * 10 + len(chunk)} of {len(cards)}", "source_rows": len(cards)})
        return parts
    if chart_type in ("quiz_reveal", "clue_reveal"):
        raise ConversionError(f"{ctx} quiz/reveal evidence must be compiled from its ordered quiz + separate reveal slides; a single quiz scene cannot reveal its answer safely.", code="unsupported_source")
    raise ConversionError(
        f"{ctx} uses chart type “{chart_type}”, which is not supported by M9.5 Convert to Reel. Supported chart types: {', '.join(sorted(SUPPORTED_CHART_TYPES))}. The source project was not changed; export or rebuild it with a supported chart type.",
        code="unsupported_source", details={"chart_type": chart_type, "supported": sorted(SUPPORTED_CHART_TYPES)},
    )


def _chart_context_subhead(evidence: dict, chart_type: str, chart_data: dict, template_key: str) -> str:
    ev = evidence or {}
    sample = _one_line(ev.get("sample_text"))
    units = _one_line(ev.get("units"))
    extra = ""
    if chart_type == "paired_bar":
        extra = f"{_one_line(chart_data.get('left_label'))} vs {_one_line(chart_data.get('right_label'))}"
    elif chart_type == "ranked_bar":
        extra = f"{len(chart_data.get('rows') or [])} qualifying rows · {_one_line(ev.get('units'))}"
    elif chart_type in ("scatter", "quadrant"):
        extra = f"{_one_line(chart_data.get('x_label'))} vs {_one_line(chart_data.get('y_label'))}"
    elif chart_type in ("line_series", "timeline", "rolling_lines"):
        xlabels = chart_data.get("x_labels") or []
        base_extra = _one_line(chart_data.get("y_label"))
        # Do not repeat the sample's season range; keep axis/unit context only.
        extra = base_extra
    elif chart_type in ("record_table", "category_combo", "small_multiple", "profile_card", "similarity"):
        extra = units
    elif chart_type in ("stacked_share", "slope", "range_bar", "split_bars", "radar"):
        extra = units
    elif template_key == "team_matchup":
        extra = "Points per possession and pace · descriptive comparison"
    elif template_key == "positional_matchup":
        extra = "Positional scoring vs opponent allowance on one scale · descriptive, not predictive"
    elif template_key == "recent_form":
        extra = "Own last games · actual opponents · averages shown separately from endpoints"
    parts = []
    for p in (sample, extra):
        if p and p not in parts:
            parts.append(p)
    text = " · ".join(parts) or _one_line(ev.get("subtitle"))
    if len(text) > COPY_LIMITS["subhead"]:
        text = sample[:COPY_LIMITS["subhead"]]
    return text


# ---------------------------------------------------------------------------
# Slide/template to scene compilation
# ---------------------------------------------------------------------------

def _evidence_chart_type(slide: dict, template_key: str, evidence: dict) -> str:
    bd = evidence.get("body_data") or {}
    ct = str(bd.get("chart_type") or "").strip()
    if ct:
        return ct
    if template_key in SUPPORTED_M3_TEMPLATES:
        return template_key
    if slide.get("kind") in ("quiz", "reveal"):
        raise ConversionError(f"Quiz/reveal slide uses template “{template_key or '(empty)'}”, whose evidence does not expose a quiz_reveal/clue_reveal chart type. It cannot be converted safely.", code="unsupported_source")
    raise ConversionError(f"Chart slide uses template “{template_key or '(empty)'}”, which is not supported by M9.5 conversion. Supported M3 templates: {', '.join(sorted(SUPPORTED_M3_TEMPLATES))}; supported idea chart types: {', '.join(sorted(SUPPORTED_CHART_TYPES))}.", code="unsupported_source")


def _evidence_for_slide(slide: dict, bundle: dict) -> tuple[dict, bool]:
    ev = slide.get("evidence")
    if isinstance(ev, dict) and ev:
        return copy.deepcopy(ev), False
    template_key = str(slide.get("template_key") or "")
    config = slide.get("config") if isinstance(slide.get("config"), dict) else {}
    if template_key.startswith("idea:"):
        idea_id = int(template_key.split(":", 1)[1])
        return m4_ideas.build_evidence(idea_id, bundle, config), True
    if template_key in m3.TEMPLATE_ORDER:
        return m3.build_evidence(template_key, bundle, config), True
    raise ConversionError(f"Slide evidence is missing and template “{template_key}” cannot be rebuilt from the frozen bundle.", code="missing_frozen_evidence")


def _fallback_tile(missing_list: list[dict], mark: str) -> dict:
    keys = []
    for miss in missing_list or []:
        key = _one_line(miss.get("key") or "image")
        if key and key not in keys:
            keys.append(key)
    label = ", ".join(keys[:3]) or "source image"
    return {
        "label": "Image unavailable",
        "value": (mark or "C&S")[:8],
        "sub": f"Source image missing - {label}"[:58],
    }


def _tiles_from_items(items: list, limit: int = 4) -> tuple[list[dict], list]:
    tiles, leftover = [], []
    for i, item in enumerate(items or []):
        if isinstance(item, dict):
            mark = _one_line(item.get("mark") or "")[:14]
            title = _one_line(item.get("title") or "")
            detail = _one_line(item.get("detail") or "")
            if detail.lower() in GENERIC_ITEM_DETAILS:
                detail = ""
            if len(tiles) < limit and len(mark) <= 14 and len(title) <= 27 and len(detail) <= 56:
                tiles.append({"label": mark or f"POINT {i + 1:02d}", "value": title, "sub": detail})
            elif len(tiles) < limit and len(title) <= 60:
                tiles.append({"label": mark or f"POINT {i + 1:02d}", "value": mark or f"{i + 1:02d}", "sub": title + (f" · {detail}" if detail else "")[:80]})
            else:
                leftover.append({"mark": mark or f"{i + 1:02d}", "title": title, "detail": detail})
        elif isinstance(item, str) and item.strip():
            text = _one_line(item)
            if len(tiles) < limit and len(text) <= 70:
                tiles.append({"label": f"POINT {i + 1:02d}", "value": f"{i + 1:02d}", "sub": text})
            else:
                leftover.append({"mark": f"{i + 1:02d}", "title": text, "detail": ""})
    return tiles, leftover


def _tiles_from_stage(stage: dict) -> list[dict]:
    stype = stage.get("type")
    data = stage.get("data") or {}
    tiles = []
    if stype == "paired_bars":
        rows = data.get("rows") or []
        for r in rows[:2]:
            tiles.append({"label": str(data.get("left_label") or "Left")[:24], "value": m4_charts.fmt_value(r.get("left"), data.get("fmt", "dec3")), "sub": str(r.get("label") or "")[:50]})
            tiles.append({"label": str(data.get("right_label") or "Right")[:24], "value": m4_charts.fmt_value(r.get("right"), data.get("fmt", "dec3")), "sub": str(r.get("label") or "")[:50]})
        return tiles[:4]
    if stype == "ranked_bars":
        rows = data.get("rows") or []
        for i, r in enumerate(rows[:4]):
            tiles.append({"label": str(r.get("label") or "")[:20], "value": m4_charts.fmt_value(r.get("value"), data.get("fmt", "dec1")), "sub": str(r.get("detail") or f"Rank {i + 1}")[:52]})
        return tiles
    if stype == "vertical_bars":
        rows = data.get("rows") or []
        for r in rows[:4]:
            tiles.append({"label": str(r.get("label") or "")[:22], "value": str(r.get("value")), "sub": "Source value"})
        return tiles
    if stype == "scatter":
        callouts = data.get("callouts") or []
        for c in callouts[:3]:
            tiles.append({"label": str(c.get("title") or "Highlight")[:22], "value": str(c.get("name") or "")[:26], "sub": (str(c.get("line1") or "") + " · " + str(c.get("line2") or ""))[:60]})
        return tiles
    if stype == "profile_cards":
        profiles = data.get("profiles") or []
        for p in profiles[:2]:
            stats = p.get("stats") or []
            if stats:
                tiles.append({"label": str(p.get("name") or "")[:22], "value": str(stats[0].get("value") or "")[:12], "sub": str(stats[0].get("label") or "")[:50]})
        return tiles
    return tiles


def _make_copy(kicker: str, headline: str, subhead: str, takeaway: str, question: str, evidence: dict, bundle: dict, annotation: str, label: str) -> tuple[dict, list[str]]:
    head, sub, wrapped = _split_long_headline(headline, subhead, label)
    copy_data = _validate_copy({
        "kicker": kicker,
        "headline": head,
        "subhead": sub,
        "takeaway": takeaway,
        "question": question,
        "footer_source": _footer_source(evidence, bundle),
        "footer_meta": _footer_meta(evidence, annotation, label),
    }, label)
    return copy_data, (["Long headline wrapped into the subtitle to preserve the full text."] if wrapped else [])


def _copy_for_data_slide(slide: dict, design: dict, series: str, evidence: dict, bundle: dict, template_key: str, chart_type: str, chart_data: dict, slide_index: int, is_single: bool, slide_headline: str, slide_subhead: str) -> tuple[dict, list[str]]:
    label = f"slide {slide_index}" if not is_single else "single graphic"
    kicker = _kicker_from(slide, design, series, label)
    annotation = _one_line((slide.get("design") or {}).get("annotation") or design.get("annotation") or (slide.get("design") or {}).get("footer_note") or design.get("footer_note") or "")
    if is_single:
        headline = slide_headline
        subhead = slide_subhead
    else:
        headline = slide_headline
        subhead = slide_subhead
    copy_data, notes = _make_copy(kicker, headline, subhead, "", "", evidence, bundle, annotation, label)
    return copy_data, notes


def _unique_title(preferred: str, fallback: str, used: set[str], manual: bool = False) -> str:
    title = _one_line(preferred) or _one_line(fallback)
    key = _dedupe_key(title)
    if manual or key not in used:
        used.add(key)
        return title
    candidates = [fallback, f"{fallback}", f"{title} · evidence"]
    for cand in candidates:
        cand = _one_line(cand)
        if cand and _dedupe_key(cand) not in used:
            used.add(_dedupe_key(cand))
            return cand
    n = 2
    while _dedupe_key(f"{fallback} {n}") in used:
        n += 1
    result = f"{fallback} {n}"
    used.add(_dedupe_key(result))
    return result


def _compile_single(source: dict, removed_duplicates: list, missing: list) -> list[dict]:
    state = source["state"]
    bundle = source["bundle"]
    project = source["project"]
    series = state.get("series") or project.series or "wednesday"
    design = state.get("design") if isinstance(state.get("design"), dict) else {}
    tpl_key = str(state.get("template_key") or "")
    evidence, ev_warnings = _build_single_evidence({**state, "id": project.id}, bundle)
    bd = evidence.get("body_data") or {}
    chart_type = str(bd.get("chart_type") or "")
    chart_data = bd.get("chart_data") or {}
    ctx = f"project #{project.id} ({tpl_key})"
    # M3 templates are compiled from body_data keys.
    if tpl_key in SUPPORTED_M3_TEMPLATES and tpl_key not in ("pace_vs_ppp", "usage_vs_ts", "three_point_snipers"):
        # Recent-form / matchup context uses the frozen source bundle.
        parts = [_m3_stage(tpl_key, bd, evidence, bundle)]
        chart_type = tpl_key
        ev_ctx = parts[0]["context"]
    elif tpl_key in ("pace_vs_ppp", "usage_vs_ts", "three_point_snipers"):
        synthetic, chart_type = _m3_scatter_chart(tpl_key, bd)
        chart_data = synthetic
        parts = [_scatter_stage_from_chart(synthetic, evidence, ctx)]
        ev_ctx = parts[0]["context"]
    else:
        if chart_type in ("quiz_reveal", "clue_reveal"):
            # Already blocked in _build_single_evidence; guard anyway.
            raise ConversionError("Single-image quiz sources have no separate reveal slide and cannot be converted safely.", code="unsupported_source")
        parts = _chart_parts(chart_type, chart_data, evidence, tpl_key, ctx)
        ev_ctx = parts[0]["context"]
    stored_headline = _one_line(state.get("headline") or "")
    stored_subhead = _one_line(_clean_generated_subtitle(state.get("subtitle") or "", {}))
    ev_headline = _one_line(evidence.get("headline") or "")
    ev_subtitle = _one_line(evidence.get("subtitle") or "")
    headline_manual = bool(stored_headline and stored_headline != ev_headline)
    subhead_manual = bool(stored_subhead and stored_subhead != ev_subtitle)
    hook_headline = stored_headline or ev_headline
    hook_subhead = stored_subhead or ev_subtitle
    hook_copy, copy_notes = _make_copy(
        _kicker_from({}, design, series, "single graphic"), hook_headline, hook_subhead, "", "",
        evidence, bundle, _one_line(design.get("annotation") or design.get("footer_note") or ""), "single graphic",
    )
    if headline_manual:
        hook_copy["headline"] = _one_line(stored_headline)
        # manual headline may still need wrap; _make_copy already handled via hook_headline
    tiles = _tiles_from_stage(parts[0]["stage"])
    # Missing imagery: reserve a readable fallback-mark tile (never a broken or
    # invented image, and never silently dropped by the 4-tile hook layout).
    fallback_mark = _fallback_mark_from_evidence(evidence)
    if missing:
        for miss in missing:
            miss["fallback_mark"] = fallback_mark
        tiles = tiles[:3] + [_fallback_tile(missing, fallback_mark)]
    used_titles: set[str] = set()
    used_titles.add(_dedupe_key(hook_copy["headline"]))
    scenes = []
    scenes.append({
        "key": "sc-01-hook", "label": "Opening", "kind": "hook", "source_slide_index": 0, "source_slide_kind": "single",
        "source_ref": f"Single graphic · {project.name}", "source_template_key": tpl_key, "locked": False,
        "copy": hook_copy, "manual_fields": (["headline"] if headline_manual and hook_copy["headline"] == _one_line(stored_headline) else []) + (["subhead"] if subhead_manual and hook_copy["subhead"] == _one_line(stored_subhead) else []),
        "stage": {"type": "hook", "data": {}}, "tiles": tiles,
        "summary": _one_line(hook_copy["subhead"] or ev_ctx)[:150],
        "min_seconds": 3.5 + 0.12 * min(4, len(tiles)) + min(0.7, len(hook_headline) / 260.0),
        "weight": 1.0, "warnings": ev_warnings + copy_notes,
    })
    # Data scene(s)
    data_title_base = _one_line(evidence.get("template_name") or evidence.get("chart_name") or "The evidence") or "The evidence"
    data_title = _unique_title(data_title_base, "The evidence", used_titles)
    data_kicker = _kicker_from({"kicker": ""}, {**design, "kicker": ""}, series, "single graphic")
    if tpl_key in ("pace_vs_ppp", "usage_vs_ts", "three_point_snipers") or chart_type in ("team_matchup", "positional_matchup", "recent_form"):
        data_sub = _chart_context_subhead({"sample_text": evidence.get("sample_text"), "units": evidence.get("units"), "subtitle": evidence.get("subtitle")}, chart_type, chart_data, tpl_key)
    else:
        data_sub = _chart_context_subhead(evidence, chart_type, chart_data, tpl_key)
    for pi, part in enumerate(parts, start=1):
        key = f"sc-{len(scenes)+1:02d}-data" + (f"-{pi}" if len(parts) > 1 else "")
        head = data_title if pi == 1 else f"{data_title} · part {pi}"
        sub = data_sub
        kicker = data_kicker
        if len(parts) > 1:
            marker = f"{part['part']}/{part['total_parts']}"
            candidate_k = f"{kicker} · {marker}" if kicker else marker
            if len(candidate_k) <= COPY_LIMITS["kicker"]:
                kicker = candidate_k
            else:
                sub = f"Part {marker} — {sub}"
        copy_d, notes = _make_copy(kicker, head, sub, "", "", evidence, bundle, _one_line((part.get("stage") or {}).get("data", {}).get("note") or "") if False else (design.get("annotation") or ""), "single graphic")
        if len(parts) > 1:
            copy_d["subhead"] = _validate_copy({**copy_d, "subhead": sub}, "single graphic")["subhead"] if len(sub) <= COPY_LIMITS["subhead"] else copy_d["subhead"]
        # Add row-range context to footer via stage part label when split (keeps copy limits safe)
        if part.get("total_parts", 1) > 1 and part.get("part_label"):
            fm = f"{copy_d['footer_meta']} · {part['part_label']}"
            if len(fm) <= COPY_LIMITS["footer_meta"]:
                copy_d["footer_meta"] = fm
            else:
                raise ConversionError(f"Slide context/footer cannot fit the 170-character footer limit without truncation ({part['part_label']}). Shorten source metadata before converting.", code="copy_too_long", details={"field": "footer_meta"})
        scenes.append({
            "key": key, "label": f"{data_title[:28]} ({part['part']}/{part['total_parts']})" if len(parts) > 1 else data_title[:36],
            "kind": "data", "source_slide_index": 0, "source_slide_kind": "single", "source_ref": f"Single graphic · {project.name}",
            "source_template_key": tpl_key, "locked": False, "copy": copy_d, "manual_fields": [], "stage": part["stage"],
            "summary": (part.get("context") or data_sub)[:150], "min_seconds": part["min_seconds"], "weight": part.get("weight", 1.2),
            "warnings": notes,
        })
    # Closing scene
    findings = [str(f).strip() for f in evidence.get("findings") or [] if str(f).strip()]
    takeaway = next((f for f in findings if len(f) <= COPY_LIMITS["takeaway"]), "")
    if not takeaway:
        fallback_takeaway = _one_line(evidence.get("subtitle") or ev_subtitle)
        takeaway = fallback_takeaway if len(fallback_takeaway) <= COPY_LIMITS["takeaway"] else ""
    if not takeaway:
        raise ConversionError(f"Project #{project.id} has no concise finding that fits the 210-character takeaway for its closing scene. Shorten the generated finding or convert a carousel slide with explicit takeaway copy.", code="copy_too_long", details={"field": "takeaway"})
    close_title = _unique_title("The bottom line", "The bottom line", used_titles)
    question = _closing_question(evidence, series, chart_type)
    close_copy, notes = _make_copy(_kicker_from({}, design, series, "single graphic"), close_title, ev_subtitle[:COPY_LIMITS["subhead"]], takeaway, question, evidence, bundle, "", "single graphic")
    scenes.append({
        "key": f"sc-{len(scenes)+1:02d}-close", "label": "Takeaway & Question", "kind": "close", "source_slide_index": 0, "source_slide_kind": "single",
        "source_ref": f"Single graphic · {project.name}", "source_template_key": tpl_key, "locked": False, "copy": close_copy, "manual_fields": [],
        "stage": {"type": "close", "data": {}}, "tiles": [], "summary": takeaway[:150],
        "min_seconds": 4.0 + min(0.6, len(takeaway) / 320.0), "weight": 1.0, "warnings": notes,
    })
    return scenes


def _compile_carousel(source: dict, removed_duplicates: list, missing: list) -> list[dict]:
    state = source["state"]
    bundle = source["bundle"]
    project = source["project"]
    series = state.get("series") or project.series or "wednesday"
    design = state.get("design") if isinstance(state.get("design"), dict) else {}
    slides = state.get("slides") or []
    state_subtitle_raw = _clean_generated_subtitle(state.get("subtitle") or "", {})
    if not slides:
        raise ConversionError(f"Carousel project #{project.id} has no slides to convert.", code="empty_source", status=422)
    # Text already stated by later chart/quiz evidence (findings, clues). Cover
    # items repeating it are removed with an explicit note rather than shown
    # twice (e.g. a quiz cover listing the same clues as the quiz scene).
    evidence_corpus: set[str] = set()
    for s in slides:
        sev = s.get("evidence") if isinstance(s, dict) and isinstance(s.get("evidence"), dict) else {}
        for f in sev.get("findings") or []:
            key_text = _dedupe_key(str(f))
            if key_text:
                evidence_corpus.add(key_text)
        scd = ((sev.get("body_data") or {}).get("chart_data") or {}) if sev else {}
        for c in scd.get("clues") or []:
            key_text = _dedupe_key(str(c))
            if key_text:
                evidence_corpus.add(key_text)
    scenes: list[dict] = []
    used_titles: set[str] = set()
    seen_items: set[str] = set()
    seen_facts: set[str] = set()
    used_subheads: set[str] = set()
    chart_evidences: list[dict] = []
    first_chart_evidence: dict | None = None
    first_part_stage: dict | None = None
    cover_headline_used = ""
    missing_by_slide: dict[int, list[dict]] = {}
    for miss in missing:
        if miss.get("slide_index"):
            missing_by_slide.setdefault(int(miss["slide_index"]), []).append(miss)
    # fallback mark for project-level missing imagery
    project_fallback_mark = "C&S"
    has_hook = False
    has_close = False
    pending_close_index = None
    # Find a subject mark for project-level missing imagery
    for slide in slides:
        ev = slide.get("evidence") if isinstance(slide.get("evidence"), dict) else {}
        mark = _fallback_mark_from_evidence(ev, slide)
        if mark and mark != "C&S":
            project_fallback_mark = mark
            break

    def next_key(suffix: str) -> str:
        return f"sc-{len(scenes)+1:02d}-{suffix}"

    for slide_index, slide in enumerate(slides, start=1):
        if not isinstance(slide, dict):
            continue
        kind = str(slide.get("kind") or "custom")
        template_key = str(slide.get("template_key") or "")
        slide_design = slide.get("design") if isinstance(slide.get("design"), dict) else {}
        merged_design = {**design, **slide_design} if slide_design else design
        locked = bool(slide.get("locked"))
        slide_headline_raw = _one_line(slide.get("headline") or "")
        slide_headline_custom = bool(slide.get("headline_custom"))
        slide_subtitle_raw = _clean_generated_subtitle(slide.get("subtitle") or "", slide)
        slide_subtitle_custom = bool(slide.get("subtitle_custom"))
        if kind == "cover":
            has_hook = True
            ev = first_chart_evidence or (next((s.get("evidence") for s in slides if isinstance(s.get("evidence"), dict) and s.get("evidence")), {}) or {})
            kicker = _kicker_from(slide, design, series, f"slide {slide_index}")
            headline = slide_headline_raw or _one_line(state.get("headline") or "") or _one_line(ev.get("headline") or "") or _one_line(project.name or "Catch & Stats")
            subhead = slide_subtitle_raw or state_subtitle_raw or _one_line(ev.get("subtitle") or "")
            if not subhead:
                subhead = _one_line(ev.get("sample_text") or "")
            copy_data, notes = _make_copy(kicker, headline, subhead, "", "", ev, bundle, _one_line(merged_design.get("annotation") or merged_design.get("footer_note") or ""), f"slide {slide_index}")
            cover_headline_used = _dedupe_key(copy_data["headline"])
            used_titles.add(cover_headline_used)
            if _dedupe_key(copy_data["subhead"]):
                used_subheads.add(_dedupe_key(copy_data["subhead"]))
            raw_cover_items = slide.get("items") or []
            cover_items = []
            repeated_cover_count = 0
            for item in raw_cover_items:
                if isinstance(item, dict):
                    item_text = _dedupe_key(str(item.get("title") or "") + (" " + str(item.get("detail") or "") if item.get("detail") and str(item.get("detail")).lower() not in GENERIC_ITEM_DETAILS else ""))
                    item_title_key = _dedupe_key(str(item.get("title") or ""))
                    if item_title_key and item_title_key in evidence_corpus:
                        repeated_cover_count += 1
                        continue
                elif isinstance(item, str):
                    if _dedupe_key(item) in evidence_corpus:
                        repeated_cover_count += 1
                        continue
                cover_items.append(item)
            if repeated_cover_count:
                removed_duplicates.append({
                    "slide_index": slide_index, "slide_kind": "cover",
                    "reason": "Removed cover items that repeated findings/clues shown again in a later chart or quiz scene",
                    "removed_count": repeated_cover_count,
                })
            tiles, leftover = _tiles_from_items(cover_items)
            fallback_mark = _fallback_mark_from_evidence(ev, slide)
            slide_missing = missing_by_slide.get(slide_index, [])
            if slide_missing:
                for miss in slide_missing:
                    miss["fallback_mark"] = fallback_mark
                tiles = tiles[:3] + [_fallback_tile(slide_missing, fallback_mark)]
            scenes.append({
                "key": next_key("cover"), "label": _one_line(slide_headline_raw or "Opening")[:36] or "Opening", "kind": "hook",
                "source_slide_index": slide_index, "source_slide_kind": kind, "source_ref": f"Slide {slide_index} · cover", "source_template_key": template_key,
                "locked": locked, "copy": copy_data, "manual_fields": (["headline"] if slide_headline_custom else []) + (["subhead"] if slide_subtitle_custom and subhead else []),
                "stage": {"type": "hook", "data": {}}, "tiles": tiles, "summary": (copy_data["subhead"] or copy_data["headline"])[:150],
                "min_seconds": 3.6 + 0.12 * min(4, len(tiles)) + min(0.6, len(copy_data["headline"]) / 280.0), "weight": 1.0, "warnings": notes,
            })
            if leftover:
                items_chunked = _chunks(leftover, 3)
                for ci, chunk in enumerate(items_chunked):
                    title = _unique_title("Story lineup" + (f" · {ci + 1}" if len(items_chunked) > 1 else ""), "Story lineup", used_titles)
                    lcopy, lnotes = _make_copy(_kicker_from(slide, design, series, f"slide {slide_index}"), title, "", "", "", ev, bundle, "", f"slide {slide_index}")
                    scenes.append({
                        "key": next_key("lineup"), "label": "Story lineup", "kind": "text", "source_slide_index": slide_index, "source_slide_kind": "cover",
                        "source_ref": f"Slide {slide_index} · cover items", "source_template_key": "", "locked": locked, "copy": lcopy, "manual_fields": [],
                        "stage": {"type": "text_list", "data": {"items": [{"mark": it.get("mark"), "title": it.get("title"), "detail": it.get("detail")} for it in chunk]}},
                        "summary": "Cover items from slide 1", "min_seconds": 3.4 + 0.65 * len(chunk) + sum(len(str(it.get("title") or "")) + len(str(it.get("detail") or "")) for it in chunk) / 260.0,
                        "weight": 0.9, "warnings": lnotes,
                    })
            continue
        if kind == "closing":
            has_close = True
            ev = first_chart_evidence or (next((s.get("evidence") for s in slides if isinstance(s.get("evidence"), dict) and s.get("evidence")), {}) or {})
            kicker = _kicker_from(slide, design, series, f"slide {slide_index}")
            headline = slide_headline_raw or _one_line(ev.get("headline") or project.name or "Closing")
            if not slide_headline_custom and (not slide_headline_raw or _one_line(slide_headline_raw).lower().strip(". ") in GENERIC_TEXT_HEADLINES):
                headline = _unique_title("The bottom line", "The bottom line", used_titles)
            explicit_question = _one_line(slide.get("question") or "")
            raw_question = explicit_question or (slide_subtitle_raw if slide_subtitle_raw.endswith("?") else "") or (state_subtitle_raw if state_subtitle_raw.endswith("?") else "") or ""
            if not raw_question:
                raw_question = _closing_question(ev, series, "")
            qkey = _dedupe_key(raw_question)
            subhead = ""
            sub_candidates = [
                slide_subtitle_raw,
                state_subtitle_raw,
                _one_line(ev.get("subtitle") or ""),
            ]
            for cand in sub_candidates:
                cand = _one_line(cand)
                if cand and _dedupe_key(cand) != qkey:
                    subhead = cand
                    break
            if not subhead:
                subhead = _one_line(ev.get("subtitle") or "")
            takeaway = ""
            take_candidates = ([slide_subtitle_raw] if slide_subtitle_custom else []) + [str(f) for f in ev.get("findings") or []] + [
                _one_line(ev.get("subtitle") or ""),
                state_subtitle_raw,
                slide_subtitle_raw,
            ]
            for cand in take_candidates:
                cand = _one_line(cand)
                ckey = _dedupe_key(cand)
                if cand and len(cand) <= COPY_LIMITS["takeaway"] and ckey != qkey and ckey not in seen_facts and (not subhead or ckey != _dedupe_key(subhead) or len(take_candidates) == 1):
                    takeaway = cand
                    break
            if not takeaway:
                for cand in take_candidates:
                    cand = _one_line(cand)
                    ckey = _dedupe_key(cand)
                    if cand and len(cand) <= COPY_LIMITS["takeaway"] and ckey != qkey and ckey not in seen_facts:
                        takeaway = cand
                        break
            if not takeaway:
                takeaway = _one_line(ev.get("findings")[0] if ev.get("findings") else ev.get("subtitle") or headline)
            if len(takeaway) > COPY_LIMITS["takeaway"]:
                raise ConversionError(f"Closing takeaway on slide {slide_index} is {len(takeaway)} characters; the video takeaway limit is {COPY_LIMITS['takeaway']}. Shorten the closing copy in the source project before converting.", code="copy_too_long", details={"slide": slide_index, "field": "takeaway"})
            copy_data, notes = _make_copy(kicker, headline, subhead, takeaway, raw_question, ev, bundle, _one_line(merged_design.get("annotation") or merged_design.get("footer_note") or ""), f"slide {slide_index}")
            scenes.append({
                "key": next_key("close"), "label": "Closing", "kind": "close", "source_slide_index": slide_index, "source_slide_kind": kind,
                "source_ref": f"Slide {slide_index} · closing", "source_template_key": template_key, "locked": locked, "copy": copy_data,
                "manual_fields": (["headline"] if slide_headline_custom else []) + (["subhead"] if slide_subtitle_custom and subhead else []) + (["question"] if slide.get("question") else []),
                "stage": {"type": "close", "data": {}}, "tiles": [], "summary": takeaway[:150],
                "min_seconds": 4.2 + min(0.5, len(takeaway) / 400.0), "weight": 1.0, "warnings": notes,
            })
            seen_facts.add(_dedupe_key(takeaway))
            continue
        if kind in CHART_SLIDE_KINDS or (isinstance(slide.get("evidence"), dict) and slide.get("evidence")):
            ev, rebuilt = _evidence_for_slide(slide, bundle)
            if rebuilt:
                # Frozen-bundle rebuild is read-only and never refreshes the source project.
                pass
            if ev.get("available") is False:
                reason = ev.get("unavailable_message") or ev.get("status_note") or ev.get("blocked_reason") or "Evidence is unavailable in the frozen bundle."
                raise ConversionError(f"Slide {slide_index} ({slide_headline_raw or template_key or kind}) is unavailable: {reason} Remove or repair that slide in the source project before converting; nothing was omitted silently.", code="blocked_evidence", status=422, details={"slide_index": slide_index, "template_key": template_key, "status": ev.get("status")})
            bd = ev.get("body_data") or {}
            chart_type = _evidence_chart_type(slide, template_key, ev)
            if chart_type in ("quiz_reveal", "clue_reveal") or kind in ("quiz", "reveal"):
                chart_evidences.append(ev)
                first_chart_evidence = first_chart_evidence or ev
                chart_data = bd.get("chart_data") or {}
                answer_text = _strip_html(chart_data.get("answer"))
                is_reveal = kind == "reveal" or (bool(chart_data.get("reveal")) and kind != "quiz")
                # Pair each quiz scene with its separate reveal. M5 stores mutual
                # pair_id references (quiz.pair_id = reveal.id and vice versa), so
                # canonicalise the unordered pair id; fall back to adjacent slides.
                slide_id_text = str(slide.get("id") or "")
                pair_ref = str(slide.get("pair_id") or "")
                if slide_id_text and pair_ref:
                    pair_key = "pair-" + min(slide_id_text, pair_ref)
                elif kind == "quiz":
                    pair_key = f"pair-{slide_index}"
                else:
                    pair_key = f"pair-{slide_index - 1}"
                if is_reveal and not answer_text:
                    answer_text = _strip_html(slide.get("answer"))
                if is_reveal and not answer_text:
                    raise ConversionError(f"Quiz/reveal slide {slide_index} has no answer text in its frozen evidence.", code="insufficient_evidence", status=422)
                base_stage = {"kind": chart_type, "left": chart_data.get("left") or {}, "right": chart_data.get("right") or {}, "clues": chart_data.get("clues") or [], "answer_text": answer_text}
                if is_reveal:
                    stage = {"type": "reveal", "data": {k: v for k, v in base_stage.items()}}
                    default_headline = "The Reveal"
                    kicker = _kicker_from(slide, design, series, f"slide {slide_index}")
                    headline = slide_headline_raw or default_headline
                    subhead = slide_subtitle_raw or ""
                    if not subhead:
                        subhead = "The answer is revealed after the question scene."
                    copy_data, notes = _make_copy(kicker, headline, subhead, "", "", ev, bundle, _one_line(merged_design.get("annotation") or merged_design.get("footer_note") or ""), f"slide {slide_index}")
                    if _dedupe_key(copy_data["subhead"]):
                        used_subheads.add(_dedupe_key(copy_data["subhead"]))
                    scenes.append({
                        "key": next_key("reveal"), "label": "Reveal · Answer", "kind": "data", "source_slide_index": slide_index, "source_slide_kind": kind,
                        "source_ref": f"Slide {slide_index} · separate reveal", "source_template_key": template_key, "locked": locked, "copy": copy_data,
                        "manual_fields": (["headline"] if slide_headline_custom else []) + (["subhead"] if slide_subtitle_custom and slide_subtitle_raw else []),
                        "stage": stage, "summary": f"Answer: {answer_text[:120]}", "min_seconds": 4.6 + (0.35 * len(chart_data.get("clues") or []) if chart_type == "clue_reveal" else 0.0),
                        "weight": 1.0, "pair_key": pair_key, "warnings": notes,
                    })
                else:
                    # Answer/answer_text/identities are intentionally absent from quiz scene stage data and copy.
                    stage = {"type": "quiz", "data": {k: v for k, v in base_stage.items() if k != "answer_text"}}
                    kicker = _kicker_from(slide, design, series, f"slide {slide_index}")
                    headline = slide_headline_raw or "Guess the Team: Three Clues"
                    if not slide_headline_custom and _dedupe_key(headline) in used_titles:
                        headline = _unique_title(_one_line(ev.get("template_name") or "Quiz"), "Quiz", used_titles)
                    else:
                        used_titles.add(_dedupe_key(headline))
                    subhead = slide_subtitle_raw or "Read the clues. The answer comes next."
                    if not slide_subtitle_custom and _dedupe_key(subhead) in used_subheads:
                        subhead = "Read the clues. The answer comes next."
                    copy_data, notes = _make_copy(kicker, headline, subhead, "", "", ev, bundle, _one_line(merged_design.get("annotation") or merged_design.get("footer_note") or ""), f"slide {slide_index}")
                    if _dedupe_key(copy_data["subhead"]):
                        used_subheads.add(_dedupe_key(copy_data["subhead"]))
                    # Guard: never let the answer leak into quiz copy fields.
                    copy_blob = _dedupe_key(" ".join(copy_data.values()))
                    if answer_text and _dedupe_key(answer_text) and _dedupe_key(answer_text) in copy_blob:
                        raise ConversionError(f"Quiz slide {slide_index} copy contains the hidden answer; edit the quiz copy in the source so the answer only appears on the separate reveal slide.", code="quiz_leak", status=422)
                    scenes.append({
                        "key": next_key("quiz"), "label": "Quiz · Clues" if chart_type == "clue_reveal" else "Quiz · Compare", "kind": "data",
                        "source_slide_index": slide_index, "source_slide_kind": kind, "source_ref": f"Slide {slide_index} · quiz (answer hidden until separate reveal)",
                        "source_template_key": template_key, "locked": locked, "copy": copy_data,
                        "manual_fields": (["headline"] if slide_headline_custom else []) + (["subhead"] if slide_subtitle_custom and slide_subtitle_raw else []),
                        "stage": stage, "summary": "Clues only — answer is revealed in a separate later scene", "min_seconds": 6.8 if chart_type == "clue_reveal" else 6.2, "weight": 1.15, "pair_key": pair_key, "warnings": notes,
                    })
                continue
            chart_evidences.append(ev)
            first_chart_evidence = first_chart_evidence or ev
            chart_data = bd.get("chart_data") or {}
            ctx = f"slide {slide_index} ({chart_type} · {template_key or 'template'})"
            if template_key in SUPPORTED_M3_TEMPLATES and chart_type in ("team_matchup", "positional_matchup", "recent_form"):
                parts = [_m3_stage(template_key, bd, ev, bundle)]
            elif template_key in ("pace_vs_ppp", "usage_vs_ts", "three_point_snipers"):
                synthetic, chart_type = _m3_scatter_chart(template_key, bd)
                chart_data = synthetic
                parts = [_scatter_stage_from_chart(synthetic, ev, ctx)]
            else:
                parts = _chart_parts(chart_type, chart_data, ev, template_key, ctx)
            first_part_stage = first_part_stage or parts[0]["stage"]
            # Headline resolution: manual preserved; generated duplicate of cover replaced with chart/template label.
            if slide_headline_custom and slide_headline_raw:
                base_title = slide_headline_raw
                manual_title = True
                # Manual headlines are preserved even if they equal the cover; keep verbatim.
                if _dedupe_key(base_title) not in used_titles:
                    used_titles.add(_dedupe_key(base_title))
            else:
                manual_title = False
                candidate = slide_headline_raw or _one_line(ev.get("headline") or "")
                template_label = _one_line(ev.get("template_name") or ev.get("chart_name") or "")
                if not candidate or _dedupe_key(candidate) == cover_headline_used or _dedupe_key(candidate) in used_titles:
                    candidate = template_label or f"{_one_line(ev.get('chart_name') or 'The evidence')}"
                if _dedupe_key(candidate) in used_titles:
                    candidate = _unique_title(candidate, template_label or "The evidence", used_titles)
                else:
                    used_titles.add(_dedupe_key(candidate))
                base_title = candidate
            base_sub = slide_subtitle_raw or _chart_context_subhead(ev, chart_type, chart_data, template_key)
            if not slide_subtitle_custom and _dedupe_key(base_sub) in used_subheads:
                base_sub = _chart_context_subhead(ev, chart_type, chart_data, template_key)
            if _dedupe_key(base_sub):
                used_subheads.add(_dedupe_key(base_sub))
            kicker_base = _kicker_from(slide, design, series, f"slide {slide_index}")
            annotation = _one_line(merged_design.get("annotation") or merged_design.get("footer_note") or "")
            for pi, part in enumerate(parts, start=1):
                head = base_title
                sub = base_sub
                kicker = kicker_base
                if len(parts) > 1:
                    marker = f"{part['part']}/{part['total_parts']}"
                    # Keep manual headline unchanged; add part info to kicker or subtitle.
                    cand_k = f"{kicker} · {marker}" if kicker else marker
                    if len(cand_k) <= COPY_LIMITS["kicker"]:
                        kicker = cand_k
                    else:
                        cand_s = f"Part {marker} — {sub}"
                        if len(cand_s) <= COPY_LIMITS["subhead"]:
                            sub = cand_s
                        else:
                            raise ConversionError(f"Split slide {slide_index} part {marker} cannot fit the part marker with its headline/subtitle in the scene copy limits without truncation. Shorten the slide copy or annotation before converting.", code="copy_too_long", details={"slide": slide_index, "part": marker})
                # Ensure split part headline remains unique/short; only add part suffix for non-manual? Use same manual headline for all parts is okay because part marker in kicker/subhead differentiates; no need to alter headline.
                copy_data, notes = _make_copy(kicker, head, sub, "", "", ev, bundle, annotation, f"slide {slide_index}")
                # For split charts preserve manual headline; copy limit may wrap long manual headline—restore exact if it fits? _make_copy handles wrap preserving full text.
                if manual_title and slide_headline_custom and copy_data["headline"] != slide_headline_raw and len(slide_headline_raw) <= COPY_LIMITS["headline"]:
                    copy_data["headline"] = slide_headline_raw
                if part.get("total_parts", 1) > 1 and part.get("part_label"):
                    fm = f"{copy_data['footer_meta']} · {part['part_label']}"
                    if len(fm) <= COPY_LIMITS["footer_meta"]:
                        copy_data["footer_meta"] = fm
                    else:
                        sub2 = f"{copy_data['subhead']} · {part['part_label']}"
                        if len(sub2) <= COPY_LIMITS["subhead"]:
                            copy_data["subhead"] = sub2
                        else:
                            raise ConversionError(f"Slide {slide_index} split part context cannot fit the 170-character footer or 190-character subtitle limit without truncation ({part['part_label']}). Shorten source metadata before converting.", code="copy_too_long", details={"slide": slide_index, "field": "footer_meta"})
                label_short = _one_line(base_title)[:34]
                if len(parts) > 1:
                    label_short = f"{label_short} · {part['part']}/{part['total_parts']}"
                scenes.append({
                    "key": next_key("data"), "label": label_short[:52], "kind": "data", "source_slide_index": slide_index, "source_slide_kind": kind,
                    "source_ref": f"Slide {slide_index} · {template_key or chart_type}" + (f" ({part['part']}/{part['total_parts']})" if len(parts) > 1 else ""),
                    "source_template_key": template_key, "locked": locked, "copy": copy_data,
                    "manual_fields": (["headline"] if manual_title and copy_data["headline"] == slide_headline_raw else []) + (["subhead"] if slide_subtitle_custom and slide_subtitle_raw and copy_data["subhead"] == slide_subtitle_raw else []),
                    "stage": part["stage"], "summary": (part.get("context") or base_sub)[:150],
                    "min_seconds": part["min_seconds"], "weight": part.get("weight", 1.2), "warnings": notes,
                })
            continue
        if kind in TEXT_SLIDE_KINDS:
            # highlight / takeaway / custom text slides -> native list scenes with duplicate copy removed
            items: list = []
            raw_bullets = slide.get("bullets") or []
            raw_stats = slide.get("stats") or []
            raw_paragraphs = slide.get("paragraphs") or []
            raw_items = slide.get("items") or []
            if raw_bullets:
                items = [str(b).strip() for b in raw_bullets if str(b).strip()]
            elif raw_stats:
                items = [{"mark": "STAT", "title": str(st.get("value") or ""), "detail": str(st.get("label") or "")} if isinstance(st, dict) else str(st) for st in raw_stats]
            elif raw_paragraphs:
                items = [str(p).strip() for p in raw_paragraphs if str(p).strip()]
            elif raw_items:
                items = [it for it in raw_items if it]
            unique_items = []
            dup_count = 0
            for it in items:
                key_text = _dedupe_key(it.get("title", "") + " " + it.get("detail", "")) if isinstance(it, dict) else _dedupe_key(it)
                if not key_text or key_text in seen_items:
                    dup_count += 1
                    continue
                seen_items.add(key_text)
                unique_items.append(it)
            if not unique_items:
                if items:
                    removed_duplicates.append({"slide_index": slide_index, "slide_kind": kind, "reason": "All items repeated copy already shown in an earlier scene", "removed_count": dup_count or len(items)})
                continue
            if dup_count:
                removed_duplicates.append({"slide_index": slide_index, "slide_kind": kind, "reason": "Removed repeated bullet/stat copy already shown earlier", "removed_count": dup_count})
            ev = first_chart_evidence or {}
            if not ev:
                for s in slides:
                    if isinstance(s.get("evidence"), dict) and s.get("evidence"):
                        ev = s.get("evidence")
                        break
            ev = ev or {}
            raw_title = slide_headline_raw
            if raw_title and raw_title.lower().strip(". ") not in GENERIC_TEXT_HEADLINES and slide_headline_custom:
                title = raw_title
                manual_title = True
                if _dedupe_key(title) in used_titles:
                    title = _unique_title(title, f"{title} · detail", used_titles, manual=True)
                else:
                    used_titles.add(_dedupe_key(title))
            else:
                manual_title = False
                fallback = "Key numbers" if kind == "highlight" else ("The bottom line" if kind == "takeaway" else "Context")
                title = _unique_title(raw_title if raw_title and raw_title.lower().strip(". ") not in GENERIC_TEXT_HEADLINES else fallback, fallback, used_titles)
            sub = slide_subtitle_raw
            kicker = _kicker_from(slide, design, series, f"slide {slide_index}")
            # chunk items so lists stay readable; preserve all unique items
            chunks: list[list] = []
            cur: list = []
            cur_chars = 0
            for it in unique_items:
                chars = len(it.get("title", "") + it.get("detail", "")) if isinstance(it, dict) else len(str(it))
                if cur and (len(cur) >= 3 or cur_chars + chars > 260):
                    chunks.append(cur)
                    cur, cur_chars = [], 0
                cur.append(it)
                cur_chars += chars
            if cur:
                chunks.append(cur)
            for ci, chunk in enumerate(chunks, start=1):
                head = title if len(chunks) == 1 or ci == 1 else f"{title} · part {ci}"
                k = kicker
                if len(chunks) > 1:
                    marker = f"{ci}/{len(chunks)}"
                    cand = f"{k} · {marker}" if k else marker
                    if len(cand) <= COPY_LIMITS["kicker"]:
                        k = cand
                copy_sub = sub if ci == 1 else ""
                copy_data, notes = _make_copy(k, head, copy_sub, "", "", ev, bundle, _one_line(merged_design.get("annotation") or merged_design.get("footer_note") or ""), f"slide {slide_index}")
                summary = " · ".join(str(it)[:60] if not isinstance(it, dict) else f"{it.get('title', '')} {it.get('detail', '')}".strip()[:70] for it in chunk)
                scenes.append({
                    "key": next_key("text"), "label": (title[:36] + (f" · {ci}/{len(chunks)}" if len(chunks) > 1 else "")), "kind": "text",
                    "source_slide_index": slide_index, "source_slide_kind": kind, "source_ref": f"Slide {slide_index} · {kind}", "source_template_key": "", "locked": locked,
                    "copy": copy_data, "manual_fields": (["headline"] if manual_title and copy_data["headline"] == raw_title else []) + (["subhead"] if slide_subtitle_custom and copy_sub else []),
                    "stage": {"type": "text_list", "data": {"items": chunk}}, "summary": summary[:150],
                    "min_seconds": 3.4 + 0.62 * len(chunk) + sum(len(str(it.get("title", "") + it.get("detail", ""))) if isinstance(it, dict) else len(str(it)) for it in chunk) / 260.0,
                    "weight": 0.9, "warnings": notes,
                })
            continue
        raise ConversionError(f"Slide {slide_index} has unsupported slide kind “{kind}”. Supported slide kinds: {', '.join(sorted(CHART_SLIDE_KINDS | TEXT_SLIDE_KINDS))}.", code="unsupported_source", status=422)
    # Ensure opening hook exists (carousel without cover) and closing scene exists.
    if not scenes:
        raise ConversionError(f"Carousel project #{project.id} produced no convertible scenes.", code="empty_source", status=422)
    if not has_hook:
        ev = first_chart_evidence or {}
        tiles = _tiles_from_stage(first_part_stage) if first_part_stage else []
        headline = _one_line(state.get("headline") or ev.get("headline") or project.name or "Catch & Stats")
        subhead = state_subtitle_raw or _one_line(ev.get("subtitle") or "")
        copy_data, notes = _make_copy(_kicker_from({}, design, series, "project"), headline, subhead, "", "", ev, bundle, _one_line(design.get("annotation") or ""), "project")
        if missing_by_slide.get(1):
            for miss in missing_by_slide.get(1, []):
                miss["fallback_mark"] = project_fallback_mark
            tiles = tiles[:3] + [_fallback_tile(missing_by_slide.get(1, []), project_fallback_mark)]
        if missing:
            for miss in missing:
                if not miss.get("slide_index"):
                    miss["fallback_mark"] = project_fallback_mark
            project_missing = [m for m in missing if not m.get("slide_index")]
            if project_missing:
                tiles = tiles[:3] + [_fallback_tile(project_missing, project_fallback_mark)]
        hook_scene = {
            "key": "sc-00-hook", "label": "Opening", "kind": "hook", "source_slide_index": 0, "source_slide_kind": "generated",
            "source_ref": "Carousel opening (generated from project headline)", "source_template_key": "", "locked": False, "copy": copy_data,
            "manual_fields": [], "stage": {"type": "hook", "data": {}}, "tiles": tiles, "summary": (copy_data["subhead"] or headline)[:150],
            "min_seconds": 3.6 + 0.12 * min(4, len(tiles)), "weight": 1.0, "warnings": notes,
        }
        scenes.insert(0, hook_scene)
        # Re-key scenes sequentially after inserting the opening.
        for idx, sc in enumerate(scenes, start=1):
            suffix = sc["key"].split("-", 2)[-1] if sc["key"].count("-") >= 2 else sc["key"]
            sc["key"] = f"sc-{idx:02d}-{suffix}"
    else:
        # Project-level missing imagery (no slide index) attaches to hook tiles.
        hook = next((s for s in scenes if s["kind"] == "hook"), None)
        # If the cover repeated later evidence and had its items removed, use the
        # native first-chart stage highlights as a non-repetitive visual hook.
        if hook is not None and not hook.get("tiles") and first_part_stage is not None:
            stage_tiles = _tiles_from_stage(first_part_stage)[:4]
            if stage_tiles:
                hook["tiles"] = stage_tiles
        project_missing = [m for m in missing if not m.get("slide_index")]
        if hook is not None and project_missing:
            for miss in project_missing:
                miss["fallback_mark"] = project_fallback_mark
            hook["tiles"] = list(hook.get("tiles") or [])[:3] + [_fallback_tile(project_missing, project_fallback_mark)]
    if not has_close:
        ev = first_chart_evidence or {}
        findings = [str(f).strip() for f in ev.get("findings") or [] if str(f).strip()]
        takeaway = next((f for f in findings if len(f) <= COPY_LIMITS["takeaway"] and _dedupe_key(f) not in seen_facts), "")
        if not takeaway:
            takeaway = next((f for f in findings if len(f) <= COPY_LIMITS["takeaway"]), "")
        if not takeaway:
            cand = _one_line(ev.get("subtitle") or state_subtitle_raw or "")
            if len(cand) <= COPY_LIMITS["takeaway"]:
                takeaway = cand
        if not takeaway:
            raise ConversionError(f"Carousel project #{project.id} has no closing slide or concise evidence finding that fits the 210-character takeaway. Add a closing slide with takeaway copy or shorten the source finding before converting.", code="copy_too_long", details={"field": "takeaway"})
        title = _unique_title("The bottom line", "The bottom line", used_titles)
        headline = _one_line(state.get("headline") or "The bottom line") if len(_one_line(state.get("headline") or "")) <= COPY_LIMITS["headline"] else "The bottom line"
        subhead = (state_subtitle_raw or _one_line(ev.get("subtitle") or ""))[:COPY_LIMITS["subhead"]]
        question = _closing_question(ev, series, _evidence_chart_type({}, str(ev.get("template_key") or ""), ev) if False else str((ev.get("body_data") or {}).get("chart_type") or ""))
        close_copy, notes = _make_copy(_kicker_from({}, design, series, "closing"), title, subhead, takeaway, question, ev, bundle, _one_line(design.get("annotation") or ""), "closing")
        scenes.append({
            "key": f"sc-{len(scenes)+1:02d}-close", "label": "Takeaway & Question", "kind": "close", "source_slide_index": 0, "source_slide_kind": "generated",
            "source_ref": "Carousel closing (generated from the story evidence)", "source_template_key": "", "locked": False, "copy": close_copy,
            "manual_fields": [], "stage": {"type": "close", "data": {}}, "tiles": [], "summary": takeaway[:150],
            "min_seconds": 4.2 + min(0.5, len(takeaway) / 400.0), "weight": 1.0, "warnings": notes,
        })
    return scenes


# ---------------------------------------------------------------------------
# Duration fitting, styles and scene assembly
# ---------------------------------------------------------------------------

def _style_for_scene(style_key: str, kind: str, index: int, data_scene: bool) -> dict:
    if style_key == "punchy":
        return {
            "timing": {"text_delay": 0.0, "visual_delay": 0.05 if data_scene else 0.12, "speed": 1.35, "easing": "ease-out-quint", "animation": "together"},
            "transition": "cut" if index == 0 else "slide-left", "transition_duration": 0.0 if index == 0 else 0.25,
            "exit": "fade", "exit_duration": 0.2,
        }
    if style_key == "cinematic":
        return {
            "timing": {"text_delay": 0.10 if kind != "hook" else 0.05, "visual_delay": 0.30 if data_scene else 0.25, "speed": 0.8, "easing": "ease-in-out-cubic", "animation": "stagger"},
            "transition": "cut" if index == 0 else "fade", "transition_duration": 0.0 if index == 0 else 0.5,
            "exit": "fade", "exit_duration": 0.35,
        }
    return {
        "timing": {"text_delay": 0.0, "visual_delay": 0.15 if data_scene else 0.25, "speed": 1.0, "easing": "ease-out-cubic", "animation": "stagger"},
        "transition": "cut" if index == 0 else ("slide-up" if kind == "close" else "fade"), "transition_duration": 0.0 if index == 0 else 0.35,
        "exit": "fade", "exit_duration": 0.25,
    }


def _allocate_frames(min_seconds_list: list[float], weights: list[float], target_frames: int) -> tuple[list[int] | None, str | None]:
    n = len(min_seconds_list)
    min_frames = [max(MIN_SCENE_FRAMES, int(math.ceil(ms * FPS - 1e-9))) for ms in min_seconds_list]
    if n == 0:
        return None, "No scenes are selected. Select at least one scene to convert."
    if sum(min_frames) > target_frames:
        return None, "minimum_exceeds_preset"
    if target_frames > MAX_SCENE_FRAMES * n:
        return None, "max_scene_duration"
    frames = list(min_frames)
    remaining = target_frames - sum(frames)
    guard = 0
    while remaining > 0 and guard < 20:
        guard += 1
        eligible = [i for i in range(n) if frames[i] < MAX_SCENE_FRAMES]
        if not eligible:
            break
        total_w = sum(max(0.01, weights[i]) for i in eligible)
        grants = {i: remaining * max(0.01, weights[i]) / total_w for i in eligible}
        added = 0
        for i in eligible:
            room = min(MAX_SCENE_FRAMES - frames[i], int(math.floor(grants[i])))
            if room > 0:
                frames[i] += room
                added += room
        remaining = target_frames - sum(frames)
        if remaining <= 0:
            break
        order = sorted(eligible, key=lambda i: (-(grants[i] - math.floor(grants[i])), -weights[i], i))
        for i in order:
            if remaining <= 0:
                break
            if frames[i] < MAX_SCENE_FRAMES:
                frames[i] += 1
                remaining -= 1
        remaining = target_frames - sum(frames)
        if added == 0 and remaining > 0:
            # all eligible capped or no progress
            if not any(frames[i] < MAX_SCENE_FRAMES for i in range(n)):
                break
    if sum(frames) != target_frames:
        return None, "max_scene_duration"
    return frames, None


def _normalise_scene_shell(base: dict, duration_frames: int, series: str, style_key: str, index: int, source_design: dict) -> dict:
    is_data = base["kind"] == "data"
    sty = _style_for_scene(style_key, base["kind"], index, is_data)
    style = m9_studio_scenes._theme_style(series, base["kind"])
    if isinstance(source_design, dict) and source_design.get("branding") == "none":
        style["logo_enabled"] = False
    return {
        "id": base["key"],
        "kind": base["kind"],
        "label": base["label"],
        "duration": round(duration_frames / FPS, 6),
        "locked": bool(base.get("locked")),
        "copy": copy.deepcopy(base["copy"]),
        "manual_fields": list(base.get("manual_fields") or []),
        "timing": sty["timing"],
        "transition": sty["transition"],
        "transition_duration": sty["transition_duration"],
        "exit": sty["exit"],
        "exit_duration": sty["exit_duration"],
        "style": style,
        "source_key": base["key"],
    }


def _compile_conversion(project_id: int, revision_id: int | None, preset_key: str, style_key: str, included_keys: list[str] | None, headline_overrides: dict | None, *, enforce_fit: bool = False) -> dict:
    preset_key = str(preset_key if preset_key is not None else "30")
    style_key = str(style_key if style_key is not None else "editorial")
    preset = next((p for p in PRESETS if p["key"] == preset_key), None)
    if not preset:
        raise ConversionError(f"Unknown duration preset “{preset_key}”. Choose one of: {', '.join(p['key'] + 's' for p in PRESETS)}.", code="invalid_preset", status=422)
    style_def = next((s for s in STYLES if s["key"] == style_key), None)
    if style_def is None:
        raise ConversionError(f"Unknown animation style “{style_key}”. Choose one of: {', '.join(s['key'] for s in STYLES)}.", code="invalid_style", status=422)
    if included_keys is not None and not isinstance(included_keys, list):
        raise ConversionError("included_keys must be an array of scene keys.", code="invalid_config", status=422)
    if headline_overrides is not None and not isinstance(headline_overrides, dict):
        raise ConversionError("headline_overrides must be an object mapping scene keys to text.", code="invalid_config", status=422)
    source = _load_source(project_id, revision_id)
    missing = _collect_missing_imagery(source["state"])
    removed_duplicates: list[dict] = []
    warnings: list[str] = []
    if source["snapshot_stale"]:
        warnings.append(f"Source is pinned to snapshot #{source['frozen_snapshot_id']} ({(source['snapshot_meta'] or {}).get('data_date', 'date TBC')}); current snapshot is #{source['current_snapshot_id']}. Conversion uses the source project's frozen evidence and never refreshes or mutates it.")
    if not source["revision_matched"] and source["revision_id"]:
        warnings.append(f"The saved project state differs from its latest revision #{source['revision_id']}; conversion identifies both the saved state fingerprint and that revision.")
    if missing:
        warnings.append(f"{len(missing)} referenced source image(s) are unavailable locally. Readable text fallback marks are used; no broken image or invented photo is added.")
    base_scenes = _compile_carousel(source, removed_duplicates, missing) if source["state"].get("kind") == "carousel" else _compile_single(source, removed_duplicates, missing)
    if not base_scenes:
        raise ConversionError("The source produced no convertible scenes.", code="empty_source", status=422)
    all_keys = [s["key"] for s in base_scenes]
    # Validate explicit scene selection
    if included_keys is None:
        selected_keys = list(all_keys)
    else:
        selected_keys = []
        unknown = [k for k in included_keys if k not in all_keys]
        if unknown:
            raise ConversionError(f"Unknown scene key(s) in scene selection: {', '.join(map(str, unknown[:5]))}. Valid keys: {', '.join(all_keys)}.", code="invalid_scene_selection", status=422)
        for k in included_keys:
            if k not in selected_keys:
                selected_keys.append(k)
        selected_set = set(selected_keys)
        # preserve source order
        selected_keys = [k for k in all_keys if k in selected_set]
    # Quiz/reveal scene pair integrity
    pair_map: dict[str, list[str]] = {}
    for sc in base_scenes:
        if sc.get("pair_key"):
            pair_map.setdefault(sc["pair_key"], []).append(sc["key"])
    selection_problem = None
    locked_keys = [sc["key"] for sc in base_scenes if sc.get("locked")]
    missing_locked = [k for k in locked_keys if k not in selected_keys]
    if missing_locked:
        selection_problem = f"Locked source content must stay in the video ({', '.join(missing_locked)}). Locked scenes cannot be deselected; unlock them in the source project first if they should be excluded."
    for pk, keys in pair_map.items():
        chosen = [k for k in keys if k in selected_keys]
        if chosen and len(chosen) != len(keys):
            # Do not override a more fundamental locked-scene reason.
            if selection_problem is None:
                selection_problem = f"Quiz and reveal scenes must be selected together ({' + '.join(keys)}) so the answer is only shown after the separate reveal."
            break
    if not selected_keys:
        selection_problem = "Select at least one scene to convert."
    # Headline overrides (validate keys & lengths)
    overrides_clean: dict[str, str] = {}
    if headline_overrides:
        for k, v in headline_overrides.items():
            if k not in all_keys:
                raise ConversionError(f"Headline override refers to unknown scene key “{k}”.", code="invalid_config", status=422)
            if not isinstance(v, str):
                raise ConversionError(f"Headline override for scene “{k}” must be text.", code="invalid_config", status=422)
            if len(_one_line(v)) > COPY_LIMITS["headline"]:
                raise ConversionError(f"Headline override for scene “{k}” is {len(_one_line(v))} characters; the video headline limit is {COPY_LIMITS['headline']}. Shorten the headline.", code="copy_too_long", status=422, details={"scene_key": k, "field": "headline", "limit": COPY_LIMITS["headline"]})
            if _one_line(v):
                overrides_clean[k] = _one_line(v)
    selected_base = []
    for sc in base_scenes:
        if sc["key"] not in selected_keys:
            continue
        sc2 = copy.deepcopy(sc)
        if sc["key"] in overrides_clean:
            new_head = overrides_clean[sc["key"]]
            sc2["copy"]["headline"] = new_head
            mf = list(sc2.get("manual_fields") or [])
            if "headline" not in mf:
                mf.append("headline")
            sc2["manual_fields"] = mf
            sc2["warnings"] = list(sc2.get("warnings") or []) + ["Storyboard headline override applied before creation."]
            # validate copy limits again (headline override validated; other fields already valid)
            _validate_copy(sc2["copy"], sc2["label"])
        # If any copy field is too long after prior operations, fail now (never truncate silently).
        _validate_copy(sc2["copy"], sc2["label"])
        selected_base.append(sc2)
    min_seconds_list = [float(s["min_seconds"]) for s in selected_base]
    weights = [float(s.get("weight", 1.0)) for s in selected_base]
    target_frames = int(preset["seconds"]) * FPS
    required_frames = sum(max(MIN_SCENE_FRAMES, int(math.ceil(ms * FPS - 1e-9))) for ms in min_seconds_list)
    allocated_frames, alloc_err = _allocate_frames(min_seconds_list, weights, target_frames) if selected_keys else (None, "no_scenes")
    fits = alloc_err is None and selection_problem is None
    suggested_presets = []
    if not fits:
        for p in PRESETS:
            tf = int(p["seconds"]) * FPS
            if sum(max(MIN_SCENE_FRAMES, int(math.ceil(ms * FPS - 1e-9))) for ms in min_seconds_list) <= tf <= MAX_SCENE_FRAMES * len(selected_base):
                suggested_presets.append(p["key"])
    fit = {
        "fits": bool(fits),
        "preset": preset["key"],
        "preset_label": preset["label"],
        "target_seconds": preset["seconds"],
        "target_frames": target_frames,
        "required_seconds": round(required_frames / FPS, 2),
        "required_frames": required_frames,
        "scene_count": len(selected_base),
        "suggested_presets": suggested_presets,
        "reason_code": None,
        "message": "",
    }
    if not fits:
        if selection_problem:
            fit["reason_code"] = "quiz_pair" if "Quiz and reveal" in selection_problem else ("locked_scene" if "Locked source content" in selection_problem else "no_scenes")
            fit["message"] = selection_problem
        elif alloc_err == "minimum_exceeds_preset":
            excess = required_frames - target_frames
            fit["reason_code"] = "minimum_exceeds_preset"
            fit["excess_seconds"] = round(excess / FPS, 2)
            names = ", ".join(s["label"] for s in selected_base)
            sugg = ", ".join(f"{p['label']} ({p['seconds']}s)" for p in PRESETS if p["key"] in suggested_presets)
            msg = (
                f"{preset['label']} cannot fit the essential content for this source: the {len(selected_base)} selected scene(s) need at least "
                f"{required_frames / FPS:.1f}s at readable speed, but the preset is {preset['seconds']}.0s (over by {excess / FPS:.1f}s). "
            )
            if sugg:
                msg += f"Choose a longer preset that fits: {sugg}. "
            else:
                msg += "No preset up to 60s fits all selected scenes. "
            msg += "Or explicitly deselect scenes in the storyboard to fit this preset; nothing was omitted or truncated automatically."
            fit["message"] = msg
            fit["suggested_presets"] = suggested_presets
        elif alloc_err == "max_scene_duration":
            fit["reason_code"] = "max_scene_duration"
            fit["message"] = f"{preset['label']} needs at least {math.ceil(target_frames / MAX_SCENE_FRAMES)} included scenes because a single scene is capped at 20s. Select more scenes or choose a shorter preset."
        else:
            fit["reason_code"] = alloc_err or "no_scenes"
            fit["message"] = "The selected scenes cannot be fitted into this preset without violating the 2–20s per-scene readability limits."
    # Storyboard summaries (no HTML/answer leaks in quiz scene)
    scene_summaries = []
    cumulative = 0
    for i, sc in enumerate(selected_base):
        frames = allocated_frames[i] if (fits and allocated_frames) else max(MIN_SCENE_FRAMES, int(math.ceil(float(sc["min_seconds"]) * FPS - 1e-9)))
        duration = frames / FPS
        scene_summaries.append({
            "key": sc["key"], "label": sc["label"], "kind": sc["kind"], "source_slide_index": sc.get("source_slide_index"),
            "source_slide_kind": sc.get("source_slide_kind"), "source_ref": sc.get("source_ref"), "source_template_key": sc.get("source_template_key"),
            "locked": bool(sc.get("locked")), "included": True, "pair_key": sc.get("pair_key") or "",
            "headline": sc["copy"]["headline"], "kicker": sc["copy"]["kicker"], "subhead": sc["copy"]["subhead"],
            "takeaway": sc["copy"]["takeaway"], "question": sc["copy"]["question"],
            "summary": sc.get("summary") or sc["copy"]["subhead"] or sc["copy"]["headline"],
            "duration": round(duration, 3), "frames": frames, "start_frame": cumulative, "end_frame": cumulative + frames,
            "required_seconds": round(max(MIN_SCENE_FRAMES, int(math.ceil(float(sc["min_seconds"]) * FPS - 1e-9))) / FPS, 2),
            "source_stage_type": ((sc.get("stage") or {}).get("type") or ""),
            "tiles": copy.deepcopy(sc.get("tiles") or []), "warnings": list(sc.get("warnings") or []),
        })
        cumulative += frames
    fit["allocated_seconds"] = round(cumulative / FPS, 2) if fits else None
    fit["allocated_frames"] = cumulative if fits else None
    fit["exact_total_frames"] = bool(fits and cumulative == target_frames)
    # Full storyboard list (selected + explicitly deselected scenes) so the
    # conversion UI can re-check a scene without losing its source metadata.
    selected_map = {sc["key"]: (sc, allocated_frames[i] if (fits and allocated_frames) else None) for i, sc in enumerate(selected_base)}
    all_scene_summaries = []
    for sc in base_scenes:
        if sc["key"] in selected_map:
            sel_summary = next((s for s in scene_summaries if s["key"] == sc["key"]), None)
            if sel_summary is not None:
                all_scene_summaries.append(sel_summary)
                continue
        req_frames = max(MIN_SCENE_FRAMES, int(math.ceil(float(sc["min_seconds"]) * FPS - 1e-9)))
        override_head = overrides_clean.get(sc["key"])
        all_scene_summaries.append({
            "key": sc["key"], "label": sc["label"], "kind": sc["kind"], "source_slide_index": sc.get("source_slide_index"),
            "source_slide_kind": sc.get("source_slide_kind"), "source_ref": sc.get("source_ref"), "source_template_key": sc.get("source_template_key"),
            "locked": bool(sc.get("locked")), "included": False, "pair_key": sc.get("pair_key") or "",
            "headline": override_head or sc["copy"]["headline"], "kicker": sc["copy"]["kicker"], "subhead": sc["copy"]["subhead"],
            "takeaway": sc["copy"]["takeaway"], "question": sc["copy"]["question"],
            "summary": sc.get("summary") or sc["copy"]["subhead"] or sc["copy"]["headline"],
            "duration": round(req_frames / FPS, 3), "frames": req_frames, "start_frame": None, "end_frame": None,
            "required_seconds": round(req_frames / FPS, 2),
            "source_stage_type": ((sc.get("stage") or {}).get("type") or ""),
            "tiles": copy.deepcopy(sc.get("tiles") or []), "warnings": list(sc.get("warnings") or []),
        })
    # Idempotency key (same saved source revision/state, preset, style, selected scenes and headline overrides => same composition)
    key_payload = {
        "conversion_version": CONVERSION_VERSION,
        "source_project_id": source["project"].id,
        "source_revision_id": source["revision_id"],
        "source_state_hash": source["state_hash"],
        "snapshot_id": source["frozen_snapshot_id"],
        "preset": preset["key"], "style": style_key,
        "included_keys": selected_keys, "headline_overrides": overrides_clean,
    }
    idem_key = hashlib.sha256(json.dumps(key_payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()
    existing = VideoComposition.objects.filter(conversion_key=idem_key, template_key=CONVERT_TEMPLATE_KEY).first()
    result = {
        "source": source,
        "preset": preset, "style": style_def, "included_keys": selected_keys, "all_keys": all_keys,
        "base_scene_count": len(base_scenes), "removed_duplicates": removed_duplicates, "missing_imagery": missing,
        "warnings": warnings, "fit": fit, "scene_summaries": scene_summaries, "all_scene_summaries": all_scene_summaries,
        "headline_overrides": overrides_clean, "idempotency_key": idem_key, "existing": existing,
        "selected_base": selected_base, "allocated_frames": allocated_frames, "fits": fits,
        "dataset_stage_data": {}, "scenes": None, "html": None, "meta": None,
    }
    if fits:
        raw_scenes = [_normalise_scene_shell(sc, allocated_frames[i], source["state"].get("series") or source["project"].series or "wednesday", style_key, i, source["state"].get("design") or {}) for i, sc in enumerate(selected_base)]
        try:
            scenes = m9_studio_scenes.normalize_scenes(raw_scenes, CONVERT_TEMPLATE_KEY, series=source["state"].get("series") or source["project"].series or "wednesday")
        except m9_studio_data.StudioConfigError as exc:
            raise ConversionError(f"Converted storyboard configuration is invalid: {exc}", code=getattr(exc, "code", "invalid_config"), status=422, details={"field": getattr(exc, "field", "")}) from exc
        dataset_stage_data = {}
        for sc in selected_base:
            dataset_stage_data[sc["key"]] = {
                "type": (sc.get("stage") or {}).get("type") or "plain",
                "data": copy.deepcopy((sc.get("stage") or {}).get("data") or {}),
                "tiles": copy.deepcopy(sc.get("tiles") or []),
            }
        source_meta = _build_source_meta(source, preset, style_def, selected_keys, all_keys, overrides_clean, removed_duplicates, missing, warnings, idem_key, dataset_stage_data)
        doc, meta = _build_document(source["state"].get("series") or source["project"].series or "wednesday", source["state"].get("design") or {}, source_meta, scenes, dataset_stage_data)
        # Verify exact target frames (no hidden rounding drift)
        if int(meta["total_frames"]) != target_frames:
            raise ConversionError(f"Internal frame mismatch: preset needs {target_frames} frames but storyboard produced {meta['total_frames']}. Adjust scene durations or report this configuration.", code="frame_mismatch", status=500)
        result["scenes"] = scenes
        result["dataset_stage_data"] = dataset_stage_data
        result["source_meta"] = source_meta
        result["html"] = doc
        result["meta"] = meta
    return result


def _build_source_meta(source, preset, style_def, selected_keys, all_keys, overrides, removed_duplicates, missing, warnings, idem_key, dataset_stage_data) -> dict:
    p = source["project"]
    st = source["state"]
    bundle = source["bundle"]
    snap_meta = source["snapshot_meta"]
    season_label = snap_meta.get("season_label") or snap_meta.get("season_title") or ""
    series = st.get("series") or p.series or "wednesday"
    episode = ("STAT DROP" if series == "wednesday" else "MATCHUP WATCH") + " · " + str(season_label or "")
    return {
        "conversion": True,
        "conversion_version": CONVERSION_VERSION,
        "idempotency_key": idem_key,
        "source_project_id": p.id,
        "source_project_name": p.name,
        "source_project_kind": p.kind,
        "source_template_key": p.template_key,
        "source_series": series,
        "source_revision_id": source["revision_id"],
        "source_revision_kind": source["revision_kind"],
        "source_revision_kind_label": source["revision_kind_label"],
        "source_revision_created_at": source["revision_created_at"],
        "source_revision_label": source["revision_label"],
        "source_revision_matched": source["revision_matched"],
        "source_revision_explicit": source["revision_explicit"],
        "source_state_hash": source["state_hash"],
        "source_snapshot_id": source["frozen_snapshot_id"],
        "source_snapshot_meta": {
            "snapshot_id": source["frozen_snapshot_id"],
            "data_date": snap_meta.get("data_date"),
            "season_label": snap_meta.get("season_label"),
            "season_title": snap_meta.get("season_title"),
            "source": snap_meta.get("source"),
            "snapshot_created_at": snap_meta.get("snapshot_created_at"),
        },
        "source_snapshot_stale": source["snapshot_stale"],
        "current_snapshot_id": source["current_snapshot_id"],
        "preset": preset["key"], "preset_label": preset["label"], "preset_seconds": preset["seconds"],
        "style": style_def["key"], "style_label": style_def["label"],
        "included_keys": selected_keys, "all_scene_keys": all_keys, "headline_overrides": overrides,
        "removed_duplicates": removed_duplicates, "missing_imagery": missing, "warnings": warnings,
        "episode": episode,
        "coverage": coverage_info(),
        "source_evidence_signatures": _collect_signatures(st, dataset_stage_data),
        "pinned_refresh_policy": "Converted reels are pinned to the source revision and frozen evidence snapshot. Data refresh is disabled; create a new conversion from an updated source revision to use newer evidence.",
    }


def _collect_signatures(state: dict, stage_data: dict) -> list[dict]:
    sigs = []
    stored = state.get("evidence")
    if isinstance(stored, dict) and stored.get("signature") and state.get("kind") == "single":
        sigs.append({"scope": "single", "signature": stored.get("signature")})
    for idx, slide in enumerate(state.get("slides") or [], start=1):
        ev = slide.get("evidence") if isinstance(slide, dict) else None
        if isinstance(ev, dict) and ev.get("signature"):
            sigs.append({"scope": f"slide {idx}", "signature": ev.get("signature")})
    return sigs


# ---------------------------------------------------------------------------
# Converted document builder (shared deterministic preview + export runtime)
# ---------------------------------------------------------------------------

def _convert_header(series: str, style: dict, source_meta: dict) -> str:
    theme = m9_design.theme(series)
    logo = '<div class="m9-logo" role="img" aria-label="Catch &amp; Stats"></div>' if style.get("logo_enabled", True) else ""
    return (
        f'<header class="m9-header" data-safe="header">'
        f'<div class="m9-brand">{logo}<div><div class="m9-wordmark">CATCH<b>&amp;</b>STATS</div><div class="m9-wordmark-sub">EuroLeague Basketball</div></div></div>'
        f'<div class="m9-series"><div class="m9-series-label">{esc(theme["series_label"])}</div><div class="m9-series-episode">{esc(source_meta.get("episode") or "")}</div></div>'
        f'</header>'
    )


def _convert_footer(copy_data: dict, text_delay: float) -> str:
    return (
        f'<footer class="m9-footer" data-safe="footer">'
        f'<div class="m9-footer-source" data-anim="fade-up" data-group="text" data-start="{text_delay + 0.30:.2f}" data-dur="0.45">{esc(copy_data.get("footer_source", ""))}</div>'
        f'<div class="m9-footer-meta" data-anim="fade-up" data-group="text" data-start="{text_delay + 0.40:.2f}" data-dur="0.45">{esc(copy_data.get("footer_meta", ""))}</div>'
        f'</footer>'
    )


def _convert_tile_html(tile: dict, start: float, dur: float) -> str:
    value = str(tile.get("value", ""))
    span = "xlong" if len(value) > 20 else ("long" if len(value) > 11 else "")
    return (
        f'<div class="m9c-hero-tile" data-anim="fade-up" data-group="visual" data-start="{start:.2f}" data-dur="{dur:.2f}">'
        f'<div class="lbl">{esc(tile.get("label", ""))}</div>'
        f'<div class="val {span}">{esc(value)}</div>'
        f'<div class="sub">{esc(tile.get("sub", ""))}</div></div>'
    )


def _convert_scene_html(scene: dict, series: str, source_meta: dict, stage_data: dict) -> str:
    kind = scene["kind"]
    style = scene["style"]
    copy_data = scene["copy"]
    tm = scene["timing"]
    td = float(tm.get("text_delay", 0.0))
    vd = float(tm.get("visual_delay", 0.0))
    dur = m9_studio_scenes.scene_frames(scene["duration"]) / FPS
    bg = style.get("background", "gradient")
    data = stage_data or {}
    tiles = data.get("tiles") or []
    stage_type = data.get("type") or ""
    stage_payload = data.get("data") or {}
    if kind == "hook":
        stagger = 0.10 if tm.get("animation") == "stagger" else 0.02
        tiles_html = "".join(_convert_tile_html(t, vd + 0.20 + i * stagger, 0.48) for i, t in enumerate(tiles[:4]))
        grid = f'<div class="m9c-hero-grid" data-safe="visual">{tiles_html}</div>' if tiles else ""
        inner = (
            f'<div class="m9c-home">'
            f'<section class="m9-hook" data-safe="hook">'
            f'<div class="m9-kicker" data-anim="fade-up" data-group="text" data-start="{td + 0.05:.2f}" data-dur="0.40">{esc(copy_data["kicker"])}</div>'
            f'<h1 class="m9-headline {m9_design.headline_class(copy_data["headline"])}" data-anim="fade-up" data-group="text" data-start="{td + 0.25:.2f}" data-dur="0.62">{esc(copy_data["headline"])}</h1>'
            f'<div class="m9-subhead" data-anim="fade-up" data-group="text" data-start="{td + 0.80:.2f}" data-dur="0.52">{esc(copy_data["subhead"])}</div>'
            f'</section>{grid}</div>'
        )
    elif kind == "data":
        try:
            stage_html = chart_stage.build_stage({"type": stage_type, "data": stage_payload}, scene, dur)
        except chart_stage.ConvertChartError as exc:
            raise ConversionError(f"Scene “{scene.get('label')}” could not render its frozen source chart: {exc}", code="conversion_stage_error", status=422) from exc
        inner = (
            f'<section class="m9c-data-head" data-safe="hook">'
            f'<div class="m9-kicker" data-anim="fade-up" data-group="text" data-start="{td + 0.05:.2f}" data-dur="0.38">{esc(copy_data["kicker"])}</div>'
            f'<h1 class="m9c-data-title" data-anim="fade-up" data-group="text" data-start="{td + 0.18:.2f}" data-dur="0.48">{esc(copy_data["headline"])}</h1>'
            f'<div class="m9c-data-sub" data-anim="fade-up" data-group="text" data-start="{td + 0.44:.2f}" data-dur="0.42">{esc(copy_data["subhead"])}</div>'
            f'</section>'
            f'<main class="m9-stage m9-chart m9c-data-stage" data-safe="stage">{stage_html}</main>'
        )
    elif kind == "close":
        takeaway_card = (
            f'<div class="m9-card m9-takeaway" data-anim="fade-up" data-group="text" data-start="{td + 0.40:.2f}" data-dur="0.52">'
            f'<div class="m9-card-label">Takeaway</div><div class="m9-takeaway-text">{esc(copy_data["takeaway"])}</div></div>'
        )
        question_card = (
            f'<div class="m9-card m9-question" data-anim="fade-up" data-group="text" data-start="{td + 0.82:.2f}" data-dur="0.52">'
            f'<div class="m9-card-label">Your take</div><div class="m9-question-text">{esc(copy_data["question"])}</div></div>'
        )
        inner = (
            f'<div class="m9c-close" data-safe="close">'
            f'<section class="m9c-close-copy">'
            f'<div class="m9-kicker" data-anim="fade-up" data-group="text" data-start="{td + 0.05:.2f}" data-dur="0.38">{esc(copy_data["kicker"])}</div>'
            f'<h1 class="m9c-close-title" data-anim="fade-up" data-group="text" data-start="{td + 0.15:.2f}" data-dur="0.48">{esc(copy_data["headline"])}</h1>'
            f'<div class="m9c-close-sub" data-anim="fade-up" data-group="text" data-start="{td + 0.30:.2f}" data-dur="0.42">{esc(copy_data["subhead"])}</div>'
            f'</section>{takeaway_card}{question_card}</div>'
        )
    else:  # text list scene
        if not stage_type or stage_type == "plain":
            # Newly added or duplicated editable text scene without its own
            # frozen stage: render the scene's own supporting copy as a native
            # text list rather than failing or borrowing unrelated evidence.
            stage_type = "text_list"
            stage_payload = {"items": [{"mark": "NOTE", "title": copy_data.get("subhead") or copy_data.get("headline") or "Add supporting context."}]}
        try:
            stage_html = chart_stage.build_stage({"type": stage_type, "data": stage_payload}, scene, dur)
        except chart_stage.ConvertChartError as exc:
            raise ConversionError(f"Scene “{scene.get('label')}” could not render its converted text list: {exc}", code="conversion_stage_error", status=422) from exc
        sub = f'<div class="m9c-data-sub" data-anim="fade-up" data-group="text" data-start="{td + 0.40:.2f}" data-dur="0.40">{esc(copy_data["subhead"])}</div>' if copy_data.get("subhead") else ""
        inner = (
            f'<div class="m9c-list-scene" data-safe="text">'
            f'<section class="m9c-data-head">'
            f'<div class="m9-kicker" data-anim="fade-up" data-group="text" data-start="{td + 0.05:.2f}" data-dur="0.38">{esc(copy_data["kicker"])}</div>'
            f'<h1 class="m9c-data-title" data-anim="fade-up" data-group="text" data-start="{td + 0.16:.2f}" data-dur="0.46">{esc(copy_data["headline"])}</h1>'
            f'{sub}</section>'
            f'<main class="m9-stage m9-chart m9c-data-stage" data-safe="stage">{stage_html}</main>'
            f'</div>'
        )
    return (
        f'<section class="m9-root m9c-scene m9c-bg-{esc(bg)}" data-scene-id="{esc(scene["id"])}" data-scene-kind="{esc(kind)}" '
        f'style="{m9_studio_scenes._scene_vars(style)}">'
        f'<div class="m9-bg"></div><div class="m9-top-accent"></div>'
        f'<div class="m9-safe" id="m9-safe-{esc(scene["id"])}">'
        f'{_convert_header(series, style, source_meta)}{inner}{_convert_footer(copy_data, td)}'
        f'</div></section>'
    )


CONVERT_CSS = """
.m9c-list-scene{flex:1 1 0;min-height:0;display:flex;flex-direction:column;gap:10px}
.m9c-list-scene .m9c-data-head{flex:none}
.m9c-list-scene .m9c-data-title{font-size:calc(var(--m9c-title-size) * .74)}
.cv-stage{width:100%;height:100%;display:flex;flex-direction:column;justify-content:center;min-height:0}
.cv-stage svg{display:block;width:100%;height:100%}
.cv-table-wrap{justify-content:center}
.cv-table{width:100%;border-collapse:separate;border-spacing:0 7px;table-layout:fixed}
.cv-table th{font-family:var(--m9-font-display);font-size:18px;font-weight:800;letter-spacing:.05em;text-transform:uppercase;color:var(--m9-muted);padding:4px 8px 8px;text-align:right;border-bottom:1px solid rgba(148,163,184,.3);overflow-wrap:anywhere}
.cv-table th:first-child{text-align:left;width:27%}
.cv-table td{font-size:24px;line-height:1.15;padding:14px 8px;background:rgba(255,255,255,.035);border-top:1px solid rgba(148,163,184,.16);border-bottom:1px solid rgba(148,163,184,.16);text-align:right;color:#E2E8F0;font-weight:600;overflow-wrap:anywhere;vertical-align:middle}
.cv-table td:first-child{text-align:left;font-family:var(--m9-font-display);font-weight:800;font-size:24px;color:var(--m9-text);border-radius:12px 0 0 12px;padding-left:14px}
.cv-table td:last-child{border-radius:0 12px 12px 0;padding-right:14px}
.cv-table tr.hl td{background:rgba(var(--m9-highlight-rgb),.10);border-color:rgba(var(--m9-highlight-rgb),.36)}
.cv-quiz,.cv-clues{justify-content:center;gap:14px}
.cv-quiz-grid{display:grid;grid-template-columns:1fr 44px 1fr;gap:8px;align-items:stretch}
.cv-quiz-card{background:rgba(255,255,255,.045);border:1px solid rgba(148,163,184,.25);border-radius:18px;padding:16px 14px;min-width:0}
.cv-quiz-card h3{font-family:var(--m9-font-display);font-size:25px;color:var(--m9-primary);margin:0 0 10px;letter-spacing:.02em}
.cv-quiz-stat{display:flex;flex-direction:column;gap:2px;padding:9px 0;border-top:1px solid rgba(148,163,184,.18)}
.cv-quiz-stat span{font-size:16px;text-transform:uppercase;letter-spacing:.06em;color:var(--m9-muted);font-weight:700}
.cv-quiz-stat b{font-family:var(--m9-font-display);font-size:30px;line-height:1.05;color:var(--m9-text)}
.cv-quiz-vs{display:flex;align-items:center;justify-content:center;font-family:var(--m9-font-display);font-size:20px;font-weight:800;color:var(--m9-highlight)}
.cv-quiz-hint{text-align:center;font-size:21px;color:var(--m9-muted);font-weight:600}
.cv-clues-list{display:flex;flex-direction:column;gap:12px}
.cv-clue{display:grid;grid-template-columns:54px 1fr;gap:12px;align-items:center;background:rgba(255,255,255,.045);border:1px solid rgba(148,163,184,.22);border-radius:16px;padding:15px 16px}
.cv-clue span{font-family:var(--m9-font-display);font-size:26px;font-weight:800;color:var(--m9-primary)}
.cv-clue p{font-size:25px;line-height:1.25;font-weight:600;color:var(--m9-text);margin:0;overflow-wrap:anywhere}
.cv-answer{background:rgba(var(--m9-highlight-rgb),.10);border:1.5px solid rgba(var(--m9-highlight-rgb),.5);border-radius:18px;padding:16px 20px;margin-top:14px}
.cv-answer span{display:block;font-family:var(--m9-font-display);font-size:18px;font-weight:800;letter-spacing:.14em;color:var(--m9-highlight);margin-bottom:5px}
.cv-answer b{display:block;font-family:var(--m9-font-display);font-size:31px;line-height:1.2;color:var(--m9-text);overflow-wrap:anywhere}
.cv-quiz-reveal .cv-quiz-card{padding:11px 12px}
.cv-quiz-reveal .cv-quiz-stat{padding:5px 0}
.cv-quiz-reveal .cv-quiz-stat b{font-size:24px}
.cv-quiz-reveal .cv-clue{padding:10px 12px}
.cv-quiz-reveal .cv-clue p{font-size:21px}
.cv-list{justify-content:center;gap:12px}
.cv-list-row{display:grid;grid-template-columns:64px 1fr;gap:14px;align-items:center;background:rgba(255,255,255,.045);border:1px solid rgba(148,163,184,.22);border-radius:16px;padding:16px 18px}
.cv-list-row>span{font-family:var(--m9-font-display);font-size:26px;font-weight:800;color:var(--m9-primary)}
.cv-list-row b{display:block;font-size:26px;line-height:1.25;color:var(--m9-text);font-weight:650;overflow-wrap:anywhere}
.cv-list-row small{display:block;font-size:20px;line-height:1.3;color:var(--m9-muted);margin-top:4px;font-weight:500;overflow-wrap:anywhere}
.cv-sim{gap:12px}
.cv-sim-target{background:rgba(255,255,255,.045);border:1px solid rgba(148,163,184,.24);border-radius:18px;padding:14px 16px;display:grid;grid-template-columns:70px 1fr;gap:10px 14px;align-items:center}
.cv-mark{width:58px;height:44px;border-radius:10px;display:flex;align-items:center;justify-content:center;background:rgba(var(--m9-primary-rgb),.16);border:1px solid rgba(var(--m9-primary-rgb),.42);font-family:var(--m9-font-display);font-size:20px;font-weight:800;color:var(--m9-primary)}
.cv-sim-target-main b{display:block;font-family:var(--m9-font-display);font-size:28px;line-height:1.05;color:var(--m9-text)}
.cv-sim-target-main small{display:block;font-size:18px;color:var(--m9-muted);margin-top:3px}
.cv-sim-stats{grid-column:1 / -1;display:flex;flex-wrap:wrap;gap:6px}
.cv-sim-stat{background:rgba(255,255,255,.05);border:1px solid rgba(148,163,184,.2);border-radius:8px;padding:5px 8px;font-size:14px;color:var(--m9-muted);font-weight:600}
.cv-sim-stat b{color:var(--m9-text);font-size:19px;margin-right:4px;font-family:var(--m9-font-display)}
.cv-sim-list{display:flex;flex-direction:column;gap:8px}
.cv-sim-row{display:grid;grid-template-columns:42px 1fr 80px;gap:10px;align-items:center;background:rgba(255,255,255,.04);border:1px solid rgba(148,163,184,.2);border-radius:12px;padding:9px 12px}
.cv-sim-rank{font-family:var(--m9-font-display);font-size:21px;font-weight:800;color:var(--m9-muted)}
.cv-sim-main b{display:block;font-size:21px;line-height:1.2;color:var(--m9-text)}
.cv-sim-main small{display:block;font-size:15px;color:var(--m9-muted);margin-top:2px;overflow-wrap:anywhere}
.cv-sim-score{font-family:var(--m9-font-display);font-size:26px;font-weight:800;color:var(--m9-highlight);text-align:right}
.cv-categories{gap:10px}
.cv-cat-row{display:grid;grid-template-columns:200px 1fr 120px;gap:12px;align-items:center;background:rgba(255,255,255,.045);border:1px solid rgba(148,163,184,.22);border-radius:14px;padding:14px 16px}
.cv-cat-label{font-size:19px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:var(--m9-muted)}
.cv-cat-winner b{display:block;font-family:var(--m9-font-display);font-size:28px;line-height:1.1;color:var(--m9-text)}
.cv-cat-winner small{display:block;font-size:18px;color:var(--m9-muted);margin-top:2px}
.cv-cat-value{font-family:var(--m9-font-display);font-size:28px;font-weight:800;color:var(--m9-highlight);text-align:right}
.cv-small-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;align-content:center}
.cv-small-card{background:rgba(255,255,255,.045);border:1px solid rgba(148,163,184,.22);border-radius:14px;padding:12px 14px;min-width:0}
.cv-small-card.hl{border-color:rgba(var(--m9-highlight-rgb),.5);background:rgba(var(--m9-highlight-rgb),.08)}
.cv-small-team{display:block;font-family:var(--m9-font-display);font-size:20px;font-weight:800;color:var(--m9-text);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.cv-small-value{display:block;font-family:var(--m9-font-display);font-size:30px;line-height:1.1;color:var(--m9-highlight);margin-top:5px}
.cv-small-label{display:block;font-size:17px;color:var(--m9-muted);margin-top:3px;font-weight:600;letter-spacing:.04em}
.cv-stat-hero{width:100%;height:100%;display:flex;flex-direction:column;justify-content:center;align-items:flex-start;padding:12px 8px;box-sizing:border-box;gap:8px}
.cv-stat-label{font-family:var(--m9-font-display);font-size:22px;font-weight:800;letter-spacing:.1em;text-transform:uppercase;color:var(--m9-highlight);line-height:1.2}
.cv-stat-value{font-family:var(--m9-font-display);font-size:148px;line-height:.95;font-weight:800;color:var(--m9-text);letter-spacing:-2px;white-space:nowrap}
.cv-stat-value span{display:inline-block}
.cv-stat-context{font-size:27px;line-height:1.24;color:#CBD5E1;font-weight:600;max-width:760px}
.cv-stat-lines{display:flex;flex-direction:column;gap:9px;margin-top:14px;width:100%}
.cv-stat-line{display:grid;grid-template-columns:42px 1fr;gap:10px;align-items:start;background:rgba(255,255,255,.045);border:1px solid rgba(148,163,184,.22);border-radius:13px;padding:11px 14px}
.cv-stat-line span{font-family:var(--m9-font-display);font-size:18px;font-weight:800;color:var(--m9-primary)}
.cv-stat-line p{margin:0;font-size:21px;line-height:1.25;color:var(--m9-text);font-weight:600;overflow-wrap:anywhere}
"""


def _build_document(series: str, source_design: dict, source_meta: dict, scenes: list[dict], dataset_stage_data: dict, *, template_key: str = CONVERT_TEMPLATE_KEY, title: str | None = None) -> tuple[str, dict]:
    meta = m9_studio_scenes.composition_meta(scenes)
    doc_title = title or source_meta.get("template_title") or source_meta.get("source_project_name") or "Converted Reel"
    comp_meta = {**meta, "template": template_key, "series": series, "title": doc_title}
    parts_html = []
    for sc in scenes:
        parts_html.append(_convert_scene_html(sc, series, source_meta, dataset_stage_data.get(sc.get("source_key") or sc["id"]) or {}))
    meta_json = json.dumps(comp_meta, ensure_ascii=False).replace("</", "<\\/")
    theme = m9_design.theme(series)
    css = m9_studio_scenes.composition_css() + "\n" + CONVERT_CSS
    doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=1080,height=1920,initial-scale=1">
<title>{esc(doc_title)} - Catch &amp; Stats</title>
<style>{css}</style></head>
<body class="m9-page m9c-doc" data-theme="{esc(theme['key'])}">
<div class="m9c-root" id="m9c-root">{''.join(parts_html)}</div>
<script>window.M9_COMPOSITION = {meta_json};</script>
<script>{m9_studio_scenes.composition_runtime_js()}</script>
</body></html>"""
    return doc, comp_meta


# ---------------------------------------------------------------------------
# Public API/service functions
# ---------------------------------------------------------------------------

def conversion_preview(payload: dict) -> dict:
    payload = payload if isinstance(payload, dict) else {}
    project_id = payload.get("project_id")
    if project_id in (None, ""):
        raise ConversionError("project_id is required.", code="invalid_config", status=400)
    try:
        project_id = int(project_id)
    except (TypeError, ValueError) as exc:
        raise ConversionError("project_id must be an integer.", code="invalid_config", status=400) from exc
    revision_id = payload.get("revision_id")
    if revision_id not in (None, ""):
        try:
            revision_id = int(revision_id)
        except (TypeError, ValueError) as exc:
            raise ConversionError("revision_id must be an integer or null.", code="invalid_config", status=400) from exc
    else:
        revision_id = None
    included = payload.get("included_keys") if "included_keys" in payload else None
    overrides = payload.get("headline_overrides") if "headline_overrides" in payload else None
    compiled = _compile_conversion(project_id, revision_id, payload.get("preset", "30"), payload.get("style", "editorial"), included, overrides)
    source = compiled["source"]
    existing = compiled["existing"]
    other_conversions = [
        {"id": c.id, "name": c.name, "preset": (c.source_meta or {}).get("preset"), "style": (c.source_meta or {}).get("style"), "updated_at": c.updated_at.isoformat() if c.updated_at else None, "editor_url": f"/video/{c.id}"}
        for c in VideoComposition.objects.filter(template_key=CONVERT_TEMPLATE_KEY, source_project_id=source["project"].id).order_by("-updated_at")[:8]
    ]
    return {
        "ok": True,
        "source": _source_public(source),
        "presets": PRESETS,
        "styles": STYLES,
        "settings": {"preset": compiled["preset"]["key"], "style": compiled["style"]["key"], "included_keys": compiled["included_keys"], "headline_overrides": compiled["headline_overrides"]},
        "scenes": compiled["scene_summaries"],
        "all_scenes": compiled["all_scene_summaries"],
        "all_scene_keys": compiled["all_keys"],
        "fit": compiled["fit"],
        "warnings": compiled["warnings"] + [w for sc in compiled["scene_summaries"] for w in (sc.get("warnings") or [])],
        "removed_duplicates": compiled["removed_duplicates"],
        "missing_imagery": compiled["missing_imagery"],
        "coverage": coverage_info(),
        "existing_match": {"id": existing.id, "name": existing.name, "editor_url": f"/video/{existing.id}"} if existing else None,
        "existing_conversions": other_conversions,
        "html": compiled["html"] if compiled["fits"] else None,
        "meta": compiled["meta"] if compiled["fits"] else None,
        "idempotency_key": compiled["idempotency_key"],
        "message": ("This exact storyboard is already converted as composition #%d; Create will open the existing video instead of making a duplicate." % existing.id) if existing else "",
    }


def create_converted_composition(payload: dict) -> tuple[VideoComposition, bool]:
    payload = payload if isinstance(payload, dict) else {}
    project_id = payload.get("project_id")
    if project_id in (None, ""):
        raise ConversionError("project_id is required.", code="invalid_config", status=400)
    try:
        project_id = int(project_id)
    except (TypeError, ValueError) as exc:
        raise ConversionError("project_id must be an integer.", code="invalid_config", status=400) from exc
    revision_id = payload.get("revision_id")
    if revision_id not in (None, ""):
        try:
            revision_id = int(revision_id)
        except (TypeError, ValueError) as exc:
            raise ConversionError("revision_id must be an integer or null.", code="invalid_config", status=400) from exc
    else:
        revision_id = None
    compiled = _compile_conversion(project_id, revision_id, payload.get("preset", "30"), payload.get("style", "editorial"), payload.get("included_keys") if "included_keys" in payload else None, payload.get("headline_overrides") if "headline_overrides" in payload else None, enforce_fit=True)
    if compiled["existing"]:
        return compiled["existing"], False
    fit = compiled["fit"]
    if not fit["fits"]:
        raise ConversionError(fit["message"], code="duration_conflict" if fit.get("reason_code") in ("minimum_exceeds_preset", "max_scene_duration") else (fit.get("reason_code") or "invalid_config"), status=422, details={"fit": fit})
    source = compiled["source"]
    project = source["project"]
    revision = source["revision_obj"]
    preset = compiled["preset"]
    style = compiled["style"]
    name = _one_line(payload.get("name") or "")
    if not name:
        label = preset["label"]
        suffix = f" — {label}" if label.lower().endswith(("reel", "preview")) else f" — {label} Reel"
        name = (project.name[: max(10, 240 - len(suffix))] + suffix).strip()
    name = name[:240]
    dataset = {
        "schema": 1, "conversion": True, "template": CONVERT_TEMPLATE_KEY,
        "source": {k: compiled["source_meta"].get(k) for k in ("source_project_id", "source_project_name", "source_project_kind", "source_revision_id", "source_revision_label", "source_state_hash", "source_snapshot_id", "source_series", "source_template_key", "preset", "style")},
        "stage_data": compiled["dataset_stage_data"],
        "all_scene_keys": compiled["all_keys"],
        "included_keys": compiled["included_keys"],
        "removed_duplicates": compiled["removed_duplicates"],
        "missing_imagery": compiled["missing_imagery"],
        "pinned_refresh_policy": compiled["source_meta"].get("pinned_refresh_policy"),
    }
    try:
        with transaction.atomic():
            comp = VideoComposition.objects.create(
                name=name, template_key=CONVERT_TEMPLATE_KEY, series=source["state"].get("series") or project.series or "wednesday",
                snapshot=source["snapshot_obj"], snapshot_meta=source["snapshot_meta"], dataset=dataset,
                scenes=compiled["scenes"], editor_settings={"controls": {}, "zoom": 60, "playback_mode": "video", "safe_zone": True, "source_project_id": project.id},
                claims_stale=bool(source["snapshot_stale"]),
                stale_warnings=[w for w in compiled["warnings"] if "snapshot #" in w and "current snapshot" in w],
                source_project=project, source_revision=revision,
                source_meta=compiled["source_meta"], conversion_key=compiled["idempotency_key"],
            )
            VideoCompositionRevision.objects.create(
                composition=comp, kind="create",
                note=(f"Converted from project #{project.id} · {compiled['source_meta'].get('source_revision_label')} · snapshot #{source['frozen_snapshot_id']} · {preset['label']} · {style['label']}")[:240],
                payload={
                    "name": comp.name, "template_key": CONVERT_TEMPLATE_KEY, "series": comp.series,
                    "snapshot_id": comp.snapshot_id, "snapshot_meta": copy.deepcopy(comp.snapshot_meta),
                    "dataset": copy.deepcopy(comp.dataset), "editor_settings": copy.deepcopy(comp.editor_settings),
                    "scenes": copy.deepcopy(comp.scenes), "claims_stale": comp.claims_stale, "stale_warnings": copy.deepcopy(comp.stale_warnings),
                    "source_project_id": comp.source_project_id, "source_revision_id": comp.source_revision_id,
                    "source_meta": copy.deepcopy(comp.source_meta),
                },
            )
    except IntegrityError:
        existing = VideoComposition.objects.filter(conversion_key=compiled["idempotency_key"], template_key=CONVERT_TEMPLATE_KEY).first()
        if existing:
            return existing, False
        raise
    # Touch nothing on the source project; only read operations were performed.
    return comp, True


def converted_stage_data(comp: VideoComposition) -> dict:
    dataset = comp.dataset if isinstance(comp.dataset, dict) else {}
    return dataset.get("stage_data") if isinstance(dataset.get("stage_data"), dict) else {}


def _reconcile_converted_manual(comp: VideoComposition, scenes: list[dict]) -> list[dict]:
    """For converted reels all copy is source-derived or user-edited; preserve copy and recompute manual flags against the frozen baseline."""
    out = []
    stage_data = converted_stage_data(comp)
    source_meta = comp.source_meta or {}
    overrides = source_meta.get("headline_overrides") or {}
    for sc in scenes:
        sc2 = copy.deepcopy(sc)
        # Preserve provided manual flags; never overwrite converted copy automatically.
        manual = [f for f in (sc2.get("manual_fields") or []) if f in COPY_LIMITS]
        if sc2["id"] in overrides and "headline" not in manual:
            manual.append("headline")
        sc2["manual_fields"] = manual
        out.append(sc2)
    return out


def validate_converted_state(comp: VideoComposition, payload: dict) -> tuple[dict, dict, list[dict], dict]:
    """Validate scenes for an M9.4 edit/save on a stage-driven (CV/Txx) composition."""
    key = comp.template_key if is_stage_template_key(comp.template_key) else CONVERT_TEMPLATE_KEY
    dataset = comp.dataset or {}
    controls = {}  # converted compositions have no live controls
    raw_scenes = payload.get("scenes", comp.scenes)
    scenes = m9_studio_scenes.normalize_scenes(raw_scenes, key, series=comp.series or "wednesday")
    stage_data = converted_stage_data(comp)
    for sc in scenes:
        if sc["kind"] == "data":
            sk = sc.get("source_key") or sc["id"]
            if sk not in stage_data:
                raise m9_studio_data.StudioConfigError(
                    f"Converted data scene “{sc['label']}” references missing frozen stage “{sk}”. Duplicate an existing converted data scene or add a text scene instead; source evidence cannot be refreshed here.",
                    field="scenes",
                )
        if sc["kind"] == "hook":
            pass
    scenes = _reconcile_converted_manual(comp, scenes)
    doc, meta = _build_document(comp.series or "wednesday", {}, comp.source_meta or {}, scenes, stage_data, template_key=key, title=(comp.source_meta or {}).get("template_title") or (comp.source_meta or {}).get("source_project_name"))
    controls = {}
    settings = _converted_editor_settings(payload.get("editor_settings", comp.editor_settings or {}))
    return controls, settings, scenes, {"doc": doc, "meta": meta}


def _converted_editor_settings(raw: dict | None) -> dict:
    raw = raw if isinstance(raw, dict) else {}
    out = {}
    for key in ("zoom", "playback_mode", "safe_zone", "selected_scene_id"):
        if key in raw and raw[key] is not None:
            if key == "zoom":
                try:
                    out[key] = max(20, min(240, int(raw[key])))
                except (TypeError, ValueError):
                    out[key] = 60
            elif key == "playback_mode":
                out[key] = "scene" if raw[key] == "scene" else "video"
            elif key == "safe_zone":
                out[key] = bool(raw[key])
            elif key == "selected_scene_id":
                out[key] = str(raw[key])[:64]
    if "audio" in raw and raw.get("audio") is not None:
        out["audio"] = copy.deepcopy(raw["audio"])
    out["controls"] = {}
    return out


def build_converted_document(comp: VideoComposition, scenes: list[dict] | None = None) -> tuple[str, dict]:
    scenes_in = scenes if scenes is not None else (comp.scenes or [])
    key = comp.template_key if is_stage_template_key(comp.template_key) else CONVERT_TEMPLATE_KEY
    normalized = m9_studio_scenes.normalize_scenes(scenes_in, key, series=comp.series or "wednesday")
    normalized = _reconcile_converted_manual(comp, normalized)
    stage_data = converted_stage_data(comp)
    for sc in normalized:
        if sc["kind"] == "data" and (sc.get("source_key") or sc["id"]) not in stage_data:
            raise m9_studio_data.StudioConfigError(f"Converted data scene “{sc['label']}” references missing frozen stage data.", field="scenes")
    return _build_document(comp.series or "wednesday", {}, comp.source_meta or {}, normalized, stage_data, template_key=key, title=(comp.source_meta or {}).get("template_title") or (comp.source_meta or {}).get("source_project_name"))


def preview_converted_document(comp: VideoComposition, payload: dict | None = None) -> dict:
    payload = payload if isinstance(payload, dict) else {}
    key = comp.template_key if is_stage_template_key(comp.template_key) else CONVERT_TEMPLATE_KEY
    raw_scenes = payload.get("scenes", comp.scenes)
    scenes = m9_studio_scenes.normalize_scenes(raw_scenes, key, series=comp.series or "wednesday")
    scenes = _reconcile_converted_manual(comp, scenes)
    stage_data = converted_stage_data(comp)
    for sc in scenes:
        if sc["kind"] == "data" and (sc.get("source_key") or sc["id"]) not in stage_data:
            raise m9_studio_data.StudioConfigError(f"Converted data scene “{sc['label']}” references missing frozen stage data.", field="scenes")
    doc, meta = _build_document(comp.series or "wednesday", {}, comp.source_meta or {}, scenes, stage_data, template_key=key, title=(comp.source_meta or {}).get("template_title") or (comp.source_meta or {}).get("source_project_name"))
    return {
        "html": doc, "meta": meta, "scenes": scenes, "controls": {},
        "manual_fields": {sc["id"]: sc.get("manual_fields") or [] for sc in scenes},
        "scene_defaults": converted_scene_defaults(comp), "control_options": {},
    }


def converted_scene_defaults(comp: VideoComposition) -> dict | None:
    """Compatible scene defaults for adding scenes inside the M9.4 editor."""
    try:
        scenes = comp.scenes or []
        defaults = {}
        for kind in ("hook", "data", "close", "text"):
            same = next((s for s in scenes if s.get("kind") == kind), None)
            if same is None and kind == "data":
                same = next((s for s in scenes if s.get("kind") == "data"), None)
            if same is not None:
                sc = copy.deepcopy(same)
                sc["id"] = f"new-{kind}"
                sc["label"] = {"hook": "Hook", "data": "Data Story copy", "close": "Takeaway & Question", "text": "Text Card"}[kind]
                sc["locked"] = False
                sc["duration"] = 4.0 if kind in ("text", "hook") else (6.0 if kind == "data" else 5.0)
                sc["manual_fields"] = []
                defaults[kind] = sc
            else:
                # Fallback plain scene
                series = comp.series or "wednesday"
                copy_default = {
                    "kicker": "Wednesday · Stat Drop" if series == "wednesday" else "Sunday · Matchup Watch",
                    "headline": "Your headline" if kind != "close" else "The takeaway",
                    "subhead": "Add supporting context.",
                    "takeaway": "Add a takeaway." if kind == "close" else "",
                    "question": "What stands out to you?" if kind == "close" else "",
                    "footer_source": f"Source: {(comp.snapshot_meta or {}).get('source') or 'Catch & Stats'} · {(comp.snapshot_meta or {}).get('data_date') or ''}".strip(),
                    "footer_meta": "Add sample or units.",
                }
                sc = {
                    "id": f"new-{kind}", "kind": kind, "label": {"hook": "Hook", "data": "Data Story", "close": "Takeaway & Question", "text": "Text Card"}[kind],
                    "duration": 4.0, "locked": False, "copy": copy_default, "manual_fields": [],
                    "timing": m9_studio_scenes._default_timing(kind), "transition": "fade" if kind != "hook" else "cut",
                    "transition_duration": 0.35 if kind != "hook" else 0.0, "exit": "fade", "exit_duration": 0.25,
                    "style": m9_studio_scenes._theme_style(series, kind),
                }
                if kind == "text":
                    sc["stage"] = {"type": "plain", "data": {}}
                    sc.pop("source_key", None)
                defaults[kind] = sc
        return defaults
    except Exception:  # noqa: BLE001
        return None


def converted_template_meta(comp: VideoComposition) -> dict:
    source_meta = comp.source_meta or {}
    return {
        "key": CONVERT_TEMPLATE_KEY,
        "series": comp.series,
        "title": source_meta.get("source_project_name") or "Converted Reel",
        "short_title": "Converted Reel",
        "workflow": f"Converted from {source_meta.get('source_project_kind') or 'project'} · {source_meta.get('preset_label') or 'Reel'}",
        "description": source_meta.get("pinned_refresh_policy") or "Converted Reel pinned to its source revision and frozen evidence.",
        "controls": [],
        "chart_types": [],
        "metric_options": [],
        "approved_example": None,
        "conversion": True,
    }


def converted_dataset_summary(comp: VideoComposition) -> dict:
    sm = comp.source_meta or {}
    return {
        "template": CONVERT_TEMPLATE_KEY,
        "conversion": True,
        "source_project_id": sm.get("source_project_id"),
        "source_project_name": sm.get("source_project_name"),
        "source_project_kind": sm.get("source_project_kind"),
        "source_revision_id": sm.get("source_revision_id"),
        "source_revision_label": sm.get("source_revision_label"),
        "source_snapshot_id": sm.get("source_snapshot_id"),
        "source_data_date": (sm.get("source_snapshot_meta") or {}).get("data_date"),
        "source_season": (sm.get("source_snapshot_meta") or {}).get("season_label"),
        "preset": sm.get("preset"),
        "preset_label": sm.get("preset_label"),
        "style": sm.get("style"),
        "style_label": sm.get("style_label"),
        "missing_imagery": sm.get("missing_imagery") or [],
        "removed_duplicates": sm.get("removed_duplicates") or [],
        "warnings": sm.get("warnings") or [],
        "pinned_refresh_policy": sm.get("pinned_refresh_policy"),
    }


def converted_refresh_error() -> ConversionError:
    return ConversionError(
        "This converted Reel is pinned to its source project, source revision and frozen evidence snapshot. Image/carousel evidence is never refreshed silently. To use newer source evidence, save a new source revision and create a new conversion; the existing video and source project remain unchanged.",
        code="converted_pinned", status=409,
    )
