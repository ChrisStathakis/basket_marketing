"""M4.1 regression and evidence-integrity tests.

The all-90 checks use a gzipped copy of the real frozen snapshot bundle plus the
completed-season history, not hand-built fake statistics.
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
from analytics.services.history import _team_game_aggregates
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


def test_registry_has_honest_status_taxonomy_and_configurable_filters():
    registry = m4_catalog.load_registry()
    statuses = Counter(item["data_status"] for item in registry)
    assert statuses == Counter({
        "available": 80,
        "partial": 2,
        "blocked_missing_ingestion": 7,
        "blocked_missing_source": 1,
    })
    for item in registry:
        assert item["chart_type"] in m4_catalog.CHART_TYPES, item["id"]
        assert item["calculation"], item["id"]
        assert item["required_data"], item["id"]
        assert item["filters"], item["id"]
        if item["data_status"].startswith("blocked"):
            assert item["blocked_reason"], item["id"]
            assert item["calculation"].startswith("blocked_"), item["id"]
        else:
            assert item["calculation"] in m4_ideas.CALCULATORS, item["id"]
        if item["data_status"] == "partial":
            assert item["status_note"], item["id"]

    # The old implementation-gap claim is now a real taxonomy.
    assert not any(item["data_status"] == "blocked_implementation_gap" for item in registry)
    assert sum(1 for item in registry if item["data_status"] == "blocked_missing_source") == 1
    assert sum(1 for item in registry if item["data_status"] == "blocked_missing_ingestion") == 7


def test_source_cv_is_not_scoring_variation_and_share_estimates_are_blocked(bundle):
    current = next(player for player in bundle["players"] if (player.get("stats") or {}).get("cv") is not None)
    stats = current["stats"]
    assert "scoring_sd" not in stats
    assert stats.get("source_cv_metric") == "unverified_source_consistency"

    # The source std/cv do not reproduce points. They are an undocumented
    # consistency coefficient, so the Studio does not relabel them as scoring.
    history_rows = [
        row for row in bundle["history"]["player_seasons"]
        if row.get("cv") and row.get("std") is not None and row.get("score") is not None
    ]
    assert history_rows
    mismatches = [
        row for row in history_rows
        if abs(row["std"] / row["cv"] - row["score"]) > 0.5
    ]
    assert len(mismatches) >= int(len(history_rows) * 0.7)

    for idea_id in (15, 55):
        evidence = m4_ideas.build_evidence(idea_id, bundle)
        assert evidence["status"] == "blocked_missing_ingestion"
        assert "undocumented" in evidence["unavailable_message"].lower()
        assert "not verified as scoring" in evidence["unavailable_message"].lower()

    for idea_id in (16, 35):
        evidence = m4_ideas.build_evidence(idea_id, bundle)
        assert evidence["status"] == "blocked_missing_ingestion"
        assert "participation" in evidence["unavailable_message"].lower()
        assert "not used" in evidence["unavailable_message"].lower()


def test_missed_game_share_is_blocked_not_ranked_from_derived_gp(bundle):
    """A player who missed games must not produce an estimated share ranking."""
    data = deepcopy(bundle)
    player = data["players"][0]
    player["games_played"] = 1
    player["stats"]["score"] = 20.0
    player["stats"]["assistances"] = 5.0
    for idea_id in (16, 35):
        evidence = m4_ideas.build_evidence(idea_id, data)
        assert evidence["status"] == "blocked_missing_ingestion"
        assert evidence["available"] is False
        assert not evidence["body_data"]["chart_data"]
        assert "exact" in evidence["unavailable_message"].lower()
        assert "derived games played" in evidence["unavailable_message"].lower()
        assert "not used" in evidence["unavailable_message"].lower()


def test_chart_family_audit_distinguishes_alternates_and_unavailable_histogram(bundle):
    assert len(m4_charts.RENDERER_MAP) == 20
    assert set(m4_charts.RENDERER_MAP) == set(m4_catalog.CHART_TYPES)
    assert len(m4_charts.UNIQUE_RENDERERS) == 19
    assert len(set(m4_charts.BASE_PRIMITIVES.values())) == 17
    assert m4_charts.ALTERNATE_FAMILIES == {
        "rolling_lines": "line_series",
        "quadrant": "scatter",
        "timeline": "line_series",
    }
    for family in ("rolling_lines", "quadrant", "timeline"):
        assert m4_charts.BASE_PRIMITIVES[family] != family
    rendered_families = {
        item["chart_type"]
        for item in m4_catalog.load_registry()
        if item["data_status"] in ("available", "partial")
    }
    assert len(rendered_families) == 19
    assert set(m4_catalog.CHART_TYPES) - rendered_families == {"histogram"}

    # The audit is based on real calculations, not just declared renderers.
    histogram = m4_ideas.build_evidence(55, bundle)
    assert histogram["status"] == "blocked_missing_ingestion"
    assert histogram["available"] is False


def test_all_90_evaluate_all_computable_render_and_public_copy_is_clean(bundle):
    statuses = Counter()
    rendered = 0
    for item in m4_catalog.load_registry():
        evidence = m4_ideas.build_evidence(item["id"], bundle)
        statuses[evidence["status"]] += 1
        if not evidence["available"]:
            assert evidence["status"] in ("blocked_missing_source", "blocked_missing_ingestion")
            assert evidence["unavailable_message"]
            continue
        assert evidence["status"] in ("available", "partial")
        rendered += 1
        html = m3.render_evidence_html(evidence, evidence["headline"], evidence["subtitle"])
        assert 'class="m4-chart"' in html
        text = visible_text(html)
        found = [term for term in PUBLIC_BANNED if term in text]
        assert not found, (item["id"], found)
    assert statuses == Counter({
        "available": 80,
        "partial": 2,
        "blocked_missing_ingestion": 7,
        "blocked_missing_source": 1,
    })
    assert rendered == 82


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


def test_history_is_completed_seasons_only_and_dynamic_labels(bundle):
    seasons = bundle["history"]["seasons"]
    assert len(seasons) == 10
    assert [season["season_label"][:4] for season in seasons] == [
        "2016", "2017", "2018", "2019", "2020", "2021", "2022", "2023", "2024", "2025",
    ]
    assert all(season["complete"] for season in seasons)
    assert bundle["history"]["team_season_count"] == 176
    assert bundle["history"]["player_season_count"] >= 3000
    assert all(season.get("season") != "2026-2027" for season in seasons)

    pace = m4_ideas.build_evidence(10, bundle)
    assert pace["status"] == "available"
    assert len(pace["body_data"]["chart_data"]["x_labels"]) == 10
    assert pace["body_data"]["chart_data"]["x_labels"][-1].startswith("2025")

    threes = m4_ideas.build_evidence(30, bundle)
    assert threes["status"] == "available"
    assert threes["body_data"]["chart_data"]["series"][0]["label"] == "3PA per team game"

    change = m4_ideas.build_evidence(75, bundle)
    assert change["status"] == "available"
    assert len(change["body_data"]["chart_data"]["series"]) == 3
    assert all(label.startswith("League") for label in [series["label"] for series in change["body_data"]["chart_data"]["series"]])

    ppp = m4_ideas.build_evidence(77, bundle)
    assert ppp["status"] == "available"
    assert len(ppp["body_data"]["chart_data"]["x_labels"]) == 10

    dominant = m4_ideas.build_evidence(80, bundle)
    assert dominant["status"] == "available"
    assert len(dominant["body_data"]["chart_data"]["rows"]) == 12
    assert "2026" not in json.dumps(dominant["body_data"]["chart_data"])

    first, second = seasons[-2], seasons[-1]
    identity = m4_ideas.build_evidence(50, bundle)
    assert [row["label"] for row in identity["body_data"]["chart_data"]["rows"]] == [
        first["season_label"], second["season_label"],
    ]
    slope = m4_ideas.build_evidence(57, bundle)
    assert slope["status"] == "partial"
    assert slope["body_data"]["chart_data"]["before_label"] == first["season_label"]
    assert slope["body_data"]["chart_data"]["after_label"] == second["season_label"]
    table = m4_ideas.build_evidence(71, bundle)
    assert table["body_data"]["chart_data"]["columns"][1:3] == [first["season_label"], second["season_label"]]
    positional = m4_ideas.build_evidence(79, bundle)
    assert positional["body_data"]["chart_data"]["before_label"] == first["season_label"]
    assert positional["body_data"]["chart_data"]["after_label"] == second["season_label"]


def test_player_history_calculations_and_assist_rate_fallback(bundle):
    ast = m4_ideas.build_evidence(40, bundle)
    assert ast["status"] == "available"
    assert len(ast["body_data"]["chart_data"]["x_labels"]) == 10
    assert any(value > 0 for value in ast["body_data"]["chart_data"]["series"][0]["points"])

    minutes = m4_ideas.build_evidence(58, bundle)
    assert minutes["status"] == "available"
    assert len(minutes["body_data"]["chart_data"]["series"]) == 2
    assert all(len(series["points"]) == 10 for series in minutes["body_data"]["chart_data"]["series"])
    ts = m4_ideas.build_evidence(59, bundle)
    assert ts["status"] == "available"
    assert max(ts["body_data"]["chart_data"]["series"][0]["points"]) > 50
    scoring = m4_ideas.build_evidence(74, bundle)
    assert scoring["status"] == "available"
    assert len(scoring["body_data"]["chart_data"]["series"][0]["points"]) == 10

    peak = m4_ideas.build_evidence(72, bundle)
    assert peak["status"] == "available"
    profiles = peak["body_data"]["chart_data"]["profiles"]
    assert len(profiles) == 2
    assert all(len(profile["stats"]) >= 3 for profile in profiles)
    era = m4_ideas.build_evidence(73, bundle)
    assert era["status"] == "available"
    assert len(era["body_data"]["chart_data"]["matches"]) == 5

    shooting = m4_ideas.build_evidence(76, bundle)
    assert shooting["status"] == "available"
    assert len(shooting["body_data"]["chart_data"]["rows"]) == 12
    assert all(row["value"] <= 1 for row in shooting["body_data"]["chart_data"]["rows"])

    usage = m4_ideas.build_evidence(32, bundle)
    assert usage["status"] == "partial"
    assert "2025" in usage["headline"]
    points = usage["body_data"]["chart_data"]["points"]
    assert points
    assert any(point["x"] > 0 for point in points)
    assert any(point["y"] > 0 for point in points)


def test_mobile_pair_layout_has_marks_fixture_date_and_shared_scale(bundle):
    for idea_id in (48, 49):
        evidence = m4_ideas.build_evidence(idea_id, bundle)
        chart = evidence["body_data"]["chart_data"]
        assert chart["large"] is True
        assert "15 dec 2026" in chart["fixture"].lower()
        assert "round 17" in chart["fixture"].lower()
        assert len(chart["rows"]) == 2
        assert all(row.get("mark") for row in chart["rows"])
        assert all("15 dec 2026" in row.get("meta", "").lower() for row in chart["rows"])
        assert "same scale" in chart["note"].lower()
        html = m3.render_evidence_html(evidence, evidence["headline"], evidence["subtitle"])
        assert "m4-pair-large" in html
        assert "m4-pair-card" in html
        assert "m4-pair-metrics" in html


def test_quiz_and_clue_answers_are_hidden_until_revealed(bundle):
    for idea_id in (84, 85):
        hidden = m4_ideas.build_evidence(idea_id, bundle)
        assert hidden["body_data"]["chart_data"]["reveal"] is False
        hidden_html = m3.render_evidence_html(hidden, hidden["headline"], hidden["subtitle"])
        assert "<summary>Reveal answer</summary>" in hidden_html
        assert "m4-reveal-hidden" in hidden_html

        config = m4_ideas.default_config(idea_id, bundle)
        config["reveal_answer"] = True
        revealed = m4_ideas.build_evidence(idea_id, bundle, config)
        assert revealed["body_data"]["chart_data"]["reveal"] is True
        revealed_html = m3.render_evidence_html(revealed, revealed["headline"], revealed["subtitle"])
        assert "<summary>Reveal answer</summary>" not in revealed_html
        assert "m4-reveal-copy" not in revealed_html.split("</style>", 1)[-1]


def test_m3_six_workflows_still_build_and_render(real_bundle):
    assert len(m3.TEMPLATE_ORDER) == 6
    assert len(m3.template_catalog()) == 6
    for key in m3.TEMPLATE_ORDER:
        evidence = m3.build_evidence(key, deepcopy(real_bundle))
        assert evidence["available"] is True, key
        html = m3.render_evidence_html(evidence)
        assert "Catch" in html and "CATCH" in html.upper()
        assert evidence["template_key"] == key


def test_history_team_game_aggregation_is_bounded_and_exact():
    rows = [
        {"team": 1, "win_status": True, "standingScore": 80, "allowed_points": 70,
         "field_goals_attempted_total": 60, "field_goals_attempted_three": 20,
         "free_throws_attempted": 10, "turnovers": 5},
        {"team": 1, "win_status": False, "standingScore": 75, "allowed_points": 77,
         "field_goals_attempted_total": 62, "field_goals_attempted_three": 24,
         "free_throws_attempted": 12, "turnovers": 7},
    ]
    agg = _team_game_aggregates(rows)[1]
    assert agg["games"] == 2
    assert agg["wins"] == 1
    assert agg["losses"] == 1
    assert agg["fga3"] == 44
    assert agg["three_attempts_per_game"] == 22
    assert agg["three_rate"] == pytest.approx(44 / 122)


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
    assert result["counts"]["active"] == 82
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
    assert payload["counts"]["available"] == 80
    assert payload["counts"]["partial"] == 2
    assert payload["counts"]["blocked"] == 8
    assert payload["counts"]["missing_source"] == 1
    assert payload["counts"]["missing_ingestion"] == 7
    assert payload["counts"]["implementation_gaps"] == 0
    assert len(payload["results"]) == 90
    assert len(payload["chart_types"]) == 20

    assert client.get("/studio-api/v1/m4/ideas/?q=faster").json()["count"] == 1
    assert client.get("/studio-api/v1/m4/ideas/?series=sunday").json()["count"] == 30
    assert client.get("/studio-api/v1/m4/ideas/?status=blocked").json()["count"] == 8
    assert client.get("/studio-api/v1/m4/ideas/?status=missing_source").json()["count"] == 1
    assert client.get("/studio-api/v1/m4/ideas/?status=missing_ingestion").json()["count"] == 7
    assert client.get("/studio-api/v1/m4/ideas/?favorite=1").json()["count"] == 0

    detail = client.get("/studio-api/v1/m4/ideas/1/")
    assert detail.status_code == 200
    detail_payload = detail.json()
    assert detail_payload["can_preview"] is True
    assert detail_payload["can_create"] is True
    assert detail_payload["idea"]["can_preview"] is True
    assert detail_payload["evidence"]["available"] is True
    assert detail_payload["config"]["game_id"]

    blocked_detail = client.get("/studio-api/v1/m4/ideas/15/").json()
    assert blocked_detail["can_preview"] is False
    assert blocked_detail["evidence"]["status"] == "blocked_missing_ingestion"
    assert "undocumented" in blocked_detail["evidence"]["unavailable_message"].lower()

    preview = client.post(
        "/studio-api/v1/m4/ideas/1/preview/",
        data=json.dumps({}), content_type="application/json",
    )
    assert preview.status_code == 200
    preview_payload = preview.json()
    assert preview_payload["available"] is True
    assert 'class="m4-chart"' in preview_payload["html"]

    blocked_preview = client.post(
        "/studio-api/v1/m4/ideas/15/preview/",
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
        "/studio-api/v1/m4/ideas/15/create/",
        data="{}", content_type="application/json",
    )
    assert blocked_create.status_code == 422
    assert "undocumented" in blocked_create.json()["error"].lower()

    matrix = client.get("/studio-api/v1/m4/matrix/")
    assert matrix.status_code == 200
    assert matrix.json()["counts"]["registered"] == 91
    assert matrix.json()["counts"]["custom"] == 1
    assert matrix.json()["counts"]["available"] == 81
    assert matrix.json()["counts"]["partial"] == 2
    assert matrix.json()["counts"]["blocked"] == 8
    assert matrix.json()["counts"]["missing_source"] == 1
    assert matrix.json()["counts"]["missing_ingestion"] == 7
    assert matrix.json()["counts"]["rendered_ok"] == 82
    assert matrix.json()["counts"]["render_failures"] == 0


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
    assert files, "Run manage.py export_m4_matrix before the M4.1 test suite."
    payload = json.loads(files[0].read_text(encoding="utf-8"))
    counts = payload["counts"]
    assert counts == {
        "registered": 90, "canonical": 90, "custom": 0,
        "available": 80, "partial": 2, "blocked": 8,
        "missing_source": 1, "missing_ingestion": 7,
        "implementation_gaps": 0,
        "rendered": 82, "rendered_ok": 82, "render_failures": 0,
    }
    rows = payload["rows"]
    assert [row["id"] for row in rows] == list(range(1, 91))
    assert {row["chart_type"] for row in rows} == set(m4_catalog.CHART_TYPES)
    assert sum(1 for row in rows if row["rendered"]) == 82
    assert [row["id"] for row in rows if row["chart_type"] == "histogram" and not row["rendered"]] == [55]
    for row in rows:
        if row["status"] in ("available", "partial"):
            assert row["rendered"] is True, row["id"]
            assert row["overflow_ok"] is True, row["id"]
            assert row["chart_nodes"] > 0, row["id"]
            assert Path(row["png"]).exists(), row["id"]
            assert Path(row["phone"]).exists(), row["id"]
            assert Path(row["phone"]).name.endswith("_390.png")
        else:
            assert row["rendered"] is False, row["id"]
            assert row["render_error"] == row["reason"], row["id"]
            assert row["reason"], row["id"]
