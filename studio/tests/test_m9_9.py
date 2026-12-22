"""M9.9 Render Queue and Export Center tests.

Coverage: output profiles (draft 540x960@24, 1080x1920@30/60, square 1080x1080@30,
feed 1080x1350@30, CRF 18-21), real profile encodes validated with ffprobe/full
decode, persistent queue ordering (priority/FIFO), one-concurrent worker, real
progress/ETA after enough frames, cancellation (queued and active), failure
cleanup, safe retry without overwriting outputs, restart/interruption recovery,
Export Center API + CSRF + MP4/ZIP downloads, and preservation of existing
composition download endpoints.
"""
from __future__ import annotations

import copy
import gzip
import io
import json
import threading
import time
import zipfile
from datetime import timedelta
from pathlib import Path

import pytest
from django.test import Client
from django.utils import timezone

from analytics.models import DataSnapshot
from analytics.services import m9_engine, m9_queue, m9_studio, m9_studio_scenes
from content.models import VideoComposition, VideoRenderVersion

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "m4_bundle.json.gz"


@pytest.fixture(scope="session")
def real_bundle() -> dict:
    with gzip.open(FIXTURE, "rt", encoding="utf-8") as fh:
        return json.load(fh)


@pytest.fixture
def bundle(real_bundle) -> dict:
    return copy.deepcopy(real_bundle)


@pytest.fixture
def snapshot(bundle):
    snap = DataSnapshot.objects.create(
        season_title="2026-2027", season_api_id=6, is_current=True, status="success",
        counts={"teams": 20, "players": 361}, quality={"issues": []},
    )
    bundle["snapshot"]["id"] = snap.id
    bundle["source"]["snapshot_id"] = snap.id
    return snap


@pytest.fixture
def studio(monkeypatch, bundle):
    monkeypatch.setattr(m9_studio, "_bundle", lambda: bundle)
    return bundle


@pytest.fixture
def queue_env(settings, tmp_path, monkeypatch, bundle, snapshot):
    root = tmp_path / "data"
    root.mkdir(parents=True, exist_ok=True)
    settings.DATA_ROOT = root
    monkeypatch.setattr(m9_studio, "_bundle", lambda: bundle)
    m9_queue.reset_worker_state_for_tests()
    yield root
    m9_queue.reset_worker_state_for_tests()


class FakeRenderer:
    """Deterministic stand-in for Playwright/FFmpeg engine used by queue state tests."""

    def __init__(self, *, mode: str = "ok", sleep_per_frame: float = 0.0, record: list | None = None,
                 pause_after: int | None = None, reached: threading.Event | None = None, gate: threading.Event | None = None,
                 progress_every: int = 1):
        self.mode = mode
        self.sleep_per_frame = sleep_per_frame
        self.record = record
        self.pause_after = pause_after
        self.reached = reached
        self.gate = gate
        self.progress_every = max(1, int(progress_every))

    def __call__(self, doc, meta, out_path, *, progress=None, crf=19, frame_format="jpeg", jpeg_quality=96, output_profile=None, **kwargs):
        prof = output_profile or {}
        width = int(prof.get("width") or meta.get("width") or 1080)
        height = int(prof.get("height") or meta.get("height") or 1920)
        out_fps = int(prof.get("fps") or meta.get("fps") or 30)
        src_fps = int(meta.get("fps") or 30)
        src_frames = int(meta.get("total_frames") or 0)
        total = max(1, int(round(src_frames * out_fps / float(src_fps))))
        out_path = Path(out_path)
        if self.record is not None:
            self.record.append(out_path.parent.name)
        if progress:
            progress("preflight", 0, total)
            progress("ready", 0, total)
        if self.mode == "fail_early":
            raise m9_engine.M9RenderError("FFmpeg failed for test.mp4 (exit 1): simulated encoder failure. Check that FFmpeg supports libx264 and retry.")
        paused = False
        for i in range(1, total + 1):
            if self.sleep_per_frame:
                time.sleep(self.sleep_per_frame)
            if self.pause_after is not None and i >= self.pause_after and not paused:
                paused = True
                if progress:
                    progress("frame", i, total)
                if self.reached is not None:
                    self.reached.set()
                if self.gate is not None:
                    self.gate.wait(8.0)
                if self.mode == "fail_late":
                    raise m9_engine.M9RenderError("FFmpeg stopped while encoding test.mp4: simulated disk error. Check that FFmpeg supports libx264 and that the output disk is writable, then retry the export.")
                if progress:
                    progress("frame", min(total, i + 1), total)
            if progress and (i % self.progress_every == 0 or i == total):
                progress("frame", i, total)
        if self.mode == "fail_late" and self.pause_after is None:
            raise m9_engine.M9RenderError("FFmpeg stopped while encoding test.mp4: simulated disk error. Check that FFmpeg supports libx264 and that the output disk is writable, then retry the export.")
        out_path.write_bytes(b"fake-mp4-" + out_path.name.encode("utf-8"))
        duration = round(total / float(out_fps), 6)
        return {
            "path": str(out_path), "frames": total, "fps": out_fps, "duration": duration,
            "width": width, "height": height, "crf": int(crf), "frame_format": frame_format,
            "jpeg_quality": int(jpeg_quality), "bytes": out_path.stat().st_size,
            "render_seconds": 0.12, "finalize_seconds": 0.01, "total_seconds": 0.13,
            "effective_render_fps": round(total / 0.12, 2), "preflight": {"checked_frames": [], "issue_count": 0},
            "source_timeline": {"width": meta.get("width"), "height": meta.get("height"), "fps": src_fps, "total_frames": src_frames, "duration": round(src_frames / float(src_fps), 6)},
            "output_profile": {"width": width, "height": height, "fps": out_fps, "crf": int(crf)},
        }


def fake_validate(mp4_path, meta, out_dir, mp4_url, *, audio_mode="silent", fps=None):
    out_dir = Path(out_dir)
    vd = out_dir / "validation_frames"
    vd.mkdir(parents=True, exist_ok=True)
    frames = {}
    urls = {}
    for label in ("start", "mid", "end"):
        p = vd / f"{label}.png"
        p.write_bytes(b"\x89PNG\r\n\x1a\nfake-" + label.encode())
        frames[label] = {"time": 0.1, "path": str(p), "width": 540, "height": 960, "nonblank": True}
        urls[label] = mp4_url.rsplit("/", 1)[0] + f"/validation_frames/{label}.png"
    f = int(fps or meta.get("fps") or 30)
    w = int(meta.get("width") or 1080)
    h = int(meta.get("height") or 1920)
    n = int(meta.get("total_frames") or 0)
    return {
        "ok": True, "errors": [],
        "checks": {"one_video_stream": True, "codec_h264": True, "width_expected": True, "height_expected": True, "fps_cfr": True},
        "ffprobe": {"duration": round(n / float(f), 6), "width": w, "height": h, "r_frame_rate": f"{f}/1", "audio_streams": 1 if audio_mode == "audio" else 0},
        "faststart": {"ok": True}, "decode": {"ok": True, "errors": []},
        "audio_validation": ({"ok": True, "pcm": {"peak_dbfs": -12.0, "clipped_samples": 0}, "streams": [{"sample_rate": 48000, "channels": 2}]} if audio_mode == "audio" else {"ok": True}),
        "sampled_frames": frames, "frame_urls": urls, "duration_within_one_frame": True,
        "expected_frames": n, "sample_times": {"start": 0.1, "mid": 0.2, "end": 0.3},
        "output": {"width": w, "height": h, "fps": f, "expected_frames": n, "expected_duration": round(n / float(f), 6)},
    }


def _comp(name: str = "M9.9 queue test") -> VideoComposition:
    return m9_studio.create_composition("V01", name)


# ---------------------------------------------------------------------------
# Profiles + real ffprobe/full-decode validation
# ---------------------------------------------------------------------------

def test_profiles_geometry_crf_eta_and_output_frame_counts():
    specs = m9_queue.profiles_payload()
    by_key = {p["key"]: p for p in specs}
    assert [p["key"] for p in specs] == m9_queue.PROFILE_ORDER
    assert (by_key["vertical_1080x1920_30"]["width"], by_key["vertical_1080x1920_30"]["height"], by_key["vertical_1080x1920_30"]["fps"]) == (1080, 1920, 30)
    assert (by_key["vertical_1080x1920_60"]["fps"], by_key["vertical_1080x1920_60"]["crf"]) == (60, 20)
    assert (by_key["draft_540x960_24"]["width"], by_key["draft_540x960_24"]["height"], by_key["draft_540x960_24"]["fps"], by_key["draft_540x960_24"]["crf"]) == (540, 960, 24, 21)
    assert (by_key["square_1080x1080_30"]["width"], by_key["square_1080x1080_30"]["height"], by_key["square_1080x1080_30"]["fps"]) == (1080, 1080, 30)
    assert (by_key["feed_1080x1350_30"]["width"], by_key["feed_1080x1350_30"]["height"], by_key["feed_1080x1350_30"]["fps"]) == (1080, 1350, 30)
    for p in specs:
        assert 18 <= p["crf"] <= 21 and p["codec"] == "libx264" and p["pix_fmt"] == "yuv420p" and p["faststart"] and p["cfr"]
        assert p["audio"] == "optional_aac_48k_stereo_silent_default"
    native = m9_queue.resolve_output_profile("default")
    assert native["key"] == "vertical_1080x1920_30" and native["fit"] == "native" and native["scale"] == 1.0
    draft = m9_queue.resolve_output_profile("draft")
    assert draft["key"] == "draft_540x960_24" and draft["fit"] == "scaled" and abs(draft["scale"] - 0.5) < 1e-6
    square = m9_queue.resolve_output_profile("square")
    assert square["fit"] == "contain" and abs(square["scale"] - 1080 / 1920) < 1e-6 and abs(square["x"] - (1080 - 1080 * square["scale"]) / 2) < 0.01
    feed = m9_queue.resolve_output_profile("feed")
    assert feed["fit"] == "contain" and abs(feed["scale"] - 1350 / 1920) < 1e-6
    assert m9_queue.resolve_output_profile("1080x1920_60")["key"] == "vertical_1080x1920_60"
    assert m9_queue.resolve_output_profile("vertical_1080x1920_30", 18)["crf"] == 18
    assert m9_queue.resolve_output_profile("vertical_1080x1920_30", 21)["crf"] == 21
    for bad in (17, 22, 19.5, "x", True):
        with pytest.raises(m9_studio.StudioError) as exc:
            m9_queue.resolve_output_profile("default", bad)
        assert exc.value.code == "invalid_crf" and exc.value.status == 422
    with pytest.raises(m9_studio.StudioError) as exc:
        m9_queue.resolve_output_profile("unknown_profile")
    assert exc.value.code == "invalid_profile" and exc.value.status == 422
    assert m9_queue.output_frame_count(750, 30, 30) == 750
    assert m9_queue.output_frame_count(750, 30, 60) == 1500
    assert m9_queue.output_frame_count(750, 30, 24) == 600
    assert m9_queue.output_frame_count(696, 30, 24) == 557
    assert m9_queue.format_eta(0) == "0:00" and m9_queue.format_eta(65) == "1:05" and m9_queue.format_eta(3661) == "1:01:01"


def test_output_profiles_real_render_and_validation_all_five(tmp_path):
    """Real engine + FFmpeg + ffprobe/full-decode validation for all five M9.9 profiles."""
    meta = {
        "fps": 30, "width": 1080, "height": 1920, "total_frames": 15, "duration": 0.5,
        "template": "TEST", "series": "wednesday", "title": "Tiny profile composition",
        "scenes": [{"id": "s1", "label": "Tiny", "kind": "text", "start_frame": 0, "end_frame": 15, "frames": 15, "duration": 0.5, "easing": "ease-out-cubic", "transition": "cut", "transition_duration": 0.0, "exit": "cut", "exit_duration": 0.0}],
        "scene_info": {},
    }
    doc = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
html,body{margin:0;width:1080px;height:1920px;background:#0B1120;overflow:hidden}
.m9c-root{position:relative;width:1080px;height:1920px;overflow:hidden}
.m9c-scene{position:absolute;inset:0;display:none}.m9c-scene.m9c-active{display:block}
.m9-safe{position:absolute;left:72px;top:180px;width:868px;height:1420px;color:#F8FAFC;font:60px sans-serif}
</style></head><body><div class="m9c-root" id="m9c-root"><section class="m9c-scene" data-scene-id="s1"><div class="m9-safe" id="m9-safe"><div data-anim="fade-up" data-start="0" data-dur="0.1">M9.9 output profile test</div></div></section></div>
<script>window.M9_COMPOSITION = """ + json.dumps(meta) + """;</script><script>""" + m9_studio_scenes.composition_runtime_js() + """</script></body></html>"""
    expectations = {
        "vertical_1080x1920_30": (1080, 1920, 30, 15, (540, 960)),
        "vertical_1080x1920_60": (1080, 1920, 60, 30, (540, 960)),
        "draft_540x960_24": (540, 960, 24, 12, (540, 960)),
        "square_1080x1080_30": (1080, 1080, 30, 15, (540, 540)),
        "feed_1080x1350_30": (1080, 1350, 30, 15, (540, 675)),
    }
    for key in m9_queue.PROFILE_ORDER:
        prof = m9_queue.resolve_output_profile(key)
        expected_w, expected_h, expected_fps, expected_frames, thumb_dims = expectations[key]
        assert (prof["width"], prof["height"], prof["fps"]) == (expected_w, expected_h, expected_fps)
        out = tmp_path / f"{key}.mp4"
        engine_profile = {"width": prof["width"], "height": prof["height"], "fps": prof["fps"], "scale": prof["scale"], "x": prof["x"], "y": prof["y"], "background": prof["background"]}
        result = m9_engine.render_composition(doc, meta, out, output_profile=engine_profile, crf=prof["crf"], progress=lambda k, d, t: None)
        assert result["frames"] == expected_frames and result["fps"] == expected_fps and result["width"] == expected_w and result["height"] == expected_h
        assert result["duration"] == pytest.approx(expected_frames / float(expected_fps), abs=1e-6)
        assert result["preflight"]["issue_count"] == 0
        assert out.is_file() and out.stat().st_size > 500
        out_meta = {**meta, "width": expected_w, "height": expected_h, "fps": expected_fps, "total_frames": expected_frames, "duration": expected_frames / float(expected_fps)}
        validation = m9_studio.validate_rendered_video(out, out_meta, tmp_path / key, f"/studio-exports/m9/studio/{key}/{out.name}", audio_mode="silent", fps=expected_fps)
        assert validation["ok"], (key, validation["errors"])
        assert all(validation["checks"].values()), (key, validation["checks"])
        assert validation["faststart"]["ok"] and validation["decode"]["ok"] and validation["duration_within_one_frame"]
        assert validation["ffprobe"]["width"] == expected_w and validation["ffprobe"]["height"] == expected_h
        assert validation["ffprobe"]["r_frame_rate"] == f"{expected_fps}/1" and validation["ffprobe"]["avg_frame_rate"] == f"{expected_fps}/1"
        assert validation["ffprobe"]["nb_read_frames"] == expected_frames and validation["ffprobe"]["nb_frames"] == expected_frames
        assert validation["ffprobe"]["codec_name"] == "h264" and validation["ffprobe"]["pix_fmt"] == "yuv420p" and validation["ffprobe"]["audio_streams"] == 0
        assert (validation["sampled_frames"]["start"]["width"], validation["sampled_frames"]["start"]["height"]) == thumb_dims
        assert set(validation["sampled_frames"]) == {"start", "mid", "end"}


# ---------------------------------------------------------------------------
# Queue ordering, failure/retry, progress/ETA, cancellation, recovery
# ---------------------------------------------------------------------------

@pytest.mark.django_db(transaction=True)
def test_queue_ordering_priority_fifo_positions_and_no_overwrite(queue_env, studio, snapshot, monkeypatch):
    comp = _comp("Ordering test")
    processed = []
    monkeypatch.setattr(m9_engine, "render_composition", FakeRenderer(record=processed))
    monkeypatch.setattr(m9_studio, "validate_rendered_video", fake_validate)
    first = m9_queue.enqueue_render(comp, profile="draft_540x960_24", priority=0, start_worker=False)
    second = m9_queue.enqueue_render(comp, profile="draft_540x960_24", priority=0, start_worker=False)
    third = m9_queue.enqueue_render(comp, profile="draft_540x960_24", priority=5, start_worker=False)
    positions = m9_queue.queue_positions()
    assert positions == {third.id: 1, first.id: 2, second.id: 3}
    assert all(r.status == "queued" for r in (first, second, third))
    assert len({r.output_dir for r in (first, second, third)}) == 3
    assert len({r.sequence_id for r in (first, second, third)}) == 3
    for expected_id in (third.id, first.id, second.id):
        assert m9_queue.process_next_job(worker_id="test-ordering") is True
        row = VideoRenderVersion.objects.get(pk=expected_id)
        assert row.status == "completed" and row.progress == 100 and row.stage == "Completed"
        assert row.width == 540 and row.height == 960 and row.fps == 24 and row.crf == 21
        assert row.metadata["profile"] == "draft_540x960_24" and row.metadata["validation"]["ok"] is True
        assert row.metadata["frames"] == 600  # V01 25s at 24fps -> 600 output frames
    assert m9_queue.process_next_job(worker_id="test-ordering") is False
    assert [Path(VideoRenderVersion.objects.get(pk=i).output_dir).name for i in (third.id, first.id, second.id)] == processed
    paths = {VideoRenderVersion.objects.get(pk=i).mp4_path for i in (third.id, first.id, second.id)}
    assert len(paths) == 3 and all(Path(p).is_file() for p in paths)
    assert m9_queue.queue_counts()["completed"] == 3 and m9_queue.queue_counts()["queued"] == 0


@pytest.mark.django_db(transaction=True)
def test_queue_worker_failure_clear_error_retry_and_no_overwrite(queue_env, studio, snapshot, monkeypatch):
    comp = _comp("Failure and retry test")
    monkeypatch.setattr(m9_engine, "render_composition", FakeRenderer(mode="fail_early"))
    monkeypatch.setattr(m9_studio, "validate_rendered_video", fake_validate)
    row = m9_studio.create_render(comp, profile="draft_540x960_24", start_worker=True)
    done = m9_queue.wait_for_render(row.id, timeout=15.0)
    done.refresh_from_db()
    assert done.status == "failed" and done.stage == "Failed"
    assert "simulated encoder failure" in done.error and "libx264" in done.error
    out_dir = Path(done.output_dir)
    assert out_dir.is_dir() and str(out_dir).startswith(str(queue_env))
    assert (out_dir / "error.txt").is_file() and "simulated encoder failure" in (out_dir / "error.txt").read_text(encoding="utf-8")
    assert not Path(done.mp4_path).exists()
    worker = m9_queue.worker_status()
    assert worker["running"] and worker["concurrency"] == 1 and worker["thread_alive"]
    assert worker["current_render_id"] is None
    # Retry creates a NEW queued render in a new output folder; original failed attempt stays intact.
    monkeypatch.setattr(m9_engine, "render_composition", FakeRenderer())
    retry = m9_studio.retry_render(comp, done.id)
    assert retry.id != done.id and retry.retry_of == done.id and retry.output_dir != done.output_dir and retry.mp4_path != done.mp4_path
    retry_done = m9_queue.wait_for_render(retry.id, timeout=15.0)
    retry_done.refresh_from_db()
    assert retry_done.status == "completed" and retry_done.progress == 100 and retry_done.stage == "Completed"
    assert Path(retry_done.mp4_path).is_file()
    original = VideoRenderVersion.objects.get(pk=done.id)
    assert original.status == "failed" and "simulated encoder failure" in original.error and not Path(original.mp4_path).exists()
    # A second export with another profile is also a fresh folder and never overwrites the retry output.
    other = m9_studio.create_render(comp, profile="vertical_1080x1920_60", crf=18, start_worker=True)
    other_done = m9_queue.wait_for_render(other.id, timeout=20.0)
    other_done.refresh_from_db()
    assert other_done.status == "completed" and other_done.fps == 60 and other_done.crf == 18
    assert other_done.output_dir not in {retry_done.output_dir, original.output_dir}
    assert len({retry_done.mp4_path, other_done.mp4_path, original.mp4_path}) == 3
    assert other_done.metadata["frames"] == 1500  # 25s at 60fps
    assert m9_queue.worker_status()["concurrency"] == 1


@pytest.mark.django_db(transaction=True)
def test_queue_progress_eta_active_cancel_and_retry_via_api(queue_env, studio, snapshot, monkeypatch):
    comp = _comp("Progress ETA cancel test")
    reached = threading.Event()
    gate = threading.Event()
    fake = FakeRenderer(sleep_per_frame=0.008, pause_after=80, reached=reached, gate=gate, progress_every=4)
    monkeypatch.setattr(m9_engine, "render_composition", fake)
    monkeypatch.setattr(m9_studio, "validate_rendered_video", fake_validate)
    row = m9_studio.create_render(comp, profile="draft_540x960_24", start_worker=True)
    assert reached.wait(10.0), "worker never reached paused frame"
    # ETA must appear after enough frames/time and be persisted for the UI/API.
    deadline = time.time() + 6.0
    summary = None
    while time.time() < deadline:
        row.refresh_from_db()
        pm = (row.metadata or {}).get("progress_metrics") or {}
        if pm.get("eta_seconds") is not None and pm.get("frames_done", 0) >= 8:
            summary = m9_studio._render_summary(row)
            break
        time.sleep(0.1)
    assert summary is not None, (row.status, row.stage, (row.metadata or {}).get("progress_metrics"))
    assert row.status == "rendering" and row.progress > 4 and row.progress < 90
    assert summary["eta_seconds"] > 0 and summary["eta_text"] and "ETA" in summary["stage"]
    assert summary["frames_total"] == 600 and summary["frames_done"] >= 8 and summary["render_fps"]
    assert summary["status_label"] == "Rendering" and summary["profile"] == "draft_540x960_24"
    # Cancel the active render via Export Center API (CSRF-protected client session).
    client = Client()
    resp = client.post(f"/studio-api/v1/m9/export-center/renders/{row.id}/cancel/", data="{}", content_type="application/json")
    assert resp.status_code == 202 and resp.json()["ok"] and resp.json()["cancel_requested"] is True
    gate.set()
    cancelled = m9_queue.wait_for_render(row.id, timeout=15.0)
    cancelled.refresh_from_db()
    assert cancelled.status == "cancelled" and cancelled.stage == "Cancelled"
    assert "cancelled" in cancelled.error.lower()
    assert not Path(cancelled.mp4_path).exists()
    assert cancelled.metadata.get("cancelled") is True
    # Retry a cancelled render via API -> new queued render, original cancelled row preserved.
    monkeypatch.setattr(m9_engine, "render_composition", FakeRenderer())
    retry_resp = client.post(f"/studio-api/v1/m9/export-center/renders/{row.id}/retry/", data="{}", content_type="application/json")
    assert retry_resp.status_code == 202 and retry_resp.json()["ok"]
    retry_payload = retry_resp.json()["render"]
    assert retry_payload["id"] != row.id and retry_payload["retry_of"] == row.id and retry_payload["profile"] == "draft_540x960_24"
    retry_done = m9_queue.wait_for_render(retry_payload["id"], timeout=15.0)
    retry_done.refresh_from_db()
    assert retry_done.status == "completed" and Path(retry_done.mp4_path).is_file()
    assert retry_done.output_dir != cancelled.output_dir
    still_cancelled = VideoRenderVersion.objects.get(pk=row.id)
    assert still_cancelled.status == "cancelled" and not Path(still_cancelled.mp4_path).exists()


@pytest.mark.django_db(transaction=True)
def test_queue_queued_cancel_non_cancellable_and_single_worker(queue_env, studio, snapshot, monkeypatch):
    comp = _comp("Queued cancel test")
    monkeypatch.setattr(m9_engine, "render_composition", FakeRenderer())
    monkeypatch.setattr(m9_studio, "validate_rendered_video", fake_validate)
    client = Client()
    # Enqueue without starting a worker so the row stays queued deterministically.
    row = m9_queue.enqueue_render(comp, profile="draft_540x960_24", start_worker=False)
    assert row.status == "queued" and row.progress == 0
    resp = client.post(f"/studio-api/v1/m9/studio/compositions/{comp.id}/renders/{row.id}/cancel/", data="{}", content_type="application/json")
    assert resp.status_code == 202 and resp.json()["status"] == "cancelled"
    row.refresh_from_db()
    assert row.status == "cancelled" and row.stage == "Cancelled before start" and row.metadata.get("cancelled_before_start") is True
    assert not Path(row.mp4_path).exists()
    # Completed render cannot be cancelled; queued row cannot be retried if completed/active.
    done = m9_queue.retry_render_row(row, start_worker=False)
    assert done.status == "queued" and done.retry_of == row.id and done.output_dir != row.output_dir
    m9_queue.process_next_job(worker_id="test-cancel")
    completed = VideoRenderVersion.objects.get(pk=done.id)
    assert completed.status == "completed"
    resp2 = client.post(f"/studio-api/v1/m9/export-center/renders/{done.id}/cancel/", data="{}", content_type="application/json")
    assert resp2.status_code == 409 and resp2.json()["code"] == "render_not_cancellable"
    resp3 = client.post(f"/studio-api/v1/m9/export-center/renders/{done.id}/retry/", data="{}", content_type="application/json")
    assert resp3.status_code == 409 and resp3.json()["code"] == "render_not_retryable"
    # Repeated ensure_worker calls reuse one worker thread/lock (concurrency 1).
    w1 = m9_queue.ensure_worker(data_root=queue_env)
    w2 = m9_queue.ensure_worker(data_root=queue_env)
    assert w1["running"] and w2["running"] and w1["worker_id"] == w2["worker_id"] and w2["concurrency"] == 1
    assert Path(queue_env / "runtime" / "m9_render_queue.lock").is_file()


@pytest.mark.django_db(transaction=True)
def test_restart_recovery_interrupts_active_and_resumes_queued_without_overwrite(queue_env, studio, snapshot, monkeypatch):
    comp = _comp("Restart recovery test")
    monkeypatch.setattr(m9_engine, "render_composition", FakeRenderer())
    monkeypatch.setattr(m9_studio, "validate_rendered_video", fake_validate)
    # Simulate a dead previous worker: queued row, then manually set it active with fresh heartbeat + partial MP4.
    dead = m9_queue.enqueue_render(comp, profile="draft_540x960_24", start_worker=False)
    partial = Path(dead.mp4_path)
    partial.write_bytes(b"partial-unpublished-output")
    VideoRenderVersion.objects.filter(pk=dead.id).update(
        status="rendering", progress=42, stage="Rendering frames 42/600", worker_id="dead-worker",
        heartbeat_at=timezone.now(), started_at=timezone.now() - timedelta(seconds=5),
    )
    queued = m9_queue.enqueue_render(comp, profile="vertical_1080x1920_60", start_worker=False)
    # Fresh non-force stale sweep must not touch a fresh heartbeat.
    fresh = m9_queue.enqueue_render(comp, profile="draft_540x960_24", start_worker=False)
    VideoRenderVersion.objects.filter(pk=fresh.id).update(status="rendering", worker_id="other-live", heartbeat_at=timezone.now())
    assert m9_queue.recover_stale(current_row_id=fresh.id) == []
    fresh.refresh_from_db()
    assert fresh.status == "rendering"
    VideoRenderVersion.objects.filter(pk=fresh.id).delete()  # remove synthetic live row before restart simulation
    # New Studio worker starts: lock acquired, previous worker's active row is interrupted, queued row resumes.
    status = m9_queue.ensure_worker(data_root=queue_env)
    assert status["running"] and status["worker_id"] != "dead-worker"
    interrupted = VideoRenderVersion.objects.get(pk=dead.id)
    assert interrupted.status == "failed" and interrupted.stage == "Interrupted"
    assert "interrupted" in interrupted.error.lower() and interrupted.metadata.get("interrupted") is True
    assert not partial.exists(), "partial unpublished MP4 must be removed on interruption recovery"
    assert (Path(interrupted.output_dir) / "error.txt").is_file()
    resumed = m9_queue.wait_for_render(queued.id, timeout=20.0)
    resumed.refresh_from_db()
    assert resumed.status == "completed" and resumed.fps == 60 and Path(resumed.mp4_path).is_file()
    assert resumed.output_dir != interrupted.output_dir and resumed.metadata["frames"] == 1500
    # Interrupted row remains failed and can be safely retried into a new output folder.
    monkeypatch.setattr(m9_engine, "render_composition", FakeRenderer())
    retry = m9_studio.retry_render(comp, interrupted.id)
    retry_done = m9_queue.wait_for_render(retry.id, timeout=20.0)
    retry_done.refresh_from_db()
    assert retry_done.status == "completed" and retry_done.output_dir not in {interrupted.output_dir, resumed.output_dir}


# ---------------------------------------------------------------------------
# Export Center API, ZIPs, downloads, CSRF, compatibility
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_export_center_api_profiles_validation_cancel_retry_downloads_zip_csrf(queue_env, studio, snapshot, monkeypatch):
    comp = _comp("Export Center API test")
    monkeypatch.setattr(m9_engine, "render_composition", FakeRenderer())
    monkeypatch.setattr(m9_studio, "validate_rendered_video", fake_validate)
    client = Client()
    tpl = client.get("/studio-api/v1/m9/studio/templates/")
    assert tpl.status_code == 200
    tj = tpl.json()
    assert tj["default_profile"] == "vertical_1080x1920_30" and tj["crf_range"] == [18, 21]
    assert [p["key"] for p in tj["export_profiles"]] == m9_queue.PROFILE_ORDER
    assert tj["queue"]["concurrency"] == 1 and tj["queue"]["persistent"] is True
    assert "preparing" in tj["queue"]["states"] and "encoding" in tj["queue"]["states"] and "cancelled" in tj["queue"]["states"]
    # Validation errors before any row is created.
    bad_profile = client.post(f"/studio-api/v1/m9/studio/compositions/{comp.id}/export/", data=json.dumps({"profile": "nope"}), content_type="application/json")
    assert bad_profile.status_code == 422 and bad_profile.json()["code"] == "invalid_profile"
    bad_crf = client.post(f"/studio-api/v1/m9/studio/compositions/{comp.id}/export/", data=json.dumps({"profile": "draft_540x960_24", "crf": 99}), content_type="application/json")
    assert bad_crf.status_code == 422 and bad_crf.json()["code"] == "invalid_crf"
    assert VideoRenderVersion.objects.filter(composition=comp).count() == 0
    # Queue a render with profile/CRF/priority.
    resp = client.post(f"/studio-api/v1/m9/studio/compositions/{comp.id}/export/", data=json.dumps({"profile": "draft_540x960_24", "crf": 20, "priority": 3}), content_type="application/json")
    assert resp.status_code == 202 and resp.json()["ok"]
    render = resp.json()["render"]
    assert render["status"] == "queued" and render["status_label"] == "Queued"
    assert render["profile"] == "draft_540x960_24" and (render["width"], render["height"], render["fps"], render["crf"]) == (540, 960, 24, 20)
    assert render["priority"] == 3 and render["queue_position"] == 1 and render["download_url"] == "" and render["zip_url"] == ""
    rid = render["id"]
    assert resp.json()["poll_url"].endswith(f"/renders/{rid}/")
    # Export Center listing/detail/filters.
    ec = client.get("/studio-api/v1/m9/export-center/")
    assert ec.status_code == 200
    ej = ec.json()
    assert ej["ok"] and ej["worker"]["concurrency"] == 1 and ej["default_profile"] == "vertical_1080x1920_30"
    assert ej["counts"]["queued"] >= 1 and any(r["id"] == rid for r in ej["renders"])
    assert [p["key"] for p in ej["profiles"]] == m9_queue.PROFILE_ORDER
    listed = next(r for r in ej["renders"] if r["id"] == rid)
    assert listed["queue_position"] == 1 and listed["status"] == "queued"
    filtered = client.get("/studio-api/v1/m9/export-center/?status=queued&profile=draft_540x960_24")
    assert filtered.status_code == 200 and all(r["status"] == "queued" and r["profile"] == "draft_540x960_24" for r in filtered.json()["renders"])
    assert client.get("/studio-api/v1/m9/export-center/?status=bogus").status_code == 422
    detail = client.get(f"/studio-api/v1/m9/export-center/renders/{rid}/")
    assert detail.status_code == 200 and detail.json()["render"]["id"] == rid
    # Cancel queued via Export Center API; incomplete downloads rejected; retry creates new queued row.
    cancel = client.post(f"/studio-api/v1/m9/export-center/renders/{rid}/cancel/", data="{}", content_type="application/json")
    assert cancel.status_code == 202 and cancel.json()["render"]["status"] == "cancelled"
    assert client.get(f"/studio-api/v1/m9/export-center/renders/{rid}/download/").status_code == 409
    assert client.get(f"/studio-api/v1/m9/export-center/renders/{rid}/zip/").status_code == 409
    retry = client.post(f"/studio-api/v1/m9/export-center/renders/{rid}/retry/", data="{}", content_type="application/json")
    assert retry.status_code == 202 and retry.json()["retry_of"] == rid and retry.json()["render"]["id"] != rid
    assert retry.json()["render"]["profile"] == "draft_540x960_24" and retry.json()["render"]["crf"] == 20
    strap = client.post("/studio-api/v1/m9/export-center/worker/start/", data="{}", content_type="application/json")
    assert strap.status_code == 200 and strap.json()["ok"] and strap.json()["worker"]["concurrency"] == 1
    # Build a completed dummy render row to test legacy MP4 download + Export Center ZIP bundle.
    out_dir = queue_env / "exports" / "m9" / "studio" / "export_center_api_test"
    (out_dir / "validation_frames").mkdir(parents=True, exist_ok=True)
    mp4 = out_dir / "CS_V01_test.mp4"
    mp4.write_bytes(b"fake-mp4-export-center-download")
    frames = {}
    frame_urls = {}
    for label in ("start", "mid", "end"):
        fp = out_dir / "validation_frames" / f"{label}.png"
        fp.write_bytes(b"\x89PNG\r\n\x1a\n" + label.encode())
        frames[label] = {"time": 0.1, "path": str(fp), "width": 540, "height": 960, "nonblank": True}
        frame_urls[label] = f"/studio-exports/m9/studio/export_center_api_test/validation_frames/{label}.png"
    completed = VideoRenderVersion.objects.create(
        composition=comp, sequence_id="m99-api-completed-test", status="completed", progress=100, stage="Completed",
        output_dir=str(out_dir), mp4_path=str(mp4), mp4_url="/studio-exports/m9/studio/export_center_api_test/CS_V01_test.mp4",
        profile="vertical_1080x1920_30", width=1080, height=1920, fps=30, crf=19,
        metadata={
            "frames": 750, "fps": 30, "duration": 25.0, "width": 1080, "height": 1920, "crf": 19, "bytes": mp4.stat().st_size,
            "render_seconds": 12.3, "total_seconds": 12.4, "audio_mode": "silent", "audio_enabled": False,
            "profile": "vertical_1080x1920_30", "profile_label": "Vertical 1080×1920 · 30 fps (default)",
            "profile_spec": m9_queue.resolve_output_profile("vertical_1080x1920_30"),
            "validation": {"ok": True, "checks": {"one_video_stream": True, "codec_h264": True}, "errors": [], "faststart": {"ok": True}, "decode": {"ok": True, "errors": []}, "duration_within_one_frame": True, "sampled_frames": frames, "frame_urls": frame_urls, "ffprobe": {"width": 1080, "height": 1920, "r_frame_rate": "30/1"}},
            "frame_urls": frame_urls, "sample_times": {"start": 0.1, "mid": 0.2, "end": 0.3}, "expected_frames": 750, "expected_duration": 25.0,
        },
    )
    legacy = client.get(f"/studio-api/v1/m9/studio/compositions/{comp.id}/renders/{completed.id}/download/")
    assert legacy.status_code == 200 and b"".join(legacy.streaming_content) == mp4.read_bytes()
    dl = client.get(f"/studio-api/v1/m9/export-center/renders/{completed.id}/download/")
    assert dl.status_code == 200 and b"".join(dl.streaming_content) == mp4.read_bytes()
    zresp = client.get(f"/studio-api/v1/m9/export-center/renders/{completed.id}/zip/")
    assert zresp.status_code == 200 and zresp["Content-Type"] == "application/zip"
    zbytes = b"".join(zresp.streaming_content)
    with zipfile.ZipFile(io.BytesIO(zbytes)) as zf:
        assert zf.testzip() is None
        names = set(zf.namelist())
        assert {"manifest.json", "profile.json", "composition.json", "README.txt", "video/CS_V01_test.mp4", "frames/start.png", "frames/mid.png", "frames/end.png"} <= names
        manifest = json.loads(zf.read("manifest.json"))
        assert manifest["render_id"] == completed.id and manifest["profile"]["key"] == "vertical_1080x1920_30"
        assert manifest["validation"]["ok"] is True and manifest["output"]["mp4_file"] == "video/CS_V01_test.mp4"
        assert manifest["mp4_sha256"] and manifest["audio"]["audio_mode"] == "silent"
        comp_json = zf.read("composition.json").decode("utf-8")
        assert "storage_path" not in zf.read("manifest.json").decode("utf-8").lower()
        assert "storage_path" not in comp_json.lower()
        assert "D:\\\\" not in comp_json and "C:\\\\Users" not in comp_json
    zresp2 = client.get(f"/studio-api/v1/m9/export-center/renders/{completed.id}/zip/")
    assert b"".join(zresp2.streaming_content) == zbytes  # cached bundle reused, not overwritten
    # CSRF protection on state-changing endpoints.
    csrf = Client(enforce_csrf_checks=True)
    assert csrf.post(f"/studio-api/v1/m9/studio/compositions/{comp.id}/export/", data="{}", content_type="application/json").status_code == 403
    assert csrf.post(f"/studio-api/v1/m9/export-center/renders/{rid}/cancel/", data="{}", content_type="application/json").status_code == 403
    assert csrf.post(f"/studio-api/v1/m9/export-center/renders/{rid}/retry/", data="{}", content_type="application/json").status_code == 403
    assert csrf.post("/studio-api/v1/m9/export-center/worker/start/", data="{}", content_type="application/json").status_code == 403
    assert csrf.get(f"/studio-api/v1/m9/export-center/renders/{completed.id}/download/").status_code == 200
