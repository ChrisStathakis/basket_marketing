"""M9.3 prototype export: render six MP4s, thumbnails, storyboards, gallery, metadata and validation."""
from __future__ import annotations

import html
import json
import subprocess
import tempfile
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from analytics.services import m3, m9_design, m9_engine, m9_evidence, m9_prototypes_gallery, m9_storyboards, m9_validate

TZ = ZoneInfo("Europe/Athens")


def extract_png(video: Path, time_s: float, out_path: Path, *, width: int = 1080, height: int = 1920) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        m9_engine.ffmpeg_binary(), "-y", "-v", "error", "-ss", f"{float(time_s):.3f}", "-i", str(video),
        "-frames:v", "1", "-vf", f"scale={width}:{height}:flags=lanczos", str(out_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=90)
    if proc.returncode != 0 or not out_path.exists():
        raise m9_engine.M9RenderError(f"Could not extract frame at {time_s}s from {video.name}: {proc.stderr[-500:]}")


def pre_render_layout_audit(payload: dict) -> list[dict]:
    scene = payload["scene"]
    duration = float(scene["duration"])
    takeaway_start = float(scene["takeaway"]["start"])
    question_start = float(scene["question"]["start"])
    times = {
        "hook": 2.0,
        "early": round(1.4 + (takeaway_start - 1.4) * 0.30, 2),
        "mid": round(1.4 + (takeaway_start - 1.4) * 0.62, 2),
        "takeaway": round(takeaway_start + 0.9, 2),
        "final": round(duration - 0.2, 2),
    }
    frames = sorted({int(round(t * 30)) for t in times.values()})
    check = m9_engine.inspect_scene_with_browser(scene, payload["stage"], frames, check_layout=True)
    issues = []
    for fr, chk in (check.get("layout") or {}).items():
        if chk.get("issue_count"):
            issues.extend({"video": payload["id"], "frame": fr, **issue} for issue in chk.get("issues", []))
        if chk.get("guides"):
            issues.append({"video": payload["id"], "frame": fr, "kind": "guides-present"})
    # also verify hook complete by 2s and final question/takeaway visible
    f2 = str(int(round(2.0 * 30)))
    ffinal = str(int(round((duration - 0.2) * 30)))
    hook_styles = check["frames"][f2]["styles"]
    final_styles = check["frames"][ffinal]["styles"]
    if not all(hook_styles.get(k) and hook_styles[k]["opacity"] >= 0.99 for k in ("kicker", "headline", "subhead")):
        issues.append({"video": payload["id"], "kind": "hook-not-complete-at-2s"})
    if not (final_styles.get("takeaway") and final_styles["takeaway"]["opacity"] >= 0.99 and final_styles.get("question") and final_styles["question"]["opacity"] >= 0.99):
        issues.append({"video": payload["id"], "kind": "final-cards-not-visible"})
    return issues


def build_storyboard_and_thumbnail(video_path: Path, payload: dict, out_dir: Path) -> dict:
    vid = payload["id"]
    scene = payload["scene"]
    duration = float(scene["duration"])
    takeaway_start = float(scene["takeaway"]["start"])
    question_start = float(scene["question"]["start"])
    thumb_time = round(question_start + 0.9, 2)
    if thumb_time >= duration - 0.1:
        thumb_time = round(duration - 0.4, 2)
    thumb_path = out_dir / "thumbnails" / f"{vid}_thumbnail.png"
    extract_png(video_path, thumb_time, thumb_path)
    sample_times = {
        "hook": 1.9,
        "reveal": round(1.4 + (takeaway_start - 1.4) * 0.30, 2),
        "later": round(1.4 + (takeaway_start - 1.4) * 0.68, 2),
        "takeaway": round(takeaway_start + 0.9, 2),
        "final": round(duration - 0.5, 2),
    }
    with tempfile.TemporaryDirectory(prefix="m9_storyboard_") as tmp:
        tmp_dir = Path(tmp)
        items = []
        for label, ts in sample_times.items():
            path = tmp_dir / f"{label}.png"
            extract_png(video_path, ts, path, width=540, height=960)
            items.append((f"{vid} · {label}", f"t = {ts:.2f}s", path))
        sheet_html = m9_storyboards._sheet_html(
            f"{vid} · {scene['title']} — M9.3 storyboard",
            "Actual frames sampled from the delivered MP4 in sequence: hook, reveal, later reveal, takeaway, closing question hold.",
            items, columns=3, thumb_width=400,
        )
        storyboard_png = out_dir / "storyboards" / f"{vid}_storyboard.png"
        m9_storyboards._render_sheet(sheet_html, storyboard_png, width=1320)
    return {
        "thumbnail": f"thumbnails/{vid}_thumbnail.png",
        "thumbnail_time": thumb_time,
        "storyboard": f"storyboards/{vid}_storyboard.png",
        "storyboard_times": sample_times,
    }


def export_prototypes(bundle: dict, out_dir: Path, *, progress=None, run_playback: bool = True) -> dict:
    out_dir = Path(out_dir).resolve()
    if out_dir.exists() and any(out_dir.iterdir()):
        raise m9_engine.M9RenderError(f"Refusing to overwrite existing non-empty output directory: {out_dir}")
    for sub in ("wednesday", "sunday", "thumbnails", "storyboards", "source_data"):
        (out_dir / sub).mkdir(parents=True, exist_ok=True)
    payloads = m9_evidence.build_all_prototypes(bundle)
    metadata_base = {
        "m9_version": "M9.3",
        "generated_at": datetime.now(TZ).isoformat(),
        "snapshot": m9_evidence._snapshot_meta(bundle),
        "canvas": {"width": 1080, "height": 1920, "fps": 30, "safe_margins_px": m9_design.SAFE_MARGINS},
        "render_settings": {
            "engine": "M9 deterministic native component animation (HTML/SVG/DOM + explicit frame clock)",
            "rasterizer": "Playwright Chromium per-frame screenshots (JPEG q96 streamed to FFmpeg)",
            "encoder": "FFmpeg libx264, preset medium, CRF 19, High profile, yuv420p, CFR 30 fps, faststart, no audio",
            "frame_format": "jpeg",
            "jpeg_quality": 96,
            "crf": 19,
            "ffmpeg_binary": "ffmpeg",
            "no_external_calls": True,
        },
    }
    # pre-render layout/render gate for all scenes before spending encode time
    progress and progress("Pre-render layout gate for six scenes")
    layout_errors = []
    for payload in payloads:
        layout_errors.extend(pre_render_layout_audit(payload))
    if layout_errors:
        raise m9_engine.M9RenderError(f"Pre-render layout gate failed: {layout_errors[:5]}")
    # write source_data before rendering so evidence is inspectable even on interruption
    source_index = []
    for payload in payloads:
        rel = f"source_data/{payload['id']}_source_data.json"
        (out_dir / rel).write_text(json.dumps(payload["source_data"], indent=2, ensure_ascii=False), encoding="utf-8")
        source_index.append({
            "video_id": payload["id"],
            "series": payload["series"],
            "title": payload["title"],
            "file": rel,
            "snapshot_id": payload["source_data"]["snapshot"]["snapshot_id"],
        })
    (out_dir / "source_data" / "index.json").write_text(json.dumps({
        "m9_version": "M9.3",
        "generated_at": metadata_base["generated_at"],
        "snapshot": metadata_base["snapshot"],
        "videos": source_index,
    }, indent=2, ensure_ascii=False), encoding="utf-8")

    started = time.time()
    cpu_started = time.process_time()
    videos = []
    for payload in payloads:
        vid = payload["id"]
        scene = payload["scene"]
        video_rel = f"{payload['series']}/{payload['filename']}"
        video_path = out_dir / video_rel
        if progress:
            progress(f"{vid} render start ({scene['duration']:.1f}s, {m9_engine.scene_total_frames(scene)} frames)")
        def scene_progress(kind, done, total, vid=vid):
            if progress and kind == "frame" and (done % 90 == 0 or done == total):
                progress(f"{vid} {done}/{total} frames")
        render_result = m9_engine.render_video(scene, payload["stage"], video_path, progress=scene_progress)
        render_result["path"] = video_rel
        # store deterministic layout check result summary
        li = (render_result.get("layout_initial") or {}).get("issue_count", 0)
        if li:
            raise m9_engine.M9RenderError(f"{vid} initial layout check reported {li} issues")
        art = build_storyboard_and_thumbnail(video_path, payload, out_dir)
        videos.append({
            "id": vid,
            "series": payload["series"],
            "title": payload["title"],
            "headline": scene["hook"]["headline"],
            "subhead": scene["hook"]["subhead"],
            "takeaway": scene["takeaway"]["text"],
            "question": scene["question"]["text"],
            "relative_path": video_rel,
            "thumbnail": art["thumbnail"],
            "thumbnail_time": art["thumbnail_time"],
            "storyboard": art["storyboard"],
            "storyboard_times": art["storyboard_times"],
            "source_data": f"source_data/{vid}_source_data.json",
            "duration": scene["duration"],
            "fps": scene["fps"],
            "width": scene["width"],
            "height": scene["height"],
            "frames": render_result["frames"],
            "bytes": video_path.stat().st_size,
            "render_seconds": render_result["render_seconds"],
            "finalize_seconds": render_result["finalize_seconds"],
            "total_seconds": render_result["total_seconds"],
            "effective_render_fps": render_result["effective_render_fps"],
            "frame_format": render_result.get("frame_format"),
            "jpeg_quality": render_result.get("jpeg_quality"),
            "crf": render_result.get("crf"),
            "ffmpeg_finalize_seconds": render_result["finalize_seconds"],
            "scene_config": payload["source_data"]["scene_config"],
        })
        if progress:
            progress(f"{vid} done in {render_result['total_seconds']:.1f}s ({video_path.stat().st_size/1024/1024:.1f} MB)")
    # gallery + metadata
    metadata = {
        **metadata_base,
        "prototypes_dir": "data/exports/m9/prototypes",
        "videos": videos,
        "artifacts": {
            "gallery": "gallery.html",
            "metadata": "metadata.json",
            "validation_report": "validation_report.json",
            "source_data_index": "source_data/index.json",
            "thumbnails_dir": "thumbnails/",
            "storyboards_dir": "storyboards/",
        },
        "performance": {
            "total_wall_seconds": round(time.time() - started, 3),
            "python_cpu_seconds": round(time.process_time() - cpu_started, 3),
            "total_frames": sum(v["frames"] for v in videos),
            "total_mp4_bytes": sum(v["bytes"] for v in videos),
            "per_video": {
                v["id"]: {
                    "render_seconds": v["render_seconds"],
                    "total_seconds": v["total_seconds"],
                    "frames": v["frames"],
                    "effective_render_fps": v["effective_render_fps"],
                    "bytes": v["bytes"],
                }
                for v in videos
            },
            "resource_note": "Wall-clock and Python CPU measured on this Windows host; per-process Chromium/FFmpeg peak RSS was not separately instrumented. See docs/M9_ARCHITECTURE.md for hardware context.",
        },
    }
    (out_dir / "gallery.html").write_text(m9_prototypes_gallery.build_gallery_html(metadata), encoding="utf-8")
    (out_dir / "metadata.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")
    if progress:
        progress("Running M9.3 validation (ffprobe, decode, playback, sampled frames, parity)")
    validation = m9_validate.validate_output_dir(out_dir, bundle=bundle, payloads=payloads, run_playback=run_playback)
    metadata["validation"] = {
        "ok": validation.get("ok"),
        "passed_count": (validation.get("checks") or {}).get("passed_count"),
        "failed_count": (validation.get("checks") or {}).get("failed_count"),
        "errors": validation.get("errors") or [],
        "report": "validation_report.json",
    }
    metadata["performance"]["export_plus_validation_wall_seconds"] = round(time.time() - started, 3)
    metadata["output_dir_bytes"] = sum(p.stat().st_size for p in out_dir.rglob("*") if p.is_file())
    (out_dir / "metadata.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False), encoding="utf-8")
    return {
        "ok": bool(validation.get("ok")),
        "out_dir": str(out_dir),
        "validation": validation,
        "metadata": metadata,
    }
