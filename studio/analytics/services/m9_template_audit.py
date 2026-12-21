"""M9.6 template audit: 90-idea compatibility matrix, CSV and deterministic draft-profile helpers."""
from __future__ import annotations

import csv
import io
import json
import math
import re
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from analytics.services import m3, m4_catalog, m4_ideas, m9_convert, m9_engine, m9_studio_scenes, m9_video_templates as templates

TZ = ZoneInfo("Europe/Athens")
DRAFT_PROFILE = {"width": 540, "height": 960, "fps": 24, "scale": 0.5, "codec": "H.264 High yuv420p", "crf": 24, "audio": False, "faststart": True, "label": "bulk QA draft profile (540x960 24fps deterministic, not a production export)"}


def draft_meta_and_doc(doc: str, meta: dict, *, width: int = 540, height: int = 960, fps: int = 24) -> tuple[str, dict]:
    """Scale the 1080x1920/30fps document to a deterministic 540x960/24fps draft
    profile and rewrite COMP metadata frame windows; visual seconds stay the same.
    """
    target_seconds = float(meta.get("duration") or (int(meta.get("total_frames") or 0) / float(meta.get("fps", 30))))
    target_frames = int(round(target_seconds * fps))
    old_scenes = meta.get("scenes") or []
    gross = [max(1, int(round(float(sc.get("duration") or 0) * fps))) for sc in old_scenes]
    if not gross:
        raise ValueError("draft profile needs at least one scene")
    diff = target_frames - sum(gross)
    idx = max(range(len(gross)), key=lambda i: gross[i])
    gross[idx] = max(1, gross[idx] + diff)
    if sum(gross) != target_frames:
        gross[-1] = max(1, gross[-1] + (target_frames - sum(gross)))
    new_scenes = []
    cursor = 0
    for sc, frames in zip(old_scenes, gross):
        item = dict(sc)
        item["start_frame"] = cursor; item["end_frame"] = cursor + frames; item["frames"] = frames
        item["duration"] = round(frames / float(fps), 6)
        new_scenes.append(item)
        cursor += frames
    draft_meta = dict(meta)
    draft_meta.update({"fps": fps, "width": width, "height": height, "total_frames": cursor, "duration": round(cursor / float(fps), 6), "scenes": new_scenes, "draft_profile": True, "production_profile": False, "source_fps": meta.get("fps"), "source_width": meta.get("width"), "source_height": meta.get("height")})
    # Replace window.M9_COMPOSITION JSON.
    marker = "window.M9_COMPOSITION = "
    start = doc.find(marker)
    if start < 0:
        raise ValueError("composition document is missing window.M9_COMPOSITION")
    json_start = start + len(marker)
    end = doc.find(";</script>", json_start)
    if end < 0:
        raise ValueError("composition document metadata terminator not found")
    new_json = json.dumps(draft_meta, ensure_ascii=False).replace("</", "<\\/")
    inject = (
        "<style>html,body{width:%dpx!important;height:%dpx!important;max-width:%dpx!important;max-height:%dpx!important;overflow:hidden!important;margin:0!important;padding:0!important;background:#050a14}"
        ".m9c-root{position:absolute!important;left:0!important;top:0!important;transform:scale(%.6f)!important;transform-origin:top left!important}"
        "</style>" % (width, height, width, height, width / 1080.0)
    )
    head_end = doc.find("</head>")
    if head_end < 0:
        raise ValueError("composition document is missing </head>")
    draft_doc = doc[:head_end] + inject + doc[head_end:start] + marker + new_json + doc[end:]
    return draft_doc, draft_meta


def draft_layout_js() -> str:
    js = m9_studio_scenes.COMPOSITION_LAYOUT_JS
    js = js.replace("const safe = {left: 72, top: 180, right: 940, bottom: 1600, width: 868, height: 1420};", "const safe = {left: 36, top: 90, right: 470, bottom: 800, width: 434, height: 710};")
    js = js.replace("document.documentElement.scrollWidth > 1081 || document.documentElement.scrollHeight > 1921", "document.documentElement.scrollWidth > 541 || document.documentElement.scrollHeight > 961")
    js = js.replace("window.M9_COMPOSITION", "window.M9_COMPOSITION")
    return js


def render_draft_video(compiled: dict, out_path: Path, *, crf: int = 24, progress=None) -> dict:
    """Render a compiled template document with the deterministic 540x960/24fps draft profile."""
    doc, meta = compiled["html"], compiled["meta"]
    ddoc, dmeta = draft_meta_and_doc(doc, meta)
    result = m9_engine.render_composition(ddoc, dmeta, out_path, progress=progress, crf=crf, frame_format="jpeg", jpeg_quality=84, layout_js=draft_layout_js())
    result["draft_profile"] = DRAFT_PROFILE
    result["source_total_frames"] = meta.get("total_frames")
    result["source_fps"] = meta.get("fps")
    return result


def _trim_evidence(ev: dict, row: dict) -> dict:
    return {
        "headline": ev.get("headline") or "",
        "subtitle": ev.get("subtitle") or "",
        "findings": list(ev.get("findings") or []),
        "sample_text": ev.get("sample_text") or "",
        "sample": ev.get("sample") or "",
        "units": ev.get("units") or "",
        "qualifications": list(ev.get("qualifications") or []),
        "warnings": list(ev.get("warnings") or []),
        "source": ev.get("source") or {},
        "chart_type": ((ev.get("body_data") or {}).get("chart_type") if isinstance(ev.get("body_data"), dict) else None),
        "chart_data_keys": sorted(((ev.get("body_data") or {}).get("chart_data") or {}).keys()) if isinstance(ev.get("body_data"), dict) else [],
        "signature": ev.get("signature") or "",
        "available": bool(ev.get("available")),
        "status": ev.get("status") or ("available" if ev.get("available") else "unavailable"),
        "unavailable_message": ev.get("unavailable_message") or "",
    }


def build_compatibility_matrix(bundle: dict | None = None, *, evidence_cache: dict | None = None, progress=None) -> dict:
    bundle = bundle or m3.get_current_bundle()
    cache = evidence_cache if evidence_cache is not None else {}
    reg = m4_catalog.load_registry()
    rows = []
    template_support = {tid: [] for tid in templates.TEMPLATE_ORDER}
    template_recommended = {tid: [] for tid in templates.TEMPLATE_ORDER}
    template_durations = {tid: {} for tid in templates.TEMPLATE_ORDER}
    for idx, registry_row in enumerate(sorted(reg, key=lambda r: int(r["id"])), start=1):
        iid = int(registry_row["id"])
        comp = templates.idea_compatibility(iid, bundle, cache)
        row = comp["row"]; ev = comp["evidence"]; avail = comp["availability"]
        supported_ids = comp["supported_ids"]; recommended = comp["recommended"]
        templates_detail = {}
        for tid in supported_ids:
            spec = templates.TEMPLATE_SPECS[tid]
            templates_detail[tid] = {
                "id": tid, "title": spec["title"], "durations": comp["supported"][tid]["durations"], "default_seconds": spec["default_seconds"],
                "recommended": tid in recommended, "components": spec["components"], "scene_order": spec["scene_order"],
                "hook_description": spec["hook"], "closing_question": spec["closing_question"], "adaptation": spec["adaptation"],
            }
            template_support[tid].append(iid)
            if tid in recommended:
                template_recommended[tid].append(iid)
            for d in comp["supported"][tid]["durations"]:
                template_durations[tid].setdefault(str(d), []).append(iid)
        # Compile the recommended template preview for actual scene order, hook and closing copy.
        rec_tid = recommended[0] if recommended else None
        preview_ok = False; hook = None; closing_question = None; scene_order_actual = []; components = []; preview_error = None; preview_duration = None
        if rec_tid and avail["available"]:
            try:
                rec_durs = comp["supported"].get(rec_tid, {}).get("durations") or list(templates.TEMPLATE_SPECS[rec_tid]["durations"])
                preview_duration = templates.TEMPLATE_SPECS[rec_tid]["default_seconds"] if templates.TEMPLATE_SPECS[rec_tid]["default_seconds"] in rec_durs else rec_durs[0]
                compiled = templates.compile_template(rec_tid, {"idea_id": iid, "duration_seconds": preview_duration, "style": "editorial"}, bundle=bundle, evidence_cache=cache, render_doc=False)
                preview_ok = True
                scenes = compiled["scenes"]
                hook = {"headline": scenes[0]["copy"]["headline"], "subhead": scenes[0]["copy"]["subhead"], "kicker": scenes[0]["copy"]["kicker"]}
                closing_question = scenes[-1]["copy"]["question"]
                scene_order_actual = [{"id": sc["id"], "kind": sc["kind"], "label": sc["label"], "stage_type": (sc.get("stage") or {}).get("type"), "duration": sc["duration"]} for sc in scenes]
                components = list(templates.TEMPLATE_SPECS[rec_tid]["components"])
            except Exception as exc:  # noqa: BLE001
                preview_error = f"{type(exc).__name__}: {exc}"
        row_out = {
            "index": idx, "id": iid, "stable_id": f"idea:{iid:02d}", "title": row.get("title"), "series": row.get("series"),
            "metric": row.get("metric"), "chart_type": row.get("chart_type"), "chart_name": row.get("chart_name"), "entity_type": row.get("entity_type"),
            "calculation": row.get("calculation"), "tier": "template-supported" if supported_ids else "blocked",
            "actual_availability": avail, "available": avail["available"], "blocker_reason": "" if avail["available"] else (avail["reason"] or "Evidence unavailable in frozen bundle"),
            "source_requirements": {"registry": list(registry_row.get("required_data") or []), "filters": registry_row.get("filters") or [], "actual_evidence_fields": _trim_evidence(ev, row).get("chart_data_keys") or [], "player_game_logs_required": row.get("calculation") == "player_scoring_cv"},
            "supported_templates": supported_ids, "recommended_templates": recommended, "templates": templates_detail,
            "template_errors": comp["template_reasons"],
            "recommended_template_id": rec_tid, "components": components, "scene_order": scene_order_actual, "hook": hook, "closing_question": closing_question,
            "evidence": _trim_evidence(ev, row),
            "validation": {
                "calculated": bool(ev.get("headline") or ev.get("body_data")), "evidence_available": avail["available"],
                "compile_dry_run_templates": supported_ids, "recommended_preview_compiled": preview_ok, "recommended_preview_duration": preview_duration, "recommended_preview_error": preview_error,
                "video_tested": False, "tested_template_id": None, "tested_durations": [], "video_profile": None, "status": "pending_bulk_sample",
            },
            "sample_paths": {"video": None, "poster": None, "report": None},
            "residual_limitations": list(ev.get("qualifications") or [])[:4] + ([ev.get("status_note")] if ev.get("status_note") else []),
        }
        if iid == 55:
            row_out["histogram_reconciliation"] = {
                "m8_claim": "M8 audit listed #55 Night After Night as available using exact completed-game player scoring logs.",
                "m9_5_gap": "M9.5 did not implement a native histogram stage and its snapshot bundle lacked imported player_game_logs rows, so it reported histogram unsupported/upstream-blocked.",
                "current_definition": "Scoring coefficient of variation = population standard deviation of exact observed player game scores divided by the player's scoring average across completed games in which the player participated (minutes > 0); requires at least five completed game logs and min_minutes filter (default 12 MPG); source CV field is never used.",
                "logs_present": bool(bundle.get("player_game_logs")),
                "players_with_logs": len(bundle.get("player_game_logs") or {}),
                "rows": sum(len(v or []) for v in (bundle.get("player_game_logs") or {}).values()),
                "legacy_snapshot_policy": "A bundle/snapshot without player_game_logs returns blocked_missing_ingestion with the exact sync_game_logs remediation; scoring CV is never inferred from season totals, averages, std or other source fields.",
                "native_stage_builder": "m9_convert_charts.build_histogram (animated SVG bar-v/count-up distribution)",
            }
        rows.append(row_out)
        if progress and idx % 10 == 0:
            progress(f"matrix {idx}/90")
    registered = len(reg)
    available = sum(1 for r in rows if r["available"])
    compatible = sum(1 for r in rows if r["available"] and r["supported_templates"])
    blocked = registered - compatible
    counts = {
        "registered": registered, "canonical": registered, "wednesday": sum(1 for r in rows if r["series"] == "wednesday"), "sunday": sum(1 for r in rows if r["series"] == "sunday"),
        "actually_available": available, "compatible": compatible, "compatible_with_recommended": sum(1 for r in rows if r["available"] and r["recommended_templates"]),
        "unsupported_or_blocked": blocked, "blocked_evidence": sum(1 for r in rows if not r["available"]),
        "actually_rendered": 0, "validated_samples": 0,
        "template_count": len(templates.TEMPLATE_ORDER), "templates_with_supported_ideas": sum(1 for tid in templates.TEMPLATE_ORDER if template_support[tid]),
        "total_supported_idea_template_pairs": sum(len(r["supported_templates"]) for r in rows),
        "total_recommended_idea_template_pairs": sum(len(r["recommended_templates"]) for r in rows),
    }
    coverage = []
    for tid in templates.TEMPLATE_ORDER:
        spec = templates.TEMPLATE_SPECS[tid]
        coverage.append({
            "template_id": tid, "title": spec["title"], "series_scope": spec["series_scope"], "default_seconds": spec["default_seconds"], "durations": spec["durations"],
            "components": spec["components"], "scene_order": spec["scene_order"], "default_idea_id": spec["default_idea_id"], "adaptation": spec["adaptation"],
            "supported_idea_count": len(template_support[tid]), "recommended_idea_count": len(template_recommended[tid]),
            "supported_idea_ids": template_support[tid], "recommended_idea_ids": template_recommended[tid],
            "supported_ideas_by_duration": template_durations[tid],
            "full_production_render": None, "idea_sample_count": 0,
        })
    return {
        "schema": 1, "milestone": "M9.6", "variant": "video_template_library", "generated_at": datetime.now(TZ).isoformat(),
        "snapshot": bundle.get("snapshot"), "source": bundle.get("source"),
        "data_policy": "Local validated snapshot #5 + locally cached completed-game player logs/historical seasons; zero external calls during matrix/render; frozen project bundles untouched.",
        "matrix_columns": ["index", "id", "stable_id", "title", "series", "chart_type", "entity_type", "actual_availability", "blocker_reason", "source_requirements", "supported_templates", "recommended_templates", "templates", "components", "scene_order", "hook", "closing_question", "evidence", "validation", "sample_paths"],
        "counts": counts, "template_coverage": coverage, "rows": rows,
        "definitions": {
            "registered": "Rows in the canonical 90-idea registry.",
            "compatible": "Available idea evidence plus at least one template compiler dry-run accepted the idea at a listed duration.",
            "recommended": "Best-fit idea-driven template(s); bundle_show adaptations are supported but not recommended per idea unless explicitly marked.",
            "actually_rendered": "Supported ideas with an actual playable draft sample MP4 (filled by bulk render report).",
            "validated": "Samples passing ffprobe spec/decode/exact duration/nonblank/draft layout checks (filled by post-QA).",
            "full_production_render": "One 1080x1920 CFR 30fps H.264 High yuv420p faststart MP4 per template (20 template renders).",
        },
        "histogram_policy": {
            "supported_chart_type": "histogram", "native_builder": "m9_convert_charts.build_histogram",
            "valid_when": "Frozen bundle contains player_game_logs with at least five completed observed game scoring logs per qualified player (minutes > 0) and min_minutes filter.",
            "legacy_snapshot_without_logs": "Explicit blocked_missing_ingestion reason; never estimate or infer player scoring CV from unrelated fields.",
            "local_cache_ingestion": "PlayerGameLog rows imported offline from data/history/game_logs cache (--cached-only; zero network requests). 160 of 170 current completed games cached; 10 uncached games listed and not invented.",
        },
    }


def matrix_to_csv(matrix: dict) -> str:
    buf = io.StringIO()
    fields = ["id", "stable_id", "title", "series", "chart_type", "entity_type", "available", "status", "blocker_reason", "supported_templates", "recommended_templates", "template_durations", "components", "scene_order", "hook_headline", "hook_subhead", "closing_question", "sample_video", "sample_poster", "video_tested_template", "video_profile", "validation_status", "residual_limitations"]
    writer = csv.DictWriter(buf, fieldnames=fields)
    writer.writeheader()
    for r in matrix["rows"]:
        hook = r.get("hook") or {}
        writer.writerow({
            "id": r["id"], "stable_id": r["stable_id"], "title": r["title"], "series": r["series"], "chart_type": r["chart_type"], "entity_type": r["entity_type"],
            "available": r["available"], "status": r["actual_availability"]["status"], "blocker_reason": r["blocker_reason"],
            "supported_templates": "|".join(r["supported_templates"]), "recommended_templates": "|".join(r["recommended_templates"]),
            "template_durations": json.dumps({tid: d["durations"] for tid, d in r["templates"].items()}, sort_keys=True),
            "components": "|".join(r.get("components") or []),
            "scene_order": " > ".join(f"{s.get('kind')}:{s.get('stage_type') or s.get('label')}" for s in (r.get("scene_order") or [])),
            "hook_headline": hook.get("headline") or "", "hook_subhead": hook.get("subhead") or "", "closing_question": r.get("closing_question") or "",
            "sample_video": (r.get("sample_paths") or {}).get("video") or "", "sample_poster": (r.get("sample_paths") or {}).get("poster") or "",
            "video_tested_template": (r.get("validation") or {}).get("tested_template_id") or "", "video_profile": (r.get("validation") or {}).get("video_profile") or "",
            "validation_status": (r.get("validation") or {}).get("status") or "", "residual_limitations": " | ".join(r.get("residual_limitations") or []),
        })
    return buf.getvalue()
