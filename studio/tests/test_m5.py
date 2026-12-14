"""M5 regression tests for the dashboard, Matchup Center, carousel editor
services, revisions, explicit data updates and ordered PNG export."""
from __future__ import annotations

import gzip
import json
from copy import deepcopy
from datetime import date
from pathlib import Path

import pytest
from PIL import Image
from django.test import Client

from analytics.models import DataSnapshot
from analytics.services import m3, m5_matchups, m5_projects, m5_render
from content.models import ContentIdea, IdeaFavorite, Project

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "m4_bundle.json.gz"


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


def _payload(project: Project) -> dict:
    return {
        "name": project.name,
        "config": project.config,
        "design": project.design,
        "headline": project.headline,
        "subtitle": project.subtitle,
        "captions": project.captions,
        "slides": [
            {key: value for key, value in slide.items() if key not in ("index", "preview")}
            for slide in project.slides
        ],
    }


@pytest.mark.django_db
def test_dashboard_api_is_real_and_connects_discovery_projects_and_fixtures(bundle, snapshot, monkeypatch):
    from analytics import m5_api
    monkeypatch.setattr(m5_api.m3, "get_current_bundle", lambda: bundle)
    monkeypatch.setattr(m5_api, "_api_connected", lambda: (True, "HTTP 200"))

    project = Project.objects.create(
        name="Recent dashboard project",
        template_key="idea:3",
        series="wednesday",
        kind="single",
        snapshot=snapshot,
        data_bundle=bundle,
        config={},
        design={},
        evidence={"headline": "Dashboard project"},
        headline="Dashboard project",
    )
    idea = ContentIdea.objects.get(permanent_id=3)
    IdeaFavorite.objects.create(idea=idea)

    from datetime import date
    monkeypatch.setattr(m5_api, "next_week_range", lambda: (date(2026, 12, 14), date(2026, 12, 20)))
    response = Client().get("/studio-api/v1/m5/dashboard/")
    assert response.status_code == 200, response.content
    payload = response.json()
    assert payload["season"] == "2026-2027"
    assert payload["api"]["connected"] is True
    assert payload["counts"]["teams"] == 20
    assert payload["next_week"]["start"] == "2026-12-14"
    assert len(payload["next_week"]["games"]) >= 1
    assert payload["next_week"]["games"][0]["time_label"] == "Time TBC"
    assert len(payload["discoveries"]["candidates"]) >= 1
    assert payload["favorites"][0]["id"] == 3
    assert any(row["id"] == project.id for row in payload["recent_projects"])
    assert payload["actions"]["sunday_matchups"] == "/matchups"

    matchups = Client().get("/studio-api/v1/m5/matchups/?week_start=2026-12-14")
    assert matchups.status_code == 200, matchups.content
    match_payload = matchups.json()
    assert match_payload["week"]["start"] == "2026-12-14"
    assert len(match_payload["fixtures"]) == 20
    assert len(match_payload["suggestions"]) == 3
    assert match_payload["weights"] == {
        "standings_strength": 0.30,
        "style_contrast": 0.25,
        "form": 0.20,
        "positional_differences": 0.15,
        "verified_history": 0.10,
    }
    for suggestion in match_payload["suggestions"]:
        ranking = suggestion["ranking"]
        assert 0 <= ranking["score"] <= 100
        assert ranking["components"]["verified_history"]["available"] in (True, False)
        assert abs(sum(ranking["effective_weights"].values()) - 1.0) < 0.01
        assert ranking["effective_weights"]["verified_history"] == 0.0 or ranking["components"]["verified_history"]["available"]


@pytest.mark.django_db
def test_matchup_weeks_ranking_analysis_dedup_and_empty_week(bundle):
    weeks = m5_matchups.available_weeks(bundle, today=date(2026, 12, 14))
    assert weeks[0]["start"] == "2026-12-14"
    assert weeks[0]["default"] is True
    assert weeks[0]["is_double_round"] is True
    assert weeks[0]["game_count"] == 20
    assert any(week["empty"] for week in weeks)

    fixtures, removed = m5_matchups.dedupe_fixtures(list(bundle["fixtures"][:2]) + [deepcopy(bundle["fixtures"][0])])
    assert len(fixtures) == 2 and removed == 1

    ranked = m5_matchups.rank_week(bundle, "2026-12-14")
    first = ranked["suggestions"][0]
    assert first["time_label"] == "Time TBC"
    assert first["ranking"]["components"]["verified_history"]["available"] in (True, False)
    if not first["ranking"]["components"]["verified_history"]["available"]:
        assert first["ranking"]["effective_weights"]["verified_history"] == 0.0
        assert "No current-season" in first["ranking"]["components"]["verified_history"]["explanation"]

    analysis = m5_matchups.analysis(bundle, ranked["fixtures"][0]["id"])
    assert analysis["ok"] is True
    assert analysis["teams"]["home"]["key_players"]
    assert len(analysis["teams"]["home"]["quarters"]) >= 1
    assert "home" in analysis["teams"]["home"]["splits"]
    assert analysis["head_to_head"]["verified"] in (True, False)
    assert "No rivalry metadata" in " ".join(analysis["notes"])

    h2h_week = m5_matchups.rank_week(bundle, "2027-01-11")
    with_history = [row for row in h2h_week["fixtures"] if row["ranking"]["components"]["verified_history"]["available"]]
    assert with_history
    assert with_history[0]["ranking"]["effective_weights"]["verified_history"] > 0
    assert abs(sum(with_history[0]["ranking"]["effective_weights"].values()) - 1.0) < 0.01

    empty = m5_matchups.rank_week(bundle, "2030-01-07")
    assert empty["fixtures"] == []
    assert empty["suggestions"] == []


@pytest.mark.django_db
def test_carousel_creation_quiz_reveal_and_add_chart_slide(bundle, snapshot):
    wednesday = m5_projects.create_carousel({"series": "wednesday", "name": "Test Wednesday"}, bundle)
    assert wednesday.kind == "carousel"
    assert wednesday.snapshot_id == snapshot.id
    assert len(wednesday.slides) == 5
    assert wednesday.slides[0]["kind"] == "cover"
    assert any(slide.get("evidence") for slide in wednesday.slides)

    sunday = m5_projects.create_carousel(
        {"series": "sunday", "game_ids": [row["id"] for row in bundle["fixtures"][:2]], "name": "Test Sunday"},
        bundle,
    )
    assert len(sunday.slides) == 6
    assert [slide["kind"] for slide in sunday.slides].count("matchup") == 2
    assert [slide["kind"] for slide in sunday.slides].count("comparison") == 2
    assert sunday.slides[-1]["kind"] == "closing"

    quiz = m5_projects.create_carousel({"series": "wednesday", "idea_id": 85, "name": "Test quiz"}, bundle)
    question = next(slide for slide in quiz.slides if slide["kind"] == "quiz")
    reveal = next(slide for slide in quiz.slides if slide["kind"] == "reveal")
    answer = reveal["answer"]
    assert "LDLC ASVEL" in answer
    assert "answer" not in question
    assert "LDLC ASVEL" not in json.dumps(question, ensure_ascii=False)
    rendered = m5_render.render_sequence(quiz, quiz.slides, quiz.design)
    q_html = next(row["html"] for row in rendered if row["id"] == question["id"])
    r_html = next(row["html"] for row in rendered if row["id"] == reveal["id"])
    assert "LDLC ASVEL" not in q_html
    assert "LDLC ASVEL" in r_html

    before = len(wednesday.slides)
    added = m5_projects.add_slide(wednesday, {"template_key": "idea:36"})
    assert len(added) == 1
    assert added[0]["kind"] == "main"
    assert added[0]["evidence"]["available"] is True
    assert len(wednesday.slides) == before + 1


@pytest.mark.django_db
def test_save_reopen_revisions_duplicate_and_data_update(bundle, snapshot):
    project = m5_projects.create_carousel({"series": "wednesday", "name": "Revision test"}, bundle)
    payload = _payload(project)
    payload["name"] = "Revision test renamed"
    payload["design"]["layout"] = "compact"
    m5_projects.save_project(project, payload)
    assert project.name == "Revision test renamed"
    assert project.revisions.count() >= 1
    revision = project.revisions.first()
    assert revision.kind == "save"

    restored = m5_projects.restore_revision(project, revision)
    assert restored.name == "Revision test renamed"

    duplicate = m5_projects.duplicate_project(project)
    assert duplicate.id != project.id
    assert duplicate.kind == "carousel"
    assert duplicate.slides[0]["id"] != project.slides[0]["id"]

    before_order = [slide["id"] for slide in project.slides]
    diff = m5_projects.project_diff(project, bundle, snapshot)
    assert diff["ok"] is True
    updated, warnings = m5_projects.apply_data_update(
        project, bundle, snapshot, expected_snapshot_id=snapshot.id
    )
    assert updated.snapshot_id == snapshot.id
    assert [slide["id"] for slide in updated.slides] == before_order
    assert isinstance(warnings, list)
    assert project.revisions.filter(kind="pre-update").exists()

    with pytest.raises(m5_projects.M5Error):
        m5_projects.apply_data_update(project, bundle, snapshot, expected_snapshot_id=999999)


@pytest.mark.django_db
def test_ordered_export_writes_native_phone_and_never_overwrites(bundle, snapshot, monkeypatch):
    from analytics import m5_api
    project = m5_projects.create_carousel({"series": "wednesday", "name": "Export test"}, bundle)
    project.slides = project.slides[:2]
    project.save()
    client = Client()
    payload = _payload(project)
    first = client.post(
        f"/studio-api/v1/m5/projects/{project.id}/export/",
        data=json.dumps(payload), content_type="application/json",
    )
    assert first.status_code == 200, first.content
    first_payload = first.json()
    assert len(first_payload["exports"]) == 2
    first_paths = []
    for row in first_payload["exports"]:
        png = Path(row["png"])
        phone = Path(row["phone"])
        assert png.exists() and phone.exists()
        assert Image.open(png).size == (1080, 1350)
        assert Image.open(phone).size == (390, 488)
        first_paths.append(png)

    second = client.post(
        f"/studio-api/v1/m5/projects/{project.id}/export/",
        data=json.dumps(payload), content_type="application/json",
    )
    assert second.status_code == 200, second.content
    second_payload = second.json()
    assert second_payload["sequence_id"] != first_payload["sequence_id"]
    assert all(Path(row["png"]) not in first_paths for row in second_payload["exports"])
