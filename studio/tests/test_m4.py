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
    # M8 closes the M4.1 ingestion gaps with exact cached game logs/active
    # analytics/historical player seasons; all 90 canonical ideas are computable.
    assert statuses == Counter({"available": 90})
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

    assert not any(item["data_status"] == "blocked_implementation_gap" for item in registry)
    assert sum(1 for item in registry if item["data_status"].startswith("blocked")) == 0
    assert sum(1 for item in registry if item["data_status"] == "partial") == 0


def test_source_cv_is_never_scoring_variation_and_missing_logs_block_honestly(bundle):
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

    # With exact game logs, #15/#55 use real game-score dispersion, not cv.
    for idea_id in (15, 55):
        evidence = m4_ideas.build_evidence(idea_id, bundle)
        assert evidence["status"] == "available"
        assert evidence["available"] is True
        assert "source cv" in " ".join(evidence.get("warnings") or [] + evidence.get("qualifications") or [] + [str((evidence.get("body_data") or {}).get("chart_data", {}).get("note", ""))]).lower()
    for idea_id in (16, 35):
        evidence = m4_ideas.build_evidence(idea_id, bundle)
        assert evidence["status"] == "available"
        assert evidence["available"] is True
        assert "exact" in " ".join(evidence.get("qualifications") or []).lower()
        assert "derived games played" in " ".join(evidence.get("qualifications") or []).lower()

    # Synthetic edge without cached game logs keeps the honest ingestion block.
    data = deepcopy(bundle)
    data.pop("player_game_logs", None)
    for idea_id in (15, 16, 35, 51, 52, 55, 56):
        evidence = m4_ideas.build_evidence(idea_id, data)
        assert evidence["status"] == "blocked_missing_ingestion", idea_id
        assert evidence["available"] is False
        assert "sync_game_logs" in evidence["unavailable_message"]
        assert not evidence["body_data"]["chart_data"]

    # Synthetic edge without active analytics falls back to completed-season
    # assist-rate data and labels the fallback as partial; no zero is invented.
    no_active = deepcopy(bundle)
    for player in no_active["players"]:
        player["stats"].pop("active_analytics_id", None)
        player["stats"]["ast_pct"] = 0
    fallback = m4_ideas.build_evidence(32, no_active)
    assert fallback["status"] == "partial"
    assert fallback["available"] is True
    assert "latest completed season" in " ".join(fallback.get("warnings") or []).lower()

    # Synthetic edge without history blocks #57/#78 honestly.
    no_history = deepcopy(bundle)
    no_history["history"] = {"seasons": [], "team_seasons": [], "player_seasons": []}
    for idea_id in (57, 78):
        evidence = m4_ideas.build_evidence(idea_id, no_history)
        assert evidence["status"] in ("blocked_missing_ingestion", "blocked_missing_data"), idea_id
        assert evidence["available"] is False


def test_exact_participation_share_ignores_derived_games_played(bundle):
    """Shares use exact player-game participation, never derived games played."""
    data = deepcopy(bundle)
    for player in data["players"]:
        player["games_played"] = 1
        player["stats"]["score"] = 99.0
        player["stats"]["assistances"] = 99.0
    for idea_id, key in ((16, "team_points"), (35, "team_assists")):
        evidence = m4_ideas.build_evidence(idea_id, data)
        assert evidence["status"] == "available"
        chart = evidence["body_data"]["chart_data"]
        assert chart["rows"]
        top_label = chart["rows"][0]["label"]
        # Recompute the top row from exact game logs, independent of derived GP.
        player = next(p for p in bundle["players"] if p["last"] == top_label)
        logs = bundle["player_game_logs"][str(player["id"])]
        stat_key = "score" if idea_id == 16 else "assists"
        expected = sum(log[stat_key] for log in logs) / sum(log[key] for log in logs) * 100
        assert chart["rows"][0]["value"] == pytest.approx(expected)


def test_chart_family_audit_has_all_20_families_accessible(bundle):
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
    assert len(rendered_families) == 20
    assert set(m4_catalog.CHART_TYPES) - rendered_families == set()

    # The histogram family now has a real game-log calculation (#55).
    histogram = m4_ideas.build_evidence(55, bundle)
    assert histogram["status"] == "available"
    assert histogram["available"] is True
    bins = histogram["body_data"]["chart_data"]["bins"]
    assert len(bins) == 8 and sum(item["count"] for item in bins) > 50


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
    assert statuses == Counter({"available": 90})
    assert rendered == 90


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
    assert slope["status"] == "available"
    assert slope["body_data"]["chart_data"]["before_label"] == first["season_label"]
    assert slope["body_data"]["chart_data"]["after_label"] == second["season_label"]
    assert slope["body_data"]["chart_data"]["rows"]
    assert "2026" not in json.dumps(slope["body_data"]["chart_data"])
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
    assert usage["status"] == "available"
    assert "2026" in usage["headline"]
    points = usage["body_data"]["chart_data"]["points"]
    assert points
    assert any(point["x"] > 0 for point in points)
    assert any(point["y"] > 0 for point in points)
    # Assist-rate values are a real 0–100 scale; any zero is kept, not dropped.
    assert all(point["x"] >= 0 for point in points)
    assert any((player.get("stats") or {}).get("ast_pct") == 0 for player in bundle["players"])


def test_m8_new_player_game_log_and_history_calculations(bundle):
    # #78 Modern Center from completed historical player seasons.
    centers = m4_ideas.build_evidence(78, bundle)
    assert centers["status"] == "available"
    chart = centers["body_data"]["chart_data"]
    assert len(chart["x_labels"]) == 10
    assert len(chart["series"]) == 2
    assert all(len(series["points"]) == 10 for series in chart["series"])
    assert all(value is not None for series in chart["series"] for value in series["points"])

    # #57 player-level improvers across the two latest completed seasons.
    improvers = m4_ideas.build_evidence(57, bundle)
    assert improvers["status"] == "available"
    rows = improvers["body_data"]["chart_data"]["rows"]
    assert rows and all(row["after"] >= row["before"] for row in rows[:3])

    # #51/#52 window configurable and #56 focus player configurable.
    last5 = m4_ideas.build_evidence(51, bundle, {"window": 3, "qualified_only": True, "min_minutes": 12, "highlight_player_ids": []})
    assert last5["status"] == "available"
    assert len(last5["body_data"]["chart_data"]["series"][0]["points"]) == 2
    assert "last 3" in last5["subtitle"].lower()
    ts = m4_ideas.build_evidence(52, bundle, {"window": 4, "qualified_only": True, "min_minutes": 12, "highlight_player_ids": []})
    assert ts["status"] == "available"
    assert "last 4" in ts["subtitle"].lower()
    focus_player = bundle["players"][0]
    logs = bundle["player_game_logs"].get(str(focus_player["id"]))
    assert logs
    roller = m4_ideas.build_evidence(56, bundle, {"window": 5, "qualified_only": False, "min_minutes": 0, "highlight_player_ids": [focus_player["id"]]})
    assert roller["status"] == "available"
    assert roller["headline"].startswith(focus_player["last"])
    assert len(roller["body_data"]["chart_data"]["x_labels"]) == min(5, len(logs))

    # Exact minutes filter narrows the pool for #15/#16/#35.
    strict = m4_ideas.build_evidence(16, bundle, {"qualified_only": True, "min_minutes": 20, "highlight_player_ids": []})
    assert strict["status"] == "available"
    assert len(strict["body_data"]["chart_data"]["rows"]) <= 10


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
    assert result["counts"]["active"] == 90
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
    baseline = m4_discovery.rank(bundle, limit=90)
    assert any(candidate["id"] == 82 for candidate in baseline["candidates"])

    IdeaActivity.objects.create(idea=idea, kind="dismiss")
    dismissed = m4_discovery.rank(bundle, limit=90)
    assert not any(candidate["id"] == 82 for candidate in dismissed["candidates"])
    assert any(candidate["id"] == 82 and "dismiss" in candidate["summary"].lower() for candidate in dismissed["suppressed"])

    IdeaActivity.objects.all().delete()
    IdeaActivity.objects.create(idea=idea, kind="create")
    created = m4_discovery.rank(bundle, limit=90)
    assert not any(candidate["id"] == 82 for candidate in created["candidates"])
    assert any(candidate["id"] == 82 and "created" in candidate["summary"].lower() for candidate in created["suppressed"])

    IdeaActivity.objects.all().delete()
    IdeaFavorite.objects.create(idea=idea)
    IdeaActivity.objects.create(idea=idea, kind="saved_candidate")
    saved = m4_discovery.rank(bundle, limit=90)
    assert not any(candidate["id"] == 82 for candidate in saved["candidates"])
    assert any(candidate["id"] == 82 and candidate["suppressed"] == "saved" for candidate in saved["suppressed"])
    included = m4_discovery.rank(bundle, limit=90, include_saved=True)
    saved_candidate = next(candidate for candidate in included["candidates"] if candidate["id"] == 82)
    assert saved_candidate["saved"] is True

    IdeaActivity.objects.all().delete()
    IdeaFavorite.objects.filter(idea=idea).delete()
    IdeaActivity.objects.create(idea=idea, kind="preview")
    previewed = m4_discovery.rank(bundle, limit=90)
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
    assert payload["counts"]["available"] == 90
    assert payload["counts"]["partial"] == 0
    assert payload["counts"]["blocked"] == 0
    assert payload["counts"]["missing_source"] == 0
    assert payload["counts"]["missing_ingestion"] == 0
    assert payload["counts"]["implementation_gaps"] == 0
    assert len(payload["results"]) == 90
    assert len(payload["chart_types"]) == 20

    assert client.get("/studio-api/v1/m4/ideas/?q=faster").json()["count"] == 1
    assert client.get("/studio-api/v1/m4/ideas/?series=sunday").json()["count"] == 30
    assert client.get("/studio-api/v1/m4/ideas/?status=blocked").json()["count"] == 0
    assert client.get("/studio-api/v1/m4/ideas/?status=missing_source").json()["count"] == 0
    assert client.get("/studio-api/v1/m4/ideas/?status=missing_ingestion").json()["count"] == 0
    assert client.get("/studio-api/v1/m4/ideas/?favorite=1").json()["count"] == 0

    detail = client.get("/studio-api/v1/m4/ideas/1/")
    assert detail.status_code == 200
    detail_payload = detail.json()
    assert detail_payload["can_preview"] is True
    assert detail_payload["can_create"] is True
    assert detail_payload["idea"]["can_preview"] is True
    assert detail_payload["evidence"]["available"] is True
    assert detail_payload["config"]["game_id"]

    game_log_detail = client.get("/studio-api/v1/m4/ideas/15/").json()
    assert game_log_detail["can_preview"] is True
    assert game_log_detail["evidence"]["status"] == "available"
    assert game_log_detail["evidence"]["available"] is True

    preview = client.post(
        "/studio-api/v1/m4/ideas/1/preview/",
        data=json.dumps({}), content_type="application/json",
    )
    assert preview.status_code == 200
    preview_payload = preview.json()
    assert preview_payload["available"] is True
    assert 'class="m4-chart"' in preview_payload["html"]

    game_log_preview = client.post(
        "/studio-api/v1/m4/ideas/15/preview/",
        data=json.dumps({}), content_type="application/json",
    )
    assert game_log_preview.status_code == 200
    assert game_log_preview.json()["available"] is True
    assert 'class="m4-chart"' in game_log_preview.json()["html"]

    # Synthetic edge without cached game logs is rejected by create with 422.
    no_logs = deepcopy(bundle)
    no_logs.pop("player_game_logs", None)
    monkeypatch.setattr("analytics.m4_api.m3.get_current_bundle", lambda: no_logs)
    blocked_create = client.post(
        "/studio-api/v1/m4/ideas/15/create/",
        data="{}", content_type="application/json",
    )
    assert blocked_create.status_code == 422
    assert "sync_game_logs" in blocked_create.json()["error"]
    monkeypatch.setattr("analytics.m4_api.m3.get_current_bundle", lambda: bundle)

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

    matrix = client.get("/studio-api/v1/m4/matrix/")
    assert matrix.status_code == 200
    assert matrix.json()["counts"]["registered"] == 91
    assert matrix.json()["counts"]["custom"] == 1
    assert matrix.json()["counts"]["available"] == 91
    assert matrix.json()["counts"]["partial"] == 0
    assert matrix.json()["counts"]["blocked"] == 0
    assert matrix.json()["counts"]["missing_source"] == 0
    assert matrix.json()["counts"]["missing_ingestion"] == 0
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
    # Historical audit artifacts live in the real workspace data tree and are
    # read-only; a clean release checkout without them skips this audit test.
    root = Path(settings.VIDEOS_ROOT) / "data" / "exports" / "m4"
    files = sorted(root.glob("*/matrix.json"), key=lambda path: path.stat().st_mtime, reverse=True)
    if not files:
        pytest.skip("Run manage.py export_m4_matrix before the M4.1 audit test suite.")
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
