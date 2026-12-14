"""M4 regression and evidence tests.

The all-90 checks use a gzipped copy of the real frozen snapshot bundle, not a
hand-built fake: ``fixtures/m4_bundle.json.gz`` contains the same aggregate
team/player data and confirmed fixture metadata that the Studio renders.
"""
from __future__ import annotations

import gzip
import html as html_lib
import json
import re
from collections import Counter
from copy import deepcopy
from pathlib import Path

import pytest
from django.conf import settings
from django.core.cache import cache
from django.test import Client

from analytics.models import DataSnapshot
from analytics.services import m3, m4_catalog, m4_charts, m4_discovery, m4_ideas
from content.models import ContentIdea, IdeaActivity, IdeaFavorite, Project

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "m4_bundle.json.gz"
PUBLIC_BANNED = ("ppp", "ortg", "drtg", "snapshot", "matchup edge", "validation")


@pytest.fixture(scope="session")
def real_bundle() -> dict:
    with gzip.open(FIXTURE, "rt", encoding="utf-8") as fh:
        return json.load(fh)


@pytest.fixture
def bundle(real_bundle) -> dict:
    data = deepcopy(real_bundle)
    data["snapshot"]["id"] = 3
    data["source"]["snapshot_id"] = 3
    return data


def visible_text(html: str) -> str:
    html = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S | re.I)
    html = re.sub(r"<[^>]+>", " ", html)
    return re.sub(r"\s+", " ", html_lib.unescape(html)).lower()


def test_canonical_registry_matches_the_social_series_mapping():
    registry = m4_catalog.load_registry()
    assert [item["id"] for item in registry] == list(range(1, 91))
    assert sum(1 for item in registry if item["series"] == "wednesday") == 60
    assert sum(1 for item in registry if item["series"] == "sunday") == 30

    source = Path(settings.DATA_ROOT) / "social-series.html"
    if source.exists():
        parsed = m4_catalog.parse_social_series(source)
        assert [
            (item["id"], item["series"], item["title"], item["metric"])
            for item in registry
        ] == [
            (item["id"], item["series"], item["title"], item["metric"])
            for item in parsed
        ]


def test_every_idea_has_a_chart_calculation_data_filters_and_honest_status():
    registry = m4_catalog.load_registry()
    assert len(m4_catalog.CHART_TYPES) == 20
    assert {item["chart_type"] for item in registry} == set(m4_catalog.CHART_TYPES)
    for item in registry:
        assert item["chart_type"] in m4_catalog.CHART_TYPES
        assert item["calculation"], item["id"]
        assert item["required_data"], item["id"]
        assert item["filters"], item["id"]
        assert item["data_status"] in ("available", "partial", "blocked_missing_data")
        if item["data_status"] == "blocked_missing_data":
            assert item["blocked_reason"], item["id"]
            assert item["calculation"].startswith("blocked_"), item["id"]
        else:
            assert item["calculation"] in m4_ideas.CALCULATORS, item["id"]
        if item["data_status"] == "partial":
            assert item["status_note"], item["id"]


def test_all_90_evaluate_and_available_ideas_render_without_public_abbreviations(bundle):
    statuses = Counter()
    rendered = 0
    for item in m4_catalog.load_registry():
        evidence = m4_ideas.build_evidence(item["id"], bundle)
        statuses[evidence["status"]] += 1
        if not evidence["available"]:
            assert evidence["status"] in ("blocked_missing_data", "blocked_implementation_gap")
            assert evidence["unavailable_message"]
            continue
        assert evidence["status"] in ("available", "partial")
        rendered += 1
        html = m3.render_evidence_html(evidence, evidence["headline"], evidence["subtitle"])
        assert 'class="m4-chart"' in html
        text = visible_text(html)
        found = [term for term in PUBLIC_BANNED if term in text]
        assert not found, (item["id"], found)
    assert statuses == Counter({"available": 68, "partial": 8, "blocked_missing_data": 14})
    assert rendered == 76


def test_sunday_uses_confirmed_fixtures_and_never_ortg_vs_drtg(bundle):
    banned_axes = {"ortg", "drtg", "offensive_rating", "defensive_rating"}
    for item in m4_catalog.load_registry():
        params = item.get("params") or {}
        if item["chart_type"] in ("scatter", "quadrant"):
            assert params.get("x") not in banned_axes, item["id"]
            assert params.get("y") not in banned_axes, item["id"]
        if item["series"] != "sunday" or item["data_status"].startswith("blocked"):
            continue
        assert any(control["type"] == "fixture" for control in item["filters"]), item["id"]
        config = m4_ideas.default_config(item["id"], bundle)
        game = m4_ideas._game_by_id(bundle, config["game_id"])
        assert game, item["id"]
        assert game["status"] == "confirmed upcoming"
        assert game["home_id"] != game["away_id"]
        fixture_ids = {fixture["id"] for fixture in bundle["fixtures"]}
        assert game["id"] in fixture_ids


def test_units_thresholds_and_derived_games_are_not_the_minimum_flag(bundle):
    players = bundle["players"]
    assert players
    assert all(str(player["games_played_source"]).startswith("derived") for player in players)
    qualified = [player for player in players if player["qualified"]]
    assert any(player["games_played"] not in (None, 5) for player in qualified)

    evidence = m4_ideas.build_evidence(16, bundle)
    assert evidence["status"] == "partial"
    assert "derived" in " ".join(evidence["qualifications"] + evidence["warnings"]).lower()
    note = (evidence["body_data"]["chart_data"].get("note") or "").lower()
    assert "derived" in note
    assert "not used as a game count" in note

    threshold = m4_ideas.build_evidence(27, bundle)
    assert threshold["status"] == "available"
    for row in threshold["body_data"]["chart_data"]["rows"]:
        fg, three, ft = (float(row["cells"][index]) for index in (1, 2, 3))
        assert fg >= 50 and three >= 40 and ft >= 90

    timeline = m4_ideas.build_evidence(75, bundle)
    assert timeline["status"] == "partial"
    labels = timeline["body_data"]["chart_data"]["x_labels"]
    assert len(labels) == 2
    assert labels[0].startswith("2025") and labels[1].startswith("2026")
    assert "three" in " ".join(timeline["warnings"]).lower()


def test_team_similarity_and_winner_calculations_use_real_values(bundle):
    evidence = m4_ideas.build_evidence(82, bundle)
    chart = evidence["body_data"]["chart_data"]
    assert chart["target"]["name"]
    assert len(chart["matches"]) == 5
    assert all(match["score"].endswith("%") for match in chart["matches"])

    paired = m4_ideas.build_evidence(3, bundle)["body_data"]["chart_data"]["rows"]
    teams = {team["short"]: team for team in bundle["teams"]}
    by_label = {row["label"]: row for row in paired}
    for label, row in by_label.items():
        team = teams[label]
        assert row["left"] == pytest.approx(team["ppp"])
        assert row["right"] == pytest.approx(team["allowed_ppp"])


def test_m3_six_workflows_still_build_and_render(real_bundle):
    assert len(m3.TEMPLATE_ORDER) == 6
    assert len(m3.template_catalog()) == 6
    for key in m3.TEMPLATE_ORDER:
        evidence = m3.build_evidence(key, deepcopy(real_bundle))
        assert evidence["available"] is True, key
        html = m3.render_evidence_html(evidence)
        assert "Catch" in html and "CATCH" in html.upper()
        assert evidence["template_key"] == key


@pytest.mark.django_db
def test_discovery_weights_are_exact_and_scores_recompute(bundle):
    cache.clear()
    result = m4_discovery.rank(bundle, limit=20)
    assert result["weights"] == {
        "distinctiveness": 0.30,
        "reliability": 0.20,
        "novelty": 0.20,
        "timeliness": 0.15,
        "visual_clarity": 0.15,
    }
    assert result["counts"]["registered"] == 90
    assert result["counts"]["active"] == 76
    assert len(result["candidates"]) == 20
    for candidate in result["candidates"]:
        expected = round(sum(candidate["scores"][key] * result["weights"][key] for key in result["weights"]), 1)
        assert candidate["total"] == expected
        assert all(0 <= candidate["scores"][key] <= 100 for key in result["weights"])
        assert candidate["explanations"].keys() == result["weights"].keys()
        assert candidate["open_url"] == f"/ideas/{candidate['id']}"


@pytest.mark.django_db
def test_discovery_suppresses_dismissals_creations_saved_and_previews(bundle):
    cache.clear()
    idea = ContentIdea.objects.get(permanent_id=82)

    baseline = m4_discovery.rank(bundle, limit=50)
    assert any(candidate["id"] == 82 for candidate in baseline["candidates"])

    IdeaActivity.objects.create(idea=idea, kind="dismiss")
    dismissed = m4_discovery.rank(bundle, limit=50)
    assert not any(candidate["id"] == 82 for candidate in dismissed["candidates"])
    assert any(candidate["id"] == 82 and "dismiss" in candidate["summary"].lower() for candidate in dismissed["suppressed"])

    IdeaActivity.objects.all().delete()
    IdeaActivity.objects.create(idea=idea, kind="create")
    created = m4_discovery.rank(bundle, limit=50)
    assert not any(candidate["id"] == 82 for candidate in created["candidates"])
    assert any(candidate["id"] == 82 and "created" in candidate["summary"].lower() for candidate in created["suppressed"])

    IdeaActivity.objects.all().delete()
    IdeaFavorite.objects.create(idea=idea)
    IdeaActivity.objects.create(idea=idea, kind="saved_candidate")
    saved = m4_discovery.rank(bundle, limit=50)
    assert not any(candidate["id"] == 82 for candidate in saved["candidates"])
    assert any(candidate["id"] == 82 and candidate["suppressed"] == "saved" for candidate in saved["suppressed"])
    included = m4_discovery.rank(bundle, limit=50, include_saved=True)
    saved_candidate = next(candidate for candidate in included["candidates"] if candidate["id"] == 82)
    assert saved_candidate["saved"] is True

    IdeaActivity.objects.all().delete()
    IdeaFavorite.objects.filter(idea=idea).delete()
    IdeaActivity.objects.create(idea=idea, kind="preview")
    previewed = m4_discovery.rank(bundle, limit=50)
    candidate = next(candidate for candidate in previewed["candidates"] if candidate["id"] == 82)
    assert candidate["scores"]["novelty"] == 65


@pytest.mark.django_db
def test_m4_api_library_detail_preview_favorite_duplicate_create_and_m3_integration(monkeypatch, real_bundle):
    cache.clear()
    snapshot = DataSnapshot.objects.create(
        season_title="2026-2027", season_api_id=6, is_current=True,
        status="success", counts={"teams": 20, "players": 361}, quality={"issues": []},
    )
    bundle = deepcopy(real_bundle)
    bundle["snapshot"]["id"] = snapshot.id
    bundle["source"]["snapshot_id"] = snapshot.id
    monkeypatch.setattr("analytics.m4_api.m3.get_current_bundle", lambda: bundle)
    client = Client()

    library = client.get("/studio-api/v1/m4/ideas/")
    assert library.status_code == 200, library.content
    payload = library.json()
    assert payload["counts"]["registered"] == 90
    assert payload["counts"]["available"] == 68
    assert payload["counts"]["partial"] == 8
    assert payload["counts"]["blocked"] == 14
    assert payload["counts"]["implementation_gaps"] == 0
    assert len(payload["results"]) == 90
    assert len(payload["chart_types"]) == 20

    assert client.get("/studio-api/v1/m4/ideas/?q=faster").json()["count"] == 1
    assert client.get("/studio-api/v1/m4/ideas/?series=sunday").json()["count"] == 30
    assert client.get("/studio-api/v1/m4/ideas/?status=blocked").json()["count"] == 14
    assert client.get("/studio-api/v1/m4/ideas/?favorite=1").json()["count"] == 0

    detail = client.get("/studio-api/v1/m4/ideas/1/")
    assert detail.status_code == 200
    detail_payload = detail.json()
    assert detail_payload["can_preview"] is True
    assert detail_payload["can_create"] is True
    assert detail_payload["idea"]["can_preview"] is True
    assert detail_payload["evidence"]["available"] is True
    assert detail_payload["config"]["game_id"]

    blocked_detail = client.get("/studio-api/v1/m4/ideas/10/").json()
    assert blocked_detail["can_preview"] is False
    assert blocked_detail["evidence"]["status"] == "blocked_missing_data"
    assert blocked_detail["evidence"]["unavailable_message"]

    preview = client.post(
        "/studio-api/v1/m4/ideas/1/preview/",
        data=json.dumps({}), content_type="application/json",
    )
    assert preview.status_code == 200
    preview_payload = preview.json()
    assert preview_payload["available"] is True
    assert 'class="m4-chart"' in preview_payload["html"]

    blocked_preview = client.post(
        "/studio-api/v1/m4/ideas/10/preview/",
        data=json.dumps({}), content_type="application/json",
    )
    assert blocked_preview.status_code == 200
    assert blocked_preview.json()["available"] is False

    favorited = client.post("/studio-api/v1/m4/ideas/5/favorite/", data="{}", content_type="application/json")
    assert favorited.status_code == 200 and favorited.json()["favorite"] is True
    assert client.get("/studio-api/v1/m4/ideas/?favorite=1").json()["count"] == 1
    unfavorited = client.post("/studio-api/v1/m4/ideas/5/favorite/", data="{}", content_type="application/json")
    assert unfavorited.json()["favorite"] is False

    duplicated = client.post(
        "/studio-api/v1/m4/ideas/1/duplicate/",
        data=json.dumps({"title": "Does Faster Mean More Efficient? (test copy)"}),
        content_type="application/json",
    )
    assert duplicated.status_code == 201, duplicated.content
    custom_id = duplicated.json()["idea"]["id"]
    assert custom_id >= 1000
    custom_detail = client.get(f"/studio-api/v1/m4/ideas/{custom_id}/")
    assert custom_detail.status_code == 200
    assert custom_detail.json()["idea"]["is_custom"] is True
    assert custom_detail.json()["idea"]["base_id"] == 1
    assert client.get("/studio-api/v1/m4/ideas/?custom=1").json()["count"] == 1

    created = client.post(
        "/studio-api/v1/m4/ideas/1/create/",
        data=json.dumps({"name": "Idea 1 test project"}), content_type="application/json",
    )
    assert created.status_code == 201, created.content
    project_payload = created.json()["project"]
    project_id = project_payload["id"]
    assert project_payload["template_key"] == "idea:1"
    assert Project.objects.get(pk=project_id).snapshot_id == snapshot.id

    project_detail = client.get(f"/studio-api/v1/m3/projects/{project_id}/")
    assert project_detail.status_code == 200
    project = project_detail.json()["project"]
    assert project["template"]["key"] == "idea:1"
    assert project["template"]["controls"]
    assert project["options"]["teams"]
    assert project["headline"]

    project_preview = client.post(
        f"/studio-api/v1/m3/projects/{project_id}/preview/",
        data=json.dumps({"config": {"min_games": 5}}), content_type="application/json",
    )
    assert project_preview.status_code == 200, project_preview.content
    assert 'class="m4-chart"' in project_preview.json()["html"]

    saved = client.post(
        f"/studio-api/v1/m3/projects/{project_id}/save/",
        data=json.dumps({"config": {"min_games": 10}}), content_type="application/json",
    )
    assert saved.status_code == 200
    assert saved.json()["project"]["config"]["min_games"] == 10

    render = client.get(f"/studio/render/{project_id}/")
    assert render.status_code == 200
    assert b"m4-chart" in render.content

    blocked_create = client.post(
        "/studio-api/v1/m4/ideas/10/create/",
        data="{}", content_type="application/json",
    )
    assert blocked_create.status_code == 422
    assert "2025-26 and 2026-27" in blocked_create.json()["error"]

    matrix = client.get("/studio-api/v1/m4/matrix/")
    assert matrix.status_code == 200
    assert matrix.json()["counts"]["registered"] == 91
    assert matrix.json()["counts"]["custom"] == 1
    assert matrix.json()["counts"]["available"] == 69


@pytest.mark.django_db
def test_discovery_api_save_dismiss_and_suppression(monkeypatch, real_bundle):
    cache.clear()
    snapshot = DataSnapshot.objects.create(
        season_title="2026-2027", season_api_id=6, is_current=True,
        status="success", counts={}, quality={},
    )
    bundle = deepcopy(real_bundle)
    bundle["snapshot"]["id"] = snapshot.id
    bundle["source"]["snapshot_id"] = snapshot.id
    monkeypatch.setattr("analytics.m4_api.m3.get_current_bundle", lambda: bundle)
    client = Client()

    listing = client.get("/studio-api/v1/m4/discovery/")
    assert listing.status_code == 200
    payload = listing.json()
    assert payload["weights"]["distinctiveness"] == 0.30
    assert len(payload["candidates"]) == 20
    top_id = payload["candidates"][0]["id"]

    saved = client.post(f"/studio-api/v1/m4/discovery/{top_id}/save/", data="{}", content_type="application/json")
    assert saved.status_code == 200 and saved.json()["saved"] is True
    after_save = client.get("/studio-api/v1/m4/discovery/").json()
    assert not any(candidate["id"] == top_id for candidate in after_save["candidates"])
    assert any(candidate["id"] == top_id and candidate["suppressed"] == "saved" for candidate in after_save["suppressed"])

    next_id = after_save["candidates"][0]["id"]
    dismissed = client.post(f"/studio-api/v1/m4/discovery/{next_id}/dismiss/", data="{}", content_type="application/json")
    assert dismissed.status_code == 200
    after_dismiss = client.get("/studio-api/v1/m4/discovery/").json()
    assert not any(candidate["id"] == next_id for candidate in after_dismiss["candidates"])
    assert any(candidate["id"] == next_id and candidate["suppressed"] == "dismissed" for candidate in after_dismiss["suppressed"])


def test_idea_project_export_filename_is_windows_safe():
    from datetime import datetime

    from analytics.m3_api import _export_filename_base

    class FakeProject:
        pk = 9
        template_key = "idea:1"

    base = _export_filename_base(FakeProject(), datetime(2026, 12, 14, 11, 10, 22))
    assert base == "m3_009_idea_1_111022"
    assert ":" not in base and "/" not in base and "\\" not in base


def test_m4_mutations_require_csrf():
    client = Client(enforce_csrf_checks=True)
    response = client.post("/studio-api/v1/m4/ideas/1/favorite/", data="{}", content_type="application/json")
    assert response.status_code == 403


def test_latest_m4_render_matrix_accounts_for_every_id():
    root = Path(settings.DATA_ROOT) / "exports" / "m4"
    files = sorted(root.glob("*/matrix.json"), key=lambda path: path.stat().st_mtime, reverse=True)
    assert files, "Run manage.py export_m4_matrix before the M4 test suite."
    payload = json.loads(files[0].read_text(encoding="utf-8"))
    counts = payload["counts"]
    assert counts == {
        "registered": 90, "canonical": 90, "custom": 0,
        "available": 68, "partial": 8, "blocked": 14,
        "implementation_gaps": 0, "rendered": 76, "rendered_ok": 76, "render_failures": 0,
    }
    rows = payload["rows"]
    assert [row["id"] for row in rows] == list(range(1, 91))
    assert {row["chart_type"] for row in rows} == set(m4_catalog.CHART_TYPES)
    for row in rows:
        if row["status"] in ("available", "partial"):
            assert row["rendered"] is True, row["id"]
            assert row["overflow_ok"] is True, row["id"]
            assert row["chart_nodes"] > 0, row["id"]
            assert Path(row["png"]).exists(), row["id"]
            assert Path(row["phone"]).exists(), row["id"]
            phone_path = Path(row["phone"])
            assert phone_path.name.endswith("_390.png")
        else:
            assert row["rendered"] is False, row["id"]
            assert row["render_error"] == row["reason"], row["id"]
            assert row["reason"], row["id"]
