"""M9.9 persistent local render queue, output profiles and export bundles.

A single local worker thread (started lazily through Studio) processes queued
``VideoRenderVersion`` rows one at a time (default concurrency 1). Queue state
lives in the local database; a lock file with heartbeat prevents two Studio
processes from running workers against the same data directory. Active rows
from a dead/restarted worker are recovered as interrupted failures without
publishing partial outputs, while queued rows resume in priority/FIFO order.

States: queued -> preparing -> rendering -> encoding -> validating ->
completed | failed | cancelled. Outputs are always written into a fresh
per-render folder and never overwrite prior or completed outputs.
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
import threading
import time
import uuid
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

from django.conf import settings
from django.db import close_old_connections
from django.db.models import Count
from django.utils import timezone

from analytics.services import m9_audio, m9_engine, m9_studio
from content.models import VideoRenderVersion

DEFAULT_PROFILE = "vertical_1080x1920_30"
PROFILE_ORDER = [
    "vertical_1080x1920_30",
    "vertical_1080x1920_60",
    "draft_540x960_24",
    "square_1080x1080_30",
    "feed_1080x1350_30",
]
RENDER_PROFILES = {
    "vertical_1080x1920_30": {
        "key": "vertical_1080x1920_30", "label": "Vertical 1080×1920 · 30 fps (default)", "short": "Vertical 30",
        "width": 1080, "height": 1920, "fps": 30, "crf": 19,
        "description": "Default full-resolution vertical Reel: native 1080×1920 layout at CFR 30 fps, H.264 High yuv420p CRF 19, faststart, silent by default (optional AAC stereo 48 kHz).",
    },
    "vertical_1080x1920_60": {
        "key": "vertical_1080x1920_60", "label": "Vertical 1080×1920 · 60 fps", "short": "Vertical 60",
        "width": 1080, "height": 1920, "fps": 60, "crf": 20,
        "description": "Full-resolution vertical Reel at CFR 60 fps (smooth 60 Hz sampling of the same deterministic timeline), H.264 High yuv420p CRF 20, faststart, silent by default.",
    },
    "draft_540x960_24": {
        "key": "draft_540x960_24", "label": "Draft 540×960 · 24 fps", "short": "Draft 24",
        "width": 540, "height": 960, "fps": 24, "crf": 21,
        "description": "Fast draft/QA profile: scaled 540×960 portrait at CFR 24 fps, H.264 High yuv420p CRF 21, faststart, silent by default.",
    },
    "square_1080x1080_30": {
        "key": "square_1080x1080_30", "label": "Square 1080×1080 · 30 fps", "short": "Square 30",
        "width": 1080, "height": 1080, "fps": 30, "crf": 19,
        "description": "Square 1:1 export at CFR 30 fps. The full 1080×1920 composition is scaled to fit (contain) and centered on the themed background so no evidence or footer is cropped.",
    },
    "feed_1080x1350_30": {
        "key": "feed_1080x1350_30", "label": "Feed 1080×1350 · 30 fps", "short": "Feed 4:5",
        "width": 1080, "height": 1350, "fps": 30, "crf": 19,
        "description": "Feed 4:5 export at CFR 30 fps. The full 1080×1920 composition is scaled to fit (contain) and centered on the themed background so no evidence or footer is cropped.",
    },
}
PROFILE_ALIASES = {
    "default": "vertical_1080x1920_30", "vertical": "vertical_1080x1920_30", "vertical_30": "vertical_1080x1920_30",
    "vertical_1080x1920": "vertical_1080x1920_30", "1080x1920_30": "vertical_1080x1920_30", "full": "vertical_1080x1920_30",
    "vertical_60": "vertical_1080x1920_60", "1080x1920_60": "vertical_1080x1920_60", "60fps": "vertical_1080x1920_60", "60": "vertical_1080x1920_60",
    "draft": "draft_540x960_24", "draft_24": "draft_540x960_24", "540x960": "draft_540x960_24", "540x960_24": "draft_540x960_24", "24fps": "draft_540x960_24", "24": "draft_540x960_24",
    "square": "square_1080x1080_30", "square_30": "square_1080x1080_30", "1080x1080": "square_1080x1080_30", "1080x1080_30": "square_1080x1080_30", "1:1": "square_1080x1080_30",
    "feed": "feed_1080x1350_30", "feed_30": "feed_1080x1350_30", "1080x1350": "feed_1080x1350_30", "1080x1350_30": "feed_1080x1350_30", "4:5": "feed_1080x1350_30",
}
STATUS_ORDER = ["queued", "preparing", "rendering", "encoding", "validating", "completed", "failed", "cancelled"]
STATUS_LABELS = {
    "queued": "Queued", "preparing": "Preparing", "rendering": "Rendering", "encoding": "Encoding",
    "validating": "Validating", "completed": "Completed", "failed": "Failed", "cancelled": "Cancelled",
}
ACTIVE_STATUSES = ("preparing", "rendering", "encoding", "validating")
TERMINAL_STATUSES = ("completed", "failed", "cancelled")
ALLOWED_CRF = (18, 21)
CONCURRENCY = 1
ETA_MIN_FRAMES = 8
ETA_MIN_ELAPSED_SECONDS = 0.5
HEARTBEAT_STALE_SECONDS = 30.0
INTERRUPTED_MESSAGE = (
    "Render was interrupted when the Studio worker stopped or restarted. "
    "No partial output was published; retry creates a new queued export without overwriting earlier outputs."
)
_BUNDLE_LOCK = threading.Lock()
_QLOCK = threading.RLock()
_CANCEL_EVENTS: dict[int, threading.Event] = {}
_STATE: dict = {
    "thread": None, "stop": None, "wake": None, "root": None, "worker_id": None,
    "lock_owned": False, "started_at": None, "current_row": None, "lock_holder": None,
}


# ---------------------------------------------------------------------------
# Output profiles
# ---------------------------------------------------------------------------

def normalize_profile(value=None) -> str:
    if value in (None, ""):
        return DEFAULT_PROFILE
    raw = str(value).strip().lower().replace(" ", "_").replace("×", "x")
    key = PROFILE_ALIASES.get(raw, raw)
    if key not in RENDER_PROFILES:
        raise m9_studio.StudioError(
            f"Unknown output profile “{value}”. Choose one of: {', '.join(PROFILE_ORDER)}.",
            code="invalid_profile", status=422, details={"profiles": PROFILE_ORDER},
        )
    return key


def resolve_output_profile(profile=None, crf=None) -> dict:
    key = normalize_profile(profile)
    base = dict(RENDER_PROFILES[key])
    if crf not in (None, ""):
        bad = isinstance(crf, bool)
        try:
            c = int(crf)
            if isinstance(crf, float) and not float(crf).is_integer():
                bad = True
        except (TypeError, ValueError):
            bad = True
            c = 0
        if bad or not (ALLOWED_CRF[0] <= c <= ALLOWED_CRF[1]):
            raise m9_studio.StudioError(
                f"CRF must be an integer between {ALLOWED_CRF[0]} and {ALLOWED_CRF[1]} for the CPU H.264 default profile.",
                code="invalid_crf", status=422, details={"allowed": list(ALLOWED_CRF)},
            )
        base["crf"] = c
    width, height, fps = int(base["width"]), int(base["height"]), int(base["fps"])
    scale = min(width / 1080.0, height / 1920.0)
    x = (width - 1080.0 * scale) / 2.0
    y = (height - 1920.0 * scale) / 2.0
    if abs(scale * 1080.0 - width) < 0.5 and abs(scale * 1920.0 - height) < 0.5:
        fit = "native" if (width == 1080 and height == 1920) else "scaled"
    else:
        fit = "contain"
    base.update({
        "scale": round(scale, 8), "x": round(x, 4), "y": round(y, 4), "fit": fit, "background": "#0B1120",
        "codec": "libx264", "profile": "high", "preset": "medium", "pix_fmt": "yuv420p",
        "crf_range": list(ALLOWED_CRF), "faststart": True, "cfr": True,
        "audio": "optional_aac_48k_stereo_silent_default",
    })
    return base


def profiles_payload() -> list[dict]:
    items = []
    for key in PROFILE_ORDER:
        spec = resolve_output_profile(key)
        items.append({
            "key": spec["key"], "label": spec["label"], "short": spec["short"],
            "width": spec["width"], "height": spec["height"], "fps": spec["fps"], "crf": spec["crf"],
            "crf_range": spec["crf_range"], "fit": spec["fit"], "scale": spec["scale"],
            "codec": spec["codec"], "profile": spec["profile"], "preset": spec["preset"],
            "pix_fmt": spec["pix_fmt"], "faststart": spec["faststart"], "cfr": spec["cfr"],
            "audio": spec["audio"], "description": spec["description"],
        })
    return items


def output_frame_count(src_frames: int, src_fps: int, out_fps: int) -> int:
    return max(1, int(round(int(src_frames) * int(out_fps) / float(max(1, int(src_fps))))))


def format_eta(seconds: float | None) -> str:
    if seconds is None:
        return ""
    s = max(0, int(round(float(seconds))))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    if h:
        return f"{h}:{m:02d}:{sec:02d}"
    return f"{m}:{sec:02d}"


# ---------------------------------------------------------------------------
# Small helpers (paths, PIDs, locks)
# ---------------------------------------------------------------------------

def _data_root(data_root=None) -> Path:
    return Path(data_root or settings.DATA_ROOT).resolve()


def _lock_path(root: Path) -> Path:
    return root / "runtime" / "m9_render_queue.lock"


def _now_iso() -> str:
    return datetime.now(m9_studio.TZ).isoformat()


def _pid_alive(pid) -> bool:
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    if pid == os.getpid():
        return True
    if os.name == "nt":
        try:
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            handle = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
            if not handle:
                return False
            try:
                code = ctypes.c_ulong()
                ok = ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
                return bool(ok and code.value == 259)
            finally:
                ctypes.windll.kernel32.CloseHandle(handle)
        except Exception:  # noqa: BLE001
            return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


def _read_lock(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def _write_lock(path: Path, info: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def _try_acquire_worker_lock(root: Path, worker_id: str) -> tuple[bool, dict]:
    path = _lock_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    now = time.time()
    info = {"worker_id": worker_id, "pid": os.getpid(), "heartbeat": now, "started_at": _now_iso()}
    for _ in range(3):
        try:
            fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(info, fh)
            return True, info
        except FileExistsError:
            existing = _read_lock(path)
            if existing.get("worker_id") == worker_id:
                return True, existing
            age = now - float(existing.get("heartbeat") or 0)
            pid = existing.get("pid")
            stale = (not _pid_alive(pid)) or age > HEARTBEAT_STALE_SECONDS or (pid == os.getpid())
            if stale:
                try:
                    path.unlink()
                except FileNotFoundError:
                    pass
                except Exception:  # noqa: BLE001
                    pass
                continue
            return False, existing
    return False, _read_lock(path)


def _touch_worker_lock(root: Path, worker_id: str, current_row=None) -> None:
    try:
        path = _lock_path(root)
        existing = _read_lock(path)
        if existing.get("worker_id") != worker_id:
            return
        existing["heartbeat"] = time.time()
        existing["pid"] = os.getpid()
        existing["current_render_id"] = current_row
        _write_lock(path, existing)
    except Exception:  # noqa: BLE001
        pass


def _release_worker_lock(root: Path, worker_id: str) -> None:
    try:
        path = _lock_path(root)
        existing = _read_lock(path)
        if existing.get("worker_id") == worker_id:
            path.unlink()
    except Exception:  # noqa: BLE001
        pass


def _new_worker_id() -> str:
    return f"m9q-{os.getpid()}-{uuid.uuid4().hex[:8]}"


def _current_row_id():
    with _QLOCK:
        return _STATE.get("current_row")


# ---------------------------------------------------------------------------
# Enqueue / cancel / retry
# ---------------------------------------------------------------------------

def _build_plan(comp, profile: dict) -> tuple[str, dict, dict]:
    doc, src_meta = m9_studio.saved_document(comp)
    src_frames = int(src_meta.get("total_frames") or 0)
    if src_frames <= 0:
        raise m9_studio.StudioError("Composition has no frames to render.", code="empty_timeline", status=422)
    audio_spec = m9_audio.build_audio_render_spec(comp, src_meta)
    return doc, src_meta, audio_spec


def enqueue_render(comp, *, profile=None, crf=None, priority=0, retry_of=None, source="editor", data_root=None, start_worker: bool = True) -> VideoRenderVersion:
    prof = resolve_output_profile(profile, crf)
    try:
        prio = int(priority or 0)
    except (TypeError, ValueError) as exc:
        raise m9_studio.StudioError("Queue priority must be an integer between -100 and 100.", code="invalid_priority", status=422) from exc
    if prio < -100 or prio > 100:
        raise m9_studio.StudioError("Queue priority must be between -100 and 100.", code="invalid_priority", status=422)
    root = _data_root(data_root)
    doc, src_meta, audio_spec = _build_plan(comp, prof)
    src_frames = int(src_meta.get("total_frames") or 0)
    src_fps = int(src_meta.get("fps") or 30)
    src_duration = round(src_frames / float(src_fps), 6)
    out_frames = output_frame_count(src_frames, src_fps, prof["fps"])
    out_duration = round(out_frames / float(prof["fps"]), 6)
    now = datetime.now(m9_studio.TZ)
    short = uuid.uuid4().hex[:8]
    seq = f"m9studio-{comp.id}-{now:%Y%m%d-%H%M%S}-{short}"
    studio_root = root / "exports" / "m9" / "studio"
    studio_root.mkdir(parents=True, exist_ok=True)
    out_dir = studio_root / f"{comp.id}_{now:%Y%m%d_%H%M%S}_{short}"
    while out_dir.exists():
        short = uuid.uuid4().hex[:8]
        seq = f"m9studio-{comp.id}-{now:%Y%m%d-%H%M%S}-{short}"
        out_dir = studio_root / f"{comp.id}_{now:%Y%m%d_%H%M%S}_{short}"
    out_dir.mkdir(parents=True, exist_ok=False)
    key = comp.template_key
    if m9_studio.m9_video_templates.is_template_key(key):
        filename_base = f"CS_{key}"
    elif key == m9_studio.m9_convert.CONVERT_TEMPLATE_KEY:
        filename_base = "CS_ConvertedReel"
    else:
        filename_base = m9_studio.get_template(key)["filename_base"]
    filename = f"{filename_base}_{now:%Y%m%d_%H%M%S}_{short}.mp4"
    mp4_path = out_dir / filename
    mp4_url = f"/studio-exports/m9/studio/{out_dir.name}/{filename}"
    latest_rev = comp.revisions.first() if hasattr(comp, "revisions") else None
    audio_mode = str(audio_spec.get("mode") or "silent")
    plan = {
        "schema": 1, "doc": doc, "meta": src_meta, "audio_spec": audio_spec, "profile": prof,
        "composition_id": comp.id, "composition_name": comp.name, "sequence_id": seq,
        "mp4_path": str(mp4_path.resolve()), "out_dir": str(out_dir.resolve()), "mp4_url": mp4_url,
        "created_at": now.isoformat(),
    }
    try:
        (out_dir / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, default=str), encoding="utf-8")
        metadata = {
            "expected_frames": out_frames, "expected_duration": out_duration,
            "source_frames": src_frames, "source_fps": src_fps, "source_duration": src_duration,
            "profile": prof["key"], "profile_label": prof["label"],
            "profile_spec": {k: prof.get(k) for k in ("key", "label", "width", "height", "fps", "crf", "scale", "x", "y", "fit", "codec", "preset", "pix_fmt", "profile", "crf_range", "faststart", "cfr", "audio")},
            "output_profile": {"width": prof["width"], "height": prof["height"], "fps": prof["fps"], "fit": prof["fit"], "scale": prof["scale"]},
            "template": key, "composition_name": comp.name,
            "converted": key == m9_studio.m9_convert.CONVERT_TEMPLATE_KEY,
            "template_library": m9_studio.m9_video_templates.is_template_key(key),
            "template_id": key if m9_studio.m9_video_templates.is_template_key(key) else None,
            "idea_id": (comp.source_meta or {}).get("inspiration_idea_id"),
            "source_project_id": comp.source_project_id, "source_revision_id": comp.source_revision_id,
            "audio_mode": audio_mode, "audio_enabled": audio_mode == "audio",
            "audio_summary": audio_spec.get("summary") or {},
            "audio_tracks": audio_spec.get("track_meta") or [],
            "audio_tracks_count": len(audio_spec.get("track_meta") or []),
            "audio_peak_protection": (audio_spec.get("resolved") or {}).get("peak_protection"),
            "cancelled": False, "interrupted": False,
            "queue": {"priority": prio, "source": source, "enqueued_at": now.isoformat(), "retry_of": retry_of},
            "retry_of": retry_of, "attempt": 1,
            "progress_metrics": {"frames_done": 0, "frames_total": out_frames, "render_fps": None, "eta_seconds": None, "eta_text": "", "elapsed_seconds": 0.0},
        }
        row = VideoRenderVersion.objects.create(
            composition=comp, sequence_id=seq, status="queued", progress=0, stage="Queued for local render",
            revision_id=latest_rev.id if latest_rev else None, output_dir=str(out_dir.resolve()), mp4_path=str(mp4_path.resolve()),
            mp4_url=mp4_url, profile=prof["key"], width=prof["width"], height=prof["height"], fps=prof["fps"],
            crf=prof["crf"], priority=prio, attempt=1, retry_of=retry_of, metadata=metadata,
        )
    except Exception:
        try:
            if out_dir.exists() and out_dir.is_dir():
                for p in out_dir.iterdir():
                    try:
                        p.unlink()
                    except Exception:  # noqa: BLE001
                        pass
                out_dir.rmdir()
        except Exception:  # noqa: BLE001
            pass
        raise
    if start_worker:
        ensure_worker(data_root=root)
    return row


def cancel_render_row(row: VideoRenderVersion) -> dict:
    row.refresh_from_db()
    if row.status == "queued":
        meta = dict(row.metadata or {})
        meta["cancelled"] = True
        meta["cancelled_before_start"] = True
        updated = VideoRenderVersion.objects.filter(pk=row.id, status="queued").update(
            status="cancelled", stage="Cancelled before start", progress=0, cancel_requested=True,
            completed_at=timezone.now(), heartbeat_at=timezone.now(), metadata=meta,
        )
        if not updated:
            row.refresh_from_db()
            return cancel_render_row(row)
        return {
            "ok": True, "cancel_requested": True, "render_id": row.id, "status": "cancelled",
            "message": "Queued render cancelled before it started. No output was published.",
        }
    if row.status in ACTIVE_STATUSES:
        VideoRenderVersion.objects.filter(pk=row.id).update(cancel_requested=True)
        ev = _CANCEL_EVENTS.get(row.id)
        if ev is not None:
            ev.set()
        return {
            "ok": True, "cancel_requested": True, "render_id": row.id, "status": row.status,
            "message": "Cancel requested. The local worker will stop and no output will be published.",
        }
    raise m9_studio.StudioError(
        f"Render #{row.id} is already {row.status}; only a queued or active render can be cancelled.",
        code="render_not_cancellable", status=409,
    )


def retry_render_row(row: VideoRenderVersion, *, profile=None, crf=None, priority=None, data_root=None, start_worker: bool = True) -> VideoRenderVersion:
    row.refresh_from_db()
    if row.status not in ("failed", "cancelled"):
        raise m9_studio.StudioError(
            f"Render #{row.id} is {row.status}; only a failed or cancelled render can be retried.",
            code="render_not_retryable", status=409,
        )
    use_crf = crf if crf not in (None, "") else (row.crf if ALLOWED_CRF[0] <= int(row.crf or 19) <= ALLOWED_CRF[1] else None)
    use_priority = row.priority if priority is None else priority
    return enqueue_render(
        row.composition, profile=profile or row.profile or DEFAULT_PROFILE, crf=use_crf, priority=use_priority,
        retry_of=row.id, source=f"retry:{row.id}", data_root=data_root, start_worker=start_worker,
    )


# ---------------------------------------------------------------------------
# Recovery / locking
# ---------------------------------------------------------------------------

def _interrupt_row(row: VideoRenderVersion, message: str) -> None:
    out_dir = Path(row.output_dir) if row.output_dir else None
    if out_dir and out_dir.is_dir():
        for name in ([Path(row.mp4_path).name] if row.mp4_path else []) + ["video_silent.mp4"]:
            try:
                f = out_dir / name
                if f.exists() and f.is_file():
                    f.unlink()
            except Exception:  # noqa: BLE001
                pass
        try:
            (out_dir / "error.txt").write_text(message + "\n", encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
    meta = dict(row.metadata or {})
    meta["cancelled"] = False
    meta["interrupted"] = True
    hist = list(meta.get("stage_history") or [])
    hist.append({"status": "failed", "stage": "Interrupted", "progress": int(row.progress or 0), "at": _now_iso()})
    meta["stage_history"] = hist[-60:]
    VideoRenderVersion.objects.filter(pk=row.id, status__in=ACTIVE_STATUSES).update(
        status="failed", stage="Interrupted", error=message[:4000], completed_at=timezone.now(),
        heartbeat_at=timezone.now(), metadata=meta,
    )


def recover_interrupted(*, worker_id: str | None = None, root=None, force: bool = False, older_than_seconds: float | None = None) -> list[int]:
    cutoff = timezone.now() - timedelta(seconds=HEARTBEAT_STALE_SECONDS if older_than_seconds is None else float(older_than_seconds))
    recovered: list[int] = []
    for row in VideoRenderVersion.objects.filter(status__in=ACTIVE_STATUSES).order_by("id"):
        if worker_id and row.worker_id == worker_id:
            continue
        if not force and row.heartbeat_at is not None and row.heartbeat_at > cutoff:
            continue
        _interrupt_row(row, INTERRUPTED_MESSAGE)
        recovered.append(row.id)
    return recovered


def recover_stale(*, root=None, current_row_id=None) -> list[int]:
    recovered: list[int] = []
    for row in VideoRenderVersion.objects.filter(status__in=ACTIVE_STATUSES).order_by("id"):
        if current_row_id is not None and row.id == current_row_id:
            continue
        if row.heartbeat_at is not None:
            age = (timezone.now() - row.heartbeat_at).total_seconds()
            if age <= HEARTBEAT_STALE_SECONDS:
                continue
        _interrupt_row(row, INTERRUPTED_MESSAGE)
        recovered.append(row.id)
    return recovered


# ---------------------------------------------------------------------------
# Worker status
# ---------------------------------------------------------------------------

def worker_status(data_root=None) -> dict:
    root = _data_root(data_root)
    with _QLOCK:
        th = _STATE.get("thread")
        wid = _STATE.get("worker_id")
        started = _STATE.get("started_at")
        lock_owned = bool(_STATE.get("lock_owned"))
        current = _STATE.get("current_row")
        holder = _STATE.get("lock_holder")
        alive = bool(th is not None and th.is_alive())
    lock_info = _read_lock(_lock_path(root))
    now = time.time()
    age = None
    if lock_info.get("heartbeat") is not None:
        try:
            age = round(max(0.0, now - float(lock_info.get("heartbeat"))), 1)
        except (TypeError, ValueError):
            age = None
    return {
        "running": bool(alive and lock_owned),
        "thread_alive": alive,
        "worker_id": wid if alive else None,
        "pid": os.getpid(),
        "concurrency": CONCURRENCY,
        "data_root": str(root),
        "lock_owned": bool(lock_owned and alive),
        "lock": lock_info,
        "lock_holder": holder or (lock_info if lock_info else None),
        "lock_age_seconds": age,
        "started_at": started,
        "current_render_id": current if alive else None,
        "heartbeat_at": _now_iso() if alive and lock_owned else None,
    }


def queue_positions() -> dict[int, int]:
    ordered = list(VideoRenderVersion.objects.filter(status="queued").order_by("-priority", "created_at", "id").values_list("id", flat=True))
    return {rid: idx + 1 for idx, rid in enumerate(ordered)}


def queue_counts() -> dict[str, int]:
    counts = {key: 0 for key in STATUS_ORDER}
    for row in VideoRenderVersion.objects.values("status").annotate(n=Count("id")):
        if row["status"] in counts:
            counts[row["status"]] = int(row["n"])
    counts["active"] = sum(counts.get(k, 0) for k in ACTIVE_STATUSES)
    counts["total"] = sum(counts.get(k, 0) for k in STATUS_ORDER)
    return counts


# ---------------------------------------------------------------------------
# Worker thread + execution
# ---------------------------------------------------------------------------

def ensure_worker(data_root=None) -> dict:
    root = _data_root(data_root)
    old = None
    with _QLOCK:
        th = _STATE.get("thread")
        alive = bool(th is not None and th.is_alive())
        same_root = alive and _STATE.get("root") == root
        if same_root:
            wake = _STATE.get("wake")
            if wake is not None:
                wake.set()
        else:
            if alive:
                old = (_STATE.get("thread"), _STATE.get("root"), _STATE.get("worker_id"), _STATE.get("stop"), _STATE.get("wake"))
                if old[4] is not None:
                    old[4].set()
                if old[3] is not None:
                    old[3].set()
                _STATE.update({"thread": None, "stop": None, "wake": None, "root": None, "worker_id": None, "lock_owned": False, "current_row": None})
            stop_event = threading.Event()
            wake_event = threading.Event()
            worker_id = _new_worker_id()
            _STATE.update({
                "stop": stop_event, "wake": wake_event, "root": root, "worker_id": worker_id,
                "lock_owned": False, "started_at": _now_iso(), "current_row": None, "lock_holder": None,
            })
            thread = threading.Thread(target=_worker_loop, args=(root, worker_id, stop_event, wake_event), daemon=True, name=f"m9-render-queue-{worker_id[-4:]}")
            _STATE["thread"] = thread
            thread.start()
    if old is not None:
        old_thread, old_root, old_wid, _os, _ow = old
        if old_thread is not None and old_thread.is_alive():
            old_thread.join(timeout=5.0)
        if old_root is not None and old_wid:
            _release_worker_lock(old_root, old_wid)
    for _ in range(100):
        with _QLOCK:
            ready = bool(_STATE.get("lock_owned") or _STATE.get("lock_holder"))
        if ready:
            break
        time.sleep(0.01)
    return worker_status(data_root=root)


def _request_stop_worker():
    with _QLOCK:
        th = _STATE.get("thread")
        root = _STATE.get("root")
        wid = _STATE.get("worker_id")
        stop_event = _STATE.get("stop")
        wake = _STATE.get("wake")
        if wake is not None:
            wake.set()
        if stop_event is not None:
            stop_event.set()
        if th is None or not th.is_alive():
            _STATE.update({"thread": None, "lock_owned": False, "current_row": None, "lock_holder": None})
            th = None
        return th, root, wid


def _finish_stop_worker(th, root, wid) -> None:
    if th is not None and th.is_alive():
        th.join(timeout=5.0)
    if root is not None and wid:
        _release_worker_lock(root, wid)
    with _QLOCK:
        _STATE.update({"thread": None, "lock_owned": False, "current_row": None, "lock_holder": None, "stop": None, "wake": None, "root": None, "worker_id": None, "started_at": None})


def reset_worker_state_for_tests() -> None:
    """Stop the in-process worker thread and release its lock (tests only)."""
    th, root, wid = _request_stop_worker()
    _finish_stop_worker(th, root, wid)
    _CANCEL_EVENTS.clear()


def _worker_loop(root: Path, worker_id: str, stop_event: threading.Event, wake_event: threading.Event) -> None:
    close_old_connections()
    acquired = False
    try:
        while not stop_event.is_set():
            if not acquired:
                ok, info = _try_acquire_worker_lock(root, worker_id)
                if ok:
                    acquired = True
                    with _QLOCK:
                        _STATE["lock_owned"] = True
                        _STATE["lock_holder"] = None
                    try:
                        recover_interrupted(worker_id=worker_id, root=root, force=True)
                    except Exception:  # noqa: BLE001
                        pass
                else:
                    with _QLOCK:
                        _STATE["lock_owned"] = False
                        _STATE["lock_holder"] = info
                    stop_event.wait(0.4)
                    continue
            _touch_worker_lock(root, worker_id, current_row=_current_row_id())
            try:
                did = process_next_job(root=root, worker_id=worker_id, stop_event=stop_event)
            except Exception:  # noqa: BLE001
                did = False
            if did:
                wake_event.clear()
                continue
            try:
                recover_stale(root=root, current_row_id=_current_row_id())
            except Exception:  # noqa: BLE001
                pass
            wake_event.wait(0.35)
            wake_event.clear()
    finally:
        if acquired:
            _release_worker_lock(root, worker_id)
        with _QLOCK:
            if _STATE.get("worker_id") == worker_id:
                _STATE["lock_owned"] = False
                _STATE["current_row"] = None
        close_old_connections()


def process_next_job(*, root=None, worker_id: str | None = None, stop_event=None, recover_first: bool = False) -> bool:
    """Claim and execute the next queued render synchronously (one job)."""
    worker_id = worker_id or _new_worker_id()
    if recover_first:
        recover_stale(root=root, current_row_id=_current_row_id())
    claimed_id = None
    with _QLOCK:
        if VideoRenderVersion.objects.filter(status__in=ACTIVE_STATUSES).exists():
            return False
        row = VideoRenderVersion.objects.filter(status="queued").order_by("-priority", "created_at", "id").first()
        if row is None:
            return False
        now = timezone.now()
        updated = VideoRenderVersion.objects.filter(pk=row.id, status="queued").update(
            status="preparing", worker_id=worker_id, started_at=now, heartbeat_at=now,
            stage="Preparing render plan & preflight", progress=1, cancel_requested=False,
        )
        if not updated:
            return False
        claimed_id = row.id
        _STATE["current_row"] = claimed_id
    try:
        execute_render_row(claimed_id, worker_id=worker_id, stop_event=stop_event)
    finally:
        with _QLOCK:
            if _STATE.get("current_row") == claimed_id:
                _STATE["current_row"] = None
        close_old_connections()
    return True


def execute_render_row(row_id: int, *, worker_id: str = "inline", stop_event=None) -> None:
    close_old_connections()
    row = VideoRenderVersion.objects.filter(pk=row_id).first()
    if row is None or row.status != "preparing":
        return
    out_dir = Path(row.output_dir)
    mp4_path = Path(row.mp4_path)
    plan_path = out_dir / "plan.json"
    temp_video = out_dir / "video_silent.mp4"
    cancel_event = threading.Event()
    _CANCEL_EVENTS[row_id] = cancel_event
    meta_in = row.metadata or {}
    expected_frames = int(meta_in.get("expected_frames") or 0)
    state = {
        "status": "preparing", "stage": "Preparing render plan & preflight", "progress": 1,
        "frames_done": 0, "frames_total": expected_frames, "render_fps": None,
        "eta_seconds": None, "eta_text": "", "elapsed_seconds": 0.0, "render_started_at": None,
    }
    state_lock = threading.Lock()
    stop_reporter = threading.Event()
    last_persist = {"t": 0.0, "sig": None}
    audio_mode = str(meta_in.get("audio_mode") or "silent")
    audio_summary = meta_in.get("audio_summary") or {}
    stage_log: list[dict] = []

    def record_stage(status: str, stage: str, progress: int) -> None:
        if stage_log and stage_log[-1]["status"] == status and stage_log[-1]["stage"] == stage:
            return
        stage_log.append({"status": status, "stage": str(stage)[:180], "progress": int(progress), "at": _now_iso()})
        if len(stage_log) > 60:
            del stage_log[:20]

    def snapshot_state() -> dict:
        with state_lock:
            return dict(state)

    def update_state(**kw) -> None:
        with state_lock:
            state.update(kw)

    def persist(force: bool = False) -> None:
        now = time.time()
        snap = snapshot_state()
        sig = (snap["status"], snap["stage"], snap["progress"], snap["eta_seconds"], snap["frames_done"])
        if not force and sig == last_persist["sig"] and now - last_persist["t"] < 0.9:
            return
        last_persist["sig"] = sig
        last_persist["t"] = now
        try:
            meta = VideoRenderVersion.objects.filter(pk=row_id).values_list("metadata", flat=True).first() or {}
            meta = dict(meta) if isinstance(meta, dict) else {}
            meta["progress_metrics"] = {
                "frames_done": int(snap.get("frames_done") or 0), "frames_total": int(snap.get("frames_total") or 0),
                "render_fps": snap.get("render_fps"), "eta_seconds": snap.get("eta_seconds"),
                "eta_text": snap.get("eta_text") or "", "elapsed_seconds": snap.get("elapsed_seconds") or 0.0,
            }
            meta["stage_history"] = list(stage_log)
            VideoRenderVersion.objects.filter(pk=row_id, status__in=ACTIVE_STATUSES).update(
                status=snap["status"], stage=str(snap["stage"])[:180],
                progress=int(max(0, min(99, int(snap["progress"])))),
                heartbeat_at=timezone.now(), metadata=meta,
            )
        except Exception:  # noqa: BLE001
            pass

    def reporter() -> None:
        close_old_connections()
        last_hb = 0.0
        while not stop_reporter.is_set():
            try:
                flag = VideoRenderVersion.objects.filter(pk=row_id).values_list("cancel_requested", flat=True).first()
                if flag:
                    cancel_event.set()
            except Exception:  # noqa: BLE001
                pass
            persist(force=False)
            try:
                if time.time() - last_hb >= 0.45:
                    VideoRenderVersion.objects.filter(pk=row_id, status__in=ACTIVE_STATUSES).update(heartbeat_at=timezone.now())
                    last_hb = time.time()
            except Exception:  # noqa: BLE001
                pass
            stop_reporter.wait(0.3)
        close_old_connections()

    reporter_thread = threading.Thread(target=reporter, daemon=True, name=f"m9-queue-progress-{row_id}")
    reporter_thread.start()

    def _cancelled() -> bool:
        return bool(cancel_event.is_set() or (stop_event is not None and stop_event.is_set()))

    def _cancel_error():
        return m9_studio.StudioError("Render cancelled by user. No output was published. Start a new export when ready.", code="render_cancelled", status=409)

    try:
        record_stage("preparing", "Preparing render plan & preflight", 1)
        if _cancelled():
            raise _cancel_error()
        if not plan_path.is_file():
            raise m9_studio.StudioError(
                "Render plan file is missing from the render folder. Retry creates a fresh plan without overwriting earlier outputs.",
                code="plan_missing", status=500,
            )
        try:
            plan = json.loads(plan_path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            raise m9_studio.StudioError(f"Render plan could not be read: {exc}. Retry creates a fresh plan.", code="plan_corrupt", status=500) from exc
        doc = plan.get("doc") or ""
        src_meta = plan.get("meta") or {}
        audio_spec = plan.get("audio_spec") or {"mode": "silent"}
        profile = plan.get("profile") or resolve_output_profile(row.profile, row.crf)
        audio_mode = str(audio_spec.get("mode") or "silent")
        audio_summary = audio_spec.get("summary") or {}
        audio_tracks_meta = audio_spec.get("track_meta") or []
        width, height, out_fps = int(profile["width"]), int(profile["height"]), int(profile["fps"])
        src_frames = int(src_meta.get("total_frames") or 0)
        src_fps = int(src_meta.get("fps") or 30)
        expected_frames = output_frame_count(src_frames, src_fps, out_fps)
        expected_duration = round(expected_frames / float(out_fps), 6)
        update_state(frames_total=expected_frames)
        engine_profile = {
            "width": width, "height": height, "fps": out_fps, "scale": profile.get("scale", 1.0),
            "x": profile.get("x", 0.0), "y": profile.get("y", 0.0), "background": profile.get("background", "#0B1120"),
        }

        def frame_progress(kind: str, done: int, total: int) -> None:
            if _cancelled():
                raise _cancel_error()
            now = time.time()
            if kind == "preflight":
                update_state(status="preparing", stage="Preflight layout & safe-zone check", progress=2)
                record_stage("preparing", "Preflight layout & safe-zone check", 2)
            elif kind == "ready":
                update_state(
                    status="rendering", progress=4, frames_done=0, frames_total=total,
                    render_started_at=now, eta_seconds=None, eta_text="", render_fps=None,
                    stage=f"Rendering frames 0/{total} ({width}×{height}, {out_fps} fps)",
                )
                record_stage("rendering", f"Rendering frames 0/{total} ({width} x {height}, {out_fps} fps)", 4)
            elif kind == "frame":
                snap = snapshot_state()
                started = snap.get("render_started_at") or now
                elapsed = max(0.0001, now - started)
                avg_fps = done / elapsed if elapsed > 0 else 0.0
                span = 80 if audio_mode == "audio" else 86
                pct = 4 + int(span * (done / max(1, total)))
                eta = None
                eta_text = ""
                if done >= ETA_MIN_FRAMES and elapsed >= ETA_MIN_ELAPSED_SECONDS and avg_fps > 0:
                    eta = max(0.0, (total - done) / avg_fps)
                    eta_text = format_eta(eta)
                stage = f"Rendering frames {done}/{total} ({width}×{height}, {out_fps} fps)"
                if avg_fps > 0:
                    stage += f" · {avg_fps:.1f} fps"
                if eta is not None:
                    stage += f" · ETA {eta_text}"
                update_state(
                    status="rendering", stage=stage, progress=pct, frames_done=done, frames_total=total,
                    render_fps=round(avg_fps, 2) if avg_fps > 0 else None,
                    eta_seconds=round(eta, 1) if eta is not None else None, eta_text=eta_text,
                    elapsed_seconds=round(elapsed, 2),
                )
            elif kind == "validating":
                update_state(status="validating", stage="Validating MP4 specs, decode, frame count and duration", progress=94)

        audio_mix_seconds = 0.0
        if audio_mode == "audio":
            result_video = m9_engine.render_composition(
                doc, src_meta, temp_video, progress=frame_progress, crf=int(profile["crf"]),
                frame_format="jpeg", jpeg_quality=96, output_profile=engine_profile,
            )
            if _cancelled():
                raise _cancel_error()
            update_state(status="encoding", stage="Mixing timed audio track (FFmpeg AAC stereo 48 kHz)", progress=88)
            record_stage("encoding", "Mixing timed audio track (FFmpeg AAC stereo 48 kHz)", 88)
            persist(force=True)
            mix = m9_audio.mix_audio_track(temp_video, mp4_path, audio_spec, cancel_event=cancel_event)
            audio_mix_seconds = float(mix.get("audio_mix_seconds") or 0.0)
            try:
                temp_video.unlink()
            except Exception:  # noqa: BLE001
                pass
            result = dict(result_video)
            result["bytes"] = mp4_path.stat().st_size
            result["audio_mix_seconds"] = round(audio_mix_seconds, 3)
            result["total_seconds"] = round(float(result_video.get("total_seconds") or 0.0) + audio_mix_seconds, 3)
            result["effective_render_fps"] = round(float(result_video.get("frames") or 0) / max(0.001, float(result_video.get("render_seconds") or 0.0) + audio_mix_seconds), 2)
        else:
            result = m9_engine.render_composition(
                doc, src_meta, mp4_path, progress=frame_progress, crf=int(profile["crf"]),
                frame_format="jpeg", jpeg_quality=96, output_profile=engine_profile,
            )
            update_state(status="encoding", stage="Finalizing MP4 container (faststart)", progress=88)
            record_stage("encoding", "Finalizing MP4 container (faststart)", 88)
            persist(force=True)
        if _cancelled():
            raise _cancel_error()
        update_state(status="validating", stage="Validating MP4 specs, decode, frames, duration & audio", progress=94)
        record_stage("validating", "Validating MP4 specs, decode, frames, duration & audio", 94)
        persist(force=True)
        out_meta = {**src_meta, "width": width, "height": height, "fps": out_fps, "total_frames": expected_frames, "duration": expected_duration}
        validation = m9_studio.validate_rendered_video(mp4_path, out_meta, out_dir, row.mp4_url, audio_mode=audio_mode, fps=out_fps)
        if not validation.get("ok"):
            raise m9_engine.M9RenderError(
                "Export validation failed: " + "; ".join(validation.get("errors") or ["unknown validation error"]) +
                ". The partial MP4 was kept for diagnosis but is not offered as a completed export."
            )
        if _cancelled():
            raise _cancel_error()
        preserved_meta = VideoRenderVersion.objects.filter(pk=row_id).values_list("metadata", flat=True).first() or {}
        progress_snap = snapshot_state()
        completed_meta = {
            **(preserved_meta if isinstance(preserved_meta, dict) else {}),
            "frames": result["frames"], "fps": result["fps"], "duration": result["duration"],
            "width": result["width"], "height": result["height"], "crf": result["crf"],
            "frame_format": result.get("frame_format"), "jpeg_quality": result.get("jpeg_quality"),
            "bytes": result["bytes"], "render_seconds": result["render_seconds"],
            "finalize_seconds": result["finalize_seconds"], "total_seconds": result["total_seconds"],
            "effective_render_fps": result["effective_render_fps"], "preflight": result.get("preflight"),
            "validation": validation, "frame_urls": validation.get("frame_urls") or {},
            "sample_times": validation.get("sample_times") or {},
            "audio_mode": audio_mode, "audio_enabled": audio_mode == "audio",
            "audio_summary": audio_summary, "audio_tracks": audio_tracks_meta,
            "audio_tracks_count": len(audio_tracks_meta), "audio_mix_seconds": round(audio_mix_seconds, 3),
            "audio_peak_protection": (audio_spec.get("resolved") or {}).get("peak_protection"),
            "audio_validation": validation.get("audio_validation"),
            "cancelled": False, "interrupted": False,
            "profile": profile["key"], "profile_label": profile["label"],
            "profile_spec": {k: profile.get(k) for k in ("key", "label", "width", "height", "fps", "crf", "scale", "x", "y", "fit", "codec", "preset", "pix_fmt", "profile", "crf_range", "faststart", "cfr", "audio")},
            "output_profile": {"width": width, "height": height, "fps": out_fps, "fit": profile.get("fit"), "scale": profile.get("scale")},
            "source_timeline": result.get("source_timeline") or {"width": src_meta.get("width"), "height": src_meta.get("height"), "fps": src_fps, "total_frames": src_frames, "duration": round(src_frames / float(src_fps), 6)},
            "progress_metrics": {
                "frames_done": result["frames"], "frames_total": result["frames"],
                "render_fps": progress_snap.get("render_fps") or result.get("effective_render_fps"),
                "eta_seconds": 0, "eta_text": "0:00", "elapsed_seconds": round(float(result.get("render_seconds") or 0.0), 2),
            },
            "queue": {**(preserved_meta.get("queue") if isinstance(preserved_meta, dict) and isinstance(preserved_meta.get("queue"), dict) else {}), "worker_id": worker_id, "started_at": row.started_at.isoformat() if row.started_at else None},
            "retry_of": row.retry_of, "attempt": row.attempt, "expected_frames": expected_frames, "expected_duration": expected_duration,
        }
        record_stage("completed", "Completed", 100)
        completed_meta["stage_history"] = list(stage_log)
        stop_reporter.set()
        reporter_thread.join(timeout=3)
        VideoRenderVersion.objects.filter(pk=row_id).update(
            status="completed", progress=100, stage="Completed", error="", mp4_path=str(mp4_path),
            mp4_url=row.mp4_url, metadata=completed_meta, completed_at=timezone.now(),
            heartbeat_at=timezone.now(), cancel_requested=False, worker_id=worker_id,
        )
    except Exception as exc:  # noqa: BLE001
        was_cancelled = (
            (isinstance(exc, m9_studio.StudioError) and getattr(exc, "code", "") == "render_cancelled")
            or (isinstance(exc, m9_audio.AudioError) and getattr(exc, "code", "") == "render_cancelled")
            or cancel_event.is_set()
            or (stop_event is not None and stop_event.is_set())
        )
        if was_cancelled:
            message = "Render cancelled by user. No output was published. Start a new export when ready."
            for p in (mp4_path, temp_video):
                try:
                    if p.exists():
                        p.unlink()
                except Exception:  # noqa: BLE001
                    pass
        else:
            message = str(exc) if isinstance(exc, (m9_engine.M9RenderError, m9_studio.StudioError, m9_audio.AudioError)) else f"Renderer failed: {type(exc).__name__}: {exc}"
            if not isinstance(exc, (m9_engine.M9RenderError, m9_studio.StudioError, m9_audio.AudioError)):
                message += " Check the local FFmpeg/Chromium installation and disk space, then retry the export."
        try:
            (out_dir / "error.txt").write_text(message + "\n", encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass
        stop_reporter.set()
        try:
            reporter_thread.join(timeout=3)
        except Exception:  # noqa: BLE001
            pass
        try:
            existing_meta = VideoRenderVersion.objects.filter(pk=row_id).values_list("metadata", flat=True).first() or {}
        except Exception:  # noqa: BLE001
            existing_meta = {}
        record_stage("cancelled" if was_cancelled else "failed", "Cancelled" if was_cancelled else "Failed", 0)
        fail_meta = {
            **(existing_meta if isinstance(existing_meta, dict) else {}),
            "cancelled": bool(was_cancelled), "interrupted": False,
            "audio_mode": audio_mode, "audio_summary": audio_summary,
            "stage_history": list(stage_log),
        }
        try:
            VideoRenderVersion.objects.filter(pk=row_id).update(
                status="cancelled" if was_cancelled else "failed",
                stage="Cancelled" if was_cancelled else "Failed",
                error=message[:4000], metadata=fail_meta, completed_at=timezone.now(), heartbeat_at=timezone.now(),
            )
        except Exception:  # noqa: BLE001
            pass
    finally:
        stop_reporter.set()
        try:
            if reporter_thread.is_alive():
                reporter_thread.join(timeout=2)
        except Exception:  # noqa: BLE001
            pass
        _CANCEL_EVENTS.pop(row_id, None)
        close_old_connections()


def wait_for_render(render_id: int, *, timeout: float = 300.0, poll: float = 0.2) -> VideoRenderVersion | None:
    deadline = time.time() + max(0.1, float(timeout))
    row = VideoRenderVersion.objects.filter(pk=render_id).first()
    while time.time() < deadline:
        row = VideoRenderVersion.objects.filter(pk=render_id).first()
        if row is None or row.status in TERMINAL_STATUSES:
            return row
        time.sleep(poll)
    return VideoRenderVersion.objects.filter(pk=render_id).first()


# ---------------------------------------------------------------------------
# Export Center ZIP bundle
# ---------------------------------------------------------------------------

def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _public_manifest(row: VideoRenderVersion) -> dict:
    meta = row.metadata or {}
    comp = row.composition
    profile_spec = meta.get("profile_spec") or resolve_output_profile(row.profile, row.crf)
    validation = meta.get("validation") or {}
    frames = []
    for label in ("start", "mid", "end"):
        if (meta.get("frame_urls") or {}).get(label):
            frames.append({"label": label, "time": (meta.get("sample_times") or {}).get(label), "file": f"frames/{label}.png"})
    return {
        "kind": "m9_9_render_export_bundle", "schema": 1,
        "render_id": row.id, "sequence_id": row.sequence_id,
        "status": row.status, "created_at": row.created_at.isoformat() if row.created_at else None,
        "started_at": row.started_at.isoformat() if row.started_at else None,
        "completed_at": row.completed_at.isoformat() if row.completed_at else None,
        "retry_of": row.retry_of, "attempt": row.attempt,
        "composition": {
            "id": comp.id, "name": comp.name, "template_key": comp.template_key, "series": comp.series,
            "snapshot_id": comp.snapshot_id, "snapshot_meta": comp.snapshot_meta or {},
            "editor_url": f"/video/{comp.id}",
        },
        "profile": {k: profile_spec.get(k) for k in ("key", "label", "width", "height", "fps", "crf", "crf_range", "scale", "x", "y", "fit", "codec", "profile", "preset", "pix_fmt", "faststart", "cfr", "audio")},
        "output": {
            "mp4_file": f"video/{Path(row.mp4_path).name}",
            "frames": meta.get("frames"), "fps": meta.get("fps"), "duration": meta.get("duration"),
            "width": meta.get("width"), "height": meta.get("height"), "bytes": meta.get("bytes"),
            "render_seconds": meta.get("render_seconds"), "total_seconds": meta.get("total_seconds"),
            "effective_render_fps": meta.get("effective_render_fps"),
        },
        "source_timeline": meta.get("source_timeline") or {},
        "audio": {
            "audio_mode": meta.get("audio_mode") or "silent", "audio_enabled": bool(meta.get("audio_enabled")),
            "audio_tracks_count": meta.get("audio_tracks_count") or 0, "audio_tracks": meta.get("audio_tracks") or [],
            "audio_summary": meta.get("audio_summary") or {}, "audio_mix_seconds": meta.get("audio_mix_seconds"),
            "audio_validation": meta.get("audio_validation"),
        },
        "validation": {
            "ok": bool(validation.get("ok")), "checks": validation.get("checks") or {}, "errors": validation.get("errors") or [],
            "ffprobe": validation.get("ffprobe") or {}, "faststart": validation.get("faststart") or {},
            "decode": validation.get("decode") or {}, "duration_within_one_frame": validation.get("duration_within_one_frame"),
            "sampled_frames": {
                label: {k: v for k, v in (info or {}).items() if k != "path"}
                for label, info in (validation.get("sampled_frames") or {}).items()
            },
        },
        "frames": frames,
        "mp4_sha256": _sha256_file(Path(row.mp4_path)) if row.mp4_path and Path(row.mp4_path).is_file() else None,
        "zip_contents": ["manifest.json", "profile.json", "composition.json", "README.txt", f"video/{Path(row.mp4_path).name}"] + [f"frames/{label}.png" for label in ("start", "mid", "end")],
    }


def build_render_bundle(row: VideoRenderVersion) -> dict:
    row.refresh_from_db()
    if row.status != "completed":
        raise m9_studio.StudioError("Only a completed render can be downloaded as a ZIP bundle.", code="render_not_completed", status=409)
    mp4_path = Path(row.mp4_path or "")
    out_dir = Path(row.output_dir or "")
    if not mp4_path.is_file() or not out_dir.is_dir():
        raise m9_studio.StudioError("The completed export file is missing from local disk. Re-export the composition.", code="render_file_missing", status=404)
    zip_path = out_dir / "export_bundle.zip"
    with _BUNDLE_LOCK:
        if zip_path.is_file() and zip_path.stat().st_size > 0:
            try:
                with zipfile.ZipFile(zip_path) as zf:
                    if zf.testzip() is None:
                        files = [{"path": info.filename, "bytes": info.file_size} for info in zf.infolist()]
                        return {"path": str(zip_path), "filename": f"{row.sequence_id}_bundle.zip", "bytes": zip_path.stat().st_size, "sha256": _sha256_file(zip_path), "files": files}
            except Exception:  # noqa: BLE001
                pass
        manifest = _public_manifest(row)
        meta = row.metadata or {}
        profile_spec = meta.get("profile_spec") or resolve_output_profile(row.profile, row.crf)
        comp = row.composition
        composition_payload = {
            "id": comp.id, "name": comp.name, "template_key": comp.template_key, "series": comp.series,
            "snapshot_id": comp.snapshot_id, "snapshot_meta": comp.snapshot_meta or {},
            "scenes": comp.scenes or [], "controls": (comp.editor_settings or {}).get("controls") or {},
            "audio_plan": (comp.editor_settings or {}).get("audio") or None,
            "editor_url": f"/video/{comp.id}",
        }
        readme = (
            "Catch & Stats Studio — M9.9 local render export bundle\n"
            f"Render: #{row.id} {row.sequence_id}\n"
            f"Composition: #{comp.id} {comp.name}\n"
            f"Profile: {profile_spec.get('label')} · {profile_spec.get('width')}x{profile_spec.get('height')} @ {profile_spec.get('fps')} fps · CRF {profile_spec.get('crf')}\n"
            f"Audio: {(meta.get('audio_mode') or 'silent')}\n"
            "Contents: video/<file>.mp4, frames/{start,mid,end}.png, manifest.json, profile.json, composition.json.\n"
            "Local only — nothing was published, scheduled or uploaded.\n"
        )
        tmp_zip = out_dir / f"export_bundle.{uuid.uuid4().hex[:8]}.tmp.zip"
        files = []
        try:
            with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                entries = [
                    ("manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False, default=str).encode("utf-8")),
                    ("profile.json", json.dumps(profile_spec, indent=2, ensure_ascii=False, default=str).encode("utf-8")),
                    ("composition.json", json.dumps(composition_payload, indent=2, ensure_ascii=False, default=str).encode("utf-8")),
                    ("README.txt", readme.encode("utf-8")),
                ]
                for arc, data in entries:
                    zf.writestr(arc, data)
                    files.append({"path": arc, "bytes": len(data)})
                zf.write(mp4_path, arcname=f"video/{mp4_path.name}")
                files.append({"path": f"video/{mp4_path.name}", "bytes": mp4_path.stat().st_size})
                for label in ("start", "mid", "end"):
                    frame_path = Path(((meta.get("validation") or {}).get("sampled_frames") or {}).get(label, {}).get("path") or (out_dir / "validation_frames" / f"{label}.png"))
                    if frame_path.is_file():
                        zf.write(frame_path, arcname=f"frames/{label}.png")
                        files.append({"path": f"frames/{label}.png", "bytes": frame_path.stat().st_size})
            with zipfile.ZipFile(tmp_zip) as zf:
                if zf.testzip() is not None:
                    raise m9_studio.StudioError("Export bundle ZIP integrity check failed.", code="bundle_zip_invalid", status=500)
            if zip_path.exists():
                try:
                    tmp_zip.unlink()
                except Exception:  # noqa: BLE001
                    pass
            else:
                os.replace(tmp_zip, zip_path)
        finally:
            try:
                if tmp_zip.exists():
                    tmp_zip.unlink()
            except Exception:  # noqa: BLE001
                pass
        return {"path": str(zip_path), "filename": f"{row.sequence_id}_bundle.zip", "bytes": zip_path.stat().st_size, "sha256": _sha256_file(zip_path), "files": files}
