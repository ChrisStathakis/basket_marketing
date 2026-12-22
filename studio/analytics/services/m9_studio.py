"""M9.4 Video Studio service: persistence, explicit refresh, revisions and bounded export."""
from __future__ import annotations

import copy
import json
import threading
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import close_old_connections, transaction
from django.utils import timezone

from analytics.models import DataSnapshot
from analytics.services import m3, m9_audio, m9_convert, m9_design, m9_engine, m9_studio_data, m9_studio_scenes, m9_validate, m9_video_templates
from analytics.services.m9_studio_data import StudioConfigError, StudioDataError, TEMPLATES, get_template
from content.models import VideoComposition, VideoCompositionRevision, VideoRenderVersion

TZ = ZoneInfo("Europe/Athens")
APPROVED_GALLERY_URL = "/studio-exports/m9/prototypes/M9_2026-12-21_prototypes_v2/gallery.html"
RENDER_LOCK = threading.Lock()
RENDER_STALE_SECONDS = 15 * 60
RENDER_CANCEL_EVENTS: dict[int, threading.Event] = {}
STATUS_LABELS = {
    "queued": "Queued", "preparing": "Preparing", "rendering": "Rendering", "encoding": "Encoding",
    "validating": "Validating", "completed": "Completed", "failed": "Failed", "cancelled": "Cancelled",
}


class StudioError(RuntimeError):
    def __init__(self, message: str, *, code: str = "studio_error", status: int = 400, details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status
        self.details = details or {}


class RenderConflictError(StudioError):
    def __init__(self, message: str):
        super().__init__(message, code="render_in_progress", status=409)


# ---------------------------------------------------------------------------
# Bundle/snapshot helpers
# ---------------------------------------------------------------------------

def _bundle() -> dict:
    try:
        return m3.get_current_bundle()
    except Exception as exc:  # noqa: BLE001
        raise StudioDataError(f"Validated Studio data is unavailable: {exc}") from exc


def _snapshot_for(bundle: dict, meta: dict):
    sid = meta.get("snapshot_id") or (bundle.get("snapshot") or {}).get("id")
    snap = DataSnapshot.objects.filter(pk=sid).first() if sid else None
    if snap is None:
        snap = DataSnapshot.objects.filter(is_current=True).first()
    return snap


def _editor_settings(raw: dict | None, controls: dict) -> dict:
    raw = raw if isinstance(raw, dict) else {}
    out = {}
    # Store only small UI/session preferences; authoritative data lives in columns.
    for key in ("zoom", "playback_mode", "safe_zone", "selected_scene_id"):
        if key in raw and raw[key] is not None:
            if key == "zoom":
                try:
                    z = max(20, min(240, int(raw[key])))
                except (TypeError, ValueError):
                    z = 60
                out[key] = z
            elif key == "playback_mode":
                out[key] = "scene" if raw[key] == "scene" else "video"
            elif key == "safe_zone":
                out[key] = bool(raw[key])
            elif key == "selected_scene_id":
                out[key] = str(raw[key])[:64]
    if "audio" in raw and raw.get("audio") is not None:
        out["audio"] = copy.deepcopy(raw["audio"])
    out["controls"] = controls
    return out


def _raw_audio_for(comp: VideoComposition | None, payload: dict | None = None):
    if isinstance(payload, dict) and "audio" in payload and payload.get("audio") is not None:
        return payload.get("audio")
    p = payload.get("editor_settings") if isinstance(payload, dict) else None
    if isinstance(p, dict) and "audio" in p and p.get("audio") is not None:
        return p.get("audio")
    existing = ((comp.editor_settings or {}).get("audio") if comp is not None else None)
    return existing if existing is not None else m9_audio.default_audio_plan()


def _apply_audio_state(comp: VideoComposition | None, payload: dict | None, settings: dict, scenes: list[dict]) -> tuple[dict, dict]:
    """Normalize/validate audio plan against the current scene timeline and store it in editor_settings."""
    meta = m9_studio_scenes.composition_meta(scenes)
    state = m9_audio.build_audio_state(_raw_audio_for(comp, payload), timeline_meta=meta)
    out = dict(settings or {})
    out["audio"] = state["plan"]
    return out, state


def _audio_state_safe(comp: VideoComposition | None, meta: dict) -> dict:
    raw = ((comp.editor_settings or {}).get("audio") if comp is not None else None)
    try:
        return m9_audio.build_audio_state(raw, timeline_meta=meta)
    except m9_audio.AudioError as exc:
        return {
            "plan": m9_audio.default_audio_plan(),
            "resolved": m9_audio.resolve_audio_plan(m9_audio.default_audio_plan(), timeline_meta=meta),
            "warnings": [exc.message],
            "audio_mode": "silent",
            "error": {"code": exc.code, "message": exc.message},
        }


def _controls_from(comp: VideoComposition) -> dict:
    settings = comp.editor_settings or {}
    return dict(settings.get("controls") or {})


def _state_payload(comp: VideoComposition) -> dict:
    return {
        "name": comp.name,
        "template_key": comp.template_key,
        "series": comp.series,
        "snapshot_id": comp.snapshot_id,
        "snapshot_meta": copy.deepcopy(comp.snapshot_meta or {}),
        "dataset": copy.deepcopy(comp.dataset or {}),
        "editor_settings": copy.deepcopy(comp.editor_settings or {}),
        "scenes": copy.deepcopy(comp.scenes or []),
        "claims_stale": bool(comp.claims_stale),
        "stale_warnings": copy.deepcopy(comp.stale_warnings or []),
        "source_project_id": comp.source_project_id,
        "source_revision_id": comp.source_revision_id,
        "source_meta": copy.deepcopy(comp.source_meta or {}),
    }


def _create_revision(comp: VideoComposition, kind: str, note: str = "", payload: dict | None = None) -> VideoCompositionRevision:
    return VideoCompositionRevision.objects.create(
        composition=comp, kind=kind, note=(note or "")[:240],
        payload=payload if payload is not None else _state_payload(comp),
    )


def _revision_summary(rev: VideoCompositionRevision) -> dict:
    payload = rev.payload or {}
    scenes = payload.get("scenes") or []
    settings = payload.get("editor_settings") or {}
    return {
        "id": rev.id,
        "kind": rev.kind,
        "kind_label": dict(VideoCompositionRevision.KINDS).get(rev.kind, rev.kind),
        "note": rev.note,
        "created_at": rev.created_at.isoformat() if rev.created_at else None,
        "scene_count": len(scenes),
        "duration": round(sum(m9_studio_scenes.scene_frames(s.get("duration", 0)) for s in scenes) / 30.0, 2) if scenes else 0,
        "controls": settings.get("controls") or {},
        "snapshot_id": payload.get("snapshot_id") or (payload.get("snapshot_meta") or {}).get("snapshot_id"),
        "data_date": (payload.get("snapshot_meta") or {}).get("data_date"),
        "claims_stale": bool(payload.get("claims_stale")),
        "stale_warning_count": len(payload.get("stale_warnings") or []),
    }


def _render_summary(row: VideoRenderVersion, *, queue_positions_map: dict | None = None, light: bool = False) -> dict:
    meta = row.metadata or {}
    status = row.status or "queued"
    pm = meta.get("progress_metrics") or {}
    profile_key = getattr(row, "profile", None) or meta.get("profile") or "vertical_1080x1920_30"
    profile_spec = meta.get("profile_spec") or {}
    profile_label = meta.get("profile_label") or profile_spec.get("label") or ""
    if not profile_spec or not profile_label:
        try:
            from analytics.services import m9_queue as _q
            profile_spec = profile_spec or _q.resolve_output_profile(profile_key, getattr(row, "crf", None))
            profile_label = profile_label or profile_spec.get("label") or profile_key
        except Exception:  # noqa: BLE001
            profile_label = profile_label or profile_key
    queued_pos = None
    if status == "queued":
        try:
            if queue_positions_map is not None:
                queued_pos = queue_positions_map.get(row.id)
            else:
                from analytics.services import m9_queue as _q
                queued_pos = _q.queue_positions().get(row.id)
        except Exception:  # noqa: BLE001
            queued_pos = None
    completed = status == "completed"
    comp_name = meta.get("composition_name") or ""
    comp_series = ""
    try:
        if row.composition_id and row.composition is not None:
            comp_name = row.composition.name
            comp_series = row.composition.series
    except Exception:  # noqa: BLE001
        pass
    expected_frames = meta.get("expected_frames") or meta.get("frames")
    frames_total = pm.get("frames_total") or expected_frames
    frames_done = pm.get("frames_done")
    if frames_done is None:
        frames_done = meta.get("frames") if completed else 0
    width = getattr(row, "width", None) or meta.get("width")
    height = getattr(row, "height", None) or meta.get("height")
    fps = getattr(row, "fps", None) or meta.get("fps")
    crf = getattr(row, "crf", None) or meta.get("crf")
    download_url = f"/studio-api/v1/m9/studio/compositions/{row.composition_id}/renders/{row.id}/download/" if completed else ""
    zip_url = f"/studio-api/v1/m9/export-center/renders/{row.id}/zip/" if completed else ""
    return {
        "id": row.id,
        "composition_id": row.composition_id,
        "composition_name": comp_name,
        "series": comp_series,
        "sequence_id": row.sequence_id,
        "status": status,
        "status_label": STATUS_LABELS.get(status, status.title()),
        "progress": int(row.progress or 0),
        "stage": row.stage,
        "error": row.error,
        "revision_id": row.revision_id,
        "output_dir": row.output_dir,
        "mp4_path": row.mp4_path,
        "mp4_url": row.mp4_url,
        "download_url": download_url,
        "zip_url": zip_url,
        "profile": profile_key,
        "profile_label": profile_label,
        "profile_spec": profile_spec,
        "width": width,
        "height": height,
        "fps": fps,
        "crf": crf,
        "priority": getattr(row, "priority", 0),
        "attempt": getattr(row, "attempt", 1),
        "retry_of": getattr(row, "retry_of", None),
        "cancel_requested": bool(getattr(row, "cancel_requested", False)),
        "queue_position": queued_pos,
        "worker_id": getattr(row, "worker_id", "") or "",
        "frames_done": int(frames_done or 0),
        "frames_total": int(frames_total) if frames_total is not None else None,
        "render_fps": pm.get("render_fps") or meta.get("effective_render_fps"),
        "eta_seconds": pm.get("eta_seconds"),
        "eta_text": pm.get("eta_text") or ("0:00" if completed else ""),
        "elapsed_seconds": pm.get("elapsed_seconds"),
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "started_at": row.started_at.isoformat() if getattr(row, "started_at", None) else None,
        "heartbeat_at": row.heartbeat_at.isoformat() if getattr(row, "heartbeat_at", None) else None,
        "completed_at": row.completed_at.isoformat() if row.completed_at else None,
        "frames": meta.get("frames"),
        "duration": meta.get("duration"),
        "bytes": meta.get("bytes"),
        "render_seconds": meta.get("render_seconds"),
        "total_seconds": meta.get("total_seconds"),
        "effective_render_fps": meta.get("effective_render_fps"),
        "audio_mode": meta.get("audio_mode") or "silent",
        "audio_summary": meta.get("audio_summary") or {},
        "audio_tracks_count": int(meta.get("audio_tracks_count") or 0),
        "audio_validation": meta.get("audio_validation"),
        "validation": meta.get("validation") or {},
        "frame_urls": meta.get("frame_urls") or {},
        "sample_times": meta.get("sample_times") or (meta.get("validation") or {}).get("sample_times") or {},
        "source_timeline": meta.get("source_timeline"),
        "output_profile": meta.get("output_profile") or {},
        "progress_metrics": pm,
        **({} if light else {"metadata": meta}),
    }

def _latest_render(comp: VideoComposition):
    return comp.renders.filter(status="completed").order_by("-created_at", "-id").first()


def serialize_composition(comp: VideoComposition, *, include_detail: bool = False) -> dict:
    is_template = m9_video_templates.is_template_key(comp.template_key)
    is_converted = comp.template_key == m9_convert.CONVERT_TEMPLATE_KEY
    is_stage = is_converted or is_template
    tpl = m9_video_templates.template_public_meta(comp) if is_template else (m9_convert.converted_template_meta(comp) if is_converted else (get_template(comp.template_key) if comp.template_key in TEMPLATES else None))
    scenes = copy.deepcopy(comp.scenes or [])
    meta = m9_studio_scenes.composition_meta(scenes) if scenes else {"total_frames": 0, "duration": 0, "scenes": [], "fps": 30, "width": 1080, "height": 1920}
    latest = _latest_render(comp)
    options = {}
    scene_defaults = None
    if include_detail and is_stage:
        scene_defaults = m9_convert.converted_scene_defaults(comp)
    elif include_detail and tpl:
        try:
            options = m9_studio_data.control_options(comp.template_key, comp.dataset or {})
            bg = m9_studio_scenes.derive_copy_bundle(comp.template_key, comp.dataset or {}, _controls_from(comp), comp.snapshot_meta or {})
            _ = bg
            scene_defaults = m9_studio_scenes.make_scene_defaults(comp.template_key, comp.dataset or {}, _controls_from(comp), comp.snapshot_meta or {})
        except Exception:  # noqa: BLE001
            scene_defaults = None
    out = {
        "id": comp.id,
        "name": comp.name,
        "template_key": comp.template_key,
        "series": comp.series,
        "template": tpl,
        "snapshot_id": comp.snapshot_id,
        "snapshot_meta": comp.snapshot_meta or {},
        "controls": _controls_from(comp),
        "editor_settings": comp.editor_settings or {},
        "scenes": scenes,
        "claims_stale": bool(comp.claims_stale),
        "stale_warnings": comp.stale_warnings or [],
        "timeline": meta,
        "duration": meta.get("duration", 0),
        "total_frames": meta.get("total_frames", 0),
        "audio": _audio_state_safe(comp, meta),
        "dataset_fingerprint": m9_studio_data.dataset_fingerprint(comp.dataset or {}),
        "dataset_summary": _dataset_summary(comp),
        "control_options": options,
        "scene_defaults": scene_defaults,
        "latest_render": _render_summary(latest) if latest else None,
        "approved_example": None if is_stage else (m9_studio_data.template_public_meta(comp.template_key)["approved_example"] if tpl else None),
        "conversion": {
            "is_converted": is_converted,
            "is_template": is_template,
            "template_id": comp.template_key if is_template else None,
            "template_title": (comp.source_meta or {}).get("template_title") if is_template else None,
            "source_project_id": comp.source_project_id,
            "source_revision_id": comp.source_revision_id,
            "source_meta": comp.source_meta or {},
            "pinned_refresh_policy": (comp.source_meta or {}).get("pinned_refresh_policy") if is_stage else None,
        },
        "created_at": comp.created_at.isoformat() if comp.created_at else None,
        "updated_at": comp.updated_at.isoformat() if comp.updated_at else None,
        "editor_url": f"/video/{comp.id}",
    }
    if include_detail:
        out["revisions"] = [_revision_summary(r) for r in comp.revisions.all()[:80]]
        render_rows = list(comp.renders.all()[:30])
        qmap = None
        if any(r.status == "queued" for r in render_rows):
            try:
                from analytics.services import m9_queue as _q
                qmap = _q.queue_positions()
            except Exception:  # noqa: BLE001
                qmap = None
        out["renders"] = [_render_summary(r, queue_positions_map=qmap) for r in render_rows]
    return out


def _dataset_summary(comp: VideoComposition) -> dict:
    ds = comp.dataset or {}
    key = comp.template_key
    if m9_video_templates.is_template_key(key):
        return m9_video_templates.template_dataset_summary(comp)
    if key == m9_convert.CONVERT_TEMPLATE_KEY:
        return m9_convert.converted_dataset_summary(comp)
    out = {"template": key, "source": (comp.snapshot_meta or {}).get("source"), "data_date": (comp.snapshot_meta or {}).get("data_date"), "season": (comp.snapshot_meta or {}).get("season_label") or (comp.snapshot_meta or {}).get("season_title")}
    if key == "V01":
        out.update({"teams": len(ds.get("rows") or []), "rows": len(ds.get("rows") or [])})
    elif key in ("V02", "V03"):
        players = ds.get("players") or []
        out.update({"players": len(players), "qualified_players": len(players)})
        if key == "V03":
            out["max_attempts"] = max([p.get("attempts", 0) for p in players] or [0])
        else:
            out["max_minutes"] = max([p.get("minutes", 0) for p in players] or [0])
    else:
        fixtures = ds.get("fixtures") or []
        ctx = ds.get("context") or {}
        out.update({"fixtures": len(fixtures), "week_start": ctx.get("week_start"), "week_end": ctx.get("week_end"), "week_label": ctx.get("week_label")})
        if fixtures:
            top = fixtures[0]
            out["top_fixture"] = {"id": top["fixture"]["id"], "label": f"{top['home']['short']} vs {top['away']['short']}", "date": top["fixture"].get("date_label"), "round": top["fixture"].get("round")}
    return out


# ---------------------------------------------------------------------------
# CRUD / save / revisions
# ---------------------------------------------------------------------------

def list_compositions() -> list[dict]:
    return [serialize_composition(c) for c in VideoComposition.objects.all().order_by("-updated_at", "-id")]


def get_composition(comp_id: int) -> VideoComposition:
    comp = VideoComposition.objects.filter(pk=comp_id).first()
    if not comp:
        raise StudioError("Video composition not found.", code="not_found", status=404)
    return comp


def get_revision(comp: VideoComposition, revision_id: int) -> VideoCompositionRevision:
    rev = comp.revisions.filter(pk=revision_id).first()
    if not rev:
        raise StudioError("Revision not found.", code="not_found", status=404)
    return rev


def get_render(comp: VideoComposition, render_id: int) -> VideoRenderVersion:
    row = comp.renders.filter(pk=render_id).first()
    if not row:
        raise StudioError("Render version not found.", code="not_found", status=404)
    return row


def _clean_name(name, fallback: str = "Untitled video") -> str:
    text = str(name or "").strip()
    if not text:
        raise StudioError("A composition name is required.", code="invalid_name", status=400)
    if len(text) > 240:
        raise StudioError("Composition name must be 240 characters or fewer.", code="invalid_name", status=400)
    return text


def create_composition(template_key: str, name: str | None = None, bundle: dict | None = None) -> VideoComposition:
    tpl = get_template(template_key)
    key = tpl["key"]
    bundle = bundle or _bundle()
    snapshot_meta = m9_studio_data.dataset_source(bundle)
    dataset = m9_studio_data.build_dataset(bundle, key)
    controls = m9_studio_data.normalize_controls(key, dataset, {})
    scenes = m9_studio_scenes.make_default_scenes(key, dataset, controls, snapshot_meta)
    scenes = m9_studio_scenes.compute_manual_fields(scenes, m9_studio_scenes.derive_copy_bundle(key, dataset, controls, snapshot_meta), snapshot_meta)
    # validate full document before persisting
    m9_studio_scenes.build_composition_document(key, dataset, controls, scenes, snapshot_meta)
    clean = _clean_name(name or f"{tpl['short_title']} \u2014 editable composition")
    snap = _snapshot_for(bundle, snapshot_meta)
    with transaction.atomic():
        comp = VideoComposition.objects.create(
            name=clean, template_key=key, series=tpl["series"], snapshot=snap,
            snapshot_meta=snapshot_meta, dataset=dataset, scenes=scenes,
            editor_settings=_editor_settings({}, controls), claims_stale=False, stale_warnings=[],
        )
        _create_revision(comp, "create", note=f"Created from {key} \u00b7 snapshot #{snapshot_meta.get('snapshot_id')}")
    return comp


def rename_composition(comp: VideoComposition, name: str) -> VideoComposition:
    clean = _clean_name(name)
    old = comp.name
    if clean == old:
        return comp
    with transaction.atomic():
        comp.name = clean
        comp.save(update_fields=["name", "updated_at"])
        _create_revision(comp, "rename", note=f"Renamed from \u201c{old[:120]}\u201d")
    return comp


def duplicate_composition(comp: VideoComposition) -> VideoComposition:
    base = f"{comp.name} (copy)"[:240]
    name = base
    n = 2
    while VideoComposition.objects.filter(name=name).exists():
        suffix = f" (copy {n})"
        name = comp.name[: 240 - len(suffix)] + suffix
        n += 1
    with transaction.atomic():
        clone = VideoComposition.objects.create(
            name=name, template_key=comp.template_key, series=comp.series, snapshot=comp.snapshot,
            snapshot_meta=copy.deepcopy(comp.snapshot_meta or {}), dataset=copy.deepcopy(comp.dataset or {}),
            scenes=copy.deepcopy(comp.scenes or []), editor_settings=copy.deepcopy(comp.editor_settings or {}),
            claims_stale=bool(comp.claims_stale), stale_warnings=copy.deepcopy(comp.stale_warnings or []),
            source_project=comp.source_project, source_revision=comp.source_revision,
            source_meta=copy.deepcopy(comp.source_meta or {}), conversion_key=None,
        )
        # A duplicate is an independent video copy; it keeps provenance but is not
        # the idempotent target of the original conversion request.
        _create_revision(clone, "duplicate", note=f"Duplicated from composition #{comp.id}")
    return clone


def _locked_violation(prev_scenes: list[dict], new_scenes: list[dict]) -> str | None:
    def strip(sc):
        out = copy.deepcopy(sc or {})
        out.pop("locked", None)
        out.pop("manual_fields", None)
        return out
    for index, prev in enumerate(prev_scenes):
        if not prev.get("locked"):
            continue
        label = prev.get("label") or prev.get("kind") or prev.get("id")
        match = next((sc for sc in new_scenes if sc.get("id") == prev.get("id")), None)
        if match is None:
            return f"Scene '{label}' is locked; unlock it before removing or replacing it."
        if not match.get("locked"):
            # The save explicitly unlocks this scene; editing/moving it in the
            # same save is equivalent to the user unlocking then editing.
            continue
        new_index = new_scenes.index(match)
        if new_index != index:
            return f"Scene '{label}' is locked; unlock it before reordering it."
        if strip(match) != strip(prev):
            return f"Scene '{label}' is locked; unlock it before editing its copy, timing, style or transition."
    return None


def _validate_state(comp: VideoComposition, payload: dict) -> tuple[dict, dict, list[dict], dict]:
    """Validate controls/scenes/audio/dataset and return normalized state (no save)."""
    key = comp.template_key
    if m9_convert.is_stage_template_key(key):
        controls, settings, scenes, copy_bundle = m9_convert.validate_converted_state(comp, payload)
        settings, _state = _apply_audio_state(comp, payload, settings, scenes)
        return controls, settings, scenes, copy_bundle
    dataset = comp.dataset or {}
    controls = m9_studio_data.normalize_controls(key, dataset, payload.get("controls", _controls_from(comp)))
    raw_scenes = payload.get("scenes", comp.scenes)
    scenes = m9_studio_scenes.normalize_scenes(raw_scenes, key)
    copy_bundle = m9_studio_scenes.derive_copy_bundle(key, dataset, controls, comp.snapshot_meta or {})
    scenes = m9_studio_scenes.reconcile_copy_fields(
        key, dataset, comp.snapshot_meta or {}, controls, _controls_from(comp),
        comp.scenes or [], scenes, new_bundle=copy_bundle, tracked=bool(payload.get("track_manual_fields")),
    )
    # Build the exact deterministic document to catch missing-data/overflow configs early.
    m9_studio_scenes.build_composition_document(key, dataset, controls, scenes, comp.snapshot_meta or {})
    settings = _editor_settings(payload.get("editor_settings", comp.editor_settings or {}), controls)
    settings, _state = _apply_audio_state(comp, payload, settings, scenes)
    return controls, settings, scenes, copy_bundle


def save_composition(comp: VideoComposition, payload: dict, *, autosave: bool = False, note: str = "") -> VideoComposition:
    payload = payload if isinstance(payload, dict) else {}
    controls, settings, scenes, _copy = _validate_state(comp, payload)
    violation = _locked_violation(comp.scenes or [], scenes)
    if violation:
        raise StudioError(violation, code="scene_locked", status=409)
    new_fp = m9_studio_scenes.scenes_fingerprint(scenes, controls, {k: v for k, v in settings.items() if k != "controls"})
    latest = comp.revisions.first()
    latest_payload = latest.payload if latest else None
    if autosave and latest_payload:
        old_scenes = latest_payload.get("scenes") or []
        old_controls = (latest_payload.get("editor_settings") or {}).get("controls") or {}
        old_fp = m9_studio_scenes.scenes_fingerprint(old_scenes, old_controls, {k: v for k, v in (latest_payload.get("editor_settings") or {}).items() if k != "controls"})
        if old_fp == new_fp:
            # Nothing changed relative to latest stored revision; still persist lightweight autosave.
            comp.editor_settings = settings
            comp.scenes = scenes
            comp.save(update_fields=["editor_settings", "scenes", "updated_at"])
            return comp
    with transaction.atomic():
        comp.scenes = scenes
        comp.editor_settings = settings
        comp.save(update_fields=["scenes", "editor_settings", "updated_at"])
        kind = "autosave" if autosave else "save"
        _create_revision(comp, kind, note=note or ("Autosaved edits" if autosave else "Manual save"))
    return comp


def restore_revision(comp: VideoComposition, revision: VideoCompositionRevision) -> VideoComposition:
    payload = revision.payload or {}
    if not payload.get("scenes"):
        raise StudioError("This revision has no restorable scene payload.", code="invalid_revision", status=422)
    key = comp.template_key
    if m9_convert.is_stage_template_key(key):
        dataset = payload.get("dataset") or comp.dataset or {}
        snapshot_meta = payload.get("snapshot_meta") or comp.snapshot_meta or {}
        source_meta = payload.get("source_meta") or comp.source_meta or {}
        series = payload.get("series") or comp.series or "wednesday"
        scenes = m9_studio_scenes.normalize_scenes(payload.get("scenes"), key, series=series)
        stage_data = dataset.get("stage_data") if isinstance(dataset.get("stage_data"), dict) else {}
        for sc in scenes:
            if sc["kind"] == "data" and (sc.get("source_key") or sc["id"]) not in stage_data:
                raise StudioError(
                    f"Revision #{revision.id} references missing frozen stage data for scene “{sc['label']}”; it cannot be restored safely.",
                    code="invalid_revision", status=422,
                )
        # Validate the exact deterministic document before restoring.
        m9_convert._build_document(series, {}, source_meta, m9_convert._reconcile_converted_manual(comp, scenes), stage_data, template_key=key, title=source_meta.get("template_title") or source_meta.get("source_project_name"))
        settings = m9_convert._converted_editor_settings(payload.get("editor_settings") or {})
        raw_audio = (payload.get("editor_settings") or {}).get("audio") if ("audio" in (payload.get("editor_settings") or {})) else payload.get("audio")
        try:
            audio_state = m9_audio.build_audio_state(raw_audio if raw_audio is not None else m9_audio.default_audio_plan(), timeline_meta=m9_studio_scenes.composition_meta(scenes))
        except m9_audio.AudioError as exc:
            raise StudioError(f"Revision #{revision.id} audio settings cannot be restored: {exc.message}", code="invalid_revision", status=422) from exc
        settings["audio"] = audio_state["plan"]
        snap = DataSnapshot.objects.filter(pk=payload.get("snapshot_id")).first() if payload.get("snapshot_id") else None
        with transaction.atomic():
            comp.dataset = copy.deepcopy(dataset)
            comp.snapshot_meta = copy.deepcopy(snapshot_meta)
            comp.snapshot = snap
            comp.source_meta = copy.deepcopy(source_meta)
            if payload.get("source_project_id"):
                comp.source_project_id = payload.get("source_project_id")
            if payload.get("source_revision_id"):
                comp.source_revision_id = payload.get("source_revision_id")
            comp.scenes = scenes
            comp.editor_settings = settings
            comp.claims_stale = bool(payload.get("claims_stale"))
            comp.stale_warnings = copy.deepcopy(payload.get("stale_warnings") or [])
            comp.save(update_fields=["dataset", "snapshot_meta", "snapshot", "source_project", "source_revision", "source_meta", "scenes", "editor_settings", "claims_stale", "stale_warnings", "updated_at"])
            _create_revision(comp, "restore", note=f"Restored revision #{revision.id} ({revision.kind})")
        return comp
    dataset = payload.get("dataset") or comp.dataset or {}
    snapshot_meta = payload.get("snapshot_meta") or comp.snapshot_meta or {}
    controls = m9_studio_data.normalize_controls(key, dataset, (payload.get("editor_settings") or {}).get("controls") or _controls_from(comp))
    scenes = m9_studio_scenes.normalize_scenes(payload.get("scenes"), key)
    copy_bundle = m9_studio_scenes.derive_copy_bundle(key, dataset, controls, snapshot_meta)
    scenes = m9_studio_scenes.compute_manual_fields(scenes, copy_bundle, snapshot_meta)
    m9_studio_scenes.build_composition_document(key, dataset, controls, scenes, snapshot_meta)
    settings = _editor_settings(payload.get("editor_settings") or {}, controls)
    raw_audio = (payload.get("editor_settings") or {}).get("audio") if ("audio" in (payload.get("editor_settings") or {})) else payload.get("audio")
    try:
        audio_state = m9_audio.build_audio_state(raw_audio if raw_audio is not None else m9_audio.default_audio_plan(), timeline_meta=m9_studio_scenes.composition_meta(scenes))
    except m9_audio.AudioError as exc:
        raise StudioError(f"Revision #{revision.id} audio settings cannot be restored: {exc.message}", code="invalid_revision", status=422) from exc
    settings["audio"] = audio_state["plan"]
    snap = DataSnapshot.objects.filter(pk=payload.get("snapshot_id")).first() if payload.get("snapshot_id") else None
    with transaction.atomic():
        comp.dataset = copy.deepcopy(dataset)
        comp.snapshot_meta = copy.deepcopy(snapshot_meta)
        comp.snapshot = snap
        comp.scenes = scenes
        comp.editor_settings = settings
        comp.claims_stale = bool(payload.get("claims_stale"))
        comp.stale_warnings = copy.deepcopy(payload.get("stale_warnings") or [])
        comp.save(update_fields=["dataset", "snapshot_meta", "snapshot", "scenes", "editor_settings", "claims_stale", "stale_warnings", "updated_at"])
        _create_revision(comp, "restore", note=f"Restored revision #{revision.id} ({revision.kind})")
    return comp


# ---------------------------------------------------------------------------
# Preview document
# ---------------------------------------------------------------------------

def preview_document(comp: VideoComposition, payload: dict | None = None, *, persist_manual: bool = False) -> dict:
    payload = payload if isinstance(payload, dict) else {}
    key = comp.template_key
    if m9_convert.is_stage_template_key(key):
        result = m9_convert.preview_converted_document(comp, payload)
        if payload.get("check_locks"):
            violation = _locked_violation(comp.scenes or [], result["scenes"])
            if violation:
                raise StudioError(violation, code="scene_locked", status=409)
        audio_state = m9_audio.build_audio_state(_raw_audio_for(comp, payload), timeline_meta=result["meta"])
        result.update({"audio_plan": audio_state["plan"], "audio_resolved": audio_state["resolved"], "audio_warnings": audio_state["warnings"], "audio_mode": audio_state["audio_mode"]})
        return result
    dataset = comp.dataset or {}
    controls = m9_studio_data.normalize_controls(key, dataset, payload.get("controls", _controls_from(comp)))
    raw_scenes = payload.get("scenes", comp.scenes)
    scenes = m9_studio_scenes.normalize_scenes(raw_scenes, key)
    copy_bundle = m9_studio_scenes.derive_copy_bundle(key, dataset, controls, comp.snapshot_meta or {})
    scenes = m9_studio_scenes.reconcile_copy_fields(
        key, dataset, comp.snapshot_meta or {}, controls, _controls_from(comp),
        comp.scenes or [], scenes, new_bundle=copy_bundle, tracked=bool(payload.get("track_manual_fields")),
    )
    if payload.get("check_locks"):
        violation = _locked_violation(comp.scenes or [], scenes)
        if violation:
            raise StudioError(violation, code="scene_locked", status=409)
    doc, meta = m9_studio_scenes.build_composition_document(key, dataset, controls, scenes, comp.snapshot_meta or {})
    if persist_manual:
        comp.scenes = scenes
        comp.save(update_fields=["scenes", "updated_at"])
    try:
        scene_defaults = m9_studio_scenes.make_scene_defaults(key, dataset, controls, comp.snapshot_meta or {})
    except Exception:  # noqa: BLE001
        scene_defaults = None
    try:
        control_options = m9_studio_data.control_options(key, dataset)
    except Exception:  # noqa: BLE001
        control_options = {}
    audio_state = m9_audio.build_audio_state(_raw_audio_for(comp, payload), timeline_meta=meta)
    return {
        "html": doc, "meta": meta, "scenes": scenes, "controls": controls,
        "manual_fields": {sc["id"]: sc["manual_fields"] for sc in scenes},
        "scene_defaults": scene_defaults, "control_options": control_options,
        "audio_plan": audio_state["plan"], "audio_resolved": audio_state["resolved"],
        "audio_warnings": audio_state["warnings"], "audio_mode": audio_state["audio_mode"],
    }


def saved_document(comp: VideoComposition) -> tuple[str, dict]:
    if m9_convert.is_stage_template_key(comp.template_key):
        try:
            return m9_convert.build_converted_document(comp)
        except (StudioConfigError, StudioDataError) as exc:
            raise StudioError(getattr(exc, "message", str(exc)), code=getattr(exc, "code", "invalid_config"), status=422) from exc
    try:
        return m9_studio_scenes.build_composition_document(comp.template_key, comp.dataset or {}, _controls_from(comp), comp.scenes or [], comp.snapshot_meta or {})
    except (StudioConfigError, StudioDataError) as exc:
        raise StudioError(str(exc), code=getattr(exc, "code", "invalid_config"), status=422) from exc


# ---------------------------------------------------------------------------
# Explicit data refresh: diff (no mutation) + apply (atomic, revisioned)
# ---------------------------------------------------------------------------

def _refresh_plan(comp: VideoComposition) -> dict:
    key = comp.template_key
    bundle = _bundle()
    new_dataset = m9_studio_data.build_dataset(bundle, key)
    new_snapshot_meta = m9_studio_data.dataset_source(bundle)
    old_snapshot_meta = comp.snapshot_meta or {}
    old_dataset = comp.dataset or {}
    try:
        controls = m9_studio_data.normalize_controls(key, new_dataset, _controls_from(comp))
    except StudioConfigError as exc:
        raise StudioDataError(
            f"Refresh preview cannot keep the current selection: {exc}. Change the affected selection before refreshing, or cancel.",
            details={"control_error": str(exc), "field": getattr(exc, "field", "")},
        ) from exc
    dataset_diff = m9_studio_data.diff_datasets(key, old_dataset, new_dataset)
    snapshot_changed = any(
        old_snapshot_meta.get(k) != new_snapshot_meta.get(k)
        for k in ("snapshot_id", "data_date", "season_label", "snapshot_created_at")
    )
    new_scenes, stale_warnings = m9_studio_scenes.sync_scenes_for_refresh(
        key, old_dataset, new_dataset, controls, old_snapshot_meta, new_snapshot_meta, comp.scenes or [],
    )
    # Ensure refreshed state still builds; errors here are actionable and block apply.
    doc, meta = m9_studio_scenes.build_composition_document(key, new_dataset, controls, new_scenes, new_snapshot_meta)
    new_bundle = m9_studio_scenes.derive_copy_bundle(key, new_dataset, controls, new_snapshot_meta)
    new_scenes = m9_studio_scenes.compute_manual_fields(new_scenes, new_bundle, new_snapshot_meta)
    copy_changes = []
    old_bundle = m9_studio_scenes.derive_copy_bundle(key, old_dataset, _controls_from(comp), old_snapshot_meta)
    for sc in comp.scenes or []:
        if sc.get("kind") == "text":
            continue
        old_copy = m9_studio_scenes.derived_copy_for_kind(old_bundle, sc["kind"], old_snapshot_meta)
        new_copy = m9_studio_scenes.derived_copy_for_kind(new_bundle, sc["kind"], new_snapshot_meta)
        for field in m9_studio_scenes.COPY_FIELDS:
            if old_copy.get(field) != new_copy.get(field):
                copy_changes.append({
                    "scene_id": sc["id"], "scene_label": sc.get("label"), "kind": sc["kind"], "field": field,
                    "before": old_copy.get(field, ""), "after": new_copy.get(field, ""),
                    "manual": sc["copy"].get(field, "") != old_copy.get(field, ""),
                })
    changed = bool(dataset_diff["change_count"] or snapshot_changed or copy_changes)
    return {
        "template": key,
        "changed": changed,
        "snapshot_before": {k: old_snapshot_meta.get(k) for k in ("snapshot_id", "snapshot_created_at", "data_date", "season_label", "source", "footer_source")},
        "snapshot_after": {k: new_snapshot_meta.get(k) for k in ("snapshot_id", "snapshot_created_at", "data_date", "season_label", "source", "footer_source")},
        "snapshot_changed": snapshot_changed,
        "dataset_diff": dataset_diff,
        "copy_changes": copy_changes,
        "stale_warnings": stale_warnings,
        "stale_warning_count": len(stale_warnings),
        "controls_before": _controls_from(comp),
        "controls_after": controls,
        "dataset_fingerprint_before": dataset_diff["before_fingerprint"],
        "after_fingerprint": dataset_diff["after_fingerprint"],
        "new_dataset": new_dataset,
        "new_snapshot_meta": new_snapshot_meta,
        "new_scenes": new_scenes,
        "controls": controls,
        "meta": meta,
        "message": "Data is already up to date with the current validated snapshot." if not changed else f"{dataset_diff['change_count']} evidence value(s) changed; {len(copy_changes)} derived copy field(s) updated; {len(stale_warnings)} stale-claim warning(s).",
    }


def refresh_diff(comp: VideoComposition) -> dict:
    if m9_video_templates.is_template_key(comp.template_key):
        raise m9_video_templates.template_pinned_error()
    if comp.template_key == m9_convert.CONVERT_TEMPLATE_KEY:
        raise m9_convert.converted_refresh_error()
    plan = _refresh_plan(comp)
    return {
        "ok": True,
        "composition_id": comp.id,
        "changed": plan["changed"],
        "message": plan["message"],
        "snapshot_before": plan["snapshot_before"],
        "snapshot_after": plan["snapshot_after"],
        "snapshot_changed": plan["snapshot_changed"],
        "dataset_diff": plan["dataset_diff"],
        "copy_changes": plan["copy_changes"],
        "stale_warnings": plan["stale_warnings"],
        "stale_warning_count": plan["stale_warning_count"],
        "controls_before": plan["controls_before"],
        "controls_after": plan["controls_after"],
        "after_fingerprint": plan["after_fingerprint"],
        "meta": plan["meta"],
        "message_hint": "Review the before/after diff and stale-claim warnings. Nothing is changed until you choose Apply refresh.",
    }


def apply_refresh(comp: VideoComposition, expected_fingerprint: str | None = None) -> dict:
    if m9_video_templates.is_template_key(comp.template_key):
        raise m9_video_templates.template_pinned_error()
    if comp.template_key == m9_convert.CONVERT_TEMPLATE_KEY:
        raise m9_convert.converted_refresh_error()
    bundle = _bundle()
    plan = _refresh_plan(comp)
    if expected_fingerprint and expected_fingerprint != plan["after_fingerprint"]:
        raise StudioError(
            "The validated data changed after this refresh preview was generated. Re-open Refresh data and review the new before/after comparison before applying.",
            code="refresh_stale_preview", status=409,
        )
    if not plan["changed"]:
        return {"ok": True, "changed": False, "composition": serialize_composition(comp, include_detail=True), "message": plan["message"]}
    snap = _snapshot_for(bundle, plan["new_snapshot_meta"])
    with transaction.atomic():
        _create_revision(comp, "pre-refresh", note=f"Before data refresh to snapshot #{plan['new_snapshot_meta'].get('snapshot_id')}", payload=_state_payload(comp))
        comp.dataset = plan["new_dataset"]
        comp.snapshot_meta = plan["new_snapshot_meta"]
        comp.snapshot = snap
        comp.scenes = plan["new_scenes"]
        comp.editor_settings = _editor_settings(comp.editor_settings or {}, plan["controls"])
        comp.claims_stale = bool(plan["stale_warnings"])
        comp.stale_warnings = plan["stale_warnings"]
        comp.save(update_fields=["dataset", "snapshot_meta", "snapshot", "scenes", "editor_settings", "claims_stale", "stale_warnings", "updated_at"])
        _create_revision(comp, "data-refresh", note=f"Refreshed data to snapshot #{plan['new_snapshot_meta'].get('snapshot_id')} \u00b7 {plan['dataset_diff']['change_count']} value change(s) \u00b7 {len(plan['stale_warnings'])} stale warning(s)")
    return {
        "ok": True, "changed": True, "composition": serialize_composition(comp, include_detail=True),
        "stale_warnings": plan["stale_warnings"], "stale_warning_count": len(plan["stale_warnings"]),
        "dataset_diff": plan["dataset_diff"], "copy_changes": plan["copy_changes"],
        "message": f"Data refreshed to snapshot #{plan['new_snapshot_meta'].get('snapshot_id')}. {len(plan['stale_warnings'])} stale-claim warning(s); manual edits were preserved.",
    }


# ---------------------------------------------------------------------------
# Export / bounded local background renderer
# ---------------------------------------------------------------------------

def _recover_stale_renders() -> None:
    from analytics.services import m9_queue
    m9_queue.recover_stale()

def validate_rendered_video(mp4_path: Path, meta: dict, out_dir: Path, mp4_url: str, *, audio_mode: str = "silent", fps: int | None = None) -> dict:
    """Verify MP4 video/audio spec, decode, exact frame count, duration within one frame and non-blank frames.

    Supports any M9.9 output profile (dimensions/fps from ``meta``; ``fps`` override optional).
    """
    errors: list[str] = []
    fps = int(fps or meta.get("fps") or 30)
    width = int(meta.get("width") or 1080)
    height = int(meta.get("height") or 1920)
    expected_frames = int(meta.get("total_frames") or meta.get("expected_frames") or 0)
    expected_duration = expected_frames / float(fps) if fps else 0.0
    frame_tol = 1.0 / float(max(1, fps))
    try:
        probe = m9_validate.ffprobe_file(mp4_path)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "errors": [f"ffprobe failed: {exc}"], "checks": {}}
    streams = probe.get("streams") or []
    vstreams = [s for s in streams if s.get("codec_type") == "video"]
    astreams = [s for s in streams if s.get("codec_type") == "audio"]
    vs = vstreams[0] if vstreams else {}
    fmt = probe.get("format") or {}
    duration = float(fmt.get("duration") or 0)
    decoded_frames = int(vs.get("nb_read_frames") or 0)
    checks = {
        "one_video_stream": len(vstreams) == 1,
        "codec_h264": vs.get("codec_name") == "h264",
        "profile_high": vs.get("profile") == "High",
        "width_expected": int(vs.get("width") or 0) == width,
        "height_expected": int(vs.get("height") or 0) == height,
        "pix_fmt_yuv420p": vs.get("pix_fmt") == "yuv420p",
        "fps_cfr": vs.get("r_frame_rate") == f"{fps}/1" and vs.get("avg_frame_rate") == f"{fps}/1",
        "format_mp4": "mp4" in str(fmt.get("format_name") or ""),
        "exact_frame_count": decoded_frames == expected_frames and int(vs.get("nb_frames") or 0) == expected_frames,
        "duration_within_one_frame": abs(duration - expected_duration) <= frame_tol + 1e-6,
        "duration_matches_composition": abs(duration - float(meta.get("duration") or expected_duration)) <= frame_tol + 1e-6,
        "size_nonzero": int(fmt.get("size") or 0) > 0,
    }
    if audio_mode == "audio":
        try:
            audio_check = m9_audio.validate_audio_output(mp4_path, expected_duration, expect_audio=True, fps=fps)
            checks.update(audio_check.get("checks") or {})
            errors.extend(audio_check.get("errors") or [])
        except Exception as exc:  # noqa: BLE001
            audio_check = {"ok": False, "errors": [f"audio validation error: {exc}"], "checks": {}}
            checks["audio_validation"] = False
            errors.append(f"audio validation error: {exc}")
    else:
        checks["no_audio_stream"] = len(astreams) == 0
        try:
            audio_check = m9_audio.validate_audio_output(mp4_path, expected_duration, expect_audio=False, fps=fps)
            checks.update(audio_check.get("checks") or {})
            errors.extend(audio_check.get("errors") or [])
        except Exception as exc:  # noqa: BLE001
            checks["audio_stream_count_zero"] = len(astreams) == 0
            audio_check = {"ok": len(astreams) == 0, "errors": [f"silent audio check error: {exc}"] if len(astreams) != 0 else [], "checks": {"no_audio_stream": len(astreams) == 0}}
    for name, ok in checks.items():
        if not ok:
            msg = f"spec check failed: {name}"
            if msg not in errors:
                errors.append(msg)
    fast = m9_validate.faststart_check(mp4_path)
    if not fast.get("ok"):
        errors.append("faststart check failed (moov must precede mdat)")
    decode = m9_validate.decode_file(mp4_path)
    if not decode.get("ok"):
        errors.append(f"full decode failed: {(decode.get('errors') or [])[:2]}")
    # non-blank + readable sampled frames at start, middle, end (proportional thumbnail dimensions)
    validation_dir = out_dir / "validation_frames"
    validation_dir.mkdir(parents=True, exist_ok=True)
    thumb_w = min(540, width)
    thumb_h = max(1, int(round(thumb_w * height / float(width))))
    sample_times = {
        "start": round(min(1.2, duration * 0.20), 3),
        "mid": round(duration * 0.50, 3),
        "end": round(max(min(1.2, duration * 0.20), duration - min(0.35, duration * 0.20)), 3),
    }
    frames = {}
    frame_urls = {}
    for label, ts in sample_times.items():
        target = validation_dir / f"{label}.png"
        try:
            info = m9_validate.extract_frame(mp4_path, ts, target, width=thumb_w, height=thumb_h)
            frames[label] = {"time": ts, "path": str(target), "width": info["width"], "height": info["height"], "mean_luma": info["mean_luma"], "std_luma": info["std_luma"], "nonblank": info["nonblank"]}
            frame_urls[label] = mp4_url.rsplit("/", 1)[0] + f"/validation_frames/{label}.png"
            if not info["nonblank"]:
                errors.append(f"sampled {label} frame appears blank")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"sampled {label} frame extraction failed: {exc}")
    return {
        "ok": not errors,
        "errors": errors,
        "checks": checks,
        "ffprobe": {
            "duration": duration, "size": int(fmt.get("size") or 0), "bit_rate": int(fmt.get("bit_rate") or 0),
            "codec_name": vs.get("codec_name"), "profile": vs.get("profile"), "width": vs.get("width"), "height": vs.get("height"),
            "pix_fmt": vs.get("pix_fmt"), "r_frame_rate": vs.get("r_frame_rate"), "avg_frame_rate": vs.get("avg_frame_rate"),
            "nb_frames": int(vs.get("nb_frames") or 0), "nb_read_frames": decoded_frames, "audio_streams": len(astreams),
        },
        "faststart": fast,
        "decode": {"ok": decode.get("ok"), "errors": (decode.get("errors") or [])[:5]},
        "audio_validation": audio_check,
        "sampled_frames": frames,
        "frame_urls": frame_urls,
        "duration_within_one_frame": checks["duration_within_one_frame"],
        "expected_frames": expected_frames,
        "sample_times": sample_times,
        "output": {"width": width, "height": height, "fps": fps, "expected_frames": expected_frames, "expected_duration": round(expected_duration, 6)},
    }

def create_render(comp: VideoComposition, *, profile: str | None = None, crf=None, priority: int = 0, start_worker: bool = True) -> VideoRenderVersion:
    """Enqueue a persistent local render (M9.9). Returns the queued VideoRenderVersion."""
    from analytics.services import m9_queue
    row = m9_queue.enqueue_render(comp, profile=profile, crf=crf, priority=priority, source="editor", data_root=Path(settings.DATA_ROOT), start_worker=start_worker)
    return row


def retry_render(comp: VideoComposition, render_id: int, *, profile: str | None = None, crf=None, priority=None, start_worker: bool = True) -> VideoRenderVersion:
    row = comp.renders.filter(pk=render_id).first()
    if not row:
        raise StudioError("Render version not found.", code="not_found", status=404)
    from analytics.services import m9_queue
    return m9_queue.retry_render_row(row, profile=profile, crf=crf, priority=priority, data_root=Path(settings.DATA_ROOT), start_worker=start_worker)


def cancel_render(comp: VideoComposition, render_id: int) -> dict:
    row = comp.renders.filter(pk=render_id).first()
    if not row:
        raise StudioError("Render version not found.", code="not_found", status=404)
    from analytics.services import m9_queue
    return m9_queue.cancel_render_row(row)


def run_render_inline(comp: VideoComposition, *, profile: str | None = None, crf=None, timeout: float = 300.0) -> VideoRenderVersion:
    """Testing helper: enqueue and wait for the worker to reach a terminal state."""
    from analytics.services import m9_queue
    row = create_render(comp, profile=profile, crf=crf, start_worker=True)
    waited = m9_queue.wait_for_render(row.id, timeout=timeout)
    return waited or row
