"""M9.8 automatic Reels generation: connected multi-format packages on top of M7.

One local, on-demand generation job creates a connected package from a single
pinned snapshot lineage, reusing existing pipelines only:

* M7 candidate/selection, repeat suppression, Sunday fixture/angle evaluation
* M5.1 editorial projects (single post / carousel) + M6 deterministic copy,
  validation and export versions (post native, carousel native, story graphic)
* M9.6 real template compatibility + compiler (or M9.5 conversion fallback) for
  the editable M9.4 vertical Reel, with optional opt-in M9.7 local audio
* M9.4 existing single-render path for the real MP4 (silent by default)
* deterministic Reel caption, thumbnail, complete package ZIP + manifest

Nothing is published, scheduled externally, pushed or sent to any network or
paid service. Completed packages/outputs are never deleted by later jobs.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import time
import uuid
import zipfile
from datetime import date
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from analytics.services import (
    m3,
    m5_projects,
    m6_copy,
    m6_exports,
    m7_generate,
    m9_audio,
    m9_convert,
    m9_studio,
    m9_studio_scenes,
    m9_video_templates as T,
)
from content.models import AudioAsset, ContentIdea, GenerationJob, GenerationPackage, IdeaActivity, Project, VideoComposition, VideoRenderVersion
from exports.models import ExportVersion

M98Error = m7_generate.M7Error

WEDNESDAY_FORMATS = [
    {"key": "post", "label": "Post", "short": "Single image post", "description": "Single 1080×1350 post graphic + square export, IG/FB captions, evidence validation."},
    {"key": "carousel", "label": "Carousel", "short": "Coherent carousel", "description": "Editable multi-slide carousel project + native M6 export ZIP, captions and copy validation."},
    {"key": "reel", "label": "Reel", "short": "Vertical Reel", "description": "Editable vertical M9.4 Reel from a compatible M9.6 template (or M9.5 conversion) + real MP4 export. Silent by default; optional local audio."},
    {"key": "all", "label": "All Formats", "short": "Connected package", "description": "Post + Carousel + editable Reel with real MP4 + Story graphic + IG/FB/Reel captions + thumbnail + complete package ZIP from one pinned lineage."},
]
SUNDAY_FORMATS = [
    {"key": "single_reel", "label": "Single Matchup Reel", "short": "One-game vertical Reel", "description": "Editable vertical Reel for one selected confirmed matchup using a supported Sunday concept + real MP4. Silent by default; optional local audio."},
    {"key": "three_games", "label": "Three Games to Watch", "short": "Multi-game Reel", "description": "Editable T08 Reel for the selected confirmed fixtures, with accurate One/Two/Three Games to Watch labels + real MP4."},
    {"key": "carousel", "label": "Carousel", "short": "Fixture-ordered carousel", "description": "Editable Sunday carousel project with chosen primary/complementary angles + native M6 export ZIP."},
    {"key": "all", "label": "All Formats", "short": "Connected package", "description": "Post + Carousel + editable Reel with real MP4 (Three Games/Two Games/One Game or Single Matchup for one fixture) + Story graphic + IG/FB/Reel captions + thumbnail + complete package ZIP."},
]
FORMAT_LABELS = {x["key"]: x["label"] for x in WEDNESDAY_FORMATS + SUNDAY_FORMATS}
AUDIO_PRESETS = [
    {"key": "music_bed", "label": "Subtle local music bed", "description": "Built-in original non-vocal loop, −14 dB, loop on, short fades, master −1 dB."},
    {"key": "music_and_stings", "label": "Music bed + opening/closing accents", "description": "Built-in loop plus subtle opening sting at frame 0 and closing button on the last scene."},
]
STYLES = [{"key": s["key"], "label": s["label"], "description": s["description"]} for s in m9_convert.STYLES]
QUIZ_TEMPLATES = set(T.QUIZ_TEMPLATE_IDS)


def _bool(value, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in ("1", "true", "yes", "on")


def _plain(value) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _pct(progress: int) -> int:
    return max(0, min(99, int(progress)))


def _generated_root() -> Path:
    return Path(settings.DATA_ROOT) / "exports" / "m9" / "generate" / "packages"


def _safe_slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(value or "").lower()).strip("_")[:60] or "package"


# ---------------------------------------------------------------------------
# Request normalization / format options
# ---------------------------------------------------------------------------

def is_package_request(request) -> bool:
    if not isinstance(request, dict):
        return False
    if request.get("workflow") == "m9_8" or request.get("m98") or request.get("package") is True:
        return True
    return any(k in request for k in ("format", "m98_format", "formats"))


def format_options(series: str) -> list[dict]:
    return list(WEDNESDAY_FORMATS if series == m7_generate.WEDNESDAY_SERIES else SUNDAY_FORMATS)


def normalize_format(series: str, request: dict) -> str:
    raw = request.get("format")
    if raw in (None, "") and isinstance(request.get("formats"), list) and request["formats"]:
        raw = request["formats"][0]
    raw = request.get("m98_format") or raw
    key = str(raw or "").strip().lower().replace("-", "_").replace(" ", "_")
    allowed = [x["key"] for x in format_options(series)]
    if not key:
        return "carousel"
    aliases = {
        "single": "post" if series == m7_generate.WEDNESDAY_SERIES else "single_reel",
        "single_image": "post",
        "single_post": "post",
        "all_formats": "all",
        "package": "all",
        "video": "reel",
        "vertical": "reel",
        "reel_only": "reel",
        "single_matchup": "single_reel",
        "single_matchup_reel": "single_reel",
        "three": "three_games",
        "three_games_to_watch": "three_games",
        "multi_game": "three_games",
        "multi": "three_games",
    }
    key = aliases.get(key, key)
    if key not in allowed:
        raise M98Error(f"Unsupported {series} format “{raw}”. Choose one of: {', '.join(allowed)}.", status=422, code="invalid_format", details={"formats": allowed})
    return key


def normalize_reel_settings(series: str, request: dict) -> dict:
    rs = request.get("reel") if isinstance(request.get("reel"), dict) else {}
    audio_req = request.get("audio") if isinstance(request.get("audio"), dict) else {}
    style = str(rs.get("style") or request.get("reel_style") or "editorial").strip().lower()
    if style not in T.STYLE_KEYS:
        raise M98Error(f"Unknown animation style “{style}”. Choose editorial, punchy or cinematic.", status=422, code="invalid_style", details={"styles": T.STYLE_KEYS})
    dur_raw = rs.get("duration_seconds", rs.get("duration", request.get("reel_duration_seconds")))
    duration = None
    if dur_raw not in (None, ""):
        try:
            duration = int(dur_raw)
            if isinstance(dur_raw, float) and not float(dur_raw).is_integer():
                raise ValueError()
        except (TypeError, ValueError) as exc:
            raise M98Error("reel duration_seconds must be an integer number of seconds.", status=422, code="invalid_duration") from exc
        if duration not in (15, 20, 25, 30, 45, 60):
            raise M98Error("reel duration_seconds must be one of 15, 20, 25, 30, 45 or 60 seconds.", status=422, code="invalid_duration", details={"allowed": [15, 20, 25, 30, 45, 60]})
    tid = rs.get("template_id") or request.get("reel_template_id")
    template_id = str(tid).strip().upper() if tid not in (None, "") else None
    if template_id is not None and template_id not in T.TEMPLATE_ORDER:
        raise M98Error(f"Unknown video template “{tid}”.", status=422, code="invalid_template", details={"templates": T.TEMPLATE_ORDER})
    route = str(rs.get("route") or request.get("reel_route") or "auto").strip().lower()
    if route not in ("auto", "template", "conversion"):
        raise M98Error("reel route must be auto, template or conversion.", status=422, code="invalid_reel_route")
    audio_enabled = _bool(rs.get("audio_enabled", request.get("audio_enabled", audio_req.get("enabled", False))))
    preset = str(rs.get("audio_preset") or request.get("audio_preset") or audio_req.get("preset") or "music_bed").strip().lower()
    if audio_enabled and preset not in {p["key"] for p in AUDIO_PRESETS}:
        raise M98Error(f"Unknown audio preset “{preset}”. Choose music_bed or music_and_stings.", status=422, code="invalid_audio_preset", details={"presets": [p["key"] for p in AUDIO_PRESETS]})
    preset_key = str(rs.get("conversion_preset") or request.get("conversion_preset") or "").strip().lower() or None
    if preset_key is not None and preset_key not in {p["key"] for p in m9_convert.PRESETS}:
        raise M98Error(f"Unknown conversion preset “{preset_key}”.", status=422, code="invalid_conversion_preset")
    return {
        "template_id": template_id, "duration_seconds": duration, "style": style, "route": route,
        "audio_enabled": audio_enabled, "audio_preset": preset if audio_enabled else "silent",
        "conversion_preset": preset_key,
    }


def _idea_row(bundle: dict | None, idea_id: int) -> dict:
    row = T.registry_map().get(int(idea_id))
    if row is None:
        raise M98Error(f"Canonical idea #{idea_id} was not found in the 90-idea registry.", status=404, code="unknown_idea")
    return row


def _is_quiz_idea(idea_id: int) -> bool:
    row = T.registry_map().get(int(idea_id)) or {}
    return row.get("chart_type") in ("quiz_reveal", "clue_reveal")


def reel_compatibility_options(idea_id: int, bundle: dict, *, fixture: dict | None = None, exclude_t08: bool = True) -> dict:
    """Test real M9.6 template compatibility for one idea (optionally with a fixture)."""
    comp = T.idea_compatibility(int(idea_id), bundle)
    supported = []
    for tid in comp.get("supported_ids") or []:
        if exclude_t08 and tid == "T08":
            continue
        info = comp["supported"][tid]
        ok_durations = []
        for dur in info["durations"]:
            payload = {"idea_id": int(idea_id), "duration_seconds": dur, "style": "editorial"}
            if fixture is not None:
                payload["fixture_id"] = fixture.get("id") if isinstance(fixture, dict) else fixture
            try:
                T.compile_template(tid, payload, bundle=bundle, render_doc=False)
                ok_durations.append(dur)
            except Exception:  # noqa: BLE001
                continue
        if ok_durations:
            default_dur = info.get("default_seconds") if info.get("default_seconds") in ok_durations else ok_durations[0]
            supported.append({"id": tid, "title": info.get("title"), "durations": ok_durations, "default_seconds": default_dur, "recommended": tid in (comp.get("recommended") or [])})
    # For quiz ideas keep quiz templates first so auto-selection preserves secrecy.
    if _is_quiz_idea(idea_id):
        supported.sort(key=lambda x: (0 if x["id"] in QUIZ_TEMPLATES else 1, 0 if x["recommended"] else 1))
    else:
        supported.sort(key=lambda x: (0 if x["recommended"] else 1, 0 if x["id"] in (comp.get("recommended") or []) else 1))
    default = supported[0] if supported else None
    return {
        "idea_id": int(idea_id), "is_quiz": _is_quiz_idea(idea_id),
        "availability": comp.get("availability"),
        "supported": supported, "supported_ids": [s["id"] for s in supported],
        "recommended": [s["id"] for s in supported if s["recommended"]][:2],
        "default_template_id": default["id"] if default else None,
        "default_duration_seconds": default["default_seconds"] if default else None,
        "fixture_id": (fixture.get("id") if isinstance(fixture, dict) else fixture),
    }


def _t08_option(bundle: dict, fixture_ids: list[int] | None = None) -> dict:
    ids = [int(x) for x in (fixture_ids or [])]
    count = len(ids)
    title = {1: "One Game to Watch", 2: "Two Games to Watch", 3: "Three Games to Watch"}.get(count, "Three Games to Watch")
    info = {"template_id": "T08", "title": title, "durations": [60], "default_seconds": 60, "fixture_count": count, "supported": True, "error": ""}
    if ids:
        try:
            compiled = T.compile_template("T08", {"fixture_ids": ids[:3], "duration_seconds": 60, "style": "editorial"}, bundle=bundle, render_doc=False)
            info["title"] = compiled["source_meta"].get("template_title") or title
            info["fixture_ids"] = compiled["source_meta"].get("fixture_ids") or ids[:3]
        except Exception as exc:  # noqa: BLE001
            info["supported"] = False
            info["error"] = getattr(exc, "message", str(exc))
    return info


def format_options_payload(series: str, *, idea_id: int | None = None, fixture_id: int | None = None, fixture_ids: list[int] | None = None, bundle: dict | None = None) -> dict:
    series = str(series or "").strip().lower()
    if series not in (m7_generate.WEDNESDAY_SERIES, m7_generate.SUNDAY_SERIES):
        raise M98Error("series must be wednesday or sunday.", status=400, code="invalid_series")
    bundle = bundle or m7_generate.load_validated_bundle()[0]
    payload = {
        "ok": True, "series": series, "formats": format_options(series),
        "default_format": "carousel", "styles": STYLES,
        "audio": {"default": "silent", "presets": [{"key": "silent", "label": "Silent export (default)", "description": "No audio stream; existing silent default."}] + AUDIO_PRESETS},
        "reel": None,
    }
    if series == m7_generate.WEDNESDAY_SERIES and idea_id:
        try:
            payload["reel"] = reel_compatibility_options(int(idea_id), bundle, exclude_t08=True)
        except Exception as exc:  # noqa: BLE001
            payload["reel"] = {"idea_id": int(idea_id), "supported": [], "supported_ids": [], "recommended": [], "error": getattr(exc, "message", str(exc))}
    if series == m7_generate.SUNDAY_SERIES:
        payload["three_games"] = _t08_option(bundle, fixture_ids)
        if idea_id and fixture_id:
            try:
                payload["reel"] = reel_compatibility_options(int(idea_id), bundle, fixture={"id": int(fixture_id)}, exclude_t08=True)
                payload["reel"]["fixture_id"] = int(fixture_id)
            except Exception as exc:  # noqa: BLE001
                payload["reel"] = {"idea_id": int(idea_id), "fixture_id": int(fixture_id), "supported": [], "supported_ids": [], "recommended": [], "error": getattr(exc, "message", str(exc))}
    return payload


def reel_preview_payload(series: str, payload: dict, *, bundle: dict | None = None) -> dict:
    """Preview a Reel template/compilation + style/timing without saving anything."""
    series = str(series or payload.get("series") or "").strip().lower()
    if series not in (m7_generate.WEDNESDAY_SERIES, m7_generate.SUNDAY_SERIES):
        raise M98Error("series must be wednesday or sunday.", status=400, code="invalid_series")
    bundle = bundle or m7_generate.load_validated_bundle()[0]
    settings = normalize_reel_settings(series, {"reel": payload.get("reel") if isinstance(payload.get("reel"), dict) else payload})
    fixture_ids = [int(x) for x in payload.get("fixture_ids")] if isinstance(payload.get("fixture_ids"), list) and payload.get("fixture_ids") else None
    fixture_id = payload.get("fixture_id")
    idea_id = payload.get("idea_id")
    if fixture_ids:
        if (settings["template_id"] and settings["template_id"] != "T08") or settings["route"] == "conversion":
            raise M98Error("Multi-game Sunday Reels use the Three Games to Watch template (T08).", status=422, code="incompatible_template")
        dur = settings["duration_seconds"] or 60
        if dur != 60:
            raise M98Error("T08 Three Games to Watch supports 60 seconds only.", status=422, code="duration_conflict", details={"template_id": "T08", "supported_durations": [60], "requested": dur})
        compiled = T.compile_template("T08", {"fixture_ids": fixture_ids[:3], "fixture_id": fixture_id, "duration_seconds": 60, "style": settings["style"]}, bundle=bundle, render_doc=True)
        return {
            "ok": True, "series": series, "template_id": "T08", "template_title": compiled["source_meta"].get("template_title"),
            "duration_seconds": 60, "style": settings["style"], "html": compiled["html"], "meta": compiled["meta"],
            "fit": compiled["fit"], "fixture_ids": compiled["source_meta"].get("fixture_ids"), "fixture_count": compiled["source_meta"].get("fixture_count"),
            "is_quiz": False, "source_meta": {k: compiled["source_meta"].get(k) for k in ("template_id", "template_title", "fixture_id", "fixture_ids", "fixture_count", "week_start", "week_end", "source_snapshot_id")},
            "warnings": compiled["source_meta"].get("warnings") or [],
        }
    if idea_id in (None, ""):
        raise M98Error("idea_id is required for a single-idea Reel preview.", status=422, code="invalid_idea")
    options = reel_compatibility_options(int(idea_id), bundle, fixture={"id": int(fixture_id)} if fixture_id not in (None, "") else None)
    if settings["route"] == "conversion":
        raise M98Error("M9.5 conversion preview is available after the M7 draft source project exists; use template preview here.", status=422, code="conversion_preview_unavailable")
    if not options["supported"]:
        raise M98Error("No M9.6 template supports this idea/fixture in the frozen bundle; generation will fall back to M9.5 conversion.", status=422, code="incompatible_template", details={"supported_templates": [], "fallback": "m9_5_conversion"})
    tid, dur, _tmpl = _choose_template(options, settings)
    compile_payload = {"idea_id": int(idea_id), "duration_seconds": dur, "style": settings["style"]}
    if fixture_id not in (None, ""):
        compile_payload["fixture_id"] = int(fixture_id)
    compiled = T.compile_template(tid, compile_payload, bundle=bundle, render_doc=True)
    return {
        "ok": True, "series": series, "template_id": tid, "template_title": compiled["source_meta"].get("template_title") or compiled["template"].get("title"),
        "duration_seconds": dur, "style": settings["style"], "html": compiled["html"], "meta": compiled["meta"], "fit": compiled["fit"],
        "is_quiz": tid in QUIZ_TEMPLATES, "idea_id": int(idea_id), "fixture_id": int(fixture_id) if fixture_id not in (None, "") else None,
        "source_meta": {k: compiled["source_meta"].get(k) for k in ("template_id", "template_title", "fixture_id", "fixture_ids", "source_snapshot_id", "duration_seconds", "style")},
        "warnings": compiled["source_meta"].get("warnings") or [],
    }


def _choose_template(options: dict, settings: dict) -> tuple[str, int, dict]:
    supported = options.get("supported") or []
    by_id = {s["id"]: s for s in supported}
    tid_req = settings.get("template_id")
    dur_req = settings.get("duration_seconds")
    if not supported:
        if tid_req:
            raise M98Error(f"Template {tid_req} is not supported for idea #{options.get('idea_id')} in this snapshot.", status=422, code="incompatible_template", details={"supported_templates": [], "recommended": options.get("recommended") or [], "fallback": "m9_5_conversion"})
        raise M98Error("No M9.6 template supports this selection.", status=422, code="incompatible_template", details={"supported_templates": []})
    if tid_req:
        if tid_req not in by_id:
            raise M98Error(f"Template {tid_req} is not compatible with idea #{options.get('idea_id')} for this selection. Supported: {', '.join(by_id)}.", status=422, code="incompatible_template", details={"supported_templates": list(by_id), "requested": tid_req, "recommended": options.get("recommended") or []})
        tmpl = by_id[tid_req]
        if dur_req is not None and dur_req not in tmpl["durations"]:
            raise M98Error(f"{tid_req} {tmpl['title']} supports durations {tmpl['durations']} seconds; {dur_req}s is a duration conflict. Choose a supported duration.", status=422, code="duration_conflict", details={"template_id": tid_req, "supported_durations": tmpl["durations"], "requested": dur_req})
        return tid_req, (dur_req if dur_req is not None else tmpl["default_seconds"]), tmpl
    if dur_req is not None:
        tmpl = next((s for s in supported if dur_req in s["durations"]), None)
        if tmpl is None:
            raise M98Error(f"No compatible template supports {dur_req}s for this selection. Choose another duration or template; supported: " + ", ".join(f"{s['id']} {s['durations']}" for s in supported[:4]) + ".", status=422, code="duration_conflict", details={"supported": [{"id": s["id"], "durations": s["durations"]} for s in supported], "requested": dur_req})
        return tmpl["id"], dur_req, tmpl
    tmpl = supported[0]
    return tmpl["id"], tmpl["default_seconds"], tmpl


# ---------------------------------------------------------------------------
# Audio opt-in (M9.7 built-ins only; generated Reel composition only)
# ---------------------------------------------------------------------------

def _audio_plan_for(comp: VideoComposition, series: str, preset: str) -> dict:
    builtins = {a.key: a for a in m9_audio.ensure_builtin_audio_library()}
    music_key = "builtin-music-orange-pulse" if series == m7_generate.WEDNESDAY_SERIES else "builtin-music-blue-floor"
    music = builtins.get(music_key)
    if music is None:
        raise M98Error("Built-in local audio library is unavailable; run sync_audio_library.", status=500, code="audio_library_unavailable")
    scenes = comp.scenes or []
    last_scene = scenes[-1] if scenes else None
    plan = m9_audio.default_audio_plan()
    plan["enabled"] = True
    plan["master_gain_db"] = -1.0
    plan["music"] = {
        "asset_id": music.id, "offset_seconds": 0.3, "trim_start_seconds": 0.0, "trim_end_seconds": None,
        "gain_db": -14.0, "mute": False, "fade_in_seconds": 0.5, "fade_out_seconds": 0.8, "loop": True,
    }
    effects = []
    if preset == "music_and_stings":
        opening = builtins.get("builtin-sfx-opening")
        closing = builtins.get("builtin-sfx-closing")
        if opening:
            effects.append({"id": "m98-opening", "label": "Opening Sting", "asset_id": opening.id, "anchor": "timeline_frame", "scene_id": None, "frame_offset": 0, "timeline_frame": 0, "trim_start_seconds": 0.0, "trim_end_seconds": None, "gain_db": -8.0, "mute": False, "fade_in_seconds": 0.0, "fade_out_seconds": 0.0})
        if closing and last_scene:
            effects.append({"id": "m98-closing", "label": "Closing Button", "asset_id": closing.id, "anchor": "scene_start", "scene_id": last_scene["id"], "frame_offset": 0, "timeline_frame": 0, "trim_start_seconds": 0.0, "trim_end_seconds": None, "gain_db": -8.0, "mute": False, "fade_in_seconds": 0.0, "fade_out_seconds": 0.0})
    plan["effects"] = effects
    return plan


def apply_audio_preset(comp: VideoComposition, series: str, preset: str) -> dict:
    plan = _audio_plan_for(comp, series, preset)
    comp = m9_studio.save_composition(
        comp, {"scenes": comp.scenes, "controls": m9_studio._controls_from(comp), "audio": plan},
        note=f"M9.8 opt-in local audio preset: {preset}",
    )
    comp.refresh_from_db()
    state = m9_studio.serialize_composition(comp).get("audio") or {}
    resolved = state.get("resolved") or {}
    return {
        "enabled": True, "preset": preset, "audio_mode": state.get("audio_mode") or "audio",
        "plan": state.get("plan") or plan, "audible_track_count": resolved.get("audible_track_count"),
        "tracks": [{"role": t.get("role"), "asset_name": (t.get("asset") or {}).get("name"), "asset_key": None} for t in ([resolved.get("music"), resolved.get("narration")] + list(resolved.get("effects") or [])) if t],
        "warnings": state.get("warnings") or [], "peak_protection": resolved.get("peak_protection"),
    }


# ---------------------------------------------------------------------------
# Job progress / render / cleanup helpers
# ---------------------------------------------------------------------------

def _stage(job_id: int, progress: int, stage: str) -> None:
    GenerationJob.objects.filter(pk=job_id).update(progress=_pct(progress), stage=str(stage)[:160])
    job = GenerationJob.objects.only("cancel_requested", "status").get(pk=job_id)
    if job.cancel_requested:
        raise m7_generate.M7Cancelled("Generation cancelled by user.")


def _render_reel_composition(job: GenerationJob, comp: VideoComposition, *, progress_base: int = 74) -> VideoRenderVersion:
    """Start the existing M9.4 single-render path and wait (bounded, cancellable)."""
    job.refresh_from_db()
    if job.cancel_requested:
        raise m7_generate.M7Cancelled("Generation cancelled by user.")
    try:
        row = m9_studio.create_render(comp)
    except m9_studio.RenderConflictError as exc:
        raise M98Error(f"Reel MP4 export could not start: {exc}", status=409, code="render_busy") from exc
    except m9_audio.AudioError as exc:
        raise M98Error(f"Reel audio export cannot start: {exc.message}", status=exc.status, code=exc.code) from exc
    except m9_studio.StudioError as exc:
        raise M98Error(f"Reel export could not start: {exc.message}", status=exc.status, code=exc.code) from exc
    started = time.time()
    cancelled_by_job = False
    last_pct = -1
    active_states = ("queued", "preparing", "rendering", "encoding", "validating")
    terminal_states = ("completed", "failed", "cancelled")
    while True:
        row.refresh_from_db()
        job.refresh_from_db()
        if job.cancel_requested and row.status in active_states and not cancelled_by_job:
            cancelled_by_job = True
            try:
                m9_studio.cancel_render(comp, row.id)
            except Exception:  # noqa: BLE001
                pass
        if row.status in terminal_states:
            break
        if time.time() - started > 900.0:
            try:
                m9_studio.cancel_render(comp, row.id)
            except Exception:  # noqa: BLE001
                pass
            deadline = time.time() + 25.0
            while time.time() < deadline:
                row.refresh_from_db()
                if row.status in terminal_states:
                    break
                time.sleep(0.4)
            raise M98Error("Reel MP4 export timed out after 900 seconds. The queued render was cancelled; completed outputs were not touched.", status=504, code="render_timeout")
        pct = progress_base + int((max(0, min(100, row.progress)) / 100.0) * max(1, 94 - progress_base))
        if pct != last_pct:
            last_pct = pct
            stage_txt = row.stage or ("Queued for local render" if row.status == "queued" else "working locally")
            GenerationJob.objects.filter(pk=job.id).update(progress=_pct(pct), stage=f"Reel MP4 {row.progress}% ? {stage_txt}"[:160])
        time.sleep(0.45)
    if row.status == "cancelled" or cancelled_by_job or job.cancel_requested:
        # The queue worker cleans cancelled outputs itself.
        raise m7_generate.M7Cancelled("Generation cancelled by user.")
    if row.status != "completed":
        raise M98Error(f"Reel MP4 export failed: {row.error or 'unknown renderer error'}", status=500, code="render_failed", details={"render_id": row.id, "error": row.error})
    meta = row.metadata or {}
    validation = meta.get("validation") or {}
    if not validation.get("ok"):
        raise M98Error("Reel MP4 export failed structured validation: " + "; ".join((validation.get("errors") or ["unknown validation error"])[:5]), status=500, code="render_validation_failed", details={"render_id": row.id})
    return row


def _cleanup_created(created: dict) -> None:
    studio_root = (Path(settings.DATA_ROOT) / "exports" / "m9" / "studio").resolve()
    m6_root = (Path(settings.DATA_ROOT) / "exports" / "m6").resolve()
    for d in created.get("render_dirs") or []:
        try:
            p = Path(d).resolve()
            if p.is_dir() and (p == studio_root or studio_root in p.parents):
                shutil.rmtree(p, ignore_errors=True)
        except Exception:  # noqa: BLE001
            pass
    for rid in created.get("render_ids") or []:
        try:
            VideoRenderVersion.objects.filter(pk=rid).delete()
        except Exception:  # noqa: BLE001
            pass
    for eid in created.get("export_ids") or []:
        try:
            ev = ExportVersion.objects.filter(pk=eid).first()
            if ev is not None:
                for pth in (ev.out_dir, ev.zip_path):
                    if pth:
                        try:
                            p = Path(pth).resolve()
                            if m6_root in p.parents or m6_root == p:
                                if p.is_dir():
                                    shutil.rmtree(p, ignore_errors=True)
                                elif p.is_file():
                                    p.unlink(missing_ok=True)
                        except Exception:  # noqa: BLE001
                            pass
                ev.delete()
        except Exception:  # noqa: BLE001
            pass
    for cid in created.get("compositions") or []:
        try:
            VideoComposition.objects.filter(pk=cid).delete()
        except Exception:  # noqa: BLE001
            pass
    for pid in created.get("projects") or []:
        try:
            Project.objects.filter(pk=pid).delete()
        except Exception:  # noqa: BLE001
            pass
    pkg_id = created.get("package_id")
    if pkg_id:
        try:
            GenerationPackage.objects.filter(pk=pkg_id).delete()
        except Exception:  # noqa: BLE001
            pass


def cleanup_result(result: dict | None) -> None:
    if not isinstance(result, dict):
        return
    _cleanup_created({
        "projects": result.get("created_project_ids") or [],
        "export_ids": result.get("created_export_ids") or [],
        "compositions": result.get("created_composition_ids") or [],
        "render_ids": result.get("created_render_ids") or [],
        "render_dirs": result.get("created_render_dirs") or [],
        "package_id": result.get("package_id"),
    })
    pkg_dir = _generated_root() / f"package_{result.get('package_id')}" if result.get("package_id") else None
    if pkg_dir and pkg_dir.is_dir():
        shutil.rmtree(pkg_dir, ignore_errors=True)


# ---------------------------------------------------------------------------
# Project / export artifact helpers
# ---------------------------------------------------------------------------

def _make_m6_export(project: Project, fmt: str) -> dict:
    version = m6_exports.create_export_version(project, canvas_format=fmt, include_evidence_csv=False)
    data = m6_exports.serialize_version(version)
    out = {
        "export_id": version.id, "sequence_id": version.sequence_id, "format": fmt, "status": version.status,
        "error": version.error or "", "width": data.get("width"), "height": data.get("height"), "slide_count": data.get("slide_count"),
        "zip_url": data.get("zip_url") or "", "download_url": data.get("download_url") or "",
        "slides": data.get("slides") or [], "file_count": data.get("file_count") or 0,
        "files": data.get("files") or [], "out_dir": version.out_dir or "", "zip_path": version.zip_path or "",
        "validation": data.get("validation") or {}, "stale_warning": data.get("stale_warning") or "",
        "retry_of": data.get("retry_of"),
    }
    return out


def _ensure_export_ok(exp: dict) -> None:
    if exp.get("status") != "completed" or not exp.get("download_url"):
        raise M98Error(f"M6 {exp.get('format')} export failed: {exp.get('error') or 'export did not complete'}", status=422, code="export_failed", details={"export_id": exp.get("export_id"), "format": exp.get("format")})


def _filter_secret_copy(copy: dict, secret_tokens: list[str]) -> dict:
    """Remove reveal-slide copy (alt text / headline alternatives) for quiz projects from public package artifacts."""
    copy = dict(copy or {})
    if not secret_tokens:
        return copy
    low_tokens = [str(t).lower() for t in secret_tokens if t]

    def safe(value) -> bool:
        text = str(value or "").lower()
        return not any(tok in text for tok in low_tokens)

    alt_texts = copy.get("alt_texts") or {}
    if isinstance(alt_texts, dict):
        copy["alt_texts"] = {k: v for k, v in alt_texts.items() if safe(v)}
    elif isinstance(alt_texts, list):
        copy["alt_texts"] = [v for v in alt_texts if safe(v)]
    head_alts = copy.get("headline_alternatives") or []
    if isinstance(head_alts, list):
        copy["headline_alternatives"] = [h for h in head_alts if safe(h)]
    return copy


def _project_artifact(project: Project, validation: dict, exports: list[dict], *, role: str) -> dict:
    eff = m6_copy.effective_copy(project)
    copy_payload = {
        "captions": eff["captions"], "headline_alternatives": eff["headline_alternatives"],
        "hashtags": eff["copy_data"].get("hashtags") or [], "hashtags_text": eff["copy_data"].get("hashtags_text") or "",
        "source_attribution": eff["copy_data"].get("source_attribution") or "", "alt_texts": eff["copy_data"].get("alt_texts") or {},
        "engagement_question": eff["copy_data"].get("engagement_question") or "",
    }
    if _is_quiz_project(project):
        copy_payload = _filter_secret_copy(copy_payload, _quiz_tokens_for_project(project))
    return {
        "kind": role, "status": "completed", "project_id": project.id, "project_name": project.name, "project_kind": project.kind,
        "series": project.series, "snapshot_id": project.snapshot_id, "headline": project.headline, "subtitle": project.subtitle,
        "slide_count": len(project.slides or []) if project.kind == "carousel" else 1,
        "editor_url": f"/projects/{project.id}", "exports": exports,
        "primary_image_url": (exports[0]["slides"][0]["url"] if exports and exports[0].get("slides") else ""),
        "copy": copy_payload,
        "validation": {"ok": bool(validation.get("ok")), "issues": validation.get("issues") or [], "warnings": validation.get("warnings") or [], "quiz_hidden": bool(validation.get("quiz_hidden"))},
    }


def _export_first_slide_path(exp: dict) -> str:
    try:
        if exp.get("out_dir"):
            p = Path(exp["out_dir"]) / "slides" / "01.png"
            if p.is_file():
                return str(p)
    except Exception:  # noqa: BLE001
        pass
    return ""


def _project_thumbnail(artifact: dict) -> dict:
    for exp in artifact.get("exports") or []:
        if exp.get("format") == "story" or artifact["kind"] == "story":
            path = _export_first_slide_path(exp)
            if exp.get("slides"):
                s = exp["slides"][0]
                return {"url": s.get("url") or "", "path": path, "source": f"{artifact['kind']}_export", "width": s.get("width") or exp.get("width"), "height": s.get("height") or exp.get("height")}
    for exp in artifact.get("exports") or []:
        path = _export_first_slide_path(exp)
        if exp.get("slides"):
            s = exp["slides"][0]
            return {"url": s.get("url") or "", "path": path, "source": f"{artifact['kind']}_export", "width": s.get("width") or exp.get("width"), "height": s.get("height") or exp.get("height")}
    return {"url": "", "path": "", "source": "", "width": None, "height": None}


# ---------------------------------------------------------------------------
# Template / conversion Reel creation
# ---------------------------------------------------------------------------

def _template_display_title(compiled: dict, tid: str) -> str:
    return compiled.get("source_meta", {}).get("template_title") or compiled.get("template", {}).get("title") or T.get_spec(tid)["title"]


def _create_conversion_reel(project: Project, *, style: str, preferred_preset: str | None = None, name: str | None = None) -> tuple[VideoComposition, dict]:
    m5_projects.create_revision(project, "save", note="M9.8 package conversion source")
    project.refresh_from_db()
    attempted = []
    order = [preferred_preset] if preferred_preset else ["30", "45", "60", "15"]
    if preferred_preset:
        order = [preferred_preset]
    for preset in order:
        try:
            preview = m9_convert.conversion_preview({"project_id": project.id, "preset": preset, "style": style})
        except Exception as exc:  # noqa: BLE001
            attempted.append({"preset": preset, "fits": False, "message": getattr(exc, "message", str(exc))})
            continue
        fit = preview.get("fit") or {}
        if not fit.get("fits"):
            attempted.append({"preset": preset, "fits": False, "message": fit.get("message") or "duration conflict"})
            continue
        payload = {"project_id": project.id, "preset": preset, "style": style}
        if name:
            payload["name"] = name
        comp, created = m9_convert.create_converted_composition(payload)
        if not created:
            # Existing conversion idempotency match would mean reusing a prior composition; never silently reuse across jobs.
            raise M98Error("M9.5 conversion returned an existing composition; start a new source project for a fresh Reel.", status=409, code="conversion_not_fresh")
        return comp, {"route": "m9_5_conversion", "template_id": None, "template_title": f"M9.5 Converted Reel ({preset}s, {style})", "preset": preset, "style": style, "conversion_key": comp.conversion_key, "attempted": attempted}
    hint = attempted[-1].get("message") if attempted else "no conversion preset fits"
    code = "duration_conflict" if preferred_preset else "conversion_unavailable"
    raise M98Error(f"M9.5 conversion could not fit this source at the requested preset/style: {hint}", status=422, code=code, details={"attempted": attempted})


def _reel_caption(comp: VideoComposition, *, series: str, template_id: str | None, source_attribution: str, hashtags: list[str], is_quiz: bool = False) -> dict:
    scenes = comp.scenes or []
    hook_copy = (scenes[0].get("copy") if scenes else {}) or {}
    close_copy = (scenes[-1].get("copy") if scenes else {}) or {}
    if is_quiz and template_id in QUIZ_TEMPLATES:
        if template_id == "T13":
            headline = "Guess the Team: Three Clues"
            sub = "Three clues. One team. The identity stays hidden until the reveal."
        elif template_id == "T14":
            headline = "Blind Comparison: Two Hidden Statistical Fingerprints"
            sub = "Two players. Two stat lines. The names stay hidden until the reveal."
        else:
            headline = "Guess the Player: Two Hidden Stat Lines"
            sub = "Two players. Two stat lines. The names stay hidden until the reveal."
        question = "Which clue gave it away? Watch the reveal in the Reel." if template_id == "T13" else "Which stat line gave it away? Watch the reveal in the Reel."
    else:
        headline = _plain(hook_copy.get("headline"))[:180]
        sub = _plain(hook_copy.get("subhead") or "")[:260]
        if template_id in QUIZ_TEMPLATES:
            # Conversion/other route with a quiz concept: never echo raw quiz evidence copy into captions.
            headline = "Quiz: can you solve it before the reveal?"
            sub = "Read the clues in the Reel. The answer appears only in the separate reveal scene."
        question = _plain(close_copy.get("question") or "")[:160]
    tail = question or "Watch the evidence in this Reel."
    text = _plain(" ".join(x for x in [f"{headline}." if headline and not headline.endswith((".", "?", "!")) else headline, sub, tail, source_attribution, " ".join(hashtags)] if x))
    return {"text": text, "headline": headline, "subhead": sub, "question": tail, "is_quiz": bool(is_quiz), "template_id": template_id, "hashtags": hashtags}


def _secret_tokens_for_quiz(comp: VideoComposition) -> list[str]:
    tokens: list[str] = []
    dataset = comp.dataset or {}
    stages = dataset.get("stage_data") or {}
    for key, val in stages.items():
        if not isinstance(val, dict) or val.get("type") != "reveal":
            continue
        data = val.get("data") or {}
        answer = _plain(data.get("answer_text") or "")
        generic = {"player", "players", "team", "teams", "left", "right", "reveal", "answer"}
        # Quiz answers may read "Player One (Team) and Player Two (Team)." ? team names are public
        # fixture context, so only the player identities before the parentheses are secret.
        named = re.findall(r"([A-Za-z][A-Za-z'\u2019.\-]+(?:\s+[A-Za-z][A-Za-z'\u2019.\-]+)+)\s*\(", answer)
        secret_text = " ".join(named) if named else answer
        for chunk in re.split(r"[^A-Za-z0-9]+", secret_text):
            c = chunk.strip()
            if len(c) >= 4 and c.lower() not in generic and c not in tokens:
                tokens.append(c)
        if named:
            for phrase in named:
                ph = _plain(phrase)
                if len(ph) >= 4 and ph not in tokens:
                    tokens.insert(0, ph)
        elif answer and len(answer) >= 4 and answer not in tokens:
            tokens.insert(0, answer)
        for side in ("left", "right"):
            label = _plain((data.get(side) or {}).get("label") or "")
            if label and label.lower() not in generic and not label.lower().startswith('player ') and len(label) >= 4 and label not in tokens:
                tokens.append(label)
    return tokens


def _quiz_secrecy_check(comp: VideoComposition, template_id: str | None, public_blobs: list[str]) -> dict:
    if template_id not in QUIZ_TEMPLATES:
        return {"quiz": False, "answer_in_captions": False, "answer_in_public_lineage": False, "thumbnail_scene_kind": (comp.scenes[0].get("kind") if comp.scenes else None)}
    tokens = _secret_tokens_for_quiz(comp)
    blob = " \n ".join(str(x or "") for x in public_blobs)
    low = blob.lower()
    leaked = [t for t in tokens if t.lower() in low]
    scenes = comp.scenes or []
    first_kind = scenes[0].get("kind") if scenes else None
    first_dur = float(scenes[0].get("duration") or 0) if scenes else 0.0
    meta = m9_studio_scenes.composition_meta(scenes)
    sample_start = float((meta.get("sample_times") or {}).get("start", 1.2)) if isinstance(meta.get("sample_times"), dict) else 1.2
    return {
        "quiz": True, "template_id": template_id, "secret_token_count": len(tokens),
        "leaked_tokens": leaked[:5], "answer_in_captions": bool(leaked), "answer_in_public_lineage": bool(leaked),
        "thumbnail_scene_kind": first_kind, "thumbnail_scene_duration": first_dur, "thumbnail_safe": bool(first_kind == "hook" and first_dur > 0),
    }


def _extract_hook_thumbnail(mp4_path: Path, out_dir: Path, at_seconds: float) -> tuple[Path | None, str]:
    """Extract a full-resolution 1080x1920 hook-frame thumbnail from the real Reel MP4."""
    try:
        if not mp4_path or not Path(mp4_path).is_file() or Path(mp4_path).stat().st_size < 2000 or not out_dir.is_dir():
            return None, ""
        out = out_dir / "thumbnail_1080x1920.png"
        cmd = [m9_audio._ffmpeg(), "-y", "-v", "error", "-ss", f"{max(0.0, float(at_seconds)):.3f}", "-i", str(mp4_path), "-frames:v", "1", "-vf", "scale=1080:1920:flags=lanczos", str(out)]
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
        if proc.returncode == 0 and out.is_file() and out.stat().st_size > 10000:
            return out, f"/studio-exports/m9/studio/{out_dir.name}/thumbnail_1080x1920.png"
    except Exception:  # noqa: BLE001
        pass
    return None, ""


def _reel_artifact_from_row(comp, compiled: dict | None, row, *, template_id: str | None, template_title: str, route: str, route_meta: dict, duration: float, total_frames: int, style: str, audio_state: dict, caption_info: dict, warnings: list[str], secrecy: dict) -> dict:
    rm = copy.deepcopy(row.metadata or {})
    frame_urls = rm.get("frame_urls") or {}
    out_dir = Path(row.output_dir)
    thumb_path = out_dir / "validation_frames" / "start.png"
    sample_start = float(((rm.get("sample_times") or {}).get("start")) or 1.2)
    extracted, extracted_url = _extract_hook_thumbnail(Path(row.mp4_path), out_dir, sample_start)
    thumb_source = "reel_render_start_frame"
    if extracted is not None:
        thumb_path = extracted
        thumb_source = "reel_mp4_hook_frame_1080x1920"
    validation = rm.get("validation") or {}
    audio_mode = "audio" if (audio_state or {}).get("enabled") else "silent"
    return {
        "kind": "reel", "status": "completed", "composition_id": comp.id, "composition_name": comp.name,
        "template_key": comp.template_key, "template_id": template_id, "template_title": template_title,
        "route": route, "duration_seconds": round(float(duration), 4), "total_frames": int(total_frames),
        "style": style, "series": comp.series, "snapshot_id": comp.snapshot_id,
        "editor_url": f"/video/{comp.id}", "preview_url": f"/studio-api/v1/m9/studio/compositions/{comp.id}/preview/",
        "audio_mode": audio_mode, "audio": audio_state,
        "render": {
            "render_id": row.id, "status": row.status, "sequence_id": row.sequence_id,
            "mp4_url": row.mp4_url, "mp4_path": str(row.mp4_path),
            "download_url": f"/studio-api/v1/m9/studio/compositions/{comp.id}/renders/{row.id}/download/",
            "frames": rm.get("frames"), "fps": rm.get("fps"), "duration": rm.get("duration"), "width": rm.get("width"), "height": rm.get("height"),
            "bytes": rm.get("bytes"), "render_seconds": rm.get("render_seconds"), "audio_mix_seconds": rm.get("audio_mix_seconds"),
            "audio_mode": rm.get("audio_mode"), "audio_tracks_count": rm.get("audio_tracks_count"),
            "audio_summary": rm.get("audio_summary"), "audio_validation": rm.get("audio_validation"),
            "validation": {"ok": bool(validation.get("ok")), "checks": validation.get("checks") or {}, "errors": validation.get("errors") or [], "duration_within_one_frame": validation.get("duration_within_one_frame")},
            "frame_urls": frame_urls, "sample_times": rm.get("sample_times") or {},
        },
        "thumbnail": {"url": (extracted_url or frame_urls.get("start") or ""), "path": str(thumb_path) if thumb_path.is_file() else "", "source": thumb_source, "width": 1080, "height": 1920, "sample_time_seconds": round(sample_start, 3)},
        "caption": (caption_info or {}).get("text") or "", "caption_meta": caption_info or {},
        "secrecy": secrecy or {}, "warnings": warnings or [], "route_meta": route_meta or {},
    }


def _build_reel(
    job: GenerationJob, created: dict, bundle: dict, *, series: str, name: str,
    settings: dict, idea_id: int | None = None, fixture_id: int | None = None,
    fixture_ids: list[int] | None = None, options: dict | None = None,
    source_project: Project | None = None, source_project_factory=None,
    source_attribution: str = "", hashtags: list[str] | None = None,
    progress_base: int = 70,
) -> tuple[dict, VideoComposition]:
    hashtags = hashtags or []
    _stage(job.id, max(1, progress_base - 8), "Selecting a real compatible M9.6 template (or M9.5 conversion)")
    route_meta: dict = {}
    template_id: str | None = None
    compiled: dict | None = None
    comp: VideoComposition | None = None
    warnings: list[str] = []
    if fixture_ids:
        # Multi-game Sunday show: T08 (accurate 1/2/3-game labels) or explicit conversion.
        if settings["route"] == "conversion":
            pass
        elif settings["template_id"] and settings["template_id"] != "T08":
            raise M98Error(f"Template {settings['template_id']} is not compatible with a multi-game Sunday Reel. Use T08 Three Games to Watch or route=conversion.", status=422, code="incompatible_template", details={"supported_templates": ["T08"]})
        elif settings["duration_seconds"] not in (None, 60):
            raise M98Error("Three Games to Watch supports 60 seconds only; choose 60s or use conversion.", status=422, code="duration_conflict", details={"template_id": "T08", "supported_durations": [60], "requested": settings["duration_seconds"]})
        elif settings["route"] != "conversion":
            try:
                compiled_info = T.compile_template("T08", {"fixture_ids": list(fixture_ids)[:3], "fixture_id": fixture_id, "duration_seconds": 60, "style": settings["style"]}, bundle=bundle, render_doc=True)
                comp, compiled = T.create_template_composition({"template_id": "T08", "fixture_ids": list(fixture_ids)[:3], "fixture_id": fixture_id, "duration_seconds": 60, "style": settings["style"], "name": name}, bundle=bundle)
                created["compositions"].append(comp.id)
                template_id = "T08"
                route_meta = {"route": "m9_6_template", "template_id": "T08", "template_title": _template_display_title(compiled, "T08"), "style": settings["style"], "duration_seconds": 60, "fixture_ids": compiled["source_meta"].get("fixture_ids"), "fixture_count": compiled["source_meta"].get("fixture_count"), "is_quiz": False}
                warnings.extend(compiled["source_meta"].get("warnings") or [])
            except Exception as exc:  # noqa: BLE001
                if settings["template_id"] == "T08":
                    raise M98Error(f"T08 Three Games to Watch could not compile for the selected fixtures: {getattr(exc, 'message', str(exc))}", status=getattr(exc, "status", 422), code=getattr(exc, "code", "incompatible_template")) from exc
                warnings.append(f"M9.6 T08 could not compile for the selected fixtures ({getattr(exc, 'message', str(exc))}); using M9.5 conversion.")
    if comp is None:
        if settings["route"] == "template" and not fixture_ids:
            # explicit template route: errors handled in _choose_template; no template fallback
            pass
        options = options or (reel_compatibility_options(int(idea_id), bundle, fixture={"id": fixture_id} if fixture_id is not None else None) if idea_id is not None else {"supported": []})
        use_conversion = settings["route"] == "conversion"
        choose_error = None
        if not use_conversion:
            if not options.get("supported"):
                if settings["template_id"]:
                    raise M98Error(f"Template {settings['template_id']} is not supported for this selection; use route=conversion if you want an M9.5 converted Reel.", status=422, code="incompatible_template", details={"supported_templates": []})
                use_conversion = True
                warnings.append("No M9.6 template supports this selection in the frozen bundle; using M9.5 conversion from the generated Draft.")
            else:
                try:
                    template_id, dur, tmpl = _choose_template(options, settings)
                except M98Error as exc:
                    if settings["template_id"] or settings["duration_seconds"] is not None:
                        raise
                    choose_error = exc
                    use_conversion = True
                    warnings.append(f"M9.6 template could not compile ({exc.message}); using M9.5 conversion.")
        if not use_conversion and template_id:
            chosen = next(s for s in options["supported"] if s["id"] == template_id)
            duration = int(settings["duration_seconds"]) if settings["duration_seconds"] is not None else int(chosen["default_seconds"])
            compile_payload = {"idea_id": int(idea_id), "duration_seconds": duration, "style": settings["style"]}
            if fixture_id is not None:
                compile_payload["fixture_id"] = int(fixture_id)
            try:
                compiled = T.compile_template(template_id, compile_payload, bundle=bundle, render_doc=True)
                comp, compiled = T.create_template_composition({"template_id": template_id, "idea_id": int(idea_id), "fixture_id": fixture_id, "duration_seconds": duration, "style": settings["style"], "name": name}, bundle=bundle)
                created["compositions"].append(comp.id)
                route_meta = {"route": "m9_6_template", "template_id": template_id, "template_title": _template_display_title(compiled, template_id), "style": settings["style"], "duration_seconds": duration, "supported_templates": options.get("supported_ids") or [], "recommended": options.get("recommended") or [], "is_quiz": template_id in QUIZ_TEMPLATES}
                warnings.extend(compiled["source_meta"].get("warnings") or [])
            except Exception as exc:  # noqa: BLE001
                if settings["template_id"] or settings["duration_seconds"] is not None:
                    raise M98Error(f"M9.6 template {template_id} could not compile: {getattr(exc, 'message', str(exc))}", status=getattr(exc, "status", 422), code=getattr(exc, "code", "incompatible_template")) from exc
                warnings.append(f"M9.6 template {template_id} could not compile ({getattr(exc, 'message', str(exc))}); using M9.5 conversion.")
                comp = None
                use_conversion = True
        if comp is None:
            if source_project is None and source_project_factory is not None:
                source_project = source_project_factory()
            if source_project is None:
                raise M98Error("M9.5 conversion needs a saved Draft source project; none was available for this selection.", status=422, code="conversion_source_missing")
            conv_name = name
            comp, conv_meta = _create_conversion_reel(source_project, style=settings["style"], preferred_preset=settings.get("conversion_preset"), name=conv_name)
            created["compositions"].append(comp.id)
            route_meta = {**conv_meta, "fixture_ids": fixture_ids, "fixture_count": len(fixture_ids) if fixture_ids else None, "is_quiz": False, "source_project_id": source_project.id, "source_project_name": source_project.name, "source_project_editor_url": f"/projects/{source_project.id}"}
            warnings.extend([f"M9.5 conversion preset {conv_meta['preset']}s selected ({len(conv_meta.get('attempted') or [])} earlier preset conflict(s))."] if conv_meta.get("attempted") else [])
    assert comp is not None
    template_id = route_meta.get("template_id")
    template_title = route_meta.get("template_title") or comp.template_key
    is_quiz = bool(route_meta.get("is_quiz"))
    # Optional opt-in M9.7 audio (new generated composition only).
    audio_state: dict = {"enabled": False, "preset": "silent", "audio_mode": "silent"}
    if settings.get("audio_enabled"):
        _stage(job.id, max(1, progress_base - 3), "Applying opt-in local Audio Library preset (M9.7 built-ins)")
        audio_state = apply_audio_preset(comp, series, settings["audio_preset"])
        comp.refresh_from_db()
    else:
        comp.refresh_from_db()
        audio_state = {"enabled": False, "preset": "silent", "audio_mode": "silent"}
    meta = m9_studio_scenes.composition_meta(comp.scenes)
    caption_info = _reel_caption(comp, series=series, template_id=template_id, source_attribution=source_attribution, hashtags=hashtags, is_quiz=is_quiz)
    secrecy = _quiz_secrecy_check(comp, template_id, [caption_info["text"]])
    if is_quiz and (secrecy.get("answer_in_captions") or secrecy.get("answer_in_public_lineage")):
        raise M98Error("Generated quiz Reel caption would reveal the hidden answer before the separate reveal; generation refused.", status=422, code="quiz_leak")
    _stage(job.id, progress_base, f"Starting real MP4 render ({template_title}, {float(meta['duration']):.1f}s)")
    row = _render_reel_composition(job, comp, progress_base=progress_base + 2)
    created["render_ids"].append(row.id)
    created["render_dirs"].append(row.output_dir)
    artifact = _reel_artifact_from_row(
        comp, compiled, row, template_id=template_id, template_title=template_title, route=route_meta.get("route") or "m9_6_template",
        route_meta=route_meta, duration=float(meta["duration"]), total_frames=int(meta["total_frames"]), style=settings["style"],
        audio_state=audio_state, caption_info=caption_info, warnings=warnings, secrecy=secrecy,
    )
    return artifact, comp


# ---------------------------------------------------------------------------
# Source attribution / captions assembly
# ---------------------------------------------------------------------------

def _record_create_activity(idea_id: int, *, snapshot_id, project_id: int | None = None) -> None:
    try:
        from analytics import m4_api
        m4_api._ensure_registry_rows()
        idea = ContentIdea.objects.filter(permanent_id=int(idea_id)).first()
        if idea:
            IdeaActivity.objects.create(
                idea=idea, kind="create", snapshot_id=snapshot_id,
                metadata={"source": "m9_8_package", "project_id": project_id, "snapshot_id": snapshot_id},
            )
    except Exception:  # noqa: BLE001
        pass


def _bundle_source_attribution(bundle: dict) -> str:
    src = bundle.get("source") or {}
    snap = bundle.get("snapshot") or {}
    label = src.get("label") or "Catch & Stats"
    data_date = src.get("data_date") or (snap.get("created_at") or "")[:10]
    season = src.get("season_label") or bundle.get("season", {}).get("label") or snap.get("season_title") or ""
    sid = snap.get("id")
    parts = [f"Source: {label}"]
    if data_date:
        parts.append(str(data_date))
    if season:
        parts.append(str(season))
    return " — ".join(parts)


def _hashtags_for(series: str, extra: list[str] | None = None) -> list[str]:
    base = ["#CatchAndStats", "#EuroLeague", "#StatDrop" if series == m7_generate.WEDNESDAY_SERIES else "#MatchupWatch"]
    out = list(base)
    for tag in extra or []:
        if tag and tag not in out:
            out.append(tag)
    return out


def _is_quiz_project(project: Project | None) -> bool:
    if project is None:
        return False
    try:
        return bool(m6_copy._is_quiz_project(project))
    except Exception:  # noqa: BLE001
        return False


def _quiz_tokens_for_project(project: Project | None) -> list[str]:
    if not _is_quiz_project(project):
        return []
    toks: list[str] = []
    try:
        for t in m6_copy.quiz_answer_tokens(project):
            t = _plain(t)
            if len(t) >= 3 and t not in toks and " " not in t:
                toks.append(t.replace(".", "").strip())
    except Exception:  # noqa: BLE001
        pass
    return toks


def _package_captions(bundle: dict, series: str, *, primary_artifact: dict | None, reel_artifact: dict | None, is_quiz: bool, extra_hashtags: list[str] | None = None, secret_tokens: list[str] | None = None) -> dict:
    source_attr = _bundle_source_attribution(bundle)
    ig = fb = reel = ""
    hashtags = _hashtags_for(series, extra_hashtags)
    hashtags_text = " ".join(hashtags)
    head_alts: list[str] = []
    alt_texts: dict = {}
    if primary_artifact is not None:
        cp = primary_artifact.get("copy") or {}
        caps = cp.get("captions") or {}
        ig = str(caps.get("instagram") or "")
        fb = str(caps.get("facebook") or "")
        source_attr = str(cp.get("source_attribution") or source_attr)
        if cp.get("hashtags"):
            hashtags = list(cp["hashtags"])
            hashtags_text = " ".join(hashtags)
        head_alts = list(cp.get("headline_alternatives") or [])
        alt_texts = dict(cp.get("alt_texts") or {})
        if is_quiz and secret_tokens:
            alt_texts = {k: v for k, v in alt_texts.items() if not any(tok.lower() in str(v).lower() for tok in secret_tokens)}
            head_alts = [h for h in head_alts if not any(tok.lower() in str(h).lower() for tok in secret_tokens)]
    if reel_artifact is not None:
        reel = str(reel_artifact.get("caption") or "")
        if not ig:
            headline = _plain((reel_artifact.get("caption_meta") or {}).get("headline") or reel_artifact.get("template_title"))
            ig = _plain(f"{headline} {source_attr} {hashtags_text}")
        if not fb:
            fb = _plain(f"{reel} {source_attr} {hashtags_text} Follow Catch & Stats for the data behind every EuroLeague matchup.")
    return {
        "instagram": ig, "facebook": fb, "reel": reel,
        "source_attribution": source_attr, "hashtags": hashtags, "hashtags_text": hashtags_text,
        "headline_alternatives": head_alts, "alt_texts": alt_texts,
        "channels": {"instagram": bool(ig), "facebook": bool(fb), "reel": bool(reel)},
    }


# ---------------------------------------------------------------------------
# Package validation
# ---------------------------------------------------------------------------

def _public_package_blob(artifacts: dict, captions: dict, lineage: dict, name: str) -> str:
    blobs = [name, json.dumps(lineage, ensure_ascii=False, default=str), json.dumps(captions, ensure_ascii=False, default=str)]
    for key in ("post", "carousel", "story", "reel"):
        art = artifacts.get(key)
        if not art:
            continue
        blobs.append(json.dumps({k: art.get(k) for k in ("project_name", "headline", "subtitle", "template_title", "caption", "template_id", "route")}, ensure_ascii=False, default=str))
    return "\n".join(blobs)


def validate_package_data(*, series: str, fmt: str, artifacts: dict, captions: dict, lineage: dict, name: str, bundle: dict, snapshot_id, audio_requested: bool, reel_comp: VideoComposition | None = None, quiz_tokens: list[str] | None = None) -> dict:
    issues: list[str] = []
    warnings: list[str] = []
    checks: dict[str, bool] = {}

    def track(label, ok, msg):
        checks[label] = bool(ok)
        if not ok:
            issues.append(msg)

    need_post = fmt in ("post", "all")
    need_carousel = fmt in ("carousel", "all")
    need_reel = fmt in ("reel", "single_reel", "three_games", "all")
    need_story = fmt == "all"
    need_reel_caption = fmt in ("all", "reel", "single_reel", "three_games")
    track("post_present", bool(artifacts.get("post")) if need_post else True, "Post artifact is missing.")
    track("carousel_present", bool(artifacts.get("carousel")) if need_carousel else True, "Carousel artifact is missing.")
    track("story_present", bool(artifacts.get("story")) if need_story else True, "Story graphic artifact is missing.")
    track("reel_present", bool(artifacts.get("reel")) if need_reel else True, "Reel artifact is missing.")
    for key in ("post", "carousel"):
        art = artifacts.get(key)
        if not art:
            continue
        track(f"{key}_is_draft", art.get("status") == "completed", f"{key.title()} project is not a saved Draft.")
        track(f"{key}_snapshot_matches", snapshot_id is None or str(art.get("snapshot_id")) == str(snapshot_id), f"{key.title()} project snapshot does not match the package lineage.")
        track(f"{key}_copy_valid", bool((art.get("validation") or {}).get("ok")), f"{key.title()} copy/content validation failed: {' '.join((art.get('validation') or {}).get('issues') or [])}")
        exports = art.get("exports") or []
        track(f"{key}_export_completed", bool(exports) and all(e.get("status") == "completed" and e.get("download_url") for e in exports), f"{key.title()} M6 export did not complete.")
        if exports and not exports[0].get("slides"):
            issues.append(f"{key.title()} export has no rendered slides.")
    if artifacts.get("story"):
        st_exports = artifacts["story"].get("exports") or []
        track("story_export_completed", bool(st_exports) and all(e.get("status") == "completed" and e.get("download_url") for e in st_exports), "Story export did not complete.")
        if st_exports:
            first = st_exports[0]
            track("story_dimensions_1080x1920", int(first.get("width") or 0) == 1080 and int(first.get("height") or 0) == 1920, "Story graphic must be 1080×1920.")
    reel = artifacts.get("reel")
    if need_reel and reel:
        track("reel_snapshot_matches", snapshot_id is None or str(reel.get("snapshot_id")) == str(snapshot_id), "Reel composition snapshot does not match the package lineage.")
        render = reel.get("render") or {}
        track("reel_render_completed", render.get("status") == "completed", "Reel MP4 render did not complete.")
        track("reel_render_validated", bool((render.get("validation") or {}).get("ok")), "Reel MP4 failed structured validation: " + "; ".join((render.get("validation") or {}).get("errors") or []))
        meta = render.get("audio_mode") or reel.get("audio_mode")
        if audio_requested:
            track("reel_audio_mode_audio", meta == "audio" and bool((render.get("audio_validation") or {}).get("ok")), "Optional audio was requested but the Reel is not a validated AAC audio export.")
            track("reel_audio_tracks_present", int(render.get("audio_tracks_count") or 0) >= 1, "Optional audio was requested but no audible audio track was mixed.")
        else:
            track("reel_silent_default", meta == "silent" and reel.get("audio_mode") == "silent", "Reel export must be silent by default when audio was not explicitly enabled.")
        track("reel_mp4_url", bool(render.get("mp4_url")), "Reel MP4 URL is missing.")
        track("reel_duration_within_one_frame", bool((render.get("validation") or {}).get("duration_within_one_frame", True)), "Reel MP4 duration is not within one video frame of the planned timeline.")
        thumb = reel.get("thumbnail") or {}
        track("reel_thumbnail_present", bool(thumb.get("url")), "Reel thumbnail is missing.")
        if thumb.get("source") in ("reel_render_start_frame", "reel_mp4_hook_frame_1080x1920"):
            track("thumbnail_from_hook_start_frame", bool(thumb.get("url")), "Thumbnail start frame URL is missing.")
        secrecy = reel.get("secrecy") or {}
        if secrecy.get("quiz"):
            track("quiz_answer_hidden_before_reveal", (not secrecy.get("answer_in_captions")) and (not secrecy.get("answer_in_public_lineage")) and bool(secrecy.get("thumbnail_safe", True)), "Quiz answer leaked before the separate reveal.")
    # captions
    track("captions_instagram_present", bool(_plain(captions.get("instagram"))), "Instagram caption is missing.")
    track("captions_facebook_present", bool(_plain(captions.get("facebook"))), "Facebook caption is missing.")
    if need_reel_caption:
        track("captions_reel_present", bool(_plain(captions.get("reel"))), "Reel caption is missing.")
    track("captions_source_attribution_present", bool(_plain(captions.get("source_attribution"))) and "Source:" in str(captions.get("source_attribution")), "Public source attribution is missing.")
    if len(str(captions.get("facebook") or "")) <= len(str(captions.get("instagram") or "")):
        warnings.append("Facebook caption is not notably longer than Instagram; review caption distinction.")
    for label in ("instagram", "facebook", "reel"):
        text = str(captions.get(label) or "")
        if text and m6_copy._is_public_internal(text):
            issues.append(f"{label.title()} caption contains internal/editor language.")
            checks["captions_public_language"] = False
            break
    else:
        checks["captions_public_language"] = True
    # caption secrecy independent re-scan (quiz Reel template OR quiz carousel/post project)
    scan_tokens: list[str] = []
    if reel and reel_comp is not None and (reel.get("template_id") in QUIZ_TEMPLATES):
        scan_tokens.extend(_secret_tokens_for_quiz(reel_comp))
    for tok in (quiz_tokens or []):
        if tok and tok not in scan_tokens:
            scan_tokens.append(tok)
    if scan_tokens:
        blob = (str(captions.get("instagram") or "") + " " + str(captions.get("facebook") or "") + " " + str(captions.get("reel") or "") + " " + name + " " + json.dumps(lineage, ensure_ascii=False, default=str) + " " + json.dumps(captions, ensure_ascii=False, default=str)).lower()
        leaked = [t for t in scan_tokens if t.lower() in blob]
        track("quiz_caption_and_lineage_secret", not leaked, "Quiz caption/lineage would reveal the hidden answer before the reveal.")
        if leaked:
            checks["quiz_leaked_tokens_count"] = len(leaked)
        track("quiz_alt_texts_public_safe", not any(t.lower() in json.dumps(captions.get("alt_texts") or {}, ensure_ascii=False).lower() for t in scan_tokens), "Quiz alt text would reveal the hidden answer before the reveal.")
    if fmt == "all":
        track("all_formats_complete", all(artifacts.get(k) for k in ("post", "carousel", "story", "reel")) and bool(captions.get("instagram")) and bool(captions.get("facebook")) and bool(captions.get("reel")), "All Formats package is missing one or more connected outputs.")
    track("single_lineage_snapshot", snapshot_id is None or all(
        (not art) or str(art.get("snapshot_id")) == str(snapshot_id) for art in artifacts.values()
    ), "Connected artifacts do not share one pinned snapshot lineage.")
    return {"ok": not issues, "issues": issues, "warnings": list(dict.fromkeys(warnings)), "checks": checks}


# ---------------------------------------------------------------------------
# Artifact builders for project + story
# ---------------------------------------------------------------------------

def _create_wednesday_project(bundle: dict, request: dict, selection: dict, *, single: bool, name: str) -> tuple[Project, dict]:
    payload = {"series": m7_generate.WEDNESDAY_SERIES, "idea_id": selection["idea_id"], "single": single, "config": selection["config"], "name": name[:200]}
    project = m5_projects.create_carousel(payload, bundle)
    try:
        validation = m7_generate.validate_generated_project(project, bundle, series=m7_generate.WEDNESDAY_SERIES)
        if not validation["ok"]:
            raise M98Error("Generated Wednesday draft failed validation: " + " ".join(validation["issues"]), status=422, validation=validation)
        if selection.get("partial_warning"):
            validation["warnings"].append(f"Partial data: {selection['partial_warning']}")
        m5_projects.create_revision(project, "save", note=f"M9.8 Wednesday {'Post' if single else 'Carousel'} Draft")
        return project, validation
    except Exception:
        project.delete()
        raise


def _create_sunday_post_project(bundle: dict, game_id: int, name: str) -> tuple[Project, dict]:
    project = m5_projects.create_carousel({"series": m7_generate.SUNDAY_SERIES, "game_ids": [int(game_id)], "single": True, "name": name[:200]}, bundle)
    try:
        validation = m7_generate.validate_generated_project(project, bundle, series=m7_generate.SUNDAY_SERIES)
        if not validation["ok"]:
            raise M98Error("Generated Sunday Post draft failed validation: " + " ".join(validation["issues"]), status=422, validation=validation)
        m5_projects.create_revision(project, "save", note="M9.8 Sunday Post Draft")
        return project, validation
    except Exception:
        project.delete()
        raise


def _make_exports(project: Project, formats: list[str], created: dict, job: GenerationJob, stage_pct: int, stage_label: str) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for fmt in formats:
        _stage(job.id, _pct(stage_pct), f"{stage_label} — M6 {fmt} export")
        exp = _make_m6_export(project, fmt)
        if exp.get("export_id"):
            created["export_ids"].append(exp["export_id"])
        _ensure_export_ok(exp)
        out[fmt] = exp
    return out


# ---------------------------------------------------------------------------
# Wednesday package builder
# ---------------------------------------------------------------------------

def _build_wednesday_package(bundle: dict, job: GenerationJob, request: dict, fmt: str, settings: dict, created: dict) -> tuple[Project | None, dict]:
    current = m7_generate._today(None)
    target = m7_generate._target_wednesday(request.get("target_date"), current)
    allow_repeat = bool(request.get("regenerate_of"))
    _stage(job.id, 10, "Validating selected Wednesday idea, snapshot and repeat window")
    selection = m7_generate._validate_wednesday_selection(bundle, request, target, current, allow_repeat=allow_repeat)
    spec = selection["spec"]; idea_id = selection["idea_id"]; config = selection["config"]; subject = selection["subject"]
    warnings: list[str] = []
    if selection.get("partial_warning"):
        warnings.append(f"Partial data: {selection['partial_warning']}")
    is_quiz_idea = _is_quiz_idea(idea_id)
    label = FORMAT_LABELS.get(fmt, fmt)
    need_post = fmt in ("post", "all")
    need_carousel = fmt in ("carousel", "all")
    need_reel = fmt in ("reel", "all")
    need_story = fmt == "all"
    post_project = carousel_project = None
    post_validation = carousel_validation = None
    post_art = carousel_art = story_art = reel_art = None
    comp: VideoComposition | None = None
    compat = reel_compatibility_options(idea_id, bundle) if need_reel else None

    # Create projects
    if need_post:
        _stage(job.id, 18, "Building Wednesday Post graphic and deterministic copy")
        post_project, post_validation = _create_wednesday_project(bundle, request, selection, single=True, name=f"M9.8 Wednesday Post — {spec.get('title')}")
        created["projects"].append(post_project.id)
    if need_carousel:
        _stage(job.id, 22, "Building Wednesday Carousel slides and deterministic copy")
        carousel_project, carousel_validation = _create_wednesday_project(bundle, request, selection, single=False, name=f"M9.8 Wednesday Carousel — {spec.get('title')}")
        created["projects"].append(carousel_project.id)

    # Story / post / carousel exports (M6 deterministic render + ZIP)
    if need_post:
        exps = _make_exports(post_project, ["native"] + (["story"] if need_story else []), created, job, 32, "Exporting Wednesday Post graphic")
        post_art = _project_artifact(post_project, post_validation, [exps["native"]], role="post")
        if need_story:
            story_art = {"kind": "story", "status": "completed", "project_id": post_project.id, "snapshot_id": post_project.snapshot_id, "exports": [exps["story"]], "editor_url": f"/projects/{post_project.id}", "primary_image_url": (exps["story"].get("slides") or [{}])[0].get("url") or ""}
    if need_carousel:
        exps = _make_exports(carousel_project, ["native"], created, job, 40, "Exporting Wednesday Carousel native package")
        carousel_art = _project_artifact(carousel_project, carousel_validation, [exps["native"]], role="carousel")

    # Reel
    if need_reel:
        _stage(job.id, 48, "Preparing editable vertical Reel from M9.6 compatibility / M9.5 conversion")
        source_project = carousel_project
        if source_project is None and (settings["route"] == "conversion" or not (compat or {}).get("supported") or settings.get("template_id")):
            pass
        def make_source_project():
            nonlocal carousel_project, carousel_validation
            if carousel_project is not None:
                return carousel_project
            p, v = _create_wednesday_project(bundle, request, selection, single=False, name=f"M9.8 Wednesday Reel conversion source — {spec.get('title')}")
            created["projects"].append(p.id)
            carousel_project = p; carousel_validation = v
            return p
        source_attr = _bundle_source_attribution(bundle)
        hashtags = _hashtags_for(m7_generate.WEDNESDAY_SERIES)
        reel_art, comp = _build_reel(
            job, created, bundle, series=m7_generate.WEDNESDAY_SERIES, name=f"M9.8 Wednesday Reel — {spec.get('title')}",
            settings=settings, idea_id=idea_id, options=compat, source_project=source_project, source_project_factory=make_source_project,
            source_attribution=source_attr, hashtags=hashtags, progress_base=74,
        )
        warnings.extend(reel_art.get("warnings") or [])

    primary_project = carousel_project or post_project
    _record_create_activity(idea_id, snapshot_id=(bundle.get("snapshot") or {}).get("id"), project_id=primary_project.id if primary_project is not None else None)

    primary_for_copy = carousel_art or post_art
    _quiz_tokens = _secret_tokens_for_quiz(comp) if (is_quiz_idea and comp is not None) else []
    for _t in _quiz_tokens_for_project(primary_project):
        if _t not in _quiz_tokens:
            _quiz_tokens.append(_t)
    _is_quiz_any = bool(is_quiz_idea or _quiz_tokens)
    captions = _package_captions(bundle, m7_generate.WEDNESDAY_SERIES, primary_artifact=primary_for_copy, reel_artifact=reel_art, is_quiz=_is_quiz_any, extra_hashtags=_hashtags_for(m7_generate.WEDNESDAY_SERIES), secret_tokens=_quiz_tokens)
    artifacts: dict = {}
    if post_art: artifacts["post"] = post_art
    if carousel_art: artifacts["carousel"] = carousel_art
    if story_art: artifacts["story"] = story_art
    if reel_art: artifacts["reel"] = reel_art
    # thumbnail
    thumbnail = (reel_art or {}).get("thumbnail") if reel_art else None
    if not thumbnail or not thumbnail.get("url"):
        if story_art: thumbnail = _project_thumbnail(story_art)
        elif post_art: thumbnail = _project_thumbnail(post_art)
        elif carousel_art: thumbnail = _project_thumbnail(carousel_art)
    if is_quiz_idea:
        lineage_subject = {"hidden": True, "reason": "Quiz idea — subject identity is not included in public package lineage before the reveal."}
    else:
        lineage_subject = subject
    lineage = {
        "series": m7_generate.WEDNESDAY_SERIES, "workflow": "wednesday_stat_drop", "format": fmt, "format_label": label,
        "idea_id": idea_id, "idea_title": spec.get("title"), "idea_chart_type": spec.get("chart_type"),
        "subject": lineage_subject, "target_date": target.isoformat(), "snapshot_id": (bundle.get("snapshot") or {}).get("id"),
        "snapshot_meta": m7_generate.data_status(bundle, "reused_validated").get("snapshot_meta") or {},
        "template_compatibility": {"supported_templates": (compat or {}).get("supported_ids") or [], "recommended": (compat or {}).get("recommended") or [], "default_template_id": (compat or {}).get("default_template_id")},
        "reel": ({"route": reel_art.get("route"), "template_id": reel_art.get("template_id"), "template_title": reel_art.get("template_title"), "duration_seconds": reel_art.get("duration_seconds"), "style": reel_art.get("style"), "audio_mode": reel_art.get("audio_mode")} if reel_art else None),
        "project_ids": {k: artifacts[k]["project_id"] for k in ("post", "carousel") if artifacts.get(k)},
        "composition_id": comp.id if comp is not None else None,
        "evidence_source": _bundle_source_attribution(bundle),
        "repeat_suppression": {"allow_repeat": allow_repeat, "regenerate_of": request.get("regenerate_of")},
    }
    if is_quiz_idea and reel_art is not None:
        # Re-run secrecy scan across the full public package blob.
        blob = _public_package_blob(artifacts, captions, lineage, f"M9.8 Wednesday {label} — {spec.get('title')}")
        secrecy = _quiz_secrecy_check(comp, reel_art.get("template_id"), [blob])
        reel_art["secrecy"] = secrecy
    package_name = f"M9.8 Wednesday {label} — {reel_art['template_title'] if reel_art and not is_quiz_idea else spec.get('title')}"
    # Pre-validate before saving package row.
    validation = {"ok": True, "issues": [], "warnings": list(dict.fromkeys(warnings)), "checks": {}}
    # Validate after package object creation in _finalize so validation sees final data.
    return _finalize_package(job=job, bundle=bundle, series=m7_generate.WEDNESDAY_SERIES, fmt=fmt, name=package_name, artifacts=artifacts,
                             captions=captions, lineage=lineage, warnings=warnings, primary_project=primary_project, primary_validation=(carousel_validation or post_validation),
                             created=created, reel_comp=comp, audio_requested=bool(settings.get("audio_enabled")), thumbnail=thumbnail, source_request=request,
                             extra_summary={"idea_id": idea_id, "idea_title": spec.get("title"), "target_date": target.isoformat(), "subject": lineage_subject})


def _finalize_package(*, job, bundle, series, fmt, name, artifacts, captions, lineage, warnings, primary_project, primary_validation, created, reel_comp, audio_requested, thumbnail, source_request, extra_summary=None) -> tuple[Project | None, dict]:
    data_status = m7_generate.data_status(bundle, "reused_validated")
    snapshot = m5_projects._snapshot_for_bundle(bundle)
    data_warnings = list(data_status.get("warnings") or [])
    warnings = list(dict.fromkeys(list(warnings) + data_warnings))
    # Attach thumbnail to package root availability; if reel exists its own thumbnail is the hook frame.
    if thumbnail and artifacts.get("reel") and not artifacts["reel"].get("thumbnail", {}).get("url"):
        artifacts["reel"]["thumbnail"] = thumbnail
    project_quiz_tokens = _quiz_tokens_for_project(primary_project)
    validation = validate_package_data(
        series=series, fmt=fmt, artifacts=artifacts, captions=captions, lineage=lineage, name=name, bundle=bundle,
        snapshot_id=snapshot.id if snapshot else (bundle.get("snapshot") or {}).get("id"), audio_requested=audio_requested, reel_comp=reel_comp,
        quiz_tokens=project_quiz_tokens,
    )
    all_warnings = list(dict.fromkeys(list(warnings) + list(validation.get("warnings") or [])))
    if not validation["ok"]:
        raise M98Error("Generated package failed validation: " + " ".join(validation["issues"]), status=422, validation=validation, code="package_validation_failed")
    # Re-sync warning lists in artifacts
    if artifacts.get("reel"):
        artifacts["reel"]["warnings"] = list(dict.fromkeys((artifacts["reel"].get("warnings") or []) + all_warnings))
    summary = {
        "series": series, "format": fmt, "format_label": FORMAT_LABELS.get(fmt, fmt), "snapshot_id": snapshot.id if snapshot else (bundle.get("snapshot") or {}).get("id"),
        "snapshot_meta": m7_generate.data_status(bundle, "reused_validated").get("snapshot_meta") or {},
        "artifact_keys": sorted(artifacts.keys()), "has_reel": bool(artifacts.get("reel")), "has_post": bool(artifacts.get("post")),
        "has_carousel": bool(artifacts.get("carousel")), "has_story": bool(artifacts.get("story")),
        "reel_composition_id": (artifacts.get("reel") or {}).get("composition_id"), "reel_template_id": (artifacts.get("reel") or {}).get("template_id"),
        "reel_template_title": (artifacts.get("reel") or {}).get("template_title"), "reel_route": (artifacts.get("reel") or {}).get("route"),
        "render_id": ((artifacts.get("reel") or {}).get("render") or {}).get("render_id"),
        "mp4_url": ((artifacts.get("reel") or {}).get("render") or {}).get("mp4_url"),
        "audio_mode": (artifacts.get("reel") or {}).get("audio_mode") or ("silent" if not artifacts.get("reel") else None),
        "thumbnail": thumbnail or {}, "caption_channels": list((captions.get("channels") or {}).keys()),
        "validation_checks_count": len(validation.get("checks") or {}), "validation_ok": validation["ok"], **(extra_summary or {}),
    }
    pkg = GenerationPackage.objects.create(
        job=job, name=name[:240], series=series, format_key=fmt, status="completed", snapshot=snapshot,
        lineage=lineage, artifacts=artifacts, captions=captions, summary=summary, source_request=copy.deepcopy(source_request or {}),
        warnings=all_warnings, completed_at=timezone.now(),
    )
    created["package_id"] = pkg.id
    result = {
        "series": series, "format": fmt, "format_label": FORMAT_LABELS.get(fmt, fmt), "package_id": pkg.id,
        "package": serialize_package(pkg, light=True), "snapshot_id": summary["snapshot_id"],
        "validation": validation, "warnings": all_warnings,
        "project_id": primary_project.id if primary_project is not None else None,
        "editor_url": (f"/projects/{primary_project.id}" if primary_project is not None else ((artifacts.get("reel") or {}).get("editor_url") or f"/packages?package={pkg.id}")),
        "created_project_ids": list(created.get("projects") or []), "created_export_ids": list(created.get("export_ids") or []),
        "created_composition_ids": list(created.get("compositions") or []), "created_render_ids": list(created.get("render_ids") or []),
        "created_render_dirs": list(created.get("render_dirs") or []),
        "thumbnail": thumbnail or {}, "captions": captions,
    }
    return primary_project, result


# ---------------------------------------------------------------------------
# Sunday package builder
# ---------------------------------------------------------------------------

def _fixture_briefs(fixtures: list[dict]) -> list[dict]:
    return [{
        "id": f.get("id"), "home": f.get("home_short") or f.get("home"), "away": f.get("away_short") or f.get("away"),
        "home_id": f.get("home_id"), "away_id": f.get("away_id"), "date": f.get("date"), "date_label": f.get("date_label"),
        "round": f.get("round"), "time_label": f.get("time_label") or "Time TBC",
    } for f in fixtures]


def _build_sunday_package(bundle: dict, job: GenerationJob, request: dict, fmt: str, settings: dict, created: dict) -> tuple[Project | None, dict]:
    current = m7_generate._today(None)
    warnings: list[str] = []
    label = FORMAT_LABELS.get(fmt, fmt)
    _stage(job.id, 10, "Validating publication Sunday, fixtures and selected angles")
    plan = m7_generate._prepare_sunday_plan(bundle, job, request, current)
    resolved = plan["resolved"]; fixtures = plan["fixtures"]; week_start = plan["week_start"]; evaluated = plan["evaluated"]; angle_choices = plan["angle_choices"]
    fixture_ids_all = [int(f["id"]) for f in fixtures]
    single_game_id = request.get("single_game_id")
    if single_game_id in (None, ""):
        single_game_id = fixture_ids_all[0]
    else:
        try:
            single_game_id = int(single_game_id)
        except (TypeError, ValueError) as exc:
            raise M98Error("single_game_id must be a fixture id.", status=422, code="invalid_fixture") from exc
        if single_game_id not in fixture_ids_all:
            raise M98Error(f"Fixture #{single_game_id} is not among the confirmed selected fixtures. Refresh the Sunday selection.", status=422, code="fixture_changed")
    single_brief = next(f for f in fixtures if int(f["id"]) == single_game_id)
    need_carousel = fmt in ("carousel", "all")
    need_post = fmt == "all"
    need_story = fmt == "all"
    need_reel = fmt in ("single_reel", "three_games", "all")
    reel_kind = "single_reel" if fmt == "single_reel" else ("three_games" if fmt == "three_games" else ("three_games" if len(fixtures) >= 2 else "single_reel"))
    carousel_project = carousel_validation = post_project = post_validation = None
    carousel_art = post_art = story_art = reel_art = None
    comp: VideoComposition | None = None

    def mapped_checkpoint(progress, stage):
        mapped = {78: 34, 88: 42, 95: 48}.get(int(progress), int(progress))
        _stage(job.id, mapped, stage)

    if need_carousel:
        _stage(job.id, 28, "Building fixture-ordered Sunday Carousel Draft")
        carousel_project, carousel_validation, _draft_result = m7_generate._create_sunday_project(
            bundle, plan, request, checkpoint=mapped_checkpoint,
        )
        created["projects"].append(carousel_project.id)
        warnings.extend((carousel_validation.get("warnings") or []))
    if need_post:
        _stage(job.id, 44, "Building Sunday Post graphic from the first confirmed matchup")
        post_project, post_validation = _create_sunday_post_project(bundle, single_game_id, f"M9.8 Sunday Post — {single_brief.get('home_short')} vs {single_brief.get('away_short')}")
        created["projects"].append(post_project.id)

    # M6 exports
    if need_post:
        exps = _make_exports(post_project, ["native"] + (["story"] if need_story else []), created, job, 54, "Exporting Sunday Post graphic")
        post_art = _project_artifact(post_project, post_validation, [exps["native"]], role="post")
        if need_story:
            story_art = {"kind": "story", "status": "completed", "project_id": post_project.id, "snapshot_id": post_project.snapshot_id, "exports": [exps["story"]], "editor_url": f"/projects/{post_project.id}", "primary_image_url": (exps["story"].get("slides") or [{}])[0].get("url") or ""}
    if need_carousel:
        exps = _make_exports(carousel_project, ["native"], created, job, 58, "Exporting Sunday Carousel native package")
        carousel_art = _project_artifact(carousel_project, carousel_validation, [exps["native"]], role="carousel")

    # Reel
    if need_reel:
        _stage(job.id, 62, "Preparing editable Sunday Reel")
        source_attr = _bundle_source_attribution(bundle)
        hashtags = _hashtags_for(m7_generate.SUNDAY_SERIES)
        single_fixture = next(item for item in plan["validation"]["selected"] if int(item["brief"]["id"]) == single_game_id)
        single_primary_id = None
        if reel_kind == "single_reel":
            single_primary_id = int(angle_choices[str(single_game_id)]["primary_idea_id"])
        def make_conversion_source():
            nonlocal carousel_project, carousel_validation
            if carousel_project is not None:
                return carousel_project
            _stage(job.id, 64, "Building Sunday Draft source for M9.5 conversion")
            mini_plan = dict(plan)
            if reel_kind == "single_reel":
                mini_plan["fixtures"] = [single_brief]
                mini_plan["angle_choices"] = {str(single_game_id): angle_choices[str(single_game_id)]}
            mini_plan["name_override"] = f"M9.8 Sunday Reel conversion source — {resolved['publication_sunday'].isoformat()}"
            p, v, _r = m7_generate._create_sunday_project(bundle, mini_plan, {**request, "name": mini_plan["name_override"]}, checkpoint=lambda pr, st: None)
            created["projects"].append(p.id)
            if reel_kind != "single_reel":
                carousel_project = p; carousel_validation = v
            return p
        if reel_kind == "three_games":
            count = min(3, len(fixture_ids_all))
            count_label = {1: "One Game to Watch", 2: "Two Games to Watch", 3: "Three Games to Watch"}[count]
            reel_name = f"M9.8 Sunday {count_label} — {resolved['publication_sunday'].isoformat()}"
            reel_art, comp = _build_reel(
                job, created, bundle, series=m7_generate.SUNDAY_SERIES, name=reel_name, settings=settings,
                fixture_ids=fixture_ids_all[:3], fixture_id=None, options=None, source_project=(carousel_project if settings["route"] == "conversion" else None),
                source_project_factory=make_conversion_source, source_attribution=source_attr, hashtags=hashtags, progress_base=76,
            )
            warnings.extend(reel_art.get("warnings") or [])
            # Ensure artifact title/caption reflect accurate count for 1/2 games.
            if reel_art.get("template_id") == "T08":
                reel_art["template_title"] = reel_art.get("route_meta", {}).get("template_title") or count_label
                reel_art["fixture_count"] = count
                reel_art["fixture_ids"] = fixture_ids_all[:3]
        else:
            fx_id = single_game_id
            options = reel_compatibility_options(single_primary_id, bundle, fixture={"id": fx_id}, exclude_t08=True)
            if settings["route"] == "template" and not options["supported"]:
                # allow explicit template error path via _choose_template (raises incompatible)
                pass
            concept_title = (single_fixture["brief"].get("home_short") or "") + " vs " + (single_fixture["brief"].get("away_short") or "")
            reel_art, comp = _build_reel(
                job, created, bundle, series=m7_generate.SUNDAY_SERIES,
                name=f"M9.8 Sunday Single Matchup Reel — {concept_title}",
                settings=settings, idea_id=single_primary_id, fixture_id=fx_id, options=options,
                source_project=(carousel_project if settings["route"] == "conversion" and carousel_project else None),
                source_project_factory=make_conversion_source, source_attribution=source_attr, hashtags=hashtags, progress_base=76,
            )
            warnings.extend(reel_art.get("warnings") or [])
            reel_art["fixture_id"] = fx_id
            reel_art["primary_idea_id"] = single_primary_id
            if reel_art.get("template_id") in QUIZ_TEMPLATES:
                reel_art["fixture_ids"] = None

    # Friday? no. Activity is recorded for Sunday drafts by M7 create helper? _create_sunday_project doesn't record activity. M7 didn't record IdeaActivity for Sunday. Keep consistent.

    primary_project = carousel_project or post_project
    primary_for_copy = carousel_art or post_art
    _quiz_tokens = _secret_tokens_for_quiz(comp) if (((reel_art or {}).get("secrecy", {}).get("quiz")) and comp is not None) else []
    for _t in _quiz_tokens_for_project(primary_project):
        if _t not in _quiz_tokens:
            _quiz_tokens.append(_t)
    is_quiz_package = bool((reel_art or {}).get("secrecy", {}).get("quiz") or _quiz_tokens)
    captions = _package_captions(bundle, m7_generate.SUNDAY_SERIES, primary_artifact=primary_for_copy, reel_artifact=reel_art, is_quiz=is_quiz_package, extra_hashtags=_hashtags_for(m7_generate.SUNDAY_SERIES), secret_tokens=_quiz_tokens)
    artifacts: dict = {}
    if post_art: artifacts["post"] = post_art
    if carousel_art: artifacts["carousel"] = carousel_art
    if story_art: artifacts["story"] = story_art
    if reel_art: artifacts["reel"] = reel_art
    thumbnail = (reel_art or {}).get("thumbnail") if reel_art else None
    if not thumbnail or not thumbnail.get("url"):
        if story_art: thumbnail = _project_thumbnail(story_art)
        elif post_art: thumbnail = _project_thumbnail(post_art)
        elif carousel_art: thumbnail = _project_thumbnail(carousel_art)
    lineage = {
        "series": m7_generate.SUNDAY_SERIES, "workflow": "sunday_matchup_watch", "format": fmt, "format_label": label,
        "publication_sunday": resolved["publication_sunday"].isoformat(), "week_start": resolved["week_start"].isoformat(), "week_end": resolved["week_end"].isoformat(),
        "week": {"rounds": plan["validation"]["resolved"]["option"].get("rounds") if isinstance(plan["validation"]["resolved"].get("option"), dict) else [], "is_double_round": bool((resolved.get("option") or {}).get("is_double_round"))},
        "fixtures": _fixture_briefs(fixtures), "fixture_count": len(fixtures), "selected_game_ids": fixture_ids_all,
        "single_game_id": single_game_id, "angles": angle_choices,
        "evaluated_concepts_per_fixture": {str(row["fixture"]["id"]): row["evaluated_count"] for row in evaluated["fixtures"]},
        "reel_kind": reel_kind if need_reel else None,
        "reel": ({"route": reel_art.get("route"), "template_id": reel_art.get("template_id"), "template_title": reel_art.get("template_title"), "duration_seconds": reel_art.get("duration_seconds"), "style": reel_art.get("style"), "audio_mode": reel_art.get("audio_mode"), "fixture_ids": reel_art.get("fixture_ids"), "fixture_id": reel_art.get("fixture_id"), "primary_idea_id": reel_art.get("primary_idea_id")} if reel_art else None),
        "snapshot_id": (bundle.get("snapshot") or {}).get("id"), "snapshot_meta": m7_generate.data_status(bundle, "reused_validated").get("snapshot_meta") or {},
        "project_ids": {k: artifacts[k]["project_id"] for k in ("post", "carousel") if artifacts.get(k)},
        "composition_id": comp.id if comp is not None else None, "evidence_source": _bundle_source_attribution(bundle),
        "repeat_suppression": {"allow_repeat": False, "regenerate_of": request.get("regenerate_of")},
    }
    if is_quiz_package and reel_art is not None:
        blob = _public_package_blob(artifacts, captions, lineage, f"M9.8 Sunday {label} — {resolved['publication_sunday'].isoformat()}")
        secrecy = _quiz_secrecy_check(comp, reel_art.get("template_id"), [blob])
        reel_art["secrecy"] = secrecy
    if reel_kind == "three_games":
        count = min(3, len(fixture_ids_all))
        count_label = {1: "One Game to Watch", 2: "Two Games to Watch", 3: "Three Games to Watch"}[count]
        package_name = f"M9.8 Sunday {label} — {count_label} — {resolved['publication_sunday'].isoformat()}"
    elif reel_kind == "single_reel" and reel_art:
        package_name = f"M9.8 Sunday {label} — {single_brief.get('home_short')} vs {single_brief.get('away_short')}" + (f" — {reel_art.get('template_title')}" if reel_art else "")
    else:
        package_name = f"M9.8 Sunday {label} — {len(fixtures)} fixture{'s' if len(fixtures) != 1 else ''} — {resolved['publication_sunday'].isoformat()}"
    return _finalize_package(
        job=job, bundle=bundle, series=m7_generate.SUNDAY_SERIES, fmt=fmt, name=package_name[:240], artifacts=artifacts, captions=captions,
        lineage=lineage, warnings=warnings, primary_project=primary_project, primary_validation=(carousel_validation or post_validation),
        created=created, reel_comp=comp, audio_requested=bool(settings.get("audio_enabled")), thumbnail=thumbnail, source_request=request,
        extra_summary={"publication_sunday": resolved["publication_sunday"].isoformat(), "week_start": resolved["week_start"].isoformat(), "week_end": resolved["week_end"].isoformat(), "fixture_count": len(fixtures), "single_game_id": single_game_id, "reel_kind": reel_kind if need_reel else None},
    )


# ---------------------------------------------------------------------------
# Entry point called by M7 run_job for package requests
# ---------------------------------------------------------------------------

def build_package(bundle: dict, job: GenerationJob, request: dict) -> tuple[Project | None, dict]:
    series = job.series
    fmt = normalize_format(series, request)
    settings = normalize_reel_settings(series, request)
    created: dict = {"projects": [], "export_ids": [], "compositions": [], "render_ids": [], "render_dirs": [], "package_id": None}
    try:
        if series == m7_generate.WEDNESDAY_SERIES:
            return _build_wednesday_package(bundle, job, request, fmt, settings, created)
        if series == m7_generate.SUNDAY_SERIES:
            return _build_sunday_package(bundle, job, request, fmt, settings, created)
        raise M98Error(f"Unsupported generation series: {series}", status=400, code="invalid_series")
    except Exception:
        _cleanup_created(created)
        raise


# ---------------------------------------------------------------------------
# Serialization + package ZIP
# ---------------------------------------------------------------------------

def serialize_package(pkg: GenerationPackage, *, light: bool = False) -> dict:
    summary = pkg.summary or {}
    base = {
        "id": pkg.id, "name": pkg.name, "series": pkg.series, "format": pkg.format_key,
        "format_label": FORMAT_LABELS.get(pkg.format_key, pkg.format_key), "status": pkg.status,
        "job_id": pkg.job_id, "snapshot_id": pkg.snapshot_id, "created_at": pkg.created_at.isoformat() if pkg.created_at else None,
        "completed_at": pkg.completed_at.isoformat() if pkg.completed_at else None,
        "summary": summary, "warnings": pkg.warnings or [],
        "detail_url": f"/studio-api/v1/m9/generate/packages/{pkg.id}/",
        "download_url": f"/studio-api/v1/m9/generate/packages/{pkg.id}/download/",
        "manifest_url": f"/studio-api/v1/m9/generate/packages/{pkg.id}/manifest/",
        "package_url": f"/packages?package={pkg.id}",
    }
    if light:
        base["links"] = {
            "reel_editor_url": (f"/video/{summary.get('reel_composition_id')}" if summary.get("reel_composition_id") else ""),
            "reel_mp4_url": summary.get("mp4_url") or "",
            "thumbnail_url": (summary.get("thumbnail") or {}).get("url") or "",
            "post_editor_url": "", "carousel_editor_url": "",
        }
        return base
    artifacts = copy.deepcopy(pkg.artifacts or {})
    # Refresh render status from DB if available (normally already completed).
    reel = artifacts.get("reel")
    if reel and reel.get("render", {}).get("render_id"):
        row = VideoRenderVersion.objects.filter(pk=reel["render"]["render_id"]).first()
        if row is not None:
            reel["render"]["status"] = row.status
            if row.status == "completed" and row.metadata:
                reel["render"]["mp4_url"] = row.mp4_url or reel["render"].get("mp4_url")
                reel["render"]["bytes"] = row.metadata.get("bytes")
                reel["render"]["validation"] = {"ok": bool((row.metadata.get("validation") or {}).get("ok")), "checks": (row.metadata.get("validation") or {}).get("checks") or {}, "errors": (row.metadata.get("validation") or {}).get("errors") or [], "duration_within_one_frame": (row.metadata.get("validation") or {}).get("duration_within_one_frame")}
    base.update({
        "lineage": pkg.lineage or {}, "artifacts": artifacts, "captions": pkg.captions or {},
        "links": {
            "reel_editor_url": (artifacts.get("reel") or {}).get("editor_url") or "",
            "reel_mp4_url": ((artifacts.get("reel") or {}).get("render") or {}).get("mp4_url") or "",
            "reel_download_url": ((artifacts.get("reel") or {}).get("render") or {}).get("download_url") or "",
            "thumbnail_url": ((artifacts.get("reel") or {}).get("thumbnail") or {}).get("url") or (summary.get("thumbnail") or {}).get("url") or "",
            "post_editor_url": f"/projects/{artifacts['post']['project_id']}" if artifacts.get("post") else "",
            "carousel_editor_url": f"/projects/{artifacts['carousel']['project_id']}" if artifacts.get("carousel") else "",
        },
        "regenerate_url": f"/studio-api/v1/m9/generate/packages/{pkg.id}/regenerate/",
    })
    return base


def list_packages(series: str | None = None) -> list[dict]:
    qs = GenerationPackage.objects.all()
    if series:
        qs = qs.filter(series=series)
    return [serialize_package(p, light=True) for p in qs[:100]]


def package_zip(pkg: GenerationPackage) -> dict:
    """Build (or rebuild) the complete package ZIP from current saved outputs."""
    detail = serialize_package(pkg, light=False)
    out_dir = _generated_root() / f"package_{pkg.id}"
    out_dir.mkdir(parents=True, exist_ok=True)
    zip_path = out_dir / f"{_safe_slug(pkg.name)}_{pkg.id}.zip"
    entries: dict[str, Path | bytes] = {}
    entries["manifest.json"] = json.dumps(detail, indent=2, ensure_ascii=False, default=str).encode("utf-8")
    entries["lineage.json"] = json.dumps(detail.get("lineage") or {}, indent=2, ensure_ascii=False, default=str).encode("utf-8")
    caps = detail.get("captions") or {}
    entries["captions.json"] = json.dumps(caps, indent=2, ensure_ascii=False, default=str).encode("utf-8")
    for channel in ("instagram", "facebook", "reel"):
        if caps.get(channel):
            entries[f"captions/{channel}.txt"] = str(caps[channel]).encode("utf-8")
    thumb = (detail.get("artifacts", {}).get("reel") or {}).get("thumbnail") or (detail.get("summary") or {}).get("thumbnail") or {}
    thumb_path = Path(thumb.get("path") or "") if thumb.get("path") else None
    if thumb_path and thumb_path.is_file():
        entries["thumbnail.png"] = thumb_path
    artifacts = detail.get("artifacts") or {}
    for kind in ("post", "carousel", "story"):
        art = artifacts.get(kind)
        if not art:
            continue
        for exp in art.get("exports") or []:
            ev = ExportVersion.objects.filter(pk=exp.get("export_id")).first()
            if ev is None:
                continue
            if ev.zip_path and Path(ev.zip_path).is_file():
                entries[f"{kind}/{exp.get('sequence_id') or ('export_' + str(ev.id))}.zip"] = Path(ev.zip_path)
            slides_dir = Path(ev.out_dir) / "slides" if ev.out_dir else None
            if slides_dir and slides_dir.is_dir():
                for png in sorted(slides_dir.glob("*.png")):
                    entries[f"{kind}/{exp.get('format')}/{png.name}"] = png
    reel = artifacts.get("reel")
    if reel:
        render = reel.get("render") or {}
        mp4 = Path(render.get("mp4_path") or "") if render.get("mp4_path") else None
        if mp4 and mp4.is_file():
            entries["reel/reel.mp4"] = mp4
        out_render = Path(mp4).parent if mp4 else None
        if out_render and (out_render / "validation_frames").is_dir():
            for png in sorted((out_render / "validation_frames").glob("*.png")):
                entries[f"reel/frames/{png.name}"] = png
    file_list = []
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for arc, src in entries.items():
            if isinstance(src, (bytes, bytearray)):
                zf.writestr(arc, bytes(src))
                data = bytes(src)
            else:
                if not Path(src).is_file():
                    continue
                zf.write(src, arcname=arc)
                data = Path(src).read_bytes()
            file_list.append({"path": arc, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    with zipfile.ZipFile(zip_path, "r") as zf:
        bad = zf.testzip()
        if bad:
            raise M98Error(f"Package ZIP verification failed at {bad}.", status=500, code="package_zip_invalid")
    return {"path": str(zip_path), "filename": zip_path.name, "bytes": zip_path.stat().st_size, "sha256": hashlib.sha256(zip_path.read_bytes()).hexdigest(), "files": file_list}


def regenerate_package(pkg: GenerationPackage) -> GenerationJob:
    if not pkg.source_request:
        raise M98Error("This package has no stored generation request to regenerate.", status=422, code="regenerate_unavailable")
    request = copy.deepcopy(pkg.source_request or {})
    request["regenerate_of"] = pkg.id
    key = f"regen-{pkg.id}-{uuid.uuid4().hex[:12]}"
    job, _created = m7_generate.create_job(pkg.series, key, request)
    return job
