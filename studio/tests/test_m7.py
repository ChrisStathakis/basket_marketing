"""M7 regression tests: on-demand Wednesday/Sunday generation, candidate ranking,
repeat suppression, job idempotency/cancel/retry, validation and M6 integration.

All edge fixtures are synthetic copies inside tests; public validation projects
(94-98 M6, M7 gallery projects) are never mutated by these tests.
"""
from __future__ import annotations

import gzip
import io
import json
import shutil
import zipfile
from copy import deepcopy
from datetime import date, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from django.conf import settings
from django.test import Client

from analytics import m4_api
from analytics.models import DataSnapshot
from analytics.services import (
    m4_discovery, m4_ideas, m5_projects, m6_copy, m7_generate,
)
from content.models import ContentIdea, GenerationJob, IdeaActivity, Project

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "m4_bundle.json.gz"
TZ = ZoneInfo("Europe/Athens")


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


@pytest.fixture(autouse=True)
def clean_m7_state():
    m7_generate._ANGLE_META_CACHE.clear()
    m6_copy._PUBLIC_CONTEXT_CACHE.clear()
    yield
    m7_generate._ANGLE_META_CACHE.clear()
    m6_copy._PUBLIC_CONTEXT_CACHE.clear()


@pytest.fixture(autouse=True)
def cleanup_m6_export_artifacts():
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


def _create_project(bundle, payload):
    return m5_projects.create_carousel(payload, bundle)


def _mock_bundle_with_current_snapshot(monkeypatch, bundle):
    monkeypatch.setattr(m7_generate.m3, "get_current_bundle", lambda: bundle)
    monkeypatch.setattr(m7_generate, "_today", lambda today=None: today or date(2026, 12, 14))
    return bundle


# ---------------------------------------------------------------------------
# Wednesday
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_wednesday_candidates_evaluate_all_60_exclude_blocked_label_partial_and_preview(bundle, snapshot):
    m4_api._ensure_registry_rows()
    result = m7_generate.wednesday_candidates(bundle, today=date(2026, 12, 14))
    counts = result["counts"]
    assert counts["registered"] == 60
    assert counts["evaluated"] == 60
    assert counts["blocked"] == 0
    assert counts["partial"] == 0
    assert counts["available"] == 60
    assert result["target_date"] == "2026-12-16"
    assert result["data_status"]["external_calls"] == 0
    assert result["data_status"]["offline_fallback"] is False
    assert 1 <= len(result["candidates"]) <= 5
    assert counts["returned"] == len(result["candidates"])
    assert result["blocked"] == []
    assert result["partial"] == []
    for blocked in result["blocked"]:
        assert blocked["reason"]
        assert blocked["id"] not in {c["id"] for c in result["candidates"]}
    subjects = [c["subject"]["key"] for c in result["candidates"]]
    assert len(subjects) == len(set(subjects))
    totals = [c["total"] for c in result["candidates"]]
    assert totals == sorted(totals, reverse=True)
    for candidate in result["candidates"]:
        assert candidate["available"] is True
        assert candidate["preview_html"]
        assert candidate["headline"] and candidate["subtitle"]
        assert candidate["key_figures"]
        assert candidate["sample"]
        assert candidate["filters"]
        assert candidate["source"].get("label")
        assert candidate["source"].get("data_date")
        assert candidate["reason"].startswith("Rank #")
        assert candidate["preview_url"] == "/studio-api/v1/m7/preview/"
        assert set(candidate["weights"]) == set(m4_discovery.WEIGHTS)
        expected = round(sum(candidate["scores"][k] * m4_discovery.WEIGHTS[k] for k in m4_discovery.WEIGHTS), 1)
        assert candidate["total"] == expected
    # A synthetic bundle without cached game logs reports unavailable honestly.
    from copy import deepcopy
    no_logs = deepcopy(bundle)
    no_logs.pop("player_game_logs", None)
    preview = m7_generate.preview_concept(no_logs, 15, {})
    assert preview["available"] is False
    assert "sync_game_logs" in preview["reason"]


@pytest.mark.django_db
def test_wednesday_repeat_suppression_from_calendar_discovery_and_fewer_than_five(bundle, snapshot, monkeypatch):
    m4_api._ensure_registry_rows()
    # Planned project within four weeks suppresses its idea and primary subject.
    _create_project(bundle, {"series": "wednesday", "idea_id": 3, "name": "Scheduled repeat"})
    scheduled = Project.objects.get(name="Scheduled repeat")
    scheduled.planned_date = date(2026, 12, 16)
    scheduled.save(update_fields=["planned_date"])
    # A far-future planned project must not suppress.
    far = _create_project(bundle, {"series": "wednesday", "idea_id": 11, "name": "Far future repeat"})
    far.planned_date = date(2027, 3, 3)
    far.save(update_fields=["planned_date"])
    # Discovery activity suppression.
    idea = ContentIdea.objects.get(permanent_id=12)
    IdeaActivity.objects.create(idea=idea, kind="dismiss")
    result = m7_generate.wednesday_candidates(bundle, today=date(2026, 12, 14))
    suppressed_ids = {row["id"] for row in result["suppressed"]}
    assert 3 in suppressed_ids
    assert 12 in suppressed_ids
    reason_by_id = {row["id"]: row["suppression_reason"] for row in result["suppressed"]}
    assert "project #" in reason_by_id[3]
    assert "Discovery history" in reason_by_id[12] or "suppresses" in reason_by_id[12]
    assert 11 not in suppressed_ids
    # Subject suppression removes Olympiacos ideas from candidates.
    subjects = {c["subject"]["key"] for c in result["candidates"]}
    assert "team:olympiacos" not in subjects
    assert all(c["id"] not in suppressed_ids for c in result["candidates"])
    # Synthetic edge: fewer than five available rows returns fewer honestly.
    all_rows = m4_ideas.matrix_rows(bundle)
    chosen = [next(row for row in all_rows if row["id"] == i) for i in (82, 45, 11)]
    blocked = {
        **next(row for row in all_rows if row["id"] == 15),
        "available": False,
        "status": "blocked_missing_ingestion",
        "reason": "Synthetic blocked row without cached logs.",
    }
    monkeypatch.setattr(m7_generate.m4_ideas, "matrix_rows", lambda _bundle: chosen + [blocked])
    small = m7_generate.wednesday_candidates(bundle, today=date(2026, 12, 14))
    assert small["counts"]["registered"] == 60
    assert small["counts"]["evaluated"] == 4
    assert small["counts"]["blocked"] == 1
    assert small["counts"]["returned"] == len(small["candidates"]) == 3
    assert len(small["candidates"]) < 5


@pytest.mark.django_db
def test_wednesday_drafts_different_subjects_alternate_selection_copy_and_save(bundle, snapshot, monkeypatch):
    m4_api._ensure_registry_rows()
    _mock_bundle_with_current_snapshot(monkeypatch, bundle)
    candidates_result = m7_generate.wednesday_candidates(bundle, today=date(2026, 12, 14))
    assert len(candidates_result["candidates"]) >= 2
    first, second = candidates_result["candidates"][0], candidates_result["candidates"][1]
    assert first["subject"]["key"] != second["subject"]["key"]
    projects = {}
    for index, candidate in enumerate((first, second), start=1):
        request = {
            "idea_id": candidate["id"],
            "single": index == 2,
            "config": candidate["config"],
            "target_date": candidates_result["target_date"],
        }
        job, created = m7_generate.create_job("wednesday", f"different-subjects-{index}", request)
        assert created is True
        job = m7_generate.run_job(job.id)
        assert job.status == "completed", job.error
        project = Project.objects.get(pk=job.project_id)
        projects[index] = project
        assert project.status == "draft"
        assert project.series == "wednesday"
        assert project.planned_date is None
        assert project.snapshot_id == snapshot.id
        validation = job.result["validation"]
        assert validation["ok"] is True
        assert validation["quiz_hidden"] is True
        assert validation["source_attribution"].startswith("Source: Catch & Stats")
        assert validation["captions"]["distinct"] is True
        assert validation["captions"]["facebook_chars"] > validation["captions"]["instagram_chars"]
        assert len(project.headline_alternatives) == 3
        assert m6_copy.effective_copy(project)["validation"]["ok"] is True
        assert project.copy_data["alt_texts"]
        if index == 1:
            assert project.kind == "carousel"
            assert project.slides[0]["kind"] == "cover"
            assert "?" in project.headline
            assert any(slide.get("evidence") for slide in project.slides[1:])
        else:
            assert project.kind == "single"
            assert project.copy_data["alt_texts"].get("single")
            assert project.evidence.get("units")
            assert project.evidence.get("sample_text")
        # Save/reopen through API keeps the editable Draft and copy.
        detail = Client().get(f"/studio-api/v1/m5/projects/{project.id}/").json()["project"]
        assert detail["status"] == "draft"
        assert detail["kind"] == project.kind
        assert detail["copy_meta"]["validation"]["ok"] is True
    assert projects[1].headline != projects[2].headline
    assert projects[1].evidence.get("headline") != projects[2].evidence.get("headline")
    # Creating the selected idea again after it was used is suppressed as a recent repeat.
    again = m7_generate.wednesday_candidates(bundle, today=date(2026, 12, 14))
    used_id = first["id"]
    assert used_id in {row["id"] for row in again["suppressed"]}
    request = {"idea_id": used_id, "single": False, "config": first["config"], "target_date": again["target_date"]}
    job, _ = m7_generate.create_job("wednesday", "suppressed-selection", request)
    job = m7_generate.run_job(job.id)
    assert job.status == "failed"
    assert "suppress" in job.error.lower()
    assert job.project_id is None


@pytest.mark.django_db
def test_wednesday_quiz_hidden_until_reveal_and_single_quiz_safe(bundle, snapshot, monkeypatch):
    m4_api._ensure_registry_rows()
    _mock_bundle_with_current_snapshot(monkeypatch, bundle)
    # Quiz clue idea #85 in carousel form.
    request = {"idea_id": 85, "single": False, "config": m4_ideas.default_config(85, bundle), "target_date": "2026-12-16"}
    job, _ = m7_generate.create_job("wednesday", "wed-quiz-carousel", request)
    job = m7_generate.run_job(job.id)
    assert job.status == "completed", job.error
    project = Project.objects.get(pk=job.project_id)
    assert project.status == "draft"
    assert job.result["validation"]["ok"] is True
    assert job.result["validation"]["quiz_hidden"] is True
    assert project.slides[-1]["kind"] == "reveal"
    assert any(slide["kind"] == "quiz" for slide in project.slides)
    pre = " ".join(json.dumps(slide, ensure_ascii=False) for slide in project.slides if slide["kind"] != "reveal").lower()
    for token in ("ldlc", "asvel", "villeurbanne"):
        assert token not in pre
        assert token not in (project.captions.get("instagram") or "").lower()
        assert token not in (project.captions.get("facebook") or "").lower()
    reveal_answer = m6_copy.quiz_answer_plain(project).lower()
    assert "ldlc asvel" in reveal_answer
    reveal_alt = project.copy_data["alt_texts"][project.slides[-1]["id"]]
    assert "ldlc asvel" in reveal_alt.lower()


@pytest.mark.django_db
def test_wednesday_single_quiz_is_question_only_and_safe(bundle, snapshot, monkeypatch):
    m4_api._ensure_registry_rows()
    _mock_bundle_with_current_snapshot(monkeypatch, bundle)
    # Single quiz is question-only and never stores or emits the answer publicly.
    request_single = {"idea_id": 85, "single": True, "config": m4_ideas.default_config(85, bundle), "target_date": "2026-12-16"}
    job_single, _ = m7_generate.create_job("wednesday", "wed-quiz-single", request_single)
    job_single = m7_generate.run_job(job_single.id)
    assert job_single.status == "completed", job_single.error
    single = Project.objects.get(pk=job_single.project_id)
    assert single.kind == "single"
    assert single.status == "draft"
    public_blob = json.dumps({
        "headline": single.headline, "subtitle": single.subtitle, "evidence": single.evidence,
        "captions": single.captions, "copy": single.copy_data,
    }, ensure_ascii=False).lower()
    assert "ldlc" not in public_blob and "asvel" not in public_blob
    assert "villeurbanne" not in public_blob
    assert job_single.result["validation"]["ok"] is True
    assert job_single.result["validation"]["quiz_hidden"] is True


@pytest.mark.django_db
def test_negative_signed_claims_preserve_minus_and_validate(bundle, snapshot, monkeypatch):
    m4_api._ensure_registry_rows()
    _mock_bundle_with_current_snapshot(monkeypatch, bundle)
    request = {"idea_id": 43, "single": False, "config": m4_ideas.default_config(43, bundle), "target_date": "2026-12-16"}
    job, _ = m7_generate.create_job("wednesday", "negative-sign-43", request)
    job = m7_generate.run_job(job.id)
    assert job.status == "completed", job.error
    project = Project.objects.get(pk=job.project_id)
    assert job.result["validation"]["ok"] is True
    alt_blob = " ".join((project.copy_data.get("alt_texts") or {}).values())
    assert "-5.8" in alt_blob
    assert " 5.8 " not in alt_blob


@pytest.mark.django_db
def test_generation_preserves_manual_edits_and_locked_slides_on_regeneration(bundle, snapshot, monkeypatch):
    m4_api._ensure_registry_rows()
    _mock_bundle_with_current_snapshot(monkeypatch, bundle)
    result = m7_generate.wednesday_candidates(bundle, today=date(2026, 12, 14))
    candidate = result["candidates"][0]
    job, _ = m7_generate.create_job("wednesday", "regen-preserve", {
        "idea_id": candidate["id"], "single": False, "config": candidate["config"], "target_date": result["target_date"],
    })
    job = m7_generate.run_job(job.id)
    assert job.status == "completed", job.error
    project = Project.objects.get(pk=job.project_id)
    slides = project.slides
    locked_slide = slides[1]
    locked_before = deepcopy(locked_slide)
    locked_slide["locked"] = True
    manual_caption = "Hand-edited M7 caption with no unsupported numbers."
    m6_copy.save_copy_fields(project, {
        "captions": {"instagram": manual_caption, "facebook": project.captions["facebook"]},
        "manual": {"instagram": True},
    })
    m5_projects.save_project(project, {
        "name": project.name,
        "slides": slides,
        "design": project.design,
        "captions": {"instagram": manual_caption, "facebook": project.captions["facebook"]},
        "copy_data": project.copy_data,
        "headline_alternatives": project.headline_alternatives,
    })
    project.refresh_from_db()
    assert project.status == "draft"
    assert project.captions["instagram"] == manual_caption
    project, warnings = m5_projects.regenerate_slides(project)
    project.refresh_from_db()
    assert any("locked" in warning.lower() for warning in warnings)
    assert project.slides[1]["locked"] is True
    assert project.slides[1]["id"] == locked_before["id"]
    assert project.slides[1]["evidence"]["signature"] == locked_before["evidence"]["signature"]
    assert project.captions["instagram"] == manual_caption
    assert project.copy_data["manual"]["instagram"] is True
    reopened = Project.objects.get(pk=project.id)
    assert reopened.captions["instagram"] == manual_caption
    assert reopened.status == "draft"
    assert reopened.snapshot_id == snapshot.id


# ---------------------------------------------------------------------------
# Jobs
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_jobs_idempotency_progress_failure_retry_and_cancellation(bundle, snapshot, monkeypatch):
    m4_api._ensure_registry_rows()
    _mock_bundle_with_current_snapshot(monkeypatch, bundle)
    result = m7_generate.wednesday_candidates(bundle, today=date(2026, 12, 14))
    candidate = result["candidates"][0]
    request = {
        "idea_id": candidate["id"], "single": True, "config": candidate["config"], "target_date": result["target_date"],
    }
    job, created = m7_generate.create_job("wednesday", "idem-key-1", request)
    assert created is True
    same_job, created_again = m7_generate.create_job("wednesday", "idem-key-1", request)
    assert created_again is False and same_job.id == job.id
    with pytest.raises(m7_generate.M7Error) as conflict:
        m7_generate.create_job("wednesday", "idem-key-1", {**request, "single": False})
    assert conflict.value.status == 409
    # Simulated failure, then retry on the same job/key succeeds once.
    original_build = m7_generate.build_wednesday_draft

    def fail_once(*args, **kwargs):
        raise RuntimeError("simulated M7 builder failure")

    monkeypatch.setattr(m7_generate, "build_wednesday_draft", fail_once)
    failed = m7_generate.run_job(job.id)
    assert failed.status == "failed"
    assert "simulated M7 builder failure" in failed.error
    assert failed.project_id is None
    assert failed.progress > 0
    assert Project.objects.count() == 0
    monkeypatch.setattr(m7_generate, "build_wednesday_draft", original_build)
    retry = m7_generate.retry_job(GenerationJob.objects.get(pk=job.id))
    assert retry.status == "queued" and retry.error == ""
    completed = m7_generate.run_job(job.id)
    assert completed.status == "completed" and completed.progress == 100
    assert completed.project_id is not None
    assert completed.stage == "Draft ready for review"
    project_count = Project.objects.count()
    # Re-running a completed job or reusing its idempotency key returns the same draft.
    again = m7_generate.run_job(job.id)
    assert again.project_id == completed.project_id
    reused, created_reused = m7_generate.create_job("wednesday", "idem-key-1", request)
    assert created_reused is False and reused.project_id == completed.project_id
    assert Project.objects.count() == project_count == 1
    # Queued cancellation creates no draft.
    queued, _ = m7_generate.create_job("wednesday", "cancel-queued", request)
    cancelled = m7_generate.cancel_job(queued)
    assert cancelled.status == "cancelled"
    ran = m7_generate.run_job(queued.id)
    assert ran.status == "cancelled"
    assert Project.objects.count() == project_count
    # In-flight cancellation at the validation checkpoint cleans up the draft.
    other = result["candidates"][1]
    other_request = {
        "idea_id": other["id"], "single": True, "config": other["config"], "target_date": result["target_date"],
    }
    running, _ = m7_generate.create_job("wednesday", "cancel-running", other_request)
    original_validate = m7_generate.validate_generated_project

    def validate_then_cancel(project, *args, **kwargs):
        report = original_validate(project, *args, **kwargs)
        m7_generate.cancel_job(GenerationJob.objects.get(pk=running.id))
        return report

    monkeypatch.setattr(m7_generate, "validate_generated_project", validate_then_cancel)
    cancelled_run = m7_generate.run_job(running.id)
    assert cancelled_run.status == "cancelled"
    assert cancelled_run.project_id is None
    assert Project.objects.count() == project_count
    assert Project.objects.filter(name__contains="M7").count() == 0


# ---------------------------------------------------------------------------
# Sunday workbench / fixtures
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_sunday_workbench_publication_sunday_double_rounds_empty_and_exclusions(bundle, snapshot):
    wb = m7_generate.sunday_workbench(bundle, today=date(2026, 12, 14))
    assert wb["publication_sunday"] == "2026-12-13"
    assert wb["week_start"] == "2026-12-14" and wb["week_end"] == "2026-12-20"
    assert wb["week"]["start_weekday"] == "Monday" and wb["week"]["end_weekday"] == "Sunday"
    assert wb["week"]["is_double_round"] is True
    assert set(wb["week"]["rounds"]) == {"17", "18"}
    assert len(wb["fixtures"]) == 20
    assert len(wb["suggestions"]) == 3
    scores = [row["ranking"]["score"] for row in wb["suggestions"]]
    assert scores == sorted(scores, reverse=True)
    for fixture in wb["fixtures"]:
        assert fixture["time_label"] == "Time TBC"
        assert fixture["date"] and fixture["round"]
        assert fixture["home"]["short"] and fixture["away"]["short"]
        assert fixture["home_id"] != fixture["away_id"]
        assert "ranking_reason" in fixture and "M5 score" in fixture["ranking_reason"]
    assert any(option["empty"] for option in wb["weeks"])
    assert any(option["is_double_round"] for option in wb["weeks"])
    # Explicit publication Sunday maps to the following Monday-Sunday week.
    nxt = m7_generate.sunday_workbench(bundle, publication_sunday="2026-12-20", today=date(2026, 12, 14))
    assert nxt["week_start"] == "2026-12-21" and nxt["week_end"] == "2026-12-27"
    with pytest.raises(m7_generate.M7Error):
        m7_generate.sunday_workbench(bundle, publication_sunday="2026-12-14", today=date(2026, 12, 14))
    empty = m7_generate.sunday_workbench(bundle, publication_sunday="2027-02-14", today=date(2026, 12, 14))
    assert empty["empty"] is True
    assert empty["fixtures"] == [] and empty["suggestions"] == []
    assert empty["week"]["empty"] is True
    # Synthetic edge: played and ambiguous fixtures are excluded with reasons.
    edge = deepcopy(bundle)
    fixtures = {row["id"]: row for row in edge["fixtures"]}
    fixtures[975]["status"] = "played"
    fixtures[976]["home_id"] = None
    fixtures[977]["status"] = "TBD / postponed"
    fixtures[978]["round"] = ""
    result = m7_generate.sunday_workbench(edge, today=date(2026, 12, 14))
    excluded_ids = {row["id"] for row in result["excluded"]}
    assert {975, 976, 977, 978} <= excluded_ids
    reasons = {row["id"]: row["reason"] for row in result["excluded"]}
    assert "played" in reasons[975].lower()
    assert "ambiguous" in reasons[976].lower()
    assert "status" in reasons[977].lower()
    assert "round" in reasons[978].lower()
    assert not ({975, 976, 977, 978} & {row["id"] for row in result["fixtures"]})
    assert not ({975, 976, 977, 978} & {row["id"] for row in result["suggestions"]})
    assert len(result["fixtures"]) == 16
    # One-game week synthetic edge.
    one = deepcopy(bundle)
    keep = next(row for row in one["fixtures"] if row["id"] == 976)
    one["fixtures"] = [keep]
    for week in one.get("weeks") or []:
        week["games"] = [row for row in (week.get("games") or []) if row.get("id") == 976]
    single_week = m7_generate.sunday_workbench(one, today=date(2026, 12, 14))
    assert len(single_week["fixtures"]) == 1
    assert len(single_week["suggestions"]) == 1
    assert single_week["suggestions"][0]["id"] == 976


# ---------------------------------------------------------------------------
# Sunday concepts / angles / draft
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_sunday_angles_evaluate_all_30_choose_complementary_and_allow_alternate_angles(bundle, snapshot, monkeypatch):
    _mock_bundle_with_current_snapshot(monkeypatch, bundle)
    wb = m7_generate.sunday_workbench(bundle, today=date(2026, 12, 14))
    ids = [wb["suggestions"][0]["id"], wb["suggestions"][1]["id"]]
    angles = m7_generate.sunday_angles(bundle, publication_sunday=wb["publication_sunday"], game_ids=ids, today=date(2026, 12, 14))
    assert angles["game_ids"] == ids
    assert len(angles["fixtures"]) == 2
    assert set(angles["weights"]) == set(m4_discovery.WEIGHTS)
    for item in angles["fixtures"]:
        assert item["evaluated_count"] == 30
        assert len(item["concepts"]) == 30
        assert item["supported_count"] <= 30
        assert item["supported_count"] + item["unavailable_count"] == 30
        primary = item["recommended_primary"]
        secondary = item["recommended_complementary"]
        assert primary and primary["supported"] is True
        assert primary["id"] in {c["id"] for c in item["concepts"]}
        assert primary["reason"] and primary["scores"] and primary["total"] > 0
        if secondary:
            assert secondary["id"] != primary["id"]
            assert secondary["supported"] is True
            assert "Complementary" in item["complementary_role"]
            if primary["entity_type"] == "player":
                assert secondary["entity_type"] != "player"
                assert "situational" in item["complementary_role"].lower()
            else:
                assert secondary["entity_type"] == "player"
                assert "player" in item["complementary_role"].lower()
        for concept in item["concepts"]:
            assert concept["id"]
            assert concept["title"]
            if concept["supported"]:
                assert concept["findings"] is not None
                assert concept["sample_text"]
            else:
                assert concept["blocked_reason"]
    # Invalid selection orders/limits are rejected honestly.
    with pytest.raises(m7_generate.M7Error):
        m7_generate.sunday_angles(bundle, publication_sunday=wb["publication_sunday"], game_ids=[], today=date(2026, 12, 14))
    with pytest.raises(m7_generate.M7Error):
        m7_generate.sunday_angles(bundle, publication_sunday=wb["publication_sunday"], game_ids=[ids[0], ids[0]], today=date(2026, 12, 14))
    with pytest.raises(m7_generate.M7Error):
        m7_generate.sunday_angles(bundle, publication_sunday=wb["publication_sunday"], game_ids=ids + [ids[1], 99999], today=date(2026, 12, 14))
    # Alternate angle choice generates a draft using the selected concepts in fixture order.
    _mock_bundle_with_current_snapshot_for_sunday = bundle
    reversed_ids = [ids[1], ids[0]]
    alt_angles = m7_generate.sunday_angles(bundle, publication_sunday=wb["publication_sunday"], game_ids=reversed_ids, today=date(2026, 12, 14))
    alt_choices = {}
    fixtures_payload = []
    for index, item in enumerate(alt_angles["fixtures"]):
        supported = [c for c in item["concepts"] if c["supported"] and c["id"] != item["recommended_primary"]["id"]]
        assert supported
        choice_primary = supported[0]["id"] if index == 0 else item["recommended_primary"]["id"]
        choice_secondary = None if index == 0 else (item["recommended_complementary"]["id"] if item["recommended_complementary"] else None)
        alt_choices[str(item["fixture"]["id"])] = {"primary_idea_id": choice_primary, "complementary_idea_id": choice_secondary}
        fixtures_payload.append({
            "id": item["fixture"]["id"], "date": item["fixture"]["date"], "round": item["fixture"]["round"],
            "home_id": item["fixture"]["home_id"], "away_id": item["fixture"]["away_id"],
        })
    edges = deepcopy(alt_angles)
    assert [row["fixture"]["id"] for row in edges["fixtures"]] == reversed_ids
    request = {"publication_sunday": wb["publication_sunday"], "fixtures": fixtures_payload, "angles": alt_choices}
    job, _ = m7_generate.create_job("sunday", "sunday-alt-angles", request)
    job = m7_generate.run_job(job.id)
    assert job.status == "completed", job.error
    project = Project.objects.get(pk=job.project_id)
    assert project.status == "draft"
    assert project.config["angles"] == alt_choices
    assert [f["id"] for f in project.config["fixtures"]] == reversed_ids
    assert job.result["fixture_order"] if "fixture_order" in job.result else [f["id"] for f in job.result["fixtures"]] == reversed_ids
    assert job.result["validation"]["ok"] is True
    assert job.result["evaluated_concepts_per_fixture"] == {str(gid): 30 for gid in reversed_ids}
    # Invalid alternate angles are rejected and clean up.
    bad_request = {**request, "angles": {str(ids[0]): {"primary_idea_id": 99999}}}
    bad_job, _ = m7_generate.create_job("sunday", "sunday-bad-angle", bad_request)
    bad_job = m7_generate.run_job(bad_job.id)
    assert bad_job.status == "failed"
    assert "unknown sunday concept" in bad_job.error.lower() or "not a confirmed" in bad_job.error.lower()
    same_request = {**request, "angles": {**alt_choices, str(ids[0]): {"primary_idea_id": 20, "complementary_idea_id": 20}}}
    same_job, _ = m7_generate.create_job("sunday", "sunday-same-angle", same_request)
    same_job = m7_generate.run_job(same_job.id)
    assert same_job.status == "failed"
    assert "different" in same_job.error.lower() or "not confirmed" in same_job.error.lower()


@pytest.mark.django_db
def test_sunday_draft_one_game_order_copy_validation_reschedule_and_export(bundle, snapshot, monkeypatch):
    m4_api._ensure_registry_rows()
    _mock_bundle_with_current_snapshot(monkeypatch, bundle)
    wb = m7_generate.sunday_workbench(bundle, today=date(2026, 12, 14))
    fixture_brief = wb["suggestions"][0]
    fixture_payload = [{
        "id": fixture_brief["id"], "date": fixture_brief["date"], "round": fixture_brief["round"],
        "home_id": fixture_brief["home_id"], "away_id": fixture_brief["away_id"],
    }]
    request = {"publication_sunday": wb["publication_sunday"], "fixtures": fixture_payload}
    job, _ = m7_generate.create_job("sunday", "sunday-one-game", request)
    job = m7_generate.run_job(job.id)
    assert job.status == "completed", job.error
    project = Project.objects.get(pk=job.project_id)
    assert project.kind == "carousel" and project.status == "draft"
    assert project.series == "sunday"
    assert project.planned_date is None and project.snapshot_id == snapshot.id
    validation = job.result["validation"]
    assert validation["ok"] is True
    assert validation["captions"]["distinct"] is True
    assert validation["captions"]["facebook_chars"] > validation["captions"]["instagram_chars"]
    assert len(project.headline_alternatives) == 3
    assert project.copy_data["alt_texts"]
    assert project.slides[0]["kind"] == "cover"
    assert project.slides[-1]["kind"] == "closing"
    assert "?" in project.slides[-1]["question"]
    stated = " ".join(json.dumps({
        "headline": slide.get("headline"), "subtitle": slide.get("subtitle"),
        "items": slide.get("items"), "question": slide.get("question"),
    }, ensure_ascii=False) for slide in project.slides)
    assert f"{fixture_brief['home']['short']} vs {fixture_brief['away']['short']}" in stated
    assert fixture_brief["date"] and f"Round {fixture_brief['round']}" in stated
    assert "Time TBC" in stated
    # M6 ZIP export integration for the M7 Sunday Draft.
    client = Client()
    exported = client.post(
        f"/studio-api/v1/m6/projects/{project.id}/export/",
        data=json.dumps({"format": "native", "include_evidence_csv": True}),
        content_type="application/json",
    )
    assert exported.status_code == 201, exported.content
    version = exported.json()["version"]
    assert version["status"] == "completed" and version["slide_count"] == len(project.slides)
    zip_path = Path(job.project.export_versions.first().zip_path)
    with zipfile.ZipFile(zip_path) as archive:
        names = archive.namelist()
        assert "slides/01.png" in names and "metadata.json" in names and "evidence.csv" in names
        meta = json.loads(archive.read("metadata.json"))
        assert meta["project"]["snapshot_id"] == snapshot.id
        source = json.loads(archive.read("source_data.json"))
        assert source["series"] == "sunday"
        caption_text = archive.read("instagram_caption.txt").decode("utf-8")
        assert fixture_brief["home"]["short"] in caption_text and fixture_brief["away"]["short"] in caption_text
    # Synthetic rescheduling fixture change is detected before generation.
    changed_order = {
        "publication_sunday": wb["publication_sunday"],
        "fixtures": [{**fixture_payload[0], "date": "2026-12-16"}],
    }
    changed_job, _ = m7_generate.create_job("sunday", "sunday-rescheduled", changed_order)
    changed_job = m7_generate.run_job(changed_job.id)
    assert changed_job.status == "failed"
    assert "rescheduled" in changed_job.error.lower()
    assert changed_job.project_id is None
    # Played/ambiguous fixture selected is rejected.
    edge = deepcopy(bundle)
    for row in edge["fixtures"]:
        if row["id"] == fixture_brief["id"]:
            row["status"] = "played"
    monkeypatch.setattr(m7_generate.m3, "get_current_bundle", lambda: edge)
    played_request = {"publication_sunday": wb["publication_sunday"], "fixtures": fixture_payload}
    played_job, _ = m7_generate.create_job("sunday", "sunday-played", played_request)
    played_job = m7_generate.run_job(played_job.id)
    assert played_job.status == "failed"
    assert "excluded" in played_job.error.lower() or "not a confirmed" in played_job.error.lower()


@pytest.mark.django_db
def test_sunday_quiz_angle_hides_identities_until_reveal_and_m6_copy_variant(bundle, snapshot, monkeypatch):
    m4_api._ensure_registry_rows()
    _mock_bundle_with_current_snapshot(monkeypatch, bundle)
    wb = m7_generate.sunday_workbench(bundle, today=date(2026, 12, 14))
    fixture_brief = wb["suggestions"][0]
    fixture_payload = [{
        "id": fixture_brief["id"], "date": fixture_brief["date"], "round": fixture_brief["round"],
        "home_id": fixture_brief["home_id"], "away_id": fixture_brief["away_id"],
    }]
    angles = m7_generate.sunday_angles(bundle, publication_sunday=wb["publication_sunday"], game_ids=[fixture_brief["id"]], today=date(2026, 12, 14))
    assert angles["fixtures"][0]["evaluated_count"] == 30
    request = {
        "publication_sunday": wb["publication_sunday"],
        "fixtures": fixture_payload,
        "angles": {str(fixture_brief["id"]): {"primary_idea_id": 84, "complementary_idea_id": None}},
    }
    job, _ = m7_generate.create_job("sunday", "sunday-quiz-angle", request)
    job = m7_generate.run_job(job.id)
    assert job.status == "completed", job.error
    project = Project.objects.get(pk=job.project_id)
    assert [slide["kind"] for slide in project.slides] == ["cover", "quiz", "reveal", "closing"]
    assert job.result["validation"]["ok"] is True
    assert job.result["validation"]["quiz_hidden"] is True
    # Hidden player identities must not appear before the reveal slide or in public copy.
    answer = m6_copy.quiz_answer_plain(project)
    pre = " ".join(json.dumps(slide, ensure_ascii=False) for slide in project.slides if slide["kind"] != "reveal").lower()
    public_copy = json.dumps({
        "captions": project.captions,
        "engagement": project.copy_data.get("engagement_question"),
        "hashtags": project.copy_data.get("hashtags"),
        "alternatives": project.headline_alternatives,
    }, ensure_ascii=False).lower()
    hidden_names = [part.strip() for part in answer.replace(" and ", ",").split(",") if len(part.strip()) > 4]
    for token in hidden_names:
        clean = token.replace("(", " ").replace(")", " ").replace(".", " ").strip().split()[0] if token.strip() else ""
        if len(clean) < 3 or clean in {"Paris", "Olympiacos"}:
            continue
        assert clean.lower() not in pre
        assert clean.lower() not in public_copy
    reveal = project.slides[2]
    assert reveal.get("answer") or reveal.get("evidence", {}).get("body_data", {}).get("chart_data", {}).get("answer")
    # M6 quiz copy variant uses player-quiz wording, not clue-reveal wording.
    alternatives = project.headline_alternatives
    assert len(alternatives) == 3
    assert any("two players" in item.lower() or "stat lines" in item.lower() for item in alternatives)
    engagement = project.copy_data.get("engagement_question") or ""
    assert "clue" not in engagement.lower()
    assert "stat line" in engagement.lower() or "player" in engagement.lower()
    assert "ldlc" not in json.dumps(project.copy_data, ensure_ascii=False).lower()


# ---------------------------------------------------------------------------
# Data status / offline fallback / stale warning / API
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_data_status_offline_fallback_stale_warning_and_no_snapshot_mutation(bundle, snapshot, monkeypatch):
    snapshot_id = snapshot.id
    old = m7_generate.data_status(bundle, "reused_validated")
    assert old["external_calls"] == 0
    assert old["snapshot_id"] == snapshot_id
    calls = {"n": 0}

    def refresh_fails():
        calls["n"] += 1
        if calls["n"] == 1:
            return bundle
        raise RuntimeError("offline simulated")

    monkeypatch.setattr(m7_generate.m3, "get_current_bundle", refresh_fails)
    fallback_bundle, mode, warnings = m7_generate.load_validated_bundle(refresh=True)
    assert mode == "offline_fallback"
    assert fallback_bundle is bundle
    assert any("refresh failed" in warning.lower() for warning in warnings)
    status = m7_generate.data_status(fallback_bundle, mode, warnings)
    assert status["offline_fallback"] is True
    assert status["external_calls"] == 0
    assert "offline" in " ".join(status["warnings"]).lower()
    assert DataSnapshot.objects.get(pk=snapshot_id).id == snapshot_id
    # Stale snapshot warning is visible without changing data.
    DataSnapshot.objects.filter(pk=snapshot_id).update(created_at=snapshot.created_at - timedelta(hours=72))
    from django.utils import timezone as dj_timezone
    snapshot.refresh_from_db()
    stale = m7_generate.data_status(bundle, "reused_validated")
    assert stale["age_hours"] >= 24
    assert any("hours old" in warning.lower() for warning in stale["warnings"])


@pytest.mark.django_db
def test_m7_api_endpoints_and_csrf_protection(bundle, snapshot, monkeypatch):
    m4_api._ensure_registry_rows()
    _mock_bundle_with_current_snapshot(monkeypatch, bundle)
    client = Client()
    status = client.get("/studio-api/v1/m7/data-status/?refresh=0")
    assert status.status_code == 200 and status.json()["external_calls"] == 0
    candidates = client.get("/studio-api/v1/m7/wednesday/candidates/")
    assert candidates.status_code == 200
    body = candidates.json()
    assert body["counts"]["registered"] == 60 and body["candidates"]
    preview = client.post(
        "/studio-api/v1/m7/preview/",
        data=json.dumps({"idea_id": body["candidates"][0]["id"], "config": body["candidates"][0]["config"]}),
        content_type="application/json",
    )
    assert preview.status_code == 200 and preview.json()["available"] is True
    workbench = client.get("/studio-api/v1/m7/sunday/workbench/?publication_sunday=2026-12-13")
    assert workbench.status_code == 200 and workbench.json()["publication_sunday"] == "2026-12-13"
    game_ids = [row["id"] for row in workbench.json()["suggestions"][:2]]
    angles = client.post(
        "/studio-api/v1/m7/sunday/angles/",
        data=json.dumps({"publication_sunday": "2026-12-13", "game_ids": game_ids}),
        content_type="application/json",
    )
    assert angles.status_code == 200 and len(angles.json()["fixtures"]) == 2
    # Job lifecycle over HTTP.
    request_payload = {
        "idea_id": body["candidates"][0]["id"],
        "single": True,
        "config": body["candidates"][0]["config"],
        "target_date": body["target_date"],
    }
    created = client.post(
        "/studio-api/v1/m7/jobs/",
        data=json.dumps({"series": "wednesday", "idempotency_key": "api-job-1", "request": request_payload}),
        content_type="application/json",
    )
    assert created.status_code == 201
    job_id = created.json()["job"]["id"]
    duplicate = client.post(
        "/studio-api/v1/m7/jobs/",
        data=json.dumps({"series": "wednesday", "idempotency_key": "api-job-1", "request": request_payload}),
        content_type="application/json",
    )
    assert duplicate.status_code == 200 and duplicate.json()["created"] is False
    ran = client.post(f"/studio-api/v1/m7/jobs/{job_id}/run/", data="{}", content_type="application/json")
    assert ran.status_code == 201 and ran.json()["job"]["status"] == "completed"
    assert ran.json()["job"]["project"]["status"] == "draft"
    # Cancellation endpoint on queued job.
    queued = client.post(
        "/studio-api/v1/m7/jobs/",
        data=json.dumps({"series": "sunday", "idempotency_key": "api-cancel-1", "request": {"publication_sunday": "2026-12-13", "game_ids": game_ids[:1]}}),
        content_type="application/json",
    )
    assert queued.status_code == 201
    cancel_id = queued.json()["job"]["id"]
    cancelled = client.post(f"/studio-api/v1/m7/jobs/{cancel_id}/cancel/", data="{}", content_type="application/json")
    assert cancelled.status_code == 200 and cancelled.json()["job"]["status"] == "cancelled"
    # Mutating endpoints are CSRF-protected.
    csrf_client = Client(enforce_csrf_checks=True)
    blocked_post = csrf_client.post(
        "/studio-api/v1/m7/jobs/",
        data=json.dumps({"series": "wednesday", "idempotency_key": "csrf-test", "request": request_payload}),
        content_type="application/json",
    )
    assert blocked_post.status_code == 403
