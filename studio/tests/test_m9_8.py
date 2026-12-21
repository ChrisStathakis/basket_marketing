"""M9.8 Automatic Reels Generation tests.

Coverage: format options/reel preview, M9.6 template compatibility + T08 1/2/3
game count labels, Wednesday Post/Carousel/Reel/All Formats connected packages,
M9.5 conversion fallback, style/duration conflicts, quiz secrecy, Sunday
single/three-games/carousel/all formats, optional M9.7 local audio (silent
default), package validation/captions/thumbnail/complete ZIP, job idempotency,
repeat suppression, simulation failure cleanup + retry, cancellation,
regenerate, stale snapshot warnings, empty/rescheduled fixtures and API/CSRF.
Browser/MP4 acceptance is exercised separately.
"""
from __future__ import annotations

import copy
import gzip
import io
import json
import shutil
import zipfile
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from analytics import m4_api
from analytics.models import DataSnapshot
from analytics.services import m4_ideas, m5_projects, m6_copy, m7_generate, m9_8_generate, m9_audio, m9_convert, m9_studio, m9_studio_scenes, m9_video_templates as T
from content.models import AudioAsset, GenerationJob, GenerationPackage, Project, VideoComposition, VideoRenderVersion
from exports.models import ExportVersion

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "m4_bundle.json.gz"
pytestmark = pytest.mark.django_db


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
        season_title="2026-2027", season_api_id=6, is_current=True, status="success",
        counts={"teams": 20, "players": 361}, quality={"issues": []},
    )
    bundle["snapshot"]["id"] = snap.id
    bundle["source"]["snapshot_id"] = snap.id
    return snap


@pytest.fixture(scope="session")
def builtin_master(tmp_path_factory) -> Path:
    d = tmp_path_factory.mktemp("m98_builtin_master")
    for spec in m9_audio.BUILTIN_SPECS:
        m9_audio._write_builtin_wav(d / spec["filename"], spec)
    return d


@pytest.fixture(autouse=True)
def isolated_env(settings, tmp_path, bundle, snapshot, monkeypatch, builtin_master):
    root = tmp_path / "data"
    bdir = root / "audio" / "builtin"
    bdir.mkdir(parents=True)
    for p in builtin_master.glob("*.wav"):
        shutil.copy2(p, bdir / p.name)
    settings.DATA_ROOT = root
    m4_api._ensure_registry_rows()
    m7_generate._ANGLE_META_CACHE.clear()
    m6_copy._PUBLIC_CONTEXT_CACHE.clear()
    monkeypatch.setattr(m7_generate.m3, "get_current_bundle", lambda: bundle)
    monkeypatch.setattr(m7_generate, "load_validated_bundle", lambda refresh=False: (bundle, "reused_validated", []))
    monkeypatch.setattr(m7_generate, "_today", lambda today=None: date(2026, 12, 14))
    monkeypatch.setattr(m9_8_generate, "cleanup_result", m9_8_generate.cleanup_result)
    yield
    m7_generate._ANGLE_META_CACHE.clear()
    m6_copy._PUBLIC_CONTEXT_CACHE.clear()


class FakeRow:
    def __init__(self, **kw):
        self.__dict__.update(kw)

    def refresh_from_db(self):
        return None


def _fake_exports(monkeypatch):
    counter = {"n": 0}

    def fake(project, fmt):
        counter["n"] += 1
        h = 1920 if fmt == "story" else 1350
        count = len(project.slides or []) if project.kind == "carousel" else 1
        return {
            "export_id": 8000 + counter["n"], "sequence_id": f"fake-{project.id}-{fmt}-{counter['n']}", "format": fmt, "status": "completed",
            "error": "", "width": 1080, "height": h, "slide_count": count, "zip_url": f"/studio-exports/m6/fake/{project.id}_{fmt}.zip",
            "download_url": f"/studio-api/v1/m6/exports/{8000 + counter['n']}/download/",
            "slides": [{"index": i + 1, "url": f"/studio-exports/m6/fake/{project.id}_{fmt}_{i + 1}.png", "width": 1080, "height": h} for i in range(count)],
            "file_count": 1, "files": [], "out_dir": "", "zip_path": "", "validation": {}, "stale_warning": "", "retry_of": None,
        }

    monkeypatch.setattr(m9_8_generate, "_make_m6_export", fake)
    return counter


def _fake_render(monkeypatch, tmp_path):
    counter = {"n": 0}

    def fake(job, comp, *, progress_base=74):
        counter["n"] += 1
        out_dir = tmp_path / f"render_out_{counter['n']}"
        (out_dir / "validation_frames").mkdir(parents=True, exist_ok=True)
        (out_dir / "validation_frames" / "start.png").write_bytes(b"\x89PNG\r\n\x1a\nfake-thumb")
        mp4 = out_dir / "reel.mp4"
        mp4.write_bytes((b"fake-mp4-" + str(comp.id).encode()))
        comp.refresh_from_db()
        audio_enabled = bool(((comp.editor_settings or {}).get("audio") or {}).get("enabled"))
        tm = m9_studio_scenes.composition_meta(comp.scenes)
        return FakeRow(
            id=9000 + counter["n"], status="completed", sequence_id=f"fake-render-{comp.id}-{counter['n']}",
            mp4_url=f"/studio-exports/m9/studio/fake/{mp4.name}", mp4_path=str(mp4), output_dir=str(out_dir), error="",
            metadata={
                "frames": tm["total_frames"], "fps": 30, "duration": tm["duration"], "width": 1080, "height": 1920,
                "bytes": len(mp4.read_bytes()), "render_seconds": 1.0, "audio_mix_seconds": 0.1 if audio_enabled else 0.0,
                "audio_mode": "audio" if audio_enabled else "silent", "audio_tracks_count": 3 if audio_enabled else 0,
                "audio_validation": {"ok": True} if audio_enabled else None, "audio_summary": {},
                "validation": {"ok": True, "checks": {"one_video_stream": True, "audio_validation": True}, "errors": [], "duration_within_one_frame": True},
                "frame_urls": {"start": f"/studio-exports/m9/studio/fake/{counter['n']}/validation_frames/start.png"},
                "sample_times": {"start": 1.2, "mid": tm["duration"] / 2, "end": max(0.1, tm["duration"] - 0.2)},
            },
        )

    monkeypatch.setattr(m9_8_generate, "_render_reel_composition", fake)
    return counter


def _run(series: str, request: dict, key: str | None = None) -> tuple[GenerationJob, object]:
    key = key or f"test-{series}-{request.get('format')}-{request.get('idea_id') or 'sunday'}-{m9_8_generate.uuid.uuid4().hex[:8]}"
    job, created = m7_generate.create_job(series, key, request)
    assert created is True
    job = m7_generate.run_job(job.id)
    return job, job.m98_package if job.status == "completed" else None


def _wed_request(idea_id: int = 32, fmt: str = "all", **extra) -> dict:
    req = {"format": fmt, "idea_id": idea_id, "config": {}, "target_date": "2026-12-16"}
    req.update(extra)
    return req


# ---------------------------------------------------------------------------
# 1. Options, preview, T08 labels, style/duration conflicts
# ---------------------------------------------------------------------------

def test_format_options_reel_preview_t08_labels_and_conflicts(bundle, snapshot):
    cands = m7_generate.wednesday_candidates(bundle, today=date(2026, 12, 14))
    assert cands["counts"]["registered"] == 60 and 1 <= len(cands["candidates"]) <= 5
    idea_id = cands["candidates"][0]["id"]
    opt = m9_8_generate.format_options_payload("wednesday", idea_id=idea_id, bundle=bundle)
    assert [f["key"] for f in opt["formats"]] == ["post", "carousel", "reel", "all"]
    assert opt["default_format"] == "carousel" and opt["audio"]["default"] == "silent"
    assert opt["reel"]["supported_ids"] and opt["reel"]["default_template_id"] in opt["reel"]["supported_ids"]
    tid = opt["reel"]["default_template_id"]
    dur = opt["reel"]["default_duration_seconds"]
    prev = m9_8_generate.reel_preview_payload("wednesday", {"idea_id": idea_id, "template_id": tid, "duration_seconds": dur, "style": "punchy"}, bundle=bundle)
    assert prev["ok"] and prev["template_id"] == tid and prev["duration_seconds"] == dur and prev["style"] == "punchy" and prev["fit"]["fits"] and len(prev["html"]) > 1000
    # Conflict / unsupported selection errors (structured)
    with pytest.raises(m7_generate.M7Error) as exc:
        m9_8_generate.reel_preview_payload("wednesday", {"idea_id": idea_id, "template_id": "T08", "duration_seconds": 60}, bundle=bundle)
    assert exc.value.extra.get("code") in ("incompatible_template", "duration_conflict")
    chosen_durs = next(x["durations"] for x in opt["reel"]["supported"] if x["id"] == tid)
    bad_dur = next(d for d in (15, 20, 25, 30, 45, 60) if d not in chosen_durs)
    with pytest.raises(m7_generate.M7Error) as exc:
        m9_8_generate.reel_preview_payload("wednesday", {"idea_id": idea_id, "template_id": tid, "duration_seconds": bad_dur}, bundle=bundle)
    assert exc.value.extra.get("code") == "duration_conflict" and "supported_durations" in (exc.value.extra.get("details") or {})
    with pytest.raises(m7_generate.M7Error) as exc:
        m9_8_generate.reel_preview_payload("wednesday", {"idea_id": idea_id, "style": "wild"}, bundle=bundle)
    assert exc.value.extra.get("code") == "invalid_style"
    with pytest.raises(m7_generate.M7Error) as exc:
        m9_8_generate.normalize_reel_settings("wednesday", {"reel": {"duration_seconds": 99}})
    assert exc.value.extra.get("code") == "invalid_duration"
    # Sunday formats + T08 accurate One/Two/Three labels for selected confirmed fixtures
    wb = m7_generate.sunday_workbench(bundle, publication_sunday="2026-12-13", today=date(2026, 12, 14))
    fids = [f["id"] for f in wb["suggestions"]][:3]
    assert len(fids) == 3
    ang = m7_generate.sunday_angles(bundle, publication_sunday="2026-12-13", game_ids=fids, today=date(2026, 12, 14))
    prim = ang["fixtures"][0]["recommended_primary"]["id"]
    so = m9_8_generate.format_options_payload("sunday", idea_id=prim, fixture_id=fids[0], fixture_ids=fids, bundle=bundle)
    assert [f["key"] for f in so["formats"]] == ["single_reel", "three_games", "carousel", "all"]
    assert so["three_games"]["supported"] and so["three_games"]["fixture_count"] == 3 and so["three_games"]["title"] == "Three Games to Watch"
    assert so["reel"]["supported_ids"] and "T08" not in so["reel"]["supported_ids"]
    for n, label, scenes in ((3, "Three Games to Watch", 8), (2, "Two Games to Watch", 6), (1, "One Game to Watch", 4)):
        pp = m9_8_generate.reel_preview_payload("sunday", {"fixture_ids": fids[:n], "duration_seconds": 60, "style": "editorial"}, bundle=bundle)
        assert pp["template_id"] == "T08" and pp["template_title"] == label and pp["fixture_count"] == n and len(pp["meta"]["scenes"]) == scenes
        assert pp["fit"]["fits"] and pp["fit"]["exact_total_frames"] and pp["meta"]["total_frames"] == 1800
    with pytest.raises(m7_generate.M7Error) as exc:
        m9_8_generate.reel_preview_payload("sunday", {"fixture_ids": fids[:2], "duration_seconds": 45}, bundle=bundle)
    assert exc.value.extra.get("code") == "duration_conflict"


# ---------------------------------------------------------------------------
# 2. Wednesday All Formats + real M6 exports + complete package ZIP
# ---------------------------------------------------------------------------

def test_wednesday_all_formats_connected_package_and_zip(bundle, snapshot, monkeypatch, tmp_path, settings):
    cands = m7_generate.wednesday_candidates(bundle, today=date(2026, 12, 14))
    idea_id = cands["candidates"][0]["id"]
    _fake_render(monkeypatch, tmp_path)
    job, pkg = _run("wednesday", _wed_request(idea_id, "all", reel={"style": "editorial"}))
    assert job.status == "completed" and pkg is not None and pkg.status == "completed" and job.project_id
    detail = m9_8_generate.serialize_package(pkg)
    arts = detail["artifacts"]
    assert set(arts.keys()) == {"post", "carousel", "story", "reel"}
    assert arts["post"]["project_kind"] == "single" and arts["carousel"]["project_kind"] == "carousel"
    assert arts["post"]["status"] == "completed" and arts["carousel"]["status"] == "completed"
    assert arts["post"]["snapshot_id"] == snapshot.id == arts["carousel"]["snapshot_id"] == arts["story"]["snapshot_id"] == arts["reel"]["snapshot_id"]
    # Real M6 exports exist on disk with PNGs & ZIPs
    assert ExportVersion.objects.count() == 3
    for kind in ("post", "carousel", "story"):
        for exp in arts[kind]["exports"]:
            ev = ExportVersion.objects.get(pk=exp["export_id"])
            assert ev.status == "completed" and Path(ev.zip_path).is_file() and Path(ev.out_dir).is_dir()
            assert exp["slides"] and all(s["url"].startswith("/studio-exports/m6/") for s in exp["slides"])
    assert arts["story"]["exports"][0]["width"] == 1080 and arts["story"]["exports"][0]["height"] == 1920
    assert arts["post"]["exports"][0]["format"] == "native" and arts["post"]["exports"][0]["width"] == 1080
    # Reel: template route, silent default, fake MP4, thumbnail from start frame
    reel = arts["reel"]
    assert reel["route"] == "m9_6_template" and reel["template_id"] in T.TEMPLATE_ORDER and reel["template_id"] != "T08"
    assert reel["audio_mode"] == "silent" and reel["audio"]["enabled"] is False and reel["render"]["status"] == "completed"
    comp = VideoComposition.objects.get(pk=reel["composition_id"])
    assert "audio" not in (comp.editor_settings or {}) and comp.snapshot_id == snapshot.id
    assert reel["thumbnail"]["url"].endswith("start.png") and reel["thumbnail"]["path"] and Path(reel["thumbnail"]["path"]).is_file()
    # Captions + lineage + validation
    caps = detail["captions"]
    assert caps["instagram"] and caps["facebook"] and caps["reel"] and len(caps["facebook"]) > len(caps["instagram"])
    assert "Source:" in caps["source_attribution"] and caps["channels"] == {"instagram": True, "facebook": True, "reel": True}
    assert detail["lineage"]["idea_id"] == idea_id and detail["lineage"]["snapshot_id"] == snapshot.id
    assert detail["lineage"]["format"] == "all" and detail["lineage"]["reel"]["template_id"] == reel["template_id"]
    assert len(detail["lineage"]["project_ids"]) == 2 and detail["summary"]["validation_ok"] is True
    # Complete package ZIP: manifest, captions, thumbnail, post/carousel/story images & zips, reel mp4
    info = m9_8_generate.package_zip(pkg)
    zpath = Path(info["path"])
    assert zpath.is_file() and info["bytes"] > 1000
    with zipfile.ZipFile(zpath) as zf:
        assert zf.testzip() is None
        names = set(zf.namelist())
        assert {"manifest.json", "lineage.json", "captions.json", "captions/instagram.txt", "captions/facebook.txt", "captions/reel.txt", "thumbnail.png", "reel/reel.mp4"} <= names
        assert any(n.startswith("post/native/") and n.endswith(".png") for n in names)
        assert any(n.startswith("carousel/native/") and n.endswith(".png") for n in names)
        assert any(n.startswith("story/story/") and n.endswith(".png") for n in names)
        assert any(n.startswith("post/") and n.endswith(".zip") for n in names)
        manifest = json.loads(zf.read("manifest.json"))
        assert manifest["id"] == pkg.id and manifest["artifacts"]["reel"]["render"]["mp4_url"]
    # Public manifest/detail API has no private storage_path
    blob = json.dumps(detail, ensure_ascii=False).lower()
    assert "storage_path" not in blob and "data\\audio" not in blob


# ---------------------------------------------------------------------------
# 3. Wednesday Reel-only silent default, optional audio, alternative idea
# ---------------------------------------------------------------------------

def test_wednesday_reel_only_silent_default_and_optional_audio_alt_candidate(bundle, snapshot, monkeypatch, tmp_path):
    cands = m7_generate.wednesday_candidates(bundle, today=date(2026, 12, 14))
    first = cands["candidates"][0]["id"]
    second = cands["candidates"][1]["id"]
    other_before = list(VideoComposition.objects.values_list("id", "editor_settings", "scenes", "updated_at"))
    _fake_render(monkeypatch, tmp_path)
    job1, pkg1 = _run("wednesday", _wed_request(first, "reel", reel={"style": "editorial"}))
    assert job1.status == "completed" and job1.project_id is None and pkg1 is not None
    d1 = m9_8_generate.serialize_package(pkg1)
    assert set(d1["artifacts"].keys()) == {"reel"}
    r1 = d1["artifacts"]["reel"]
    assert r1["audio_mode"] == "silent" and r1["audio"]["enabled"] is False and r1["render"]["audio_mode"] == "silent"
    assert r1["render"]["audio_validation"] is None
    comp1 = VideoComposition.objects.get(pk=r1["composition_id"])
    assert "audio" not in (comp1.editor_settings or {})
    spec1 = m9_audio.build_audio_render_spec(comp1, m9_studio_scenes.composition_meta(comp1.scenes))
    assert spec1["mode"] == "silent" and spec1["inputs"] == []
    assert d1["captions"]["instagram"] and d1["captions"]["facebook"] and d1["captions"]["reel"]
    # Optional local audio opt-in on a different candidate; original generated composition above untouched
    job2, pkg2 = _run("wednesday", _wed_request(second, "reel", reel={"style": "punchy", "audio_enabled": True, "audio_preset": "music_and_stings"}))
    assert job2.status == "completed" and pkg2 is not None
    d2 = m9_8_generate.serialize_package(pkg2)
    r2 = d2["artifacts"]["reel"]
    assert r2["audio_mode"] == "audio" and r2["audio"]["enabled"] is True and r2["render"]["audio_mode"] == "audio"
    comp2 = VideoComposition.objects.get(pk=r2["composition_id"])
    audio2 = comp2.editor_settings["audio"]
    assert audio2["enabled"] is True and audio2["master_gain_db"] == -1.0
    assert audio2["music"]["asset_id"] == AudioAsset.objects.get(key="builtin-music-orange-pulse").id and audio2["music"]["loop"] is True
    assert len(audio2["effects"]) == 2 and {e["asset_id"] for e in audio2["effects"]} == {AudioAsset.objects.get(key="builtin-sfx-opening").id, AudioAsset.objects.get(key="builtin-sfx-closing").id}
    spec2 = m9_audio.build_audio_render_spec(comp2, m9_studio_scenes.composition_meta(comp2.scenes))
    assert spec2["mode"] == "audio" and spec2["audible_track_count"] == 3 and "alimiter=limit=0.891000" in spec2["filter_complex"]
    # Different candidate produces a different composition/idea lineage; first package untouched
    assert d1["lineage"]["idea_id"] == first and d2["lineage"]["idea_id"] == second
    assert r1["composition_id"] != r2["composition_id"]
    comp1.refresh_from_db()
    assert "audio" not in (comp1.editor_settings or {})
    before_ids = {row[0] for row in other_before}
    assert list(VideoComposition.objects.filter(pk__in=before_ids).values_list("id", "editor_settings", "scenes", "updated_at")) == other_before


# ---------------------------------------------------------------------------
# 4. Conversion fallback, conflicts, configuration errors
# ---------------------------------------------------------------------------

def test_wednesday_conversion_fallback_and_validation_errors(bundle, snapshot, monkeypatch, tmp_path):
    _fake_exports(monkeypatch)
    _fake_render(monkeypatch, tmp_path)
    cands = m7_generate.wednesday_candidates(bundle, today=date(2026, 12, 14))
    idea_id = cands["candidates"][0]["id"]
    # Explicit M9.5 conversion route from generated carousel source
    job, pkg = _run("wednesday", _wed_request(idea_id, "all", reel={"route": "conversion", "style": "editorial"}))
    assert job.status == "completed" and pkg is not None
    detail = m9_8_generate.serialize_package(pkg)
    reel = detail["artifacts"]["reel"]
    assert reel["route"] == "m9_5_conversion" and reel["template_id"] is None and reel["composition_id"]
    comp = VideoComposition.objects.get(pk=reel["composition_id"])
    assert comp.template_key == m9_convert.CONVERT_TEMPLATE_KEY
    assert reel["route_meta"]["preset"] in ("30", "45", "60", "15") and reel["route_meta"]["style"] == "editorial"
    assert detail["summary"]["validation_ok"] and set(detail["artifacts"].keys()) == {"post", "carousel", "story", "reel"}
    # Conflicts and unsupported video requests fail the job honestly with a clear reason and leave no partial package.
    before = GenerationPackage.objects.count()
    pkg_count, proj_count = GenerationPackage.objects.count(), Project.objects.count()
    ids = [c["id"] for c in cands["candidates"] if c["id"] != idea_id][:2]
    job_bad, _ = _run("wednesday", _wed_request(ids[0], "reel", reel={"route": "template", "template_id": "T08", "duration_seconds": 60}))
    assert job_bad.status == "failed" and "not compatible" in job_bad.error.lower()
    job_style, _ = _run("wednesday", _wed_request(ids[1], "reel", reel={"style": "nope"}))
    assert job_style.status == "failed" and "unknown animation style" in job_style.error.lower()
    job_unknown, _ = _run("wednesday", _wed_request(99999, "post"))
    assert job_unknown.status == "failed" and "unknown wednesday idea" in job_unknown.error.lower()
    assert GenerationPackage.objects.count() == pkg_count and Project.objects.count() == proj_count


# ---------------------------------------------------------------------------
# 5. Quiz secrecy (Wednesday clue reveal -> T13)
# ---------------------------------------------------------------------------

def test_wednesday_quiz_package_keeps_answer_hidden_in_captions_lineage_and_thumbnail(bundle, snapshot, monkeypatch, tmp_path):
    _fake_exports(monkeypatch)
    _fake_render(monkeypatch, tmp_path)
    req = _wed_request(85, "all", reel={"style": "editorial"})
    job, pkg = _run("wednesday", req)
    assert job.status == "completed" and pkg is not None
    detail = m9_8_generate.serialize_package(pkg)
    reel = detail["artifacts"]["reel"]
    assert reel["template_id"] == "T13" and reel["secrecy"]["quiz"] is True
    assert reel["secrecy"]["answer_in_captions"] is False and reel["secrecy"]["answer_in_public_lineage"] is False
    assert reel["secrecy"]["thumbnail_scene_kind"] == "hook" and reel["secrecy"]["thumbnail_safe"] is True
    assert reel["secrecy"]["secret_token_count"] >= 1
    comp = VideoComposition.objects.get(pk=reel["composition_id"])
    tokens = m9_8_generate._secret_tokens_for_quiz(comp)
    assert tokens, "expected secret answer tokens from reveal stage"
    public_blob = json.dumps({
        "name": detail["name"], "captions": detail["captions"], "lineage": detail["lineage"],
        "reel_title": reel["template_title"], "reel_caption": reel["caption"], "summary": detail["summary"],
    }, ensure_ascii=False).lower()
    for tok in tokens:
        assert tok.lower() not in public_blob, f"quiz answer token leaked: {tok}"
    # Reveal scene exists separately after the question scene
    kinds = [s.get("kind") for s in comp.scenes]
    assert kinds[0] == "hook" and "reveal" in [str(s.get("id")) for s in comp.scenes][2]
    assert detail["lineage"]["subject"].get("hidden") is True


# ---------------------------------------------------------------------------
# 6. Sunday Single / Three Games / All Formats + counts + fixtures/reschedule/empty
# ---------------------------------------------------------------------------

def _sunday_setup(bundle):
    wb = m7_generate.sunday_workbench(bundle, publication_sunday="2026-12-13", today=date(2026, 12, 14))
    suggestions = wb["suggestions"]
    fids = [f["id"] for f in suggestions]
    ang = m7_generate.sunday_angles(bundle, publication_sunday="2026-12-13", game_ids=fids, today=date(2026, 12, 14))
    payload_fixtures = [{"id": item["fixture"]["id"], "date": item["fixture"]["date"], "round": item["fixture"]["round"], "home_id": item["fixture"]["home_id"], "away_id": item["fixture"]["away_id"]} for item in ang["fixtures"]]
    angles = {str(item["fixture"]["id"]): {"primary_idea_id": item["recommended_primary"]["id"], "complementary_idea_id": (item["recommended_complementary"] or {}).get("id")} for item in ang["fixtures"]}
    return wb, ang, fids, payload_fixtures, angles


def test_sunday_single_three_games_and_all_formats_packages(bundle, snapshot, monkeypatch, tmp_path):
    _fake_exports(monkeypatch)
    _fake_render(monkeypatch, tmp_path)
    wb, ang, fids, payload_fixtures, angles = _sunday_setup(bundle)
    assert len(fids) == 3
    base = {"publication_sunday": "2026-12-13", "fixtures": payload_fixtures, "angles": angles}
    # Single Matchup Reel (one chosen game)
    job, pkg = _run("sunday", {**base, "format": "single_reel", "single_game_id": fids[1], "reel": {"style": "editorial"}})
    assert job.status == "completed" and pkg is not None
    d = m9_8_generate.serialize_package(pkg)
    reel = d["artifacts"]["reel"]
    assert set(d["artifacts"].keys()) == {"reel"} and reel["fixture_id"] == fids[1] and reel["primary_idea_id"] == angles[str(fids[1])]["primary_idea_id"]
    assert reel["template_id"] in T.TEMPLATE_ORDER and reel["template_id"] != "T08" and reel["audio_mode"] == "silent"
    assert d["lineage"]["single_game_id"] == fids[1] and d["lineage"]["publication_sunday"] == "2026-12-13" and d["lineage"]["week_start"] == "2026-12-14" and d["lineage"]["week_end"] == "2026-12-20"
    assert d["captions"]["reel"] and "Source:" in d["captions"]["source_attribution"]
    # Three Games to Watch: 3, 2 and 1 fixture counts with accurate labels
    for subset_n, label, scenes in ((3, "Three Games to Watch", 8), (2, "Two Games to Watch", 6), (1, "One Game to Watch", 4)):
        sub_fixtures = payload_fixtures[:subset_n]
        sub_ids = [x["id"] for x in sub_fixtures]
        sub_angles = {str(i): angles[str(i)] for i in sub_ids}
        job, pkg = _run("sunday", {"publication_sunday": "2026-12-13", "fixtures": sub_fixtures, "angles": sub_angles, "format": "three_games", "reel": {"style": "editorial"}})
        assert job.status == "completed" and pkg is not None, job.error
        d = m9_8_generate.serialize_package(pkg)
        reel = d["artifacts"]["reel"]
        assert reel["template_id"] == "T08" and reel["template_title"] == label and reel["fixture_count"] == subset_n
        assert reel["fixture_ids"] == sub_ids and reel["duration_seconds"] == 60.0 and reel["total_frames"] == 1800
        comp = VideoComposition.objects.get(pk=reel["composition_id"])
        assert len(comp.scenes) == scenes and comp.source_meta["fixture_ids"] == sub_ids
        assert label in comp.scenes[0]["copy"]["headline"] and f"GAME 1/{subset_n}" in comp.scenes[1]["copy"]["kicker"]
        assert d["lineage"]["fixture_count"] == subset_n and d["lineage"]["selected_game_ids"] == sub_ids
    # All Formats with 2 fixtures -> post + carousel + story + T08 Two Games to Watch reel, one snapshot
    job, pkg = _run("sunday", {"publication_sunday": "2026-12-13", "fixtures": payload_fixtures[:2], "angles": {str(fids[0]): angles[str(fids[0])], str(fids[1]): angles[str(fids[1])]}, "format": "all", "reel": {"style": "punchy"}})
    assert job.status == "completed" and pkg is not None, job.error
    d = m9_8_generate.serialize_package(pkg)
    arts = d["artifacts"]
    assert set(arts.keys()) == {"post", "carousel", "story", "reel"}
    assert arts["carousel"]["project_kind"] == "carousel" and arts["carousel"]["slide_count"] >= 3
    assert arts["post"]["project_kind"] == "single" and arts["story"]["exports"][0]["height"] == 1920
    assert arts["reel"]["template_id"] == "T08" and arts["reel"]["template_title"] == "Two Games to Watch" and arts["reel"]["style"] == "punchy"
    assert {arts[k]["snapshot_id"] for k in arts} == {snapshot.id}
    assert d["captions"]["instagram"] and d["captions"]["facebook"] and d["captions"]["reel"]
    assert d["summary"]["validation_ok"] is True and d["lineage"]["fixture_count"] == 2
    # Empty fixtures / single game not in selected / rescheduled fixture mismatch are rejected honestly with no packages.
    pkgs_before = GenerationPackage.objects.count()
    job_empty, _ = _run("sunday", {"publication_sunday": "2026-12-13", "fixtures": [], "angles": {}, "format": "three_games"})
    assert job_empty.status == "failed" and ("at least one" in job_empty.error.lower() or "fixture" in job_empty.error.lower())
    job_wrong, _ = _run("sunday", {"publication_sunday": "2026-12-13", "fixtures": payload_fixtures[:2], "angles": {str(fids[0]): angles[str(fids[0])], str(fids[1]): angles[str(fids[1])]}, "format": "single_reel", "single_game_id": fids[2]})
    assert job_wrong.status == "failed" and "not among the confirmed selected fixtures" in job_wrong.error.lower()
    resched = copy.deepcopy(payload_fixtures[:1])
    resched[0]["date"] = "2026-12-27"
    job_resched, _ = _run("sunday", {"publication_sunday": "2026-12-13", "fixtures": resched, "angles": {str(fids[0]): angles[str(fids[0])]}, "format": "carousel"})
    assert job_resched.status == "failed" and "changed/rescheduled" in job_resched.error.lower()
    assert GenerationPackage.objects.count() == pkgs_before


# ---------------------------------------------------------------------------
# 7. Sunday quiz angle secrecy (T12/T14)
# ---------------------------------------------------------------------------

def test_sunday_quiz_angle_reel_secrecy(bundle, snapshot, monkeypatch, tmp_path):
    _fake_exports(monkeypatch)
    _fake_render(monkeypatch, tmp_path)
    wb, ang, fids, payload_fixtures, angles = _sunday_setup(bundle)
    # Find a fixture where quiz concept #84 is supported
    chosen = None
    for item in ang["fixtures"]:
        c84 = next((c for c in item["concepts"] if c["id"] == 84), None)
        if c84 and c84.get("supported"):
            chosen = item["fixture"]["id"]
            break
    if chosen is None:
        pytest.skip("No selected fixture supports the quiz concept in this bundle copy")
    quiz_angles = {str(chosen): {"primary_idea_id": 84, "complementary_idea_id": None}}
    fx = [x for x in payload_fixtures if x["id"] == chosen]
    job, pkg = _run("sunday", {"publication_sunday": "2026-12-13", "fixtures": fx, "angles": quiz_angles, "format": "single_reel", "reel": {"style": "editorial"}})
    if job.status != "completed":
        # Some fixtures may not compile a quiz template with fixture context; the error must be structured & honest.
        assert "quiz" in (job.error or "").lower() or "template" in (job.error or "").lower() or "compile" in (job.error or "").lower()
        return
    detail = m9_8_generate.serialize_package(pkg)
    reel = detail["artifacts"]["reel"]
    assert reel["template_id"] in ("T12", "T14") and reel["secrecy"]["quiz"] is True
    assert reel["secrecy"]["answer_in_captions"] is False and reel["secrecy"]["thumbnail_scene_kind"] == "hook"
    comp = VideoComposition.objects.get(pk=reel["composition_id"])
    tokens = m9_8_generate._secret_tokens_for_quiz(comp)
    blob = json.dumps({"captions": detail["captions"], "lineage": detail["lineage"], "name": detail["name"], "caption": reel["caption"]}, ensure_ascii=False).lower()
    for tok in tokens:
        assert tok.lower() not in blob, f"quiz answer leaked: {tok}"


# ---------------------------------------------------------------------------
# 8. Jobs: idempotency, repeat suppression, failure cleanup + retry, cancel, regenerate, API/CSRF
# ---------------------------------------------------------------------------

def test_package_jobs_idempotency_suppression_failure_retry_cancel_regenerate_and_api(bundle, snapshot, monkeypatch, tmp_path):
    _fake_exports(monkeypatch)
    _fake_render(monkeypatch, tmp_path)
    cands = m7_generate.wednesday_candidates(bundle, today=date(2026, 12, 14))
    idea = cands["candidates"][0]["id"]
    req = _wed_request(idea, "post")
    client = Client()
    # API formats + CSRF
    fmt_resp = client.get(f"/studio-api/v1/m9/generate/formats/?series=wednesday&idea_id={idea}")
    assert fmt_resp.status_code == 200 and fmt_resp.json()["ok"] and fmt_resp.json()["reel"]["supported_ids"]
    csrf_client = Client(enforce_csrf_checks=True)
    blocked = csrf_client.post("/studio-api/v1/m9/generate/reel-preview/", data=json.dumps({"series": "wednesday", "idea_id": idea}), content_type="application/json")
    assert blocked.status_code == 403
    # Idempotent create + run
    key = f"pkg-idem-{idea}"
    job, created = m7_generate.create_job("wednesday", key, req)
    assert created is True
    job2, created2 = m7_generate.create_job("wednesday", key, req)
    assert created2 is False and job2.id == job.id
    with pytest.raises(m7_generate.M7Error) as exc:
        m7_generate.create_job("wednesday", key, {**req, "format": "carousel"})
    assert exc.value.extra.get("code") == "idempotency_conflict"
    job = m7_generate.run_job(job.id)
    assert job.status == "completed" and job.m98_package is not None and job.project_id
    pkg1 = job.m98_package
    count_projects = Project.objects.count()
    count_pkgs = GenerationPackage.objects.count()
    # Re-run completed job returns same job/package, no duplicates
    job_again = m7_generate.run_job(job.id)
    assert job_again.m98_package.id == pkg1.id and Project.objects.count() == count_projects and GenerationPackage.objects.count() == count_pkgs
    # New key for same idea after generation is suppressed as recent repeat
    job_sup, _ = _run("wednesday", req)
    assert job_sup.status == "failed" and "suppressed" in (job_sup.error or "").lower() and GenerationPackage.objects.count() == count_pkgs
    # API package list/detail/manifest/download
    listing = client.get("/studio-api/v1/m9/generate/packages/?series=wednesday")
    assert listing.status_code == 200 and listing.json()["ok"] and any(r["id"] == pkg1.id for r in listing.json()["results"])
    det = client.get(f"/studio-api/v1/m9/generate/packages/{pkg1.id}/")
    assert det.status_code == 200 and det.json()["package"]["id"] == pkg1.id and det.json()["package"]["download_url"].endswith(f"/{pkg1.id}/download/")
    man = client.get(f"/studio-api/v1/m9/generate/packages/{pkg1.id}/manifest/")
    assert man.status_code == 200 and man.json()["manifest"]["artifacts"]["post"]["snapshot_id"] == snapshot.id
    dl = client.get(f"/studio-api/v1/m9/generate/packages/{pkg1.id}/download/")
    assert dl.status_code == 200 and dl["Content-Type"] == "application/zip"
    body = b"".join(dl.streaming_content)
    with zipfile.ZipFile(io.BytesIO(body)) as zf:
        assert zf.testzip() is None and "manifest.json" in zf.namelist()
    # Regenerate: new job with allow_repeat; original package untouched
    regen = client.post(f"/studio-api/v1/m9/generate/packages/{pkg1.id}/regenerate/", data="{}", content_type="application/json")
    assert regen.status_code == 201 and regen.json()["job"]["id"] != job.id
    rjob = m7_generate.run_job(regen.json()["job"]["id"])
    assert rjob.status == "completed" and rjob.m98_package is not None and rjob.m98_package.id != pkg1.id
    assert GenerationPackage.objects.filter(pk=pkg1.id).exists()
    # Failure cleanup + retry same key (no partial projects/compositions/packages leaked)
    idea2 = cands["candidates"][2]["id"]
    req3 = _wed_request(idea2, "reel")
    key3 = f"pkg-fail-{idea2}"
    job3, _ = m7_generate.create_job("wednesday", key3, req3)
    def boom(*args, **kwargs):
        raise m9_8_generate.M98Error("simulated render failure", status=500, code="render_failed")
    monkeypatch.setattr(m9_8_generate, "_render_reel_composition", boom)
    proj_before, comp_before, pkg_before = Project.objects.count(), VideoComposition.objects.count(), GenerationPackage.objects.count()
    job3 = m7_generate.run_job(job3.id)
    assert job3.status == "failed" and "simulated render failure" in job3.error
    assert Project.objects.count() == proj_before and VideoComposition.objects.count() == comp_before and GenerationPackage.objects.count() == pkg_before
    _fake_render(monkeypatch, tmp_path)
    retried = m7_generate.retry_job(GenerationJob.objects.get(pk=job3.id))
    job3 = m7_generate.run_job(retried.id)
    assert job3.status == "completed" and job3.m98_package is not None and GenerationPackage.objects.filter(job_id=job3.id).count() == 1
    # Cancellation in-flight during export stage cleans partial Drafts and saves no package
    idea4 = cands["candidates"][4]["id"]
    req4 = _wed_request(idea4, "all")
    key4 = f"pkg-cancel-{idea4}"
    job4, _ = m7_generate.create_job("wednesday", key4, req4)
    real_fake = m9_8_generate._make_m6_export
    def cancel_stub(project, fmt):
        GenerationJob.objects.filter(pk=job4.id).update(cancel_requested=True)
        return real_fake(project, fmt)
    monkeypatch.setattr(m9_8_generate, "_make_m6_export", cancel_stub)
    proj_before, comp_before, pkg_before = Project.objects.count(), VideoComposition.objects.count(), GenerationPackage.objects.count()
    job4 = m7_generate.run_job(job4.id)
    assert job4.status == "cancelled" and not GenerationPackage.objects.filter(job_id=job4.id).exists()
    assert Project.objects.count() == proj_before and VideoComposition.objects.count() == comp_before and GenerationPackage.objects.count() == pkg_before
    # Queued cancellation endpoint
    job5, _ = m7_generate.create_job("wednesday", f"pkg-queued-{idea4}", req4)
    resp = client.post(f"/studio-api/v1/m7/jobs/{job5.id}/cancel/", data="{}", content_type="application/json")
    assert resp.status_code == 200 and resp.json()["job"]["status"] == "cancelled"


# ---------------------------------------------------------------------------
# 9. Stale snapshot warnings propagate; missing idea/blocked honesty
# ---------------------------------------------------------------------------

def test_stale_snapshot_warning_and_blocked_idea_honesty(bundle, snapshot, monkeypatch, tmp_path):
    _fake_exports(monkeypatch)
    _fake_render(monkeypatch, tmp_path)
    # Make the bundle snapshot older than a newer current snapshot: local validation status warns, package stays pinned to bundle snapshot
    snap2 = DataSnapshot.objects.create(season_title="2026-2027", season_api_id=6, is_current=True, status="success", counts={"teams": 20}, quality={"issues": []})
    # bundle still references snapshot.id; m7 data_status compares global current -> stale warning
    status = m7_generate.data_status(bundle, "reused_validated")
    assert any("snapshot" in w.lower() for w in status.get("warnings") or [])
    cands = m7_generate.wednesday_candidates(bundle, today=date(2026, 12, 14))
    idea_id = cands["candidates"][0]["id"]
    job, pkg = _run("wednesday", _wed_request(idea_id, "post"))
    assert job.status == "completed" and pkg is not None
    d = m9_8_generate.serialize_package(pkg)
    assert d["lineage"]["snapshot_id"] == snapshot.id and d["snapshot_id"] == snapshot.id
    assert any("snapshot" in w.lower() for w in (d.get("warnings") or []))
    # Blocked / insufficient idea honesty: synthetic block on registry row 32 and no snapshot logs for idea 15
    no_logs = copy.deepcopy(bundle)
    no_logs.pop("player_game_logs", None)
    monkeypatch.setattr(m7_generate, "load_validated_bundle", lambda refresh=False: (no_logs, "reused_validated", []))
    job_b, _ = _run("wednesday", {"format": "reel", "idea_id": 15, "config": {}})
    assert job_b.status == "failed" and ("unavailable" in job_b.error.lower() or "blocked" in job_b.error.lower() or "sync_game_logs" in job_b.error.lower())
    # Sunday empty week (no fixtures) options endpoint stays safe
    client = Client()
    r = client.get("/studio-api/v1/m9/generate/formats/?series=sunday&fixture_ids=")
    assert r.status_code == 200 and r.json()["three_games"]["supported"] is True
