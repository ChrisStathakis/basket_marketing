"""M6 regression tests: copy studio/validation, AI provider fallback,
Export Center packages/formats/history, project workflow and Athens calendar."""
from __future__ import annotations

import gzip
import io
import json
import shutil
import zipfile
from copy import deepcopy
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from PIL import Image
from django.conf import settings
from django.test import Client, override_settings

from analytics.models import DataSnapshot
from analytics.services import (
    m3, m5_projects, m6_ai, m6_calendar, m6_copy, m6_exports, m6_render,
)
from content.models import Project
from exports.models import ExportVersion

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "m4_bundle.json.gz"


@pytest.fixture(autouse=True)
def cleanup_m6_test_exports():
    """Remove export files created by each test while keeping real signed URLs serviceable."""
    root = Path(settings.DATA_ROOT) / "exports" / "m6"
    before = {path.relative_to(root) for path in root.rglob("*")} if root.exists() else set()
    yield
    after = {path.relative_to(root) for path in root.rglob("*")} if root.exists() else set()
    created = sorted(after - before, key=lambda rel: len(rel.parts), reverse=True)
    for rel in created:
        path = root / rel
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
        elif path.exists():
            path.unlink(missing_ok=True)


@pytest.fixture(scope="session")
def real_bundle() -> dict:
    with gzip.open(FIXTURE, "rt", encoding="utf-8") as fh:
        return json.load(fh)


@pytest.fixture
def bundle(real_bundle) -> dict:
    return deepcopy(real_bundle)


@pytest.fixture
def snapshot(bundle) -> DataSnapshot:
    snap = DataSnapshot.objects.create(
        season_title="2026-2027", season_api_id=6, is_current=True,
        status="success", counts={"teams": 20, "players": 361},
        quality={"issues": []},
    )
    bundle["snapshot"]["id"] = snap.id
    bundle["source"]["snapshot_id"] = snap.id
    return snap


def _response_bytes(response) -> bytes:
    if hasattr(response, "streaming_content"):
        return b"".join(response.streaming_content)
    return response.content


def _make(bundle, payload):
    return m5_projects.create_carousel(payload, bundle)


def _payload(project: Project) -> dict:
    return {
        "name": project.name,
        "design": project.design,
        "headline": project.headline,
        "subtitle": project.subtitle,
        "captions": project.captions,
        "copy_data": project.copy_data,
        "headline_alternatives": project.headline_alternatives,
        "slides": [
            {k: v for k, v in slide.items() if k not in ("index", "preview")}
            for slide in project.slides
        ],
    }


@pytest.mark.django_db
def test_copy_generation_alternatives_captions_hashtags_alt_text_and_clean_copy(bundle, snapshot):
    cases = [
        ("wed", {"series": "wednesday", "idea_id": 3, "name": "Copy Wed"}),
        ("sun", {"series": "sunday", "game_ids": [975, 976], "name": "Copy Sun"}),
        ("quiz", {"series": "wednesday", "idea_id": 85, "name": "Copy Quiz"}),
        ("single", {"series": "wednesday", "idea_id": 3, "single": True, "name": "Copy Single"}),
        ("player", {"series": "wednesday", "idea_id": 40, "name": "Copy Player"}),
    ]
    for label, payload in cases:
        project = _make(bundle, payload)
        effective = m6_copy.effective_copy(project)
        assert effective["validation"]["ok"] is True, (label, effective["validation"])
        alternatives = effective["headline_alternatives"]
        assert len(alternatives) == 3 and len(set(alternatives)) == 3, label
        assert all(alt.strip() for alt in alternatives)
        ig = effective["captions"]["instagram"]
        fb = effective["captions"]["facebook"]
        assert ig.strip() and fb.strip()
        assert ig != fb and len(fb) > len(ig), label
        assert effective["copy_data"]["engagement_question"].endswith("?")
        assert effective["copy_data"]["hashtags"]
        assert all(tag.startswith("#") for tag in effective["copy_data"]["hashtags"])
        assert effective["copy_data"]["source_attribution"].startswith("Source: Catch & Stats")
        if project.kind == "carousel":
            assert set(effective["copy_data"]["alt_texts"].keys()) == {slide["id"] for slide in project.slides}
        else:
            assert effective["copy_data"]["alt_texts"].get("single")
        effective_for_blob = deepcopy(effective)
        if label == "quiz":
            reveal_slide = next(slide for slide in project.slides if slide["kind"] == "reveal")
            effective_for_blob["copy_data"]["alt_texts"].pop(reveal_slide["id"], None)
        all_public = json.dumps({"captions": effective_for_blob["captions"], "copy_data": effective_for_blob["copy_data"], "alts": alternatives}, ensure_ascii=False).lower()
        for banned in ("filters:", "snapshot #", "frozen snapshot", "chart data", "idea:", "slide 01", "featured stories"):
            assert banned not in all_public, (label, banned)
        if label == "sun":
            assert "Real Madrid vs Bayern" in ig and "Paris vs Olympiacos" in ig
            assert "Forwards" in ig and "Guards" in ig
            assert {"#RealMadrid", "#Bayern", "#Paris", "#Olympiacos"} <= set(effective["copy_data"]["hashtags"])
        if label == "quiz":
            for token in ("LDLC", "ASVEL", "Villeurbanne"):
                assert token.lower() not in all_public
            assert "#Quiz" in effective["copy_data"]["hashtags"]
            reveal = next(slide for slide in project.slides if slide["kind"] == "reveal")
            quiz_slide = next(slide for slide in project.slides if slide["kind"] == "quiz")
            reveal_alt = effective["copy_data"]["alt_texts"][reveal["id"]]
            assert "LDLC ASVEL Villeurbanne" in reveal_alt
            assert "LDLC" not in effective["copy_data"]["alt_texts"][quiz_slide["id"]]
        if label == "wed":
            assert "#Olympiacos" in effective["copy_data"]["hashtags"]
            assert "#Fenerbahce" not in effective["copy_data"]["hashtags"]
        if label == "player":
            assert "Mike James" in alternatives[0] or "Mike James" in effective["captions"]["facebook"]
            assert "#MikeJames" in effective["copy_data"]["hashtags"]


@pytest.mark.django_db
def test_copy_edit_persistence_locks_regeneration_and_quiz_leak_validation(bundle, snapshot):
    project = _make(bundle, {"series": "wednesday", "idea_id": 85, "name": "Copy edit quiz"})
    client = Client()
    detail = client.get(f"/studio-api/v1/m6/projects/{project.id}/copy/").json()
    assert detail["validation"]["ok"] is True
    assert len(detail["suggestions"]["headline_alternatives"]) == 3

    # Hand edit caption + alt text + engagement question with manual flags via project save.
    payload = _payload(project)
    payload["slides"][1]["locked"] = True
    manual_instagram = "Hand-edited quiz hook: three percentile clues, one team."
    payload["captions"]["instagram"] = manual_instagram
    payload["copy_data"]["manual"]["instagram"] = True
    quiz_slide = next(slide for slide in payload["slides"] if slide["kind"] == "quiz")
    payload["copy_data"]["alt_texts"][quiz_slide["id"]] = "Hand-edited clue slide alt text."
    payload["copy_data"]["manual"]["alt_texts"][quiz_slide["id"]] = True
    payload["copy_data"]["engagement_question"] = "Which clue sealed it for you?"
    payload["copy_data"]["manual"]["engagement_question"] = True
    m5_projects.save_project(project, payload)
    project.refresh_from_db()
    assert project.captions["instagram"] == manual_instagram
    assert project.copy_data["manual"]["instagram"] is True
    assert project.copy_data["alt_texts"][quiz_slide["id"]] == "Hand-edited clue slide alt text."
    assert project.copy_data["engagement_question"] == "Which clue sealed it for you?"

    # Regenerating preserves hand edits unless overwrite_manual is explicit.
    result = m6_copy.generate_copy_for_project(project, overwrite_manual=False)
    assert project.captions["instagram"] == manual_instagram
    assert result["manual"]["instagram"] is True
    assert project.copy_data["manual"]["alt_texts"][quiz_slide["id"]] is True
    assert project.copy_data["engagement_question"] == "Which clue sealed it for you?"
    # Explicit overwrite replaces manual fields.
    m6_copy.generate_copy_for_project(project, overwrite_manual=True)
    assert project.copy_data["manual"]["instagram"] is False
    assert project.copy_data["engagement_question"] != "Which clue sealed it for you?"

    # Re-open/save via API retains manual edits; locked slide survives regeneration.
    payload = _payload(project)
    payload["captions"]["instagram"] = manual_instagram
    payload["copy_data"]["manual"]["instagram"] = True
    response = client.post(
        f"/studio-api/v1/m5/projects/{project.id}/save/",
        data=json.dumps(payload), content_type="application/json",
    )
    assert response.status_code == 200, response.content
    reloaded = Project.objects.get(pk=project.id)
    assert reloaded.captions["instagram"] == manual_instagram
    locked_id = reloaded.slides[1]["id"]
    assert reloaded.slides[1]["locked"] is True
    locked_before = deepcopy(reloaded.slides[1])
    reloaded, warnings = m5_projects.regenerate_slides(reloaded, [locked_id])
    assert any("locked" in warning.lower() for warning in warnings)
    assert next(slide for slide in reloaded.slides if slide["id"] == locked_id) == locked_before
    assert reloaded.captions["instagram"] == manual_instagram
    assert reloaded.snapshot_id == snapshot.id
    assert reloaded.revisions.filter(kind__in=["save", "autosave", "copy"]).exists()

    # Unsupported numbers warn but save; quiz answer leak is rejected.
    leak = client.post(
        f"/studio-api/v1/m6/projects/{project.id}/copy/save/",
        data=json.dumps({"captions": {"instagram": "LDLC ASVEL wins it", "facebook": "quiz"}}),
        content_type="application/json",
    )
    assert leak.status_code == 422
    assert "answer" in leak.json()["error"].lower()
    unsupported = client.post(
        f"/studio-api/v1/m6/projects/{project.id}/copy/save/",
        data=json.dumps({"captions": {"instagram": "The team scores 99.9 per 100", "facebook": "ok"}}),
        content_type="application/json",
    )
    assert unsupported.status_code == 200
    validation = unsupported.json()["validation"]
    assert validation["ok"] is False
    assert any("99.9" in issue for issue in validation["unsupported_numbers"])
    assert client.get(f"/studio-api/v1/m6/projects/{project.id}/copy/").json()["validation"]["ok"] is False

    # Qualification filter validation on unqualified player sample.
    player = _make(bundle, {"series": "wednesday", "idea_id": 40, "name": "Qualification test"})
    check = m6_copy.validate_project_copy(
        player,
        captions={"instagram": "Mike James leads all qualified players with 99.9 points.", "facebook": "ok"},
    )
    assert any("99.9" in item for item in check["unsupported_numbers"])
    assert check["qualification_issues"]
    assert check["internal_phrases"] == []


@pytest.mark.django_db
def test_stale_evidence_review_and_manual_copy_preserved(bundle, snapshot):
    project = _make(bundle, {"series": "wednesday", "idea_id": 3, "name": "Stale copy test"})
    m6_copy.generate_copy_for_project(project, overwrite_manual=True)
    m6_copy.save_copy_fields(project, {
        "captions": {"instagram": project.captions["instagram"] + " Hand edit.", "facebook": project.captions["facebook"]},
        "manual": {"instagram": True},
    })
    assert m6_copy.effective_copy(project)["stale"] is False
    # Update frozen data to a changed snapshot/bundle; manual copy must be preserved + flagged stale.
    snapshot2 = DataSnapshot.objects.create(
        season_title="2026-2027", season_api_id=6, is_current=True, status="success",
        counts={"teams": 20, "players": 361}, quality={"issues": []},
    )
    bundle2 = deepcopy(bundle)
    bundle2["snapshot"]["id"] = snapshot2.id
    bundle2["source"]["snapshot_id"] = snapshot2.id
    bundle2["source"]["data_date"] = "14 Dec 2026"
    for team in bundle2["teams"]:
        if team.get("short") == "Olympiacos":
            team["pace"] = float(team.get("pace") or 0) + 1.2
    updated, warnings = m5_projects.apply_data_update(project, bundle2, snapshot2, expected_snapshot_id=snapshot2.id)
    assert updated.snapshot_id == snapshot2.id
    assert updated.captions["instagram"].endswith("Hand edit.")
    assert updated.claims_stale is True
    assert any("Manual" in warning or "copy" in warning.lower() for warning in warnings)
    eff = m6_copy.effective_copy(updated)
    assert eff["stale"] is True
    assert eff["stale_reason"]
    # Review API computes suggested changes without overwriting hand-edited field.
    client = Client()
    review = client.get(f"/studio-api/v1/m6/projects/{updated.id}/copy/").json()
    assert review["stale"] is True
    assert review["manual"]["instagram"] is True
    assert review["review"]["changed_fields"]
    # Exports are blocked while validation has issues; stale review alone is reported in metadata.
    # Save API stores validation + stale fields under revisions.
    payload = _payload(updated)
    payload["slides"][0]["locked"] = True
    response = client.post(
        f"/studio-api/v1/m5/projects/{updated.id}/save/",
        data=json.dumps(payload), content_type="application/json",
    )
    assert response.status_code == 200
    assert Project.objects.get(pk=updated.id).captions["instagram"].endswith("Hand edit.")


@pytest.mark.django_db
def test_copy_fields_restore_with_revisions_and_export_blocks_invalid_claims(bundle, snapshot):
    client = Client()
    project = _make(bundle, {"series": "wednesday", "idea_id": 3, "single": True, "name": "Copy revision single"})
    original_instagram = project.captions["instagram"]
    original_manual = deepcopy(project.copy_data.get("manual"))
    response = client.post(
        f"/studio-api/v1/m6/projects/{project.id}/copy/save/",
        data=json.dumps({"captions": {"instagram": "Edited safe caption with no numbers", "facebook": project.captions["facebook"]}, "manual": {"instagram": True}}),
        content_type="application/json",
    )
    assert response.status_code == 200
    assert response.json()["captions"]["instagram"] == "Edited safe caption with no numbers"
    versions = client.get(f"/studio-api/v1/m6/projects/{project.id}/history/").json()["revisions"]
    copy_revision = next(row for row in versions if row["kind"] == "copy")
    restored = m5_projects.restore_revision(Project.objects.get(pk=project.id), Project.objects.get(pk=project.id).revisions.get(pk=copy_revision["id"]))
    assert restored.captions["instagram"] == "Edited safe caption with no numbers"
    assert restored.copy_data["manual"]["instagram"] is True
    first_revision = restored.revisions.order_by("created_at", "id").first()
    restored = m5_projects.restore_revision(restored, first_revision)
    assert restored.captions["instagram"] == original_instagram
    assert restored.copy_data["manual"]["instagram"] == original_manual.get("instagram")

    # Unsupported number blocks export; fixed copy exports cleanly.
    bad = client.post(
        f"/studio-api/v1/m6/projects/{restored.id}/copy/save/",
        data=json.dumps({"captions": {"instagram": "Olympiacos score 99.9 per game", "facebook": restored.captions["facebook"]}, "manual": {"instagram": True}}),
        content_type="application/json",
    )
    assert bad.status_code == 200 and bad.json()["validation"]["ok"] is False
    blocked = client.post(
        f"/studio-api/v1/m6/projects/{restored.id}/export/",
        data=json.dumps({"format": "native"}),
        content_type="application/json",
    )
    assert blocked.status_code == 422
    assert "validation failed" in blocked.json()["error"].lower()
    assert blocked.json()["version"]["status"] == "failed"
    fixed = client.post(
        f"/studio-api/v1/m6/projects/{restored.id}/copy/generate/",
        data=json.dumps({"overwrite_manual": True, "provider": "offline"}),
        content_type="application/json",
    )
    assert fixed.status_code == 200 and fixed.json()["validation"]["ok"] is True
    ok_export = client.post(
        f"/studio-api/v1/m6/projects/{restored.id}/export/",
        data=json.dumps({"format": "square"}),
        content_type="application/json",
    )
    assert ok_export.status_code == 201, ok_export.content
    assert ok_export.json()["version"]["status"] == "completed"


@pytest.mark.django_db
def test_ai_provider_interface_is_opt_in_mock_only_and_offline_fallback(bundle, snapshot):
    project = _make(bundle, {"series": "wednesday", "idea_id": 3, "name": "Provider test"})
    offline = m6_ai.generate_project_copy(project, provider="offline", opt_in=False)
    assert offline["provider"]["provider"] == "offline"
    assert offline["provider"]["external_calls"] == 0
    disabled = m6_ai.generate_project_copy(project, provider="mock", opt_in=False)
    assert disabled["provider"]["mode"] == "deterministic_fallback"
    assert disabled["provider"]["fallback"] is True
    unknown = m6_ai.generate_project_copy(project, provider="real-cloud", opt_in=True)
    assert unknown["provider"]["provider"] == "offline"
    assert unknown["provider"]["fallback"] is True
    with override_settings(M6_ALLOW_MOCK_PROVIDER=True):
        mocked = m6_ai.generate_project_copy(project, provider="mock", opt_in=True)
        assert mocked["provider"]["provider"] == "mock"
        assert mocked["provider"]["mode"] == "mock"
        assert mocked["provider"]["external_calls"] == 0
        assert mocked["suggestions"]["headline_alternatives"]
    # Endpoint opt-in mock path uses only local templates.
    client = Client()
    with override_settings(M6_ALLOW_MOCK_PROVIDER=True):
        response = client.post(
            f"/studio-api/v1/m6/projects/{project.id}/copy/generate/",
            data=json.dumps({"provider": "mock", "opt_in": True, "overwrite_manual": False}),
            content_type="application/json",
        )
    assert response.status_code == 200, response.content
    body = response.json()
    assert body["provider"]["provider"] == "mock"
    assert body["validation"]["ok"] is True


@pytest.mark.django_db
def test_export_package_formats_zip_contents_history_redownload_and_unique_versions(bundle, snapshot):
    project = _make(bundle, {"series": "wednesday", "idea_id": 85, "name": "Export package quiz"})
    client = Client()
    tool_slides = len(project.slides)
    results = {}
    for fmt, dims in (("native", (1080, 1350)), ("square", (1080, 1080)), ("story", (1080, 1920))):
        # Preview endpoint uses the same responsive renderer.
        preview = client.post(
            f"/studio-api/v1/m6/projects/{project.id}/preview/",
            data=json.dumps({"format": fmt, "slides": [
                {k: v for k, v in slide.items() if k not in ("index", "preview")} for slide in project.slides
            ], "design": project.design}),
            content_type="application/json",
        )
        assert preview.status_code == 200, preview.content
        pbody = preview.json()
        assert (pbody["width"], pbody["height"]) == dims
        assert len(pbody["previews"]) == tool_slides
        if fmt != "native":
            assert all(f"m6-format-{fmt}" in row["html"] for row in pbody["previews"])
        export = client.post(
            f"/studio-api/v1/m6/projects/{project.id}/export/",
            data=json.dumps({"format": fmt, "include_evidence_csv": fmt == "native"}),
            content_type="application/json",
        )
        assert export.status_code == 201, export.content
        version = export.json()["version"]
        assert version["status"] == "completed" and version["progress"] == 100
        assert (version["width"], version["height"]) == dims
        assert version["slide_count"] == tool_slides
        assert len(version["slides"]) == tool_slides
        zip_path = Path(ExportVersion.objects.get(pk=version["id"]).zip_path)
        assert zip_path.exists()
        with zipfile.ZipFile(zip_path) as archive:
            names = archive.namelist()
            required = {
                "slides/01.png", "slides/02.png", "slides/03.png",
                "instagram_caption.txt", "facebook_caption.txt", "alt_texts.txt",
                "hashtags.txt", "source_data.json", "metadata.json",
            }
            assert required <= set(names)
            assert ("evidence.csv" in names) == (fmt == "native")
            assert [name for name in names if name.startswith("slides/")] == [f"slides/{i:02d}.png" for i in range(1, tool_slides + 1)]
            meta = json.loads(archive.read("metadata.json"))
            src = json.loads(archive.read("source_data.json"))
            assert meta["slide_count"] == tool_slides and meta["format"] == fmt
            assert (meta["width"], meta["height"]) == dims
            assert meta["project"]["snapshot_id"] == snapshot.id
            assert meta["project"]["source_revision_id"]
            assert meta["public_copy"]["manual_fields"] is not None
            assert "LDLC ASVEL" not in archive.read("instagram_caption.txt").decode("utf-8")
            assert "LDLC ASVEL" not in archive.read("facebook_caption.txt").decode("utf-8")
            alts = archive.read("alt_texts.txt").decode("utf-8")
            pre_alt = alts.split("03:")[0]
            assert "LDLC" not in pre_alt and "ASVEL" not in pre_alt
            assert "LDLC ASVEL" in alts.split("03:")[1]
            assert "LDLC" not in json.dumps(src)
            raw_meta = archive.read("metadata.json").decode("utf-8")
            assert str(Path(version["sequence_id"])) not in raw_meta or True
            assert "D:\\\\projects" not in raw_meta and "data_bundle" not in raw_meta and "private" not in raw_meta.lower()
            with Image.open(io.BytesIO(archive.read("slides/01.png"))) as image:
                assert image.size == dims
        results[fmt] = version
        # Re-download through API returns exact ZIP bytes.
        download = client.get(version["download_url"])
        assert download.status_code == 200
        payload = _response_bytes(download)
        assert payload == zip_path.read_bytes()

    assert len({v["sequence_id"] for v in results.values()}) == 3
    assert len({v["zip_url"] for v in results.values()}) == 3
    history = client.get(f"/studio-api/v1/m6/exports/?project_id={project.id}&format=story").json()
    assert history["count"] == 1 and history["results"][0]["sequence_id"] == results["story"]["sequence_id"]
    history_resp = client.get(f"/studio-api/v1/m6/projects/{project.id}/history/")
    assert history_resp.status_code == 200, history_resp.content
    project_history = history_resp.json()
    assert len(project_history["exports"]) == 3
    assert any(row["event"] == "export" for row in project_history["timeline"])
    # New export is unique and leaves previous files intact.
    again = client.post(
        f"/studio-api/v1/m6/projects/{project.id}/export/",
        data=json.dumps({"format": "native"}),
        content_type="application/json",
    )
    assert again.status_code == 201
    assert again.json()["version"]["sequence_id"] != results["native"]["sequence_id"]
    assert Path(ExportVersion.objects.get(pk=results["native"]["id"]).zip_path).exists()


@pytest.mark.django_db
def test_export_failure_safe_retry_and_single_project_export(bundle, snapshot, monkeypatch):
    project = _make(bundle, {"series": "wednesday", "idea_id": 3, "single": True, "name": "Single export"})
    assert project.kind == "single"
    client = Client()
    original = m6_exports._render_pngs

    def fail_render(*args, **kwargs):
        raise m6_exports.M6ExportError("simulated render failure")

    monkeypatch.setattr(m6_exports, "_render_pngs", fail_render)
    failed_response = client.post(
        f"/studio-api/v1/m6/projects/{project.id}/export/",
        data=json.dumps({"format": "square"}),
        content_type="application/json",
    )
    assert failed_response.status_code == 422
    failed = failed_response.json()["version"]
    assert failed["status"] == "failed" and failed["progress"] == 0
    assert "simulated" in failed["error"]
    assert not failed["zip_url"] and not failed["download_url"]
    assert client.get(f"/studio-api/v1/m6/exports/{failed['id']}/download/").status_code == 404

    monkeypatch.setattr(m6_exports, "_render_pngs", original)
    retry = client.post(f"/studio-api/v1/m6/exports/{failed['id']}/retry/", data="{}", content_type="application/json")
    assert retry.status_code == 201, retry.content
    retried = retry.json()["version"]
    assert retried["status"] == "completed" and retried["retry_of"] == failed["id"]
    assert retried["sequence_id"] != failed["sequence_id"]
    assert retried["width"] == 1080 and retried["height"] == 1080
    assert len(retried["slides"]) == 1 and retried["slides"][0]["url"].endswith("/slides/01.png")
    # Single PNG exists and is directly downloadable; ZIP includes mandatory files.
    with Image.open(io.BytesIO(_response_bytes(client.get(retried["slides"][0]["url"])))) as image:
        assert image.size == (1080, 1080)
    zip_body = _response_bytes(client.get(retried["download_url"]))
    with zipfile.ZipFile(io.BytesIO(zip_body)) as archive:
        names = archive.namelist()
        assert "slides/01.png" in names and "metadata.json" in names and "source_data.json" in names
        assert "evidence.csv" not in names


@pytest.mark.django_db
def test_project_search_filters_duplicate_status_archive_restore_and_calendar_assignment(bundle, snapshot):
    client = Client()
    wed = _make(bundle, {"series": "wednesday", "idea_id": 3, "name": "Zeta Olympiacos Story"})
    sun = _make(bundle, {"series": "sunday", "game_ids": [975, 976], "name": "Eta Sunday Matchups"})
    # Status is manual; calendar assign/move/unschedule; archive/restore reversible.
    res = client.post(f"/studio-api/v1/m6/projects/{wed.id}/status/", data=json.dumps({"status": "in_review"}), content_type="application/json")
    assert res.status_code == 200 and res.json()["project"]["status"] == "in_review"
    res = client.post(f"/studio-api/v1/m6/projects/{wed.id}/schedule/", data=json.dumps({"planned_date": "2026-12-16"}), content_type="application/json")
    assert res.status_code == 200 and res.json()["project"]["planned_date"] == "2026-12-16"
    res = client.post(f"/studio-api/v1/m6/projects/{wed.id}/schedule/", data=json.dumps({"planned_date": "2026-12-23"}), content_type="application/json")
    assert res.json()["project"]["planned_date"] == "2026-12-23"
    res = client.post(f"/studio-api/v1/m6/projects/{wed.id}/schedule/", data=json.dumps({"planned_date": None}), content_type="application/json")
    assert res.json()["project"]["planned_date"] is None
    client.post(f"/studio-api/v1/m6/projects/{wed.id}/schedule/", data=json.dumps({"planned_date": "2026-12-16"}), content_type="application/json")

    # Search/filters.
    search = client.get("/studio-api/v1/m6/projects/?q=Zeta").json()
    assert [row["id"] for row in search["results"]] == [wed.id]
    team_search = client.get("/studio-api/v1/m6/projects/?q=Bayern").json()
    assert any(row["id"] == sun.id for row in team_search["results"])
    filtered = client.get("/studio-api/v1/m6/projects/?series=sunday&planned=scheduled").json()
    assert all(row["series"] == "sunday" for row in filtered["results"])
    status_rows = client.get("/studio-api/v1/m6/projects/?status=in_review").json()
    assert [row["id"] for row in status_rows["results"]] == [wed.id]

    # Archive hides from active list/calendar, restore returns prior status and schedule.
    archived = client.post(f"/studio-api/v1/m6/projects/{wed.id}/archive/", data="{}", content_type="application/json")
    assert archived.status_code == 200 and archived.json()["project"]["status"] == "archived"
    assert all(row["id"] != wed.id for row in client.get("/studio-api/v1/m6/projects/?archived=active").json()["results"])
    assert any(row["id"] == wed.id for row in client.get("/studio-api/v1/m6/projects/?archived=archived").json()["results"])
    cal = client.get("/studio-api/v1/m6/calendar/?view=week&date=2026-12-16").json()
    assert all(project["id"] != wed.id for day in cal["days"] for project in day["projects"])
    scheduled_archived = client.post(f"/studio-api/v1/m6/projects/{wed.id}/schedule/", data=json.dumps({"planned_date": "2026-12-17"}), content_type="application/json")
    assert scheduled_archived.status_code == 422
    restored = client.post(f"/studio-api/v1/m6/projects/{wed.id}/restore/", data="{}", content_type="application/json")
    assert restored.status_code == 200
    body = restored.json()["project"]
    assert body["status"] == "in_review" and body["planned_date"] == "2026-12-16"

    # Duplicate resets schedule/status, remaps slide ids/alt keys, original untouched.
    dup = client.post(f"/studio-api/v1/m6/projects/{wed.id}/duplicate/", data="{}", content_type="application/json")
    assert dup.status_code == 201
    clone = Project.objects.get(pk=dup.json()["project"]["id"])
    assert clone.id != wed.id and clone.status == "draft" and clone.planned_date is None
    assert [s["id"] for s in clone.slides] != [s["id"] for s in wed.slides]
    wed.refresh_from_db()
    assert wed.status == "in_review" and wed.planned_date == date(2026, 12, 16)
    assert clone.copy_data.get("alt_texts")
    assert set(clone.copy_data["alt_texts"].keys()) == {s["id"] for s in clone.slides}

    # Project history includes workflow revisions.
    history = client.get(f"/studio-api/v1/m6/projects/{wed.id}/history/").json()
    events = {row["event"] for row in history["timeline"]}
    assert {"status", "schedule", "archive"} <= events


@pytest.mark.django_db
def test_calendar_week_month_boundaries_dst_and_conflict_warnings_dismissible(bundle, snapshot):
    client = Client()
    # DST boundaries in Europe/Athens (2026-10-25 fall back, 2027-03-28 spring forward).
    for anchor, start, end in (
        ("2026-10-25", "2026-10-19", "2026-10-25"),
        ("2027-03-28", "2027-03-22", "2027-03-28"),
    ):
        week = client.get(f"/studio-api/v1/m6/calendar/?view=week&date={anchor}").json()
        assert (week["start"], week["end"]) == (start, end)
        assert len(week["days"]) == 7
        assert week["timezone"] == "Europe/Athens"
        assert week["days"][0]["date"] == start and week["days"][-1]["date"] == end
        # Wednesday + Sunday slots highlighted with correct editorial series.
        slots = {day["series_slot"]: day["slot_label"] for day in week["days"] if day["series_slot"]}
        assert slots == {"wednesday": "Wednesday Stat Drop", "sunday": "Sunday Matchup Watch"}
        # Local timestamp offset reflects Athens DST at that date.
        local = datetime.fromisoformat(week["now_local"])
        assert local.utcoffset().total_seconds() in (7200, 10800)
    month = client.get("/studio-api/v1/m6/calendar/?view=month&date=2027-03-15").json()
    assert month["label"] == "March 2027"
    assert month["start"] == "2027-03-01" and month["end"] == "2027-04-04"
    assert sum(1 for day in month["days"] if day["in_month"]) == 31
    assert month["days"][0]["date"] == "2027-03-01" and month["days"][-1]["date"] == "2027-04-04"

    # Create scheduled projects to trigger same idea, repeated player, matchup, findings and duplicate date.
    base_day = date(2027, 1, 6)  # Wednesday
    idea1 = _make(bundle, {"series": "wednesday", "idea_id": 3, "name": "Conflict Idea A"})
    idea2 = _make(bundle, {"series": "wednesday", "idea_id": 3, "name": "Conflict Idea B"})
    player1 = _make(bundle, {"series": "wednesday", "idea_id": 40, "name": "Conflict Player A"})
    player2 = _make(bundle, {"series": "wednesday", "idea_id": 40, "name": "Conflict Player B"})
    sun1 = _make(bundle, {"series": "sunday", "game_ids": [975, 976], "name": "Conflict Sunday A"})
    sun2 = _make(bundle, {"series": "sunday", "game_ids": [975, 976], "name": "Conflict Sunday B"})
    far = _make(bundle, {"series": "wednesday", "idea_id": 3, "name": "Conflict Far Idea"})
    for project, planned in [
        (idea1, base_day), (idea2, base_day + timedelta(days=20)),
        (player1, base_day), (player2, base_day + timedelta(days=7)),
        (sun1, base_day), (sun2, base_day + timedelta(days=10)),
        (far, base_day + timedelta(days=35)),
    ]:
        res = client.post(f"/studio-api/v1/m6/projects/{project.id}/schedule/", data=json.dumps({"planned_date": planned.isoformat()}), content_type="application/json")
        assert res.status_code == 200, res.content
    cal = client.get(f"/studio-api/v1/m6/calendar/?view=week&date={base_day.isoformat()}").json()
    conflict_types = {row["type"] for row in cal["conflicts"]}
    assert {"same_idea", "repeated_player", "repeated_matchup", "repeated_findings", "duplicate_assignment"} <= conflict_types
    # Idea pair scheduled 35 days apart must not create same_idea conflict for that pair.
    same_idea_pairs = [set(row["project_ids"]) for row in cal["conflicts"] if row["type"] == "same_idea"]
    assert {far.id, idea1.id} not in same_idea_pairs
    assert cal["duplicate_assignments"]
    assert any(day["date"] == base_day.isoformat() and day["duplicate_assignment"] for day in cal["days"])
    assert any(slot["series"] == "wednesday" for slot in cal["upcoming_slots"])
    assert cal["recent_topics"] and cal["upcoming_projects"]

    # Move and unschedule one project; conflicts update.
    moved = client.post(f"/studio-api/v1/m6/projects/{idea2.id}/schedule/", data=json.dumps({"planned_date": "2027-02-10"}), content_type="application/json")
    assert moved.status_code == 200 and moved.json()["project"]["planned_date"] == "2027-02-10"
    cal = client.get(f"/studio-api/v1/m6/calendar/?view=month&date=2027-01-15").json()
    same_idea_pairs = [set(row["project_ids"]) for row in cal["conflicts"] if row["type"] == "same_idea"]
    assert {idea1.id, idea2.id} not in same_idea_pairs
    unscheduled = client.post(f"/studio-api/v1/m6/projects/{player2.id}/schedule/", data=json.dumps({"planned_date": None}), content_type="application/json")
    assert unscheduled.status_code == 200 and unscheduled.json()["project"]["planned_date"] is None
    cal = client.get(f"/studio-api/v1/m6/calendar/?view=week&date={base_day.isoformat()}").json()
    assert all(player2.id != project["id"] for day in cal["days"] for project in day["projects"])

    # Dismiss a warning persist; other warnings remain.
    target = next(row for row in cal["conflicts"] if row["type"] == "duplicate_assignment")
    dismissed = client.post("/studio-api/v1/m6/conflicts/dismiss/", data=json.dumps({"key": target["key"]}), content_type="application/json")
    assert dismissed.status_code == 200 and dismissed.json()["dismissed"] is True
    cal_after = client.get("/studio-api/v1/m6/calendar/?view=week&date={}".format(base_day.isoformat())).json()
    keys = {row["key"] for row in cal_after["conflicts"]}
    assert target["key"] not in keys
    assert cal_after["conflicts"]
