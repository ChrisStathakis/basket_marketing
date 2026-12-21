"""M9.7 Audio Library and audio-track tests.

Coverage: local built-in non-vocal demo loops/SFX provenance; explicit local
upload validation (actual format/codec/duration via ffprobe, safe names/paths,
clear errors); rename/delete reference protection; plan normalization,
warnings, scene/frame effect anchors following reorder/duration; explicit
silent default; save/autosave/revision restore/duplicate/template compatibility;
FFmpeg filter/mux output AAC stereo 48 kHz peak-protected exact duration and
onset windows; missing-file/muted/silent-content handling; API/CSRF.
Browser/MP4 acceptance and isolated gallery examples are exercised separately.
"""
from __future__ import annotations

import copy
import gzip
import json
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, override_settings

from analytics.models import DataSnapshot
from analytics.services import m3, m4_ideas, m5_projects, m5_render, m9_audio, m9_convert, m9_engine, m9_studio, m9_studio_scenes, m9_video_templates as T
from content.models import AudioAsset, Project, VideoComposition

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "m4_bundle.json.gz"
pytestmark = pytest.mark.django_db


@pytest.fixture(scope="session")
def master_builtins(tmp_path_factory):
    d = tmp_path_factory.mktemp("m97_builtin_master")
    for spec in m9_audio.BUILTIN_SPECS:
        m9_audio._write_builtin_wav(d / spec["filename"], spec)
    return d


@pytest.fixture(autouse=True)
def audio_env(settings, tmp_path, master_builtins):
    root = tmp_path / "data"
    bdir = root / "audio" / "builtin"
    bdir.mkdir(parents=True)
    for p in master_builtins.glob("*.wav"):
        shutil.copy2(p, bdir / p.name)
    settings.DATA_ROOT = root
    return root


@pytest.fixture(scope="session")
def real_bundle() -> dict:
    with gzip.open(FIXTURE, "rt", encoding="utf-8") as fh:
        return json.load(fh)


@pytest.fixture
def bundle(real_bundle) -> dict:
    return copy.deepcopy(real_bundle)


@pytest.fixture
def snapshot(bundle) -> DataSnapshot:
    snap = DataSnapshot.objects.create(
        season_title="2026-2027", season_api_id=6, is_current=True,
        status="success", counts={"teams": 20, "players": 361}, quality={"issues": []},
    )
    bundle["snapshot"]["id"] = snap.id
    bundle["source"]["snapshot_id"] = snap.id
    return snap


@pytest.fixture
def studio(monkeypatch, bundle, snapshot):
    holder = {"bundle": bundle}
    monkeypatch.setattr(m9_studio, "_bundle", lambda: holder["bundle"])
    return holder


def _ffprobe_json(path: Path) -> dict:
    proc = subprocess.run([m9_audio._ffprobe(), "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def _make_audio(path: Path, *, fmt: str, seconds: float = 2.0, freq: int = 440, channels: int = 2, rate: int = 48000, codec_args: list[str] | None = None) -> Path:
    cmd = [m9_audio._ffmpeg(), "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=frequency={freq}:sample_rate={rate}:duration={seconds}", "-ac", str(channels)]
    if codec_args:
        cmd += codec_args
    elif fmt == "wav":
        cmd += ["-c:a", "pcm_s16le"]
    elif fmt == "mp3":
        cmd += ["-c:a", "libmp3lame", "-b:a", "128k"]
    elif fmt == "m4a":
        cmd += ["-c:a", "aac", "-b:a", "128k"]
    elif fmt == "aac":
        cmd += ["-c:a", "aac", "-b:a", "128k", "-f", "adts"]
    elif fmt == "ogg":
        cmd += ["-c:a", "libvorbis", "-q:a", "3"]
    cmd += [str(path)]
    subprocess.run(cmd, check=True, capture_output=True)
    return path


def _upload(path: Path, *, name: str = "", category: str = "music", **meta):
    data = path.read_bytes()
    f = SimpleUploadedFile(path.name, data, content_type="application/octet-stream")
    return m9_audio.import_audio_file(f, name=name, category=category, **meta)


def _assets() -> list[AudioAsset]:
    return list(m9_audio.ensure_builtin_audio_library())


# ---------------------------------------------------------------------------
# Builtin library + uploads + library protection
# ---------------------------------------------------------------------------

def test_builtin_library_is_original_non_vocal_usable_and_path_free():
    assets = _assets()
    assert len(assets) == 9
    music = [a for a in assets if a.category == "music"]
    sfx = [a for a in assets if a.category == "sfx"]
    assert len(music) == 3 and len(sfx) == 6
    keys = {a.key for a in assets}
    for required in ("builtin-sfx-number-tick", "builtin-sfx-bar-transition", "builtin-sfx-reveal", "builtin-sfx-ranking-change", "builtin-sfx-opening", "builtin-sfx-closing"):
        assert required in keys
    for a in assets:
        assert a.is_builtin and a.source_kind == "builtin"
        assert "non-vocal" in a.provenance_label.lower() and "original" in a.provenance_label.lower()
        assert a.credit and a.license and "no third-party" in a.provenance_label.lower()
        assert a.sample_rate == 48000 and a.channels == 2 and a.codec == "pcm_s16le"
        assert a.sha256 and a.size_bytes > 1000 and a.duration_seconds > 0.1
        path = m9_audio.resolve_asset_path(a)
        assert path.is_file() and path.is_relative_to((audit_root := Path(m9_audio.audio_root())).resolve())
        stats = m9_audio.analyze_audio_file(path)
        assert stats["clipped_samples"] == 0 and stats["peak_dbfs"] < -3.0
    public = m9_audio.list_assets()
    assert len(public) == 9
    for item in public:
        assert "storage_path" not in item and "audio\\builtin" not in json.dumps(item).lower()
        assert item["file_url"].startswith("/studio-api/v1/m9/audio/assets/")
    assert [a["category"] for a in public[:3]] == ["music", "music", "music"]


def test_import_accepts_real_mp3_wav_m4a_aac_ogg_preserves_originals_and_rejects_invalid(tmp_path):
    originals = {}
    for ext in ("wav", "mp3", "m4a", "aac", "ogg"):
        p = _make_audio(tmp_path / f"sample.{ext}", fmt=ext, seconds=1.5)
        originals[ext] = (p, p.read_bytes())
        asset = _upload(p, name=f"My {ext.upper()} source", category="narration" if ext == "wav" else "music", credit="Local test credit", license="Internal cleared use", source_url="local-fixture-note", notes=f"{ext} import")
        assert asset.source_kind == "upload" and not asset.is_builtin and asset.category == ("narration" if ext == "wav" else "music")
        assert round(asset.duration_seconds, 1) == pytest.approx(1.5, abs=0.15)
        assert asset.sample_rate == 48000 and asset.channels == 2
        assert asset.credit == "Local test credit" and asset.license == "Internal cleared use" and asset.source_url == "local-fixture-note"
        stored = m9_audio.resolve_asset_path(asset)
        assert stored.is_file() and stored.is_relative_to(Path(m9_audio.audio_root()).resolve())
        assert asset.original_filename == p.name
        assert p.read_bytes() == originals[ext][1]  # original local file untouched
        assert asset.name == f"My {ext.upper()} source"
        assert "user-imported local audio" in asset.provenance_label.lower()
    # Unsafe-ish filename is stored as basename only in metadata and never used as the storage path.
    p = _make_audio(tmp_path / "safe.wav", fmt="wav", seconds=0.8)
    f = SimpleUploadedFile("nested.wav", p.read_bytes(), content_type="audio/wav")
    weird = m9_audio.import_audio_file(f, name="Traversal test")
    assert "/" not in weird.original_filename and "\\" not in weird.original_filename
    assert Path(weird.storage_path).parent.as_posix() == "uploads"
    assert ".." not in Path(weird.storage_path).parts
    # Invalid extension / mismatched content / corrupt / video-only / too large
    txt = tmp_path / "not_audio.txt"; txt.write_text("hello")
    with pytest.raises(m9_audio.AudioError) as exc:
        _upload(txt)
    assert exc.value.code == "unsupported_audio_type"
    wrong = tmp_path / "wrong.mp3"; wrong.write_bytes(originals["wav"][1])
    with pytest.raises(m9_audio.AudioError) as exc:
        _upload(wrong)
    assert exc.value.code == "audio_codec_mismatch" and ".mp3" in exc.value.message.lower()
    corrupt = tmp_path / "corrupt.wav"; corrupt.write_bytes(b"RIFFxxxxnot a real wave")
    with pytest.raises(m9_audio.AudioError) as exc:
        _upload(corrupt)
    assert exc.value.code == "invalid_audio_file"
    assert "corrupt.wav" not in exc.value.message and "tmp" not in exc.value.message.lower() and ":\\" not in exc.value.message
    video_only = tmp_path / "video_only.m4a"
    subprocess.run([m9_audio._ffmpeg(), "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=64x64:r=10:d=1", "-c:v", "libx264", "-an", str(video_only)], check=True, capture_output=True)
    with pytest.raises(m9_audio.AudioError) as exc:
        _upload(video_only)
    assert exc.value.code == "audio_no_stream"
    with override_settings(M9_AUDIO_MAX_UPLOAD_BYTES=1024):
        with pytest.raises(m9_audio.AudioError) as exc:
            _upload(tmp_path / "sample.wav")
        assert exc.value.code == "audio_too_large" and exc.value.status == 413
    # Empty file
    empty = tmp_path / "empty.wav"; empty.write_bytes(b"")
    with pytest.raises(m9_audio.AudioError) as exc:
        _upload(empty)
    assert exc.value.code == "invalid_audio_file"


def test_rename_keeps_references_delete_protects_builtins_and_referenced_uploads(tmp_path, studio, bundle, snapshot):
    p = _make_audio(tmp_path / "track.wav", fmt="wav", seconds=1.0)
    asset = _upload(p, name="Original Name", category="music")
    updated = m9_audio.update_asset_metadata(asset.id, {"name": "Renamed Track", "credit": "New credit", "license": "Cleared local", "notes": "Renamed note"})
    assert updated.id == asset.id and updated.name == "Renamed Track" and updated.credit == "New credit"
    assert m9_audio.resolve_asset_path(updated).is_file()
    builtin = _assets()[0]
    with pytest.raises(m9_audio.AudioError) as exc:
        m9_audio.update_asset_metadata(builtin.id, {"name": "Hacked"})
    assert exc.value.code == "builtin_asset_protected"
    with pytest.raises(m9_audio.AudioError) as exc:
        m9_audio.delete_asset(builtin.id)
    assert exc.value.code == "builtin_asset_protected"
    # Reference from an isolated composition blocks deletion, renaming leaves the reference valid.
    comp = m9_studio.create_composition("V01", "Audio reference safety")
    plan = {"schema": 1, "enabled": True, "master_gain_db": 0.0, "music": {"asset_id": asset.id, "offset_seconds": 0.5, "trim_start_seconds": 0.0, "trim_end_seconds": None, "gain_db": -8.0, "mute": False, "fade_in_seconds": 0.0, "fade_out_seconds": 0.0, "loop": True}, "narration": None, "effects": []}
    m9_studio.save_composition(comp, {"scenes": comp.scenes, "controls": m9_studio._controls_from(comp), "audio": plan})
    refs = m9_audio._asset_references(asset.id)
    assert any(r["composition_id"] == comp.id for r in refs)
    with pytest.raises(m9_audio.AudioError) as exc:
        m9_audio.delete_asset(asset.id)
    assert exc.value.code == "asset_in_use" and exc.value.status == 409 and any(r["composition_id"] == comp.id for r in exc.value.details["references"])
    # Renaming after referencing stays valid (same immutable asset id/path).
    m9_audio.update_asset_metadata(asset.id, {"name": "Renamed While Referenced"})
    comp.refresh_from_db()
    state = m9_studio.serialize_composition(comp)["audio"]
    assert state["plan"]["music"]["asset_id"] == asset.id
    assert state["resolved"]["music"]["asset"]["name"] == "Renamed While Referenced"
    # Unreferenced upload can be removed with its file; a fresh upload is used for that.
    p2 = _make_audio(tmp_path / "unused.wav", fmt="wav", seconds=0.5)
    temp_asset = _upload(p2, name="Temporary")
    temp_path = m9_audio.resolve_asset_path(temp_asset)
    assert temp_path.is_file()
    res = m9_audio.delete_asset(temp_asset.id)
    assert res["deleted_id"] == temp_asset.id and not temp_path.exists() and not AudioAsset.objects.filter(pk=temp_asset.id).exists()


# ---------------------------------------------------------------------------
# Plan normalization / resolution / warnings / anchors
# ---------------------------------------------------------------------------

def test_audio_plan_normalization_errors_warnings_looping_and_scene_anchors():
    assets = _assets()
    music = next(a for a in assets if a.key == "builtin-music-quiet-countdown")  # 6s loop
    sfx = next(a for a in assets if a.key == "builtin-sfx-number-tick")
    meta = {"duration_seconds": 12.0, "total_frames": 360, "scenes": [
        {"id": "s1", "start_frame": 0, "end_frame": 120, "frames": 120, "duration": 4.0},
        {"id": "s2", "start_frame": 120, "end_frame": 240, "frames": 120, "duration": 4.0},
        {"id": "s3", "start_frame": 240, "end_frame": 360, "frames": 120, "duration": 4.0},
    ]}
    default = m9_audio.build_audio_state(None, timeline_meta=meta)
    assert default["audio_mode"] == "silent" and default["plan"]["enabled"] is False and default["resolved"]["audible"] is False
    # Explicit silent ignores configured tracks.
    plan_off = {"enabled": False, "master_gain_db": 0, "music": {"asset_id": music.id}, "narration": None, "effects": []}
    st_off = m9_audio.build_audio_state(plan_off, timeline_meta=meta)
    assert st_off["audio_mode"] == "silent" and st_off["resolved"]["audible"] is False and st_off["resolved"]["music"]["audible"] is False
    # Music loop across 12s video from 6s source, offset 1.5 → ends at 12, fade clamped warning.
    plan = {"enabled": True, "master_gain_db": -1.5, "music": {"asset_id": music.id, "offset_seconds": 1.5, "trim_start_seconds": 0.0, "trim_end_seconds": None, "gain_db": -8.0, "mute": False, "fade_in_seconds": 0.5, "fade_out_seconds": 1.0, "loop": True}, "narration": None, "effects": [
        {"id": "bar", "asset_id": sfx.id, "anchor": "scene_start", "scene_id": "s2", "frame_offset": 15, "gain_db": -6, "mute": False, "fade_in_seconds": 0, "fade_out_seconds": 0},
        {"id": "reveal", "asset_id": sfx.id, "anchor": "scene_end", "scene_id": "s1", "frame_offset": -1, "gain_db": -6, "mute": False, "fade_in_seconds": 0, "fade_out_seconds": 0},
        {"id": "timed", "asset_id": sfx.id, "anchor": "timeline_frame", "timeline_frame": 75, "gain_db": -6, "mute": False, "fade_in_seconds": 0, "fade_out_seconds": 0},
    ]}
    state = m9_audio.build_audio_state(plan, timeline_meta=meta)
    res = state["resolved"]
    assert state["audio_mode"] == "audio" and res["audible"] is True and res["audible_track_count"] == 4
    m = res["music"]
    assert m["effective_audible_duration_seconds"] == 10.5 and m["timeline_start_seconds"] == 1.5 and m["timeline_end_seconds"] == 12.0
    assert m["loop"] is True and m["fade_out_start_seconds"] == 9.5
    fx = {e["id"]: e for e in res["effects"]}
    assert fx["bar"]["resolved_frame"] == 135 and fx["bar"]["audible"] is True and fx["bar"]["anchor"] == "scene_start"
    assert fx["reveal"]["resolved_frame"] == 119
    assert fx["timed"]["resolved_frame"] == 75 and fx["timed"]["start_seconds"] == 2.5
    # Scene reorder and duration change move scene-anchored effects; timeline-frame effect stays at frame 75.
    meta2 = {"duration_seconds": 14.0, "total_frames": 420, "scenes": [
        {"id": "s2", "start_frame": 0, "end_frame": 150, "frames": 150, "duration": 5.0},
        {"id": "s1", "start_frame": 150, "end_frame": 420, "frames": 270, "duration": 9.0},
    ]}
    st2 = m9_audio.build_audio_state(plan, timeline_meta=meta2)
    fx2 = {e["id"]: e for e in st2["resolved"]["effects"]}
    assert fx2["bar"]["resolved_frame"] == 15
    assert fx2["reveal"]["resolved_frame"] == 419
    assert fx2["timed"]["resolved_frame"] == 75
    assert st2["resolved"]["music"]["timeline_end_seconds"] == 14.0 and st2["resolved"]["music"]["effective_audible_duration_seconds"] == 12.5
    # Missing scene parks the effect with warning (manual scene_id preserved).
    meta3 = copy.deepcopy(meta); meta3["scenes"] = [s for s in meta3["scenes"] if s["id"] != "s2"]
    st3 = m9_audio.build_audio_state(plan, timeline_meta=meta3)
    bar3 = next(e for e in st3["resolved"]["effects"] if e["id"] == "bar")
    assert bar3["parked"] is True and bar3["audible"] is False and any("no longer exists" in w for w in st3["warnings"])
    assert st3["plan"]["effects"][0]["scene_id"] == "s2"
    # Non-loop music ends early with warning; narration never loops and gets explicit warning.
    plan_nonloop = copy.deepcopy(plan); plan_nonloop["music"]["loop"] = False; plan_nonloop["effects"] = []
    st_nl = m9_audio.build_audio_state(plan_nonloop, timeline_meta=meta)
    assert st_nl["resolved"]["music"]["effective_audible_duration_seconds"] == 6.0
    assert any("Loop is off" in w for w in st_nl["warnings"])
    narration_asset = _upload(_make_audio(Path(m9_audio.audio_root()) / "nar.wav", fmt="wav", seconds=3.0), name="Narr", category="narration")
    plan_n = {"enabled": True, "music": None, "narration": {"asset_id": narration_asset.id, "offset_seconds": 10.0, "loop": True, "trim_end_seconds": 99.0, "fade_in_seconds": 5.0, "fade_out_seconds": 5.0}, "effects": []}
    st_n = m9_audio.build_audio_state(plan_n, timeline_meta=meta)
    nr = st_n["resolved"]["narration"]
    assert nr["loop"] is False and st_n["plan"]["narration"]["loop"] is False
    assert nr["effective_audible_duration_seconds"] == pytest.approx(2.0) and nr["source_trim_end_seconds"] == 3.0
    joined = " | ".join(st_n["warnings"])
    assert "never auto-loops" in joined and "clamped" in joined and "exceed the audible duration" in joined
    plan_late = {"enabled": True, "music": None, "narration": {"asset_id": narration_asset.id, "offset_seconds": 12.5}, "effects": []}
    st_late = m9_audio.build_audio_state(plan_late, timeline_meta=meta)
    assert any("at or beyond the video duration" in w for w in st_late["warnings"])
    assert st_late["resolved"]["narration"]["audible"] is False
    # Enabled with no tracks / all muted still audio_mode audio with explicit silent-content warning.
    st_empty = m9_audio.build_audio_state({"enabled": True, "music": None, "narration": None, "effects": []}, timeline_meta=meta)
    assert st_empty["audio_mode"] == "audio" and st_empty["resolved"]["audible"] is False and st_empty["resolved"]["audible_track_count"] == 0
    assert "no music, narration or effects" in st_empty["resolved"]["silent_reason"]
    plan_muted = {"enabled": True, "music": {"asset_id": music.id, "mute": True}, "narration": None, "effects": []}
    st_muted = m9_audio.build_audio_state(plan_muted, timeline_meta=meta)
    assert st_muted["resolved"]["audible"] is False and "muted" in st_muted["resolved"]["silent_reason"]
    # Structural validation errors.
    bad_cases = [
        ({"enabled": True, "music": {"asset_id": 999999}}, "audio_asset_missing"),
        ({"enabled": True, "music": {"asset_id": music.id, "gain_db": 99}}, "invalid_audio_config"),
        ({"enabled": True, "music": {"asset_id": music.id, "offset_seconds": -2}}, "invalid_audio_config"),
        ({"enabled": True, "music": {"asset_id": music.id, "trim_start_seconds": 2, "trim_end_seconds": 1}}, "invalid_audio_config"),
        ({"enabled": True, "effects": [{"asset_id": sfx.id, "anchor": "scene_start", "scene_id": ""}]}, "invalid_effect_anchor"),
        ({"enabled": True, "narration": {"asset_id": music.id}}, "narration_source_invalid"),
    ]
    for bad, code in bad_cases:
        with pytest.raises(m9_audio.AudioError) as exc:
            m9_audio.build_audio_state(bad, timeline_meta=meta)
        assert exc.value.code == code


# ---------------------------------------------------------------------------
# Composition integration / revisions / restore / duplicate / template
# ---------------------------------------------------------------------------

def test_audio_plan_save_preview_revision_restore_duplicate_and_template_silent_default(studio, bundle, snapshot, monkeypatch):
    assets = _assets()
    music = next(a for a in assets if a.key == "builtin-music-orange-pulse")
    sfx = next(a for a in assets if a.key == "builtin-sfx-opening")
    comp = m9_studio.create_composition("V01", "M9.7 audio lifecycle")
    ser = m9_studio.serialize_composition(comp)
    assert ser["audio"]["audio_mode"] == "silent" and ser["audio"]["plan"]["enabled"] is False
    assert m9_studio.preview_document(comp, {"scenes": comp.scenes, "controls": m9_studio._controls_from(comp), "audio": ser["audio"]["plan"]})["audio_mode"] == "silent"
    plan1 = {"schema": 1, "enabled": True, "master_gain_db": 0.0, "music": {"asset_id": music.id, "offset_seconds": 0.5, "trim_start_seconds": 0.0, "trim_end_seconds": 8.0, "gain_db": -8.0, "mute": False, "fade_in_seconds": 0.4, "fade_out_seconds": 0.8, "loop": True}, "narration": None, "effects": [{"id": "open1", "label": "Opening", "asset_id": sfx.id, "anchor": "timeline_frame", "timeline_frame": 0, "gain_db": -6.0, "mute": False, "fade_in_seconds": 0.0, "fade_out_seconds": 0.0}]}
    prev = m9_studio.preview_document(comp, {"scenes": comp.scenes, "controls": m9_studio._controls_from(comp), "audio": plan1})
    assert prev["audio_mode"] == "audio" and prev["audio_resolved"]["audible_track_count"] == 2
    assert prev["audio_resolved"]["effects"][0]["resolved_frame"] == 0 and prev["audio_plan"]["music"]["asset_id"] == music.id
    saved = m9_studio.save_composition(comp, {"scenes": comp.scenes, "controls": m9_studio._controls_from(comp), "audio": plan1}, note="Add music and opening")
    saved.refresh_from_db()
    assert saved.editor_settings["audio"]["enabled"] is True and saved.revisions.count() == 2
    audio_state = m9_studio.serialize_composition(saved)["audio"]
    assert audio_state["audio_mode"] == "audio" and audio_state["resolved"]["music"]["loop"] is True
    rev_audio1 = saved.revisions.first().id
    # Autosave changed audio field creates a revision and persists.
    plan2 = copy.deepcopy(plan1); plan2["music"]["gain_db"] = -12.0; plan2["effects"][0]["mute"] = True
    m9_studio.save_composition(saved, {"scenes": saved.scenes, "controls": m9_studio._controls_from(saved), "audio": plan2}, autosave=True)
    saved.refresh_from_db()
    assert saved.editor_settings["audio"]["music"]["gain_db"] == -12.0 and saved.revisions.count() == 3
    # Restore earlier revision brings back audio plan 1.
    rev1 = m9_studio.get_revision(saved, rev_audio1)
    restored = m9_studio.restore_revision(saved, rev1)
    restored.refresh_from_db()
    assert restored.editor_settings["audio"]["music"]["gain_db"] == -8.0 and restored.editor_settings["audio"]["effects"][0]["mute"] is False
    # Duplicate copies audio independently.
    clone = m9_studio.duplicate_composition(restored)
    assert clone.id != restored.id and clone.editor_settings["audio"]["music"]["asset_id"] == music.id
    assert clone.revisions.count() == 1 and clone.revisions.first().kind == "duplicate"
    # Saving without an audio key preserves existing audio (old clients do not silently drop it).
    scenes_clone = copy.deepcopy(clone.scenes); scenes_clone[0]["copy"]["headline"] = "Audio preserved headline"; scenes_clone[0]["manual_fields"] = ["headline"]
    m9_studio.save_composition(clone, {"scenes": scenes_clone, "controls": m9_studio._controls_from(clone)})
    clone.refresh_from_db()
    assert clone.editor_settings["audio"]["music"]["asset_id"] == music.id
    # M9.6 template compositions are silent by default and accept audio save/preview/restore.
    monkeypatch.setattr(m3, "get_current_bundle", lambda: bundle)
    monkeypatch.setattr(T.m3, "get_current_bundle", lambda: bundle)
    tcomp, compiled = T.create_template_composition({"template_id": "T01", "idea_id": 3, "duration_seconds": 15, "style": "editorial", "name": "M9.7 template audio test"})
    tser = m9_studio.serialize_composition(tcomp)
    assert tser["audio"]["audio_mode"] == "silent" and tser["conversion"]["is_template"] is True
    tplan = {"enabled": True, "master_gain_db": 0.0, "music": {"asset_id": music.id, "offset_seconds": 0.0, "trim_start_seconds": 0.0, "trim_end_seconds": None, "gain_db": -8.0, "mute": False, "fade_in_seconds": 0.0, "fade_out_seconds": 0.0, "loop": True}, "narration": None, "effects": []}
    tprev = m9_studio.preview_document(tcomp, {"scenes": tcomp.scenes, "controls": {}, "audio": tplan})
    assert tprev["audio_mode"] == "audio" and tprev["audio_resolved"]["audible_track_count"] == 1
    tsaved = m9_studio.save_composition(tcomp, {"scenes": tcomp.scenes, "controls": {}, "audio": tplan}, note="Template music")
    tsaved.refresh_from_db()
    assert tsaved.editor_settings["audio"]["enabled"] is True
    # Restoring a revision that references a now-missing asset fails clearly (invalid_revision).
    missing_asset = _upload(_make_audio(Path(m9_audio.audio_root()) / "gone.wav", fmt="wav", seconds=1.0), name="Removed later", category="music")
    plan_missing = {"enabled": True, "music": {"asset_id": missing_asset.id}, "narration": None, "effects": []}
    m9_studio.save_composition(comp, {"scenes": comp.scenes, "controls": m9_studio._controls_from(comp), "audio": plan_missing}, note="Uses temporary asset")
    comp.refresh_from_db()
    rev_missing = comp.revisions.first().id
    plan_clear = {"enabled": False, "music": None, "narration": None, "effects": []}
    m9_studio.save_composition(comp, {"scenes": comp.scenes, "controls": m9_studio._controls_from(comp), "audio": plan_clear}, note="Clear temporary asset")
    AudioAsset.objects.filter(pk=missing_asset.id).delete()
    with pytest.raises(m9_studio.StudioError) as exc:
        m9_studio.restore_revision(comp, m9_studio.get_revision(comp, rev_missing))
    assert exc.value.code == "invalid_revision" and "audio asset" in exc.value.message.lower()


# ---------------------------------------------------------------------------
# Render spec / FFmpeg mux / validation / onset / missing & muted & cancel
# ---------------------------------------------------------------------------

def test_audio_mix_mux_silence_loop_trim_muted_missing_onset_and_validation(tmp_path):
    assets = _assets()
    music = next(a for a in assets if a.key == "builtin-music-quiet-countdown")  # 6s
    tick = next(a for a in assets if a.key == "builtin-sfx-number-tick")
    video = tmp_path / "silent.mp4"
    subprocess.run([m9_audio._ffmpeg(), "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=0x0b1120:s=180x320:r=30:d=9", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast", str(video)], check=True, capture_output=True)
    meta = {"duration_seconds": 9.0, "total_frames": 270, "scenes": [{"id": "s1", "start_frame": 0, "end_frame": 270, "frames": 270, "duration": 9.0}]}
    # Silent explicit -> no audio stream.
    comp_silent = SimpleNamespace(editor_settings={"audio": {"enabled": False, "music": {"asset_id": music.id}, "effects": []}})
    spec = m9_audio.build_audio_render_spec(comp_silent, meta)
    assert spec["mode"] == "silent" and spec["summary"]["audio_mode"] == "silent"
    v_silent = m9_audio.validate_audio_output(video, 9.0, expect_audio=False)
    assert v_silent["ok"] and v_silent["checks"]["no_audio_stream"] and v_silent["checks"]["audio_stream_count_zero"]
    # Audio enabled: 6s loop starting at 1.0s + tick effect at frame 90 (3.0s) + muted extra effect.
    plan = {"schema": 1, "enabled": True, "master_gain_db": 0.0, "music": {"asset_id": music.id, "offset_seconds": 1.0, "trim_start_seconds": 0.0, "trim_end_seconds": 6.0, "gain_db": 0.0, "mute": False, "fade_in_seconds": 0.25, "fade_out_seconds": 0.5, "loop": True}, "narration": None, "effects": [
        {"id": "tick1", "asset_id": tick.id, "anchor": "timeline_frame", "timeline_frame": 90, "gain_db": 0.0, "mute": False, "fade_in_seconds": 0.0, "fade_out_seconds": 0.0},
        {"id": "muted1", "asset_id": tick.id, "anchor": "timeline_frame", "timeline_frame": 150, "gain_db": 0.0, "mute": True, "fade_in_seconds": 0.0, "fade_out_seconds": 0.0},
    ]}
    comp = SimpleNamespace(editor_settings={"audio": plan})
    spec = m9_audio.build_audio_render_spec(comp, meta)
    assert spec["mode"] == "audio" and spec["audible_track_count"] == 2 and spec["summary"]["audio_mode"] == "audio"
    assert len(spec["inputs"]) == 2 and "aloop=loop=-1:size=288000" in spec["filter_complex"]
    assert "afade=t=in:st=0:d=0.250000" in spec["filter_complex"] and "afade=t=out:st=7.500000:d=0.500000" in spec["filter_complex"]
    out = tmp_path / "with_audio.mp4"
    mix = m9_audio.mix_audio_track(video, out, spec)
    assert mix["audio_mix_seconds"] >= 0 and out.is_file()
    val = m9_audio.validate_audio_output(out, 9.0, expect_audio=True)
    assert val["ok"], val["errors"]
    assert val["checks"]["codec_aac"] and val["checks"]["sample_rate_48000"] and val["checks"]["stereo_channels"]
    assert val["checks"]["audio_duration_within_one_video_frame"] and val["checks"]["audio_duration_from_pcm_within_one_frame"]
    assert val["checks"]["no_clipping"] and val["checks"]["peak_protection_applied"] and val["checks"]["audio_full_decode"]
    st = val["streams"][0]
    assert st["codec"] == "aac" and st["sample_rate"] == 48000 and st["channels"] == 2 and st["profile"] == "LC"
    assert val["pcm"]["duration_seconds"] == pytest.approx(9.0, abs=1 / 30 + 0.02)
    assert val["pcm"]["clipped_samples"] == 0 and val["pcm"]["peak_dbfs"] <= -0.5
    # Onset timing windows: silence before music offset, energy after offset, loop continues past 6s, tick at 3.0s raises level, silence after end.
    pcm = m9_audio.decode_pcm_s16le(out)
    assert m9_audio.window_rms_dbfs(pcm, 0.0, 0.8) <= -80.0
    assert m9_audio.window_rms_dbfs(pcm, 1.5, 2.5) > -45.0
    assert m9_audio.window_rms_dbfs(pcm, 7.2, 8.2) > -45.0  # looped content beyond the 6s source
    assert m9_audio.window_rms_dbfs(pcm, 3.0, 3.12) > m9_audio.window_rms_dbfs(pcm, 2.4, 2.9) + 2.0  # tick onset at frame 90
    assert m9_audio.window_rms_dbfs(pcm, 8.9, 9.0) < -30.0
    # Enabled but all tracks muted/no tracks -> still AAC audio-mode with silent content, not an error.
    plan_silent_content = {"enabled": True, "master_gain_db": 0.0, "music": {"asset_id": music.id, "mute": True}, "narration": None, "effects": []}
    spec_s = m9_audio.build_audio_render_spec(SimpleNamespace(editor_settings={"audio": plan_silent_content}), meta)
    assert spec_s["mode"] == "audio" and spec_s["audible_track_count"] == 0 and spec_s["anullsrc"] is True
    out_s = tmp_path / "silent_content.mp4"
    m9_audio.mix_audio_track(video, out_s, spec_s)
    val_s = m9_audio.validate_audio_output(out_s, 9.0, expect_audio=True)
    assert val_s["ok"] and val_s["streams"][0]["codec"] == "aac" and val_s["pcm"]["rms_dbfs"] <= -80.0
    # Missing local file for non-muted selected track fails explicitly (never silent success).
    music_path = m9_audio.resolve_asset_path(music)
    backup = tmp_path / "music_backup.wav"; shutil.copy2(music_path, backup)
    music_path.unlink()
    with pytest.raises(m9_audio.AudioError) as exc:
        m9_audio.build_audio_render_spec(comp, meta)
    assert exc.value.code == "audio_file_missing" and "missing from local storage" in exc.value.message
    # Audio validation rejects a silent MP4 presented as an expected-audio export.
    bad_audio = m9_audio.validate_audio_output(video, 9.0, expect_audio=True)
    assert not bad_audio["ok"] and "one_audio_stream" in bad_audio["checks"] and not bad_audio["checks"]["one_audio_stream"]
    shutil.copy2(backup, music_path)
    # Cancel during mux leaves no published output and raises render_cancelled.
    import threading
    ev = threading.Event(); ev.set()
    with pytest.raises(m9_audio.AudioError) as exc:
        m9_audio.mix_audio_track(video, tmp_path / "cancelled.mp4", m9_audio.build_audio_render_spec(comp, meta), cancel_event=ev)
    assert exc.value.code == "render_cancelled"
    # Narration timing: trim + offset + non-loop ends before video; no auto-loop.
    narr = _upload(_make_audio(Path(m9_audio.audio_root()) / "narr_tone.wav", fmt="wav", seconds=3.0, freq=660), name="Narration fixture", category="narration", notes="Non-speech tone fixture")
    plan_n = {"enabled": True, "master_gain_db": 0.0, "music": None, "narration": {"asset_id": narr.id, "offset_seconds": 2.0, "trim_start_seconds": 0.5, "trim_end_seconds": 2.5, "gain_db": 0.0, "mute": False, "fade_in_seconds": 0.1, "fade_out_seconds": 0.2, "loop": True}, "effects": []}
    spec_n = m9_audio.build_audio_render_spec(SimpleNamespace(editor_settings={"audio": plan_n}), meta)
    assert spec_n["resolved"]["narration"]["loop"] is False and spec_n["resolved"]["narration"]["effective_audible_duration_seconds"] == pytest.approx(2.0)
    out_n = tmp_path / "narration.mp4"; m9_audio.mix_audio_track(video, out_n, spec_n)
    val_n = m9_audio.validate_audio_output(out_n, 9.0, expect_audio=True); assert val_n["ok"]
    pcm_n = m9_audio.decode_pcm_s16le(out_n)
    assert m9_audio.window_rms_dbfs(pcm_n, 0.0, 1.8) <= -80.0
    assert m9_audio.window_rms_dbfs(pcm_n, 2.2, 3.8) > -40.0
    assert m9_audio.window_rms_dbfs(pcm_n, 4.2, 8.5) <= -80.0  # narration never auto-loops


def test_audio_api_upload_rename_delete_stream_csrf(tmp_path):
    client = Client()
    lib = client.get("/studio-api/v1/m9/audio/assets/")
    assert lib.status_code == 200 and lib.json()["ok"] and lib.json()["summary"]["total"] == 9
    assert lib.json()["summary"]["builtin"] == 9 and lib.json()["contract"]["limiter"]["limit_dbfs"] == m9_audio.LIMITER_DBFS
    assert "storage_path" not in json.dumps(lib.json()["assets"])
    wav = _make_audio(tmp_path / "api_upload.wav", fmt="wav", seconds=1.2)
    f = SimpleUploadedFile("api_upload.wav", wav.read_bytes(), content_type="audio/wav")
    up = client.post("/studio-api/v1/m9/audio/assets/upload/", {"file": f, "name": "API upload", "category": "narration", "credit": "API credit", "license": "API license", "notes": "API notes"})
    assert up.status_code == 201 and up.json()["ok"] and up.json()["asset"]["source_kind"] == "upload"
    aid = up.json()["asset"]["id"]
    assert up.json()["asset"]["category"] == "narration" and up.json()["asset"]["credit"] == "API credit"
    detail = client.get(f"/studio-api/v1/m9/audio/assets/{aid}/")
    assert detail.status_code == 200 and detail.json()["asset"]["name"] == "API upload"
    file_resp = client.get(f"/studio-api/v1/m9/audio/assets/{aid}/file/")
    assert file_resp.status_code == 200 and file_resp["Content-Type"].startswith("audio/wav")
    body = b"".join(file_resp.streaming_content)
    assert body == wav.read_bytes()
    ren = client.post(f"/studio-api/v1/m9/audio/assets/{aid}/rename/", data=json.dumps({"name": "API renamed", "credit": "Updated credit"}), content_type="application/json")
    assert ren.status_code == 200 and ren.json()["asset"]["name"] == "API renamed" and ren.json()["asset"]["credit"] == "Updated credit"
    bad = client.post("/studio-api/v1/m9/audio/assets/upload/", {"file": SimpleUploadedFile("bad.txt", b"nope")})
    assert bad.status_code == 422 and bad.json()["code"] == "unsupported_audio_type"
    del_resp = client.post(f"/studio-api/v1/m9/audio/assets/{aid}/delete/", data="{}", content_type="application/json")
    assert del_resp.status_code == 200 and del_resp.json()["deleted_id"] == aid
    builtin_id = AudioAsset.objects.get(key="builtin-sfx-opening").id
    protected = client.post(f"/studio-api/v1/m9/audio/assets/{builtin_id}/delete/", data="{}", content_type="application/json")
    assert protected.status_code == 409 and protected.json()["code"] == "builtin_asset_protected"
    # CSRF enforced on mutating endpoints when checks enabled.
    csrf_client = Client(enforce_csrf_checks=True)
    f2 = SimpleUploadedFile("csrf.wav", wav.read_bytes(), content_type="audio/wav")
    blocked = csrf_client.post("/studio-api/v1/m9/audio/assets/upload/", {"file": f2})
    assert blocked.status_code == 403
    first = csrf_client.get("/video")
    token = first.cookies.get("csrftoken")
    assert token is not None
    f3 = SimpleUploadedFile("csrf_ok.wav", wav.read_bytes(), content_type="audio/wav")
    ok = csrf_client.post("/studio-api/v1/m9/audio/assets/upload/", {"file": f3, "name": "CSRF OK"}, HTTP_X_CSRFTOKEN=token.value)
    assert ok.status_code == 201


def test_converted_reel_audio_plan_preview_save_restore_and_silent_default(studio, bundle, snapshot):
    """M9.5 converted reels accept M9.7 audio tracks while old converted reels stay silent."""
    config = m4_ideas.default_config(3, bundle)
    ev = m4_ideas.build_evidence(3, bundle, config)
    source = Project.objects.create(
        name="M9.7 converted audio source", template_key="idea:3", series="wednesday", kind="single", snapshot=snapshot,
        data_bundle=copy.deepcopy(bundle), config=config, design=m5_render.normalize_design({}, "wednesday"), slides=[],
        evidence=m5_projects._public(ev), headline=ev.get("headline") or "Headline", subtitle=ev.get("subtitle") or "",
        captions={"instagram": "", "facebook": ""},
    )
    m5_projects.create_revision(source, "save", note="M9.7 converted audio test source")
    comp, created = m9_convert.create_converted_composition({"project_id": source.id, "preset": "30", "style": "editorial"})
    assert created is True and comp.template_key == m9_convert.CONVERT_TEMPLATE_KEY
    ser = m9_studio.serialize_composition(comp)
    assert ser["conversion"]["is_converted"] is True and ser["audio"]["audio_mode"] == "silent"
    assert "audio" not in (comp.editor_settings or {})
    assets = _assets()
    music = next(a for a in assets if a.key == "builtin-music-blue-floor")
    sfx = next(a for a in assets if a.key == "builtin-sfx-reveal")
    plan = {"schema": 1, "enabled": True, "master_gain_db": 0.0, "music": {"asset_id": music.id, "offset_seconds": 1.0, "trim_start_seconds": 0.5, "trim_end_seconds": 9.5, "gain_db": -9.0, "mute": False, "fade_in_seconds": 0.5, "fade_out_seconds": 1.0, "loop": True}, "narration": None, "effects": [{"id": "rev1", "label": "Reveal", "asset_id": sfx.id, "anchor": "scene_start", "scene_id": comp.scenes[1]["id"], "frame_offset": 10, "gain_db": -6.0, "mute": False, "fade_in_seconds": 0.0, "fade_out_seconds": 0.0}]}
    prev = m9_studio.preview_document(comp, {"scenes": comp.scenes, "controls": {}, "audio": plan})
    assert prev["audio_mode"] == "audio" and prev["audio_resolved"]["audible_track_count"] == 2
    sfx_frame = prev["audio_resolved"]["effects"][0]["resolved_frame"]
    assert sfx_frame == m9_studio_scenes.composition_meta(comp.scenes)["scenes"][1]["start_frame"] + 10
    saved = m9_studio.save_composition(comp, {"scenes": comp.scenes, "controls": {}, "audio": plan}, note="Converted reel audio")
    saved.refresh_from_db()
    assert saved.editor_settings["audio"]["enabled"] is True and saved.editor_settings["audio"]["music"]["asset_id"] == music.id
    state = m9_studio.serialize_composition(saved)["audio"]
    assert state["audio_mode"] == "audio" and state["resolved"]["music"]["loop"] is True and state["resolved"]["effects"][0]["resolved_frame"] == sfx_frame
    doc, meta = m9_studio.saved_document(saved)
    spec = m9_audio.build_audio_render_spec(saved, meta)
    assert spec["mode"] == "audio" and spec["audible_track_count"] == 2 and "aloop=loop=-1" in spec["filter_complex"]
    # Revision restore keeps audio state on converted reels.
    first_audio_rev = next(r for r in saved.revisions.all() if r.kind == "save")
    restored = m9_studio.restore_revision(saved, first_audio_rev)
    restored.refresh_from_db()
    assert restored.editor_settings["audio"]["music"]["asset_id"] == music.id and restored.editor_settings["audio"]["enabled"] is True
    clone = m9_studio.duplicate_composition(restored)
    assert clone.editor_settings["audio"]["music"]["asset_id"] == music.id and clone.template_key == m9_convert.CONVERT_TEMPLATE_KEY


def test_old_compositions_remain_silent_and_cancel_endpoint_contract(studio, bundle, snapshot):
    comp = m9_studio.create_composition("V01", "M9.7 old silent compatibility")
    comp.refresh_from_db()
    assert "audio" not in (comp.editor_settings or {})
    ser = m9_studio.serialize_composition(comp)
    assert ser["audio"]["audio_mode"] == "silent" and ser["audio"]["resolved"]["enabled"] is False
    # Exporting an old silent composition builds a silent (no audio stream) render spec even though builtins exist.
    doc, meta = m9_studio.saved_document(comp)
    spec = m9_audio.build_audio_render_spec(comp, meta)
    assert spec["mode"] == "silent" and spec["inputs"] == [] and spec["filter_complex"] is None
    # Cancel endpoint refuses non-rendering rows and unknown render ids cleanly.
    client = Client()
    r = client.get(f"/studio-api/v1/m9/studio/compositions/{comp.id}/")
    assert r.status_code == 200
    missing = client.post(f"/studio-api/v1/m9/studio/compositions/{comp.id}/renders/999999/cancel/", data="{}", content_type="application/json")
    assert missing.status_code == 404
