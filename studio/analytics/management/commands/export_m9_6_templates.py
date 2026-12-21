"""M9.6 Video Template Library export command (matrix, sample compositions, bounded renders).

Phases are bounded and resumable (JSON checkpoints in the versioned gallery):
  matrix           build the 90-idea compatibility matrix JSON/CSV
  create           create 20 editable M9.4 sample compositions (one per template)
  render-templates render one full 1080x1920 CFR30 H.264 yuv420p faststart MP4 per template
  render-ideas     render deterministic 540x960 24fps draft QA samples for all 90 ideas (+1 alternate)
  plan             write the deterministic idea-sample plan only

All work is local. No external network calls, publishing, queue or background
service; rendering is strictly sequential and reads existing frozen bundles.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import close_old_connections

from analytics.models import DataSnapshot
from analytics.services import (
    m3,
    m4_catalog,
    m4_ideas,
    m5_render,
    m9_studio,
    m9_template_audit,
    m9_validate,
    m9_video_templates as T,
)
from content.models import VideoComposition

TZ = ZoneInfo("Europe/Athens")
GALLERY_VERSION = "M9_2026-12-21_library_v1"
ROOT = Path(settings.BASE_DIR).resolve().parent
GALLERY = ROOT / "data" / "exports" / "m9" / "templates" / GALLERY_VERSION
REPORTS = GALLERY / "reports"
MEDIA = GALLERY / "media"
POSTERS = GALLERY / "posters"
IDEA_MEDIA = GALLERY / "idea_samples" / "media"
IDEA_POSTERS = GALLERY / "idea_samples" / "posters"
MATRIX_DIR = GALLERY / "matrix"

# Deterministic idea-sample template overrides so every template has at least
# one playable idea sample while preserving the recommended-first policy.
SAMPLE_TEMPLATE_OVERRIDES = {1: "T19", 55: "T20", 60: "T07", 61: "T08", 80: "T17"}
SAMPLE_SUPPLEMENTS = [(84, "T12")]  # idea 84 also gets a Guess the Player alternate draft sample


def now_iso() -> str:
    return datetime.now(TZ).isoformat()


def read_json(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default if default is not None else {}


def write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_dirs() -> None:
    for p in (MEDIA, POSTERS, IDEA_MEDIA, IDEA_POSTERS, MATRIX_DIR, REPORTS):
        p.mkdir(parents=True, exist_ok=True)


def template_slug(tid: str) -> str:
    return T.public_meta_from_spec(tid)["slug"]


def template_comp_name(tid: str) -> str:
    spec = T.TEMPLATE_SPECS[tid]
    return f"M9.6 Template Sample {tid} - {spec['title']} ({spec['default_seconds']}s)"


def disk_free_gb() -> float:
    return round(shutil.disk_usage(ROOT).free / (1024 ** 3), 2)


def build_sample_plan(bundle: dict, cache: dict) -> list[dict]:
    reg = sorted(m4_catalog.load_registry(), key=lambda r: int(r["id"]))
    plan = []
    for row in reg:
        iid = int(row["id"])
        comp = T.idea_compatibility(iid, bundle, cache)
        if not comp["availability"]["available"] or not comp["supported_ids"]:
            raise RuntimeError(f"Idea #{iid} has no supported playable template: {comp['availability']}")
        supported = comp["supported_ids"]
        rec0 = comp["recommended"][0] if comp["recommended"] else supported[0]
        tid = SAMPLE_TEMPLATE_OVERRIDES.get(iid, rec0)
        if tid not in supported:
            raise RuntimeError(f"Override template {tid} is not supported for idea #{iid}: {supported}")
        durs = comp["supported"][tid]["durations"]
        spec = T.TEMPLATE_SPECS[tid]
        dur = spec["default_seconds"] if spec["default_seconds"] in durs else durs[0]
        plan.append({
            "key": f"{iid:02d}_{tid}", "idea_id": iid, "idea_title": row["title"], "series": row["series"], "chart_type": row["chart_type"],
            "entity_type": row.get("entity_type"), "template_id": tid, "template_title": spec["title"],
            "duration_seconds": dur, "duration_source": "template_default" if dur == spec["default_seconds"] else "smallest_supported_for_idea",
            "recommended_templates": comp["recommended"], "supported_templates": supported,
            "chosen_is_recommended": tid in comp["recommended"], "supplement": False,
            "style": "editorial", "profile": "draft_540x960_24fps",
        })
    for iid, tid in SAMPLE_SUPPLEMENTS:
        row = next(r for r in reg if int(r["id"]) == iid)
        comp = T.idea_compatibility(iid, bundle, cache)
        if tid not in comp["supported_ids"]:
            raise RuntimeError(f"Supplement template {tid} is not supported for idea #{iid}")
        durs = comp["supported"][tid]["durations"]
        spec = T.TEMPLATE_SPECS[tid]
        dur = spec["default_seconds"] if spec["default_seconds"] in durs else durs[0]
        plan.append({
            "key": f"{iid:02d}_{tid}", "idea_id": iid, "idea_title": row["title"], "series": row["series"], "chart_type": row["chart_type"],
            "entity_type": row.get("entity_type"), "template_id": tid, "template_title": spec["title"],
            "duration_seconds": dur, "duration_source": "template_default" if dur == spec["default_seconds"] else "smallest_supported_for_idea",
            "recommended_templates": comp["recommended"], "supported_templates": comp["supported_ids"],
            "chosen_is_recommended": tid in comp["recommended"], "supplement": True,
            "style": "editorial", "profile": "draft_540x960_24fps",
        })
    # Primary sample per idea is supplement=False; supplemental entries are listed after.
    plan.sort(key=lambda p: (p["idea_id"], p["supplement"]))
    return plan


def sample_paths(entry: dict) -> dict:
    iid = entry["idea_id"]; tid = entry["template_id"]
    slug = template_slug(tid)
    return {
        "video": f"idea_samples/media/idea_{iid:02d}_{tid}_{slug}_draft_540x960_24fps.mp4",
        "poster": f"idea_samples/posters/idea_{iid:02d}_{tid}_poster.png",
        "report": f"reports/idea_samples/{entry['key']}.json",
    }


class Command(BaseCommand):
    help = "M9.6 Video Template Library matrix, sample compositions and bounded sequential renders."

    def add_arguments(self, parser):
        parser.add_argument("--phase", required=True, choices=["matrix", "plan", "create", "render-templates", "render-ideas"])
        parser.add_argument("--only", default="", help="Comma-separated template ids (render templates) or idea ids (render ideas).")
        parser.add_argument("--limit", type=int, default=0, help="Optional hard bound on items processed in this invocation.")
        parser.add_argument("--no-progress", action="store_true")

    def log(self, message: str, *, always: bool = False):
        stamp = datetime.now(TZ).strftime("%H:%M:%S")
        line = f"[{stamp}] {message}"
        self.stderr.write(line)
        if not self.options.get("no_progress"):
            with open(REPORTS / "export_run.log", "a", encoding="utf-8") as fh:
                fh.write(line + "\n")

    def handle(self, *args, **options):
        ensure_dirs()
        self.options = options
        self.log(f"Phase {options['phase']} starting; disk free {disk_free_gb()} GB")
        getattr(self, f"phase_{options['phase'].replace('-', '_')}")()
        self.log(f"Phase {options['phase']} finished; disk free {disk_free_gb()} GB")

    # ------------------------------------------------------------------
    def phase_matrix(self):
        bundle = m3.get_current_bundle()
        matrix = m9_template_audit.build_compatibility_matrix(bundle, evidence_cache={}, progress=lambda m: self.log(m))
        write_json(MATRIX_DIR / "m9_6_idea_template_matrix.json", matrix)
        (MATRIX_DIR / "m9_6_idea_template_matrix.csv").write_text(m9_template_audit.matrix_to_csv(matrix), encoding="utf-8")
        write_json(REPORTS / "matrix_build_summary.json", {"generated_at": now_iso(), "counts": matrix["counts"], "disk_free_gb": disk_free_gb(), "snapshot": matrix.get("snapshot")})
        self.log(f"Matrix written: {matrix['counts']}")
        self.log(f"Per-template supported counts: { {c['template_id']: c['supported_idea_count'] for c in matrix['template_coverage']} }")

    def phase_plan(self):
        bundle = m3.get_current_bundle()
        plan = build_sample_plan(bundle, {})
        write_json(REPORTS / "idea_sample_plan.json", {"generated_at": now_iso(), "draft_profile": m9_template_audit.DRAFT_PROFILE, "count": len(plan), "entries": plan})
        total = sum(p["duration_seconds"] * 24 for p in plan)
        self.log(f"Plan written: {len(plan)} draft samples, {sum(p['duration_seconds'] for p in plan)}s, {total} frames at 24fps")
        self.log(f"Template sample coverage: { {tid: sum(1 for p in plan if p['template_id'] == tid) for tid in T.TEMPLATE_ORDER} }")

    # ------------------------------------------------------------------
    def phase_create(self):
        bundle = m3.get_current_bundle()
        snap = DataSnapshot.objects.filter(is_current=True).first()
        manifest = []
        for tid in T.TEMPLATE_ORDER:
            spec = T.TEMPLATE_SPECS[tid]
            name = template_comp_name(tid)
            comp = VideoComposition.objects.filter(template_key=tid, name=name).order_by("id").first()
            created = False
            if comp is None:
                comp, compiled = T.create_template_composition({
                    "template_id": tid, "idea_id": spec["default_idea_id"], "duration_seconds": spec["default_seconds"],
                    "style": "editorial", "name": name,
                })
                created = True
            doc, meta = m9_studio.saved_document(comp)
            manifest.append({
                "template_id": tid, "title": spec["title"], "composition_id": comp.id, "name": comp.name,
                "created_now": created, "snapshot_id": comp.snapshot_id, "current_snapshot_id": snap.id if snap else None,
                "series": comp.series, "duration_seconds": comp.source_meta.get("duration_seconds"),
                "total_frames": meta["total_frames"], "scene_count": len(comp.scenes or []),
                "source_meta": {k: comp.source_meta.get(k) for k in ("template_id", "template_title", "inspiration_idea_id", "idea_title", "idea_chart_type", "style", "style_label", "duration_seconds", "source_snapshot_id", "current_snapshot_id", "source_snapshot_stale", "adaptation")},
                "editor_url": f"/video/{comp.id}", "revisions": comp.revisions.count(),
            })
            self.log(f"Composition {tid} -> #{comp.id} {'(created)' if created else '(existing)'} {meta['total_frames']} frames")
        write_json(REPORTS / "template_sample_compositions.json", {"generated_at": now_iso(), "count": len(manifest), "compositions": manifest})
        self.log(f"Template sample compositions ready: {len(manifest)}")

    # ------------------------------------------------------------------
    def _wait_render(self, row, timeout_s: float = 1500.0):
        started = time.time()
        last_status = None
        while time.time() - started < timeout_s:
            row.refresh_from_db()
            key = (row.status, row.progress, row.stage)
            if key != last_status:
                last_status = key
                self.log(f"  render #{row.id} {row.status} {row.progress}% · {row.stage}")
            if row.status != "rendering":
                return row
            time.sleep(1.2)
        return row

    def phase_render_templates(self):
        only = [x.strip().upper() for x in (self.options.get("only") or "").split(",") if x.strip()]
        limit = int(self.options.get("limit") or 0)
        manifest = read_json(REPORTS / "template_sample_compositions.json", {}).get("compositions")
        if not manifest:
            raise RuntimeError("Run --phase create first to create the 20 template sample compositions.")
        checkpoint_path = REPORTS / "render_templates_checkpoint.json"
        checkpoint = read_json(checkpoint_path, {})
        checkpoint.setdefault("entries", {})
        processed = 0
        for row in manifest:
            tid = row["template_id"]
            if only and tid not in only:
                continue
            if limit and processed >= limit:
                break
            slug = template_slug(tid)
            media_path = MEDIA / f"{tid}_{slug}.mp4"
            poster_path = POSTERS / f"{tid}_start.png"
            prev = checkpoint["entries"].get(tid)
            if prev and prev.get("status") == "completed" and media_path.is_file() and poster_path.is_file():
                self.log(f"{tid} already rendered; skipping (checkpoint {prev.get('render_id')})")
                continue
            comp = VideoComposition.objects.filter(pk=row["composition_id"]).first()
            if comp is None:
                raise RuntimeError(f"Composition #{row['composition_id']} for {tid} is missing.")
            # Recover any stale rendering rows from interrupted commands.
            stale = m9_studio._recover_stale_renders()
            if stale:
                self.log(f"Recovered {stale} stale render row(s)")
            processed += 1
            started = time.time()
            self.log(f"Rendering full production {tid} {row['title']} · composition #{comp.id} · {row['total_frames']} frames")
            try:
                render_row = m9_studio.create_render(comp)
                render_row = self._wait_render(render_row)
                if render_row.status != "completed":
                    raise RuntimeError(f"Render #{render_row.id} ended {render_row.status}: {render_row.error}")
                src = Path(render_row.mp4_path)
                if not src.is_file():
                    raise RuntimeError(f"Completed render #{render_row.id} has no MP4 at {src}")
                meta = render_row.metadata or {}
                validation = meta.get("validation") or {}
                if not validation.get("ok"):
                    raise RuntimeError(f"Render #{render_row.id} did not pass M9.4 export validation: {validation.get('errors')}")
                tmp_media = media_path.with_name(media_path.stem + ".part.mp4")
                shutil.copy2(src, tmp_media)
                tmp_media.replace(media_path)
                extract = m9_validate.extract_frame(src, 1.1, poster_path, width=540, height=960)
                entry = {
                    "template_id": tid, "title": row["title"], "status": "completed", "composition_id": comp.id, "render_id": render_row.id,
                    "render_mp4_path": str(src), "render_mp4_url": render_row.mp4_url, "gallery_media": f"media/{media_path.name}", "gallery_media_url": f"/studio-exports/m9/templates/{GALLERY_VERSION}/media/{media_path.name}",
                    "gallery_poster": f"posters/{poster_path.name}", "gallery_poster_url": f"/studio-exports/m9/templates/{GALLERY_VERSION}/posters/{poster_path.name}",
                    "bytes": media_path.stat().st_size, "sha256": sha256(media_path), "source_sha256": sha256(src),
                    "frames": meta.get("frames"), "fps": meta.get("fps"), "width": meta.get("width"), "height": meta.get("height"),
                    "duration_seconds": meta.get("duration"), "render_seconds": round(float(meta.get("render_seconds") or 0), 2), "total_seconds": round(float(meta.get("total_seconds") or (time.time() - started)), 2),
                    "crf": meta.get("crf"), "preflight": {"issue_count": (meta.get("preflight") or {}).get("issue_count"), "issues": (meta.get("preflight") or {}).get("issues")},
                    "provenance": {"template_id": tid, "template_title": row["title"], "idea_id": (comp.source_meta or {}).get("inspiration_idea_id"), "idea_title": (comp.source_meta or {}).get("idea_title"), "series": comp.series, "duration_seconds": (comp.source_meta or {}).get("duration_seconds"), "style": (comp.source_meta or {}).get("style"), "snapshot_id": comp.snapshot_id, "pinned_refresh_disabled": True},
                    "summary_validation": {"ok": bool(validation.get("ok")), "checks": validation.get("checks"), "faststart": validation.get("faststart"), "decode": validation.get("decode")},
                    "poster_extract": extract, "rendered_at": now_iso(), "elapsed_seconds": round(time.time() - started, 2),
                }
                checkpoint["entries"][tid] = entry
                write_json(checkpoint_path, checkpoint)
                self.log(f"Completed {tid}: {media_path.name} {entry['bytes']} bytes · {entry['frames']} frames · {entry['render_seconds']}s render")
            except Exception as exc:  # noqa: BLE001
                checkpoint["entries"][tid] = {"template_id": tid, "title": row["title"], "status": "failed", "error": str(exc)[:2000], "composition_id": row["composition_id"], "failed_at": now_iso(), "elapsed_seconds": round(time.time() - started, 2)}
                write_json(checkpoint_path, checkpoint)
                self.log(f"FAILED {tid}: {type(exc).__name__}: {str(exc)[:500]}")
        checkpoint["updated_at"] = now_iso()
        write_json(checkpoint_path, checkpoint)

    # ------------------------------------------------------------------
    def phase_render_ideas(self):
        only = {int(x) for x in (self.options.get("only") or "").split(",") if x.strip().isdigit()}
        only_keys = {x.strip() for x in (self.options.get("only") or "").split(",") if x.strip() and not x.strip().isdigit()}
        limit = int(self.options.get("limit") or 0)
        bundle = m3.get_current_bundle()
        cached = read_json(REPORTS / "idea_sample_plan.json", {})
        if not cached.get("entries"):
            plan = build_sample_plan(bundle, {})
            write_json(REPORTS / "idea_sample_plan.json", {"generated_at": now_iso(), "draft_profile": m9_template_audit.DRAFT_PROFILE, "count": len(plan), "entries": plan})
        else:
            plan = cached["entries"]
        checkpoint_path = REPORTS / "render_ideas_checkpoint.json"
        checkpoint = read_json(checkpoint_path, {})
        checkpoint.setdefault("entries", {})
        samples_dir = REPORTS / "idea_samples"
        samples_dir.mkdir(exist_ok=True)
        ev_cache: dict = {}
        selected = []
        for entry in plan:
            if only and entry["idea_id"] not in only and entry["key"] not in only_keys:
                continue
            selected.append(entry)
        if limit:
            selected = selected[:limit]
        total_frames_target = sum(e["duration_seconds"] * 24 for e in selected)
        processed = 0
        done_frames = 0
        command_started = time.time()
        for entry in selected:
            key = entry["key"]; iid = entry["idea_id"]; tid = entry["template_id"]
            paths = sample_paths(entry)
            media_path = GALLERY / paths["video"]
            poster_path = GALLERY / paths["poster"]
            prev = checkpoint["entries"].get(key)
            if prev and prev.get("status") == "completed" and media_path.is_file() and poster_path.is_file() and Path(prev.get("report_path") or "").is_file():
                done_frames += entry["duration_seconds"] * 24
                self.log(f"{key} already rendered; skipping")
                continue
            started = time.time()
            tmp_mp4 = media_path.with_name(media_path.stem + ".part.mp4")
            report_path = GALLERY / paths["report"]
            try:
                compiled = T.compile_template(
                    tid,
                    {"idea_id": iid, "duration_seconds": entry["duration_seconds"], "style": entry["style"]},
                    bundle=bundle, evidence_cache=ev_cache, render_doc=True,
                )
                result = m9_template_audit.render_draft_video(compiled, tmp_mp4, crf=24)
                tmp_mp4.replace(media_path)
                extract = m9_validate.extract_frame(media_path, max(0.6, entry["duration_seconds"] * 0.55), poster_path, width=270, height=480)
                after = Path(media_path)
                entry_report = {
                    **entry, "status": "rendered", "generated_at": now_iso(),
                    "paths": paths, "template_id_actual": compiled["meta"]["template"], "actual_scenes": [{"id": sc["id"], "kind": sc["kind"], "label": sc["label"], "duration": sc["duration"]} for sc in compiled["scenes"]],
                    "target_frames_30fps": compiled["target_frames"], "draft_frames": result["frames"], "draft_fps": result["fps"],
                    "draft_width": result["width"], "draft_height": result["height"], "draft_duration_seconds": result["duration"],
                    "draft_profile": result["draft_profile"], "source_total_frames": result.get("source_total_frames"), "source_fps": result.get("source_fps"),
                    "render_seconds": round(float(result.get("render_seconds") or 0), 2), "bytes": after.stat().st_size,
                    "sha256": sha256(after), "crf": result.get("crf"), "preflight": result.get("preflight"),
                    "poster_extract": extract, "elapsed_seconds": round(time.time() - started, 2),
                    "evidence_headline": compiled["evidence_summary"].get("headline"), "idea_ids": compiled["source_meta"].get("idea_ids"),
                    "snapshot_id": compiled["source_meta"].get("source_snapshot_id"),
                }
                write_json(report_path, entry_report)
                checkpoint["entries"][key] = {
                    "status": "completed", "idea_id": iid, "template_id": tid, "key": key, "duration_seconds": entry["duration_seconds"],
                    "video": paths["video"], "poster": paths["poster"], "report_path": str(report_path.resolve()),
                    "draft_frames": result["frames"], "render_seconds": round(float(result.get("render_seconds") or 0), 2),
                    "elapsed_seconds": round(time.time() - started, 2), "bytes": after.stat().st_size, "sha256": sha256(after),
                    "completed_at": now_iso(),
                }
                write_json(checkpoint_path, checkpoint)
                processed += 1; done_frames += entry["duration_seconds"] * 24
                elapsed = time.time() - command_started
                fps_eff = done_frames / max(0.1, elapsed)
                remaining = max(0, total_frames_target - done_frames)
                self.log(f"{key} {tid} {entry['duration_seconds']}s -> {result['frames']}f err={preview_err(result)} in {entry_report['elapsed_seconds']}s · progress {done_frames}/{total_frames_target} frames · ~{fps_eff:.1f} fps eff · ETA {remaining / max(1.0, fps_eff) / 60:.1f} min")
            except Exception as exc:  # noqa: BLE001
                try:
                    if tmp_mp4.exists():
                        tmp_mp4.unlink()
                except Exception:  # noqa: BLE001
                    pass
                checkpoint["entries"][key] = {"status": "failed", "idea_id": iid, "template_id": tid, "key": key, "error": f"{type(exc).__name__}: {str(exc)}"[:2500], "failed_at": now_iso(), "elapsed_seconds": round(time.time() - started, 2)}
                write_json(checkpoint_path, checkpoint)
                self.log(f"FAILED {key}: {type(exc).__name__}: {str(exc)[:600]}")
        checkpoint["updated_at"] = now_iso()
        write_json(checkpoint_path, checkpoint)


def preview_err(result: dict) -> int:
    try:
        return int((result.get("preflight") or {}).get("issue_count") or 0)
    except Exception:  # noqa: BLE001
        return -1
