import json
from copy import deepcopy

import pytest
from django.test import Client

from analytics.models import DataSnapshot
from analytics.services import m3


def _team(team_id, name, short, mark, pace, diff, games=10, wins=6, losses=4, alias=""):
    return {
        "id": team_id,
        "team_season_id": team_id,
        "name": name,
        "alias": alias or short,
        "mark": mark,
        "code": mark,
        "tv_code": mark,
        "short": short,
        "games_played": games,
        "wins": wins,
        "losses": losses,
        "pace": pace,
        "ppp": 1.0 + diff / 2,
        "allowed_ppp": 1.0 - diff / 2,
        "ppp_diff": diff,
        "positional": {
            "guard_points_per_possession": 0.24,
            "allowed_guard_points_per_possession": 0.524,
            "forward_points_per_possession": 0.604,
            "allowed_forward_points_per_possession": 0.381,
            "center_points_per_possession": 0.231,
            "allowed_center_points_per_possession": 0.265,
        },
        "aggregate": {"efg": 0.573, "tov_pct": 0.16, "orb_pct": 0.30, "ft_rate": 0.25, "games": games},
    }


def _player(player_id, name, team_id, team, team_short, mark, usage, ts, minutes, attempts, pct, qualified=True):
    return {
        "id": player_id,
        "player_id": player_id,
        "name": name,
        "last": name.split()[-1],
        "team": team,
        "team_id": team_id,
        "team_short": team_short,
        "mark": mark,
        "position": "Guard",
        "qualified": qualified,
        "stats": {
            "usage_pct": usage,
            "ts_pct": ts,
            "time_played": minutes,
            "score": 12.0,
            "field_goals_three_attempted": attempts,
            "field_goals_three_percent": pct,
        },
    }


def _form_row(date_value, opponent, mark, diff):
    return {
        "date": date_value,
        "round": "18",
        "game_id": int(date_value.replace("-", "")),
        "opponent": opponent,
        "opponent_mark": mark,
        "opponent_short": opponent,
        "points": 80,
        "allowed": 80,
        "ppp_diff": diff,
    }


def synthetic_bundle(snapshot_id=1):
    oly = _team(12, "Olympiacos Piraeus", "Olympiacos", "OLY", 74.0, 0.114, wins=8, losses=2)
    pao = _team(13, "Panathinaikos AKTOR Athens", "Panathinaikos", "PAO", 75.0, 0.100, wins=7, losses=3)
    fbt = _team(9, "Fenerbahce Tarfin Istanbul", "Fenerbahce", "FBT", 75.5, 0.085, wins=7, losses=3)
    par = _team(15, "Partizan Mozzart Bet Belgrade", "Partizan", "PAR", 76.0, 0.039, wins=6, losses=4)
    dub = _team(23, "Dubai Basketball", "Dubai", "DUB", 78.0, 0.024, wins=6, losses=4)
    pbb = _team(14, "Paris Basketball", "Paris", "PBB", 77.0, -0.001, wins=5, losses=5)
    kba = _team(4, "Kosner Baskonia Vitoria-Gasteiz", "Baskonia", "KBA", 74.5, -0.095, wins=4, losses=6)
    asv = _team(10, "LDLC ASVEL Villeurbanne", "ASVEL", "ASV", 80.0, -0.132, wins=3, losses=7)
    asv["positional"] = {
        "guard_points_per_possession": 0.30, "allowed_guard_points_per_possession": 0.50,
        "forward_points_per_possession": 0.35, "allowed_forward_points_per_possession": 0.45,
        "center_points_per_possession": 0.20, "allowed_center_points_per_possession": 0.30,
    }
    asv["aggregate"] = {"efg": 0.45, "tov_pct": 0.18, "orb_pct": 0.25, "ft_rate": 0.2, "games": 10}
    dub["positional"] = {
        "guard_points_per_possession": 0.40, "allowed_guard_points_per_possession": 0.38,
        "forward_points_per_possession": 0.30, "allowed_forward_points_per_possession": 0.32,
        "center_points_per_possession": 0.25, "allowed_center_points_per_possession": 0.24,
    }
    dub["aggregate"] = {"efg": 0.54, "tov_pct": 0.15, "orb_pct": 0.28, "ft_rate": 0.22, "games": 10}
    teams = [oly, pao, fbt, par, dub, pbb, kba, asv]
    players = [
        _player(890, "Kendrick Nunn", 13, "Panathinaikos AKTOR Athens", "Panathinaikos", "PAN", 32.31, 0.6598, 24.03, 52, 39.0),
        _player(873, "Nadir Hifi", 14, "Paris Basketball", "Paris", "PRS", 38.53, 0.537, 23.0, 58, 36.0),
        _player(885, "Isaac Bonga", 12, "Olympiacos Piraeus", "Olympiacos", "OLY", 18.0, 0.60, 20.0, 26, 53.85),
        _player(799, "Marius Grigonis", 13, "Panathinaikos AKTOR Athens", "Panathinaikos", "PAN", 22.0, 0.58, 22.0, 61, 50.82),
        _player(801, "Theo Maledon", 12, "Olympiacos Piraeus", "Olympiacos", "OLY", 30.99, 0.6444, 23.0, 40, 40.0),
        _player(802, "Cameron Payne", 14, "Paris Basketball", "Paris", "PRS", 30.30, 0.5924, 21.37, 44, 38.0),
        _player(803, "Low Volume", 10, "LDLC ASVEL Villeurbanne", "ASVEL", "ASV", 12.0, 0.50, 10.0, 10, 40.0),
    ]
    fixtures = [
        {
            "id": 965, "api_id": 965, "date": "2026-12-18", "round": "18",
            "title": "Olympiacos vs Partizan",
            "home": "Olympiacos Piraeus", "away": "Partizan Mozzart Bet Belgrade",
            "home_id": 12, "away_id": 15, "home_short": "Olympiacos", "away_short": "Partizan",
            "home_mark": "OLY", "away_mark": "PAR", "status": "confirmed upcoming",
        },
        {
            "id": 963, "api_id": 963, "date": "2026-12-18", "round": "18",
            "title": "Baskonia vs Paris",
            "home": "Kosner Baskonia Vitoria-Gasteiz", "away": "Paris Basketball",
            "home_id": 4, "away_id": 14, "home_short": "Baskonia", "away_short": "Paris",
            "home_mark": "KBA", "away_mark": "PBB", "status": "confirmed upcoming",
        },
        {
            "id": 968, "api_id": 968, "date": "2026-12-17", "round": "18",
            "title": "ASVEL vs Dubai",
            "home": "LDLC ASVEL Villeurbanne", "away": "Dubai Basketball",
            "home_id": 10, "away_id": 23, "home_short": "ASVEL", "away_short": "Dubai",
            "home_mark": "ASV", "away_mark": "DUB", "status": "confirmed upcoming",
        },
    ]
    week = {
        "start": "2026-12-14", "end": "2026-12-20", "label": "14–20 Dec 2026",
        "rounds": ["17", "18"], "is_double_round": True,
        "games": fixtures, "game_count": len(fixtures),
    }
    forms = {
        "10": [
            _form_row("2026-11-17", "Fenerbahce", "FBT", -0.4294),
            _form_row("2026-11-20", "Anadolu Efes", "EFS", -0.3375),
            _form_row("2026-11-24", "Milano", "MIL", -0.0481),
            _form_row("2026-12-04", "Olympiacos", "OLY", -0.2102),
            _form_row("2026-12-10", "Hapoel", "HTA", -0.3777),
        ],
        "23": [
            _form_row("2026-11-17", "Anadolu Efes", "EFS", 0.0669),
            _form_row("2026-11-19", "Maccabi", "MTA", 0.0853),
            _form_row("2026-11-25", "Partizan", "PAR", -0.1722),
            _form_row("2026-12-04", "Zalgiris", "ZAL", 0.2399),
            _form_row("2026-12-11", "Besiktas", "BJK", 0.2806),
        ],
    }
    for team in teams:
        forms.setdefault(str(team["id"]), [
            _form_row("2026-11-17", "A", "AAA", 0.01),
            _form_row("2026-11-20", "B", "BBB", 0.02),
            _form_row("2026-11-24", "C", "CCC", 0.03),
            _form_row("2026-12-04", "D", "DDD", 0.04),
            _form_row("2026-12-10", "E", "EEE", 0.05),
        ])
    return {
        "schema": 1,
        "generated_at": "2026-12-14T10:00:00+02:00",
        "season": {"api_id": 6, "title": "2026-2027", "code": "E2026", "label": "2026–27"},
        "snapshot": {
            "id": snapshot_id, "created_at": "2026-12-13T18:51:02+00:00",
            "season_title": "2026-2027", "season_api_id": 6, "status": "success",
            "counts": {"teams": 8, "players": 7, "completed_games": 80, "upcoming_games": 3},
            "quality": {}, "is_current": True,
        },
        "source": {
            "label": "Catch & Stats", "data_date": "13 Dec 2026", "season_label": "2026–27",
            "snapshot_id": snapshot_id, "snapshot_created_at": "2026-12-13T18:51:02+00:00",
        },
        "teams": teams,
        "players": players,
        "fixtures": fixtures,
        "weeks": [week],
        "form": {"by_team_id": forms, "window_max": 12},
    }


def test_pace_evidence_uses_data_driven_top_three_and_approved_headline():
    bundle = synthetic_bundle()
    evidence = m3.build_evidence("pace_vs_ppp", bundle)
    assert evidence["headline"] == "The Best Differentials Come at a Slower Pace"
    assert evidence["available"] is True
    assert "Olympiacos +11.4" in evidence["body_data"]["labels"].values()
    assert evidence["body_data"]["top3"] == [12, 13, 9]
    assert evidence["sample_text"].startswith("8 teams")


def test_pace_evidence_suppresses_claim_when_top_three_not_below_median():
    bundle = synthetic_bundle()
    for team in bundle["teams"]:
        team["pace"] = 80.0
    evidence = m3.build_evidence("pace_vs_ppp", bundle)
    assert "Slower Pace" not in evidence["headline"]
    assert "Olympiacos Leads the Differential Race" in evidence["headline"]
    assert any("not all below the median" in warning for warning in evidence["warnings"])


def test_usage_evidence_plots_percent_scale_and_keeps_nunn_hifi():
    bundle = synthetic_bundle()
    evidence = m3.build_evidence("usage_vs_ts", bundle)
    assert evidence["headline"] == "Nunn Leads High-Usage Scorers in True Shooting"
    rows = {row["id"]: row for row in evidence["body_data"]["rows"]}
    assert rows[890]["ts"] == pytest.approx(65.98, abs=0.01)
    assert evidence["body_data"]["median_ts"] > 40
    assert evidence["body_data"]["labels"][890] == "Nunn 66.0%"
    assert evidence["body_data"]["labels"][873] == "Hifi 53.7%"
    assert "66.0%" in evidence["subtitle"] or "66.0%" in evidence["findings"][0]


def test_three_point_evidence_uses_accuracy_and_volume_leaders():
    bundle = synthetic_bundle()
    evidence = m3.build_evidence("three_point_snipers", bundle)
    assert evidence["headline"] == "Bonga Leads in Accuracy. Grigonis Brings the Volume."
    assert evidence["body_data"]["labels"][885] == "Bonga 53.9% · 26 3PA"
    assert evidence["body_data"]["labels"][799] == "Grigonis 50.8% · 61 3PA"


def test_team_matchup_defaults_to_olympiacos_partizan_and_has_clean_takeaway():
    bundle = synthetic_bundle()
    evidence = m3.build_evidence("team_matchup", bundle)
    assert evidence["headline"] == "Olympiacos vs Partizan: The Efficiency Gap"
    assert evidence["body_data"]["fixture"]["id"] == 965
    assert "pairs the stronger differential" in evidence["body_data"]["takeaway"]
    assert evidence["config"]["metrics"] == ["ppp", "allowed_ppp", "efg"]
    assert "ORTG" not in evidence["headline"] + evidence["subtitle"]


def test_positional_matchup_auto_picks_forward_and_states_denominator():
    bundle = synthetic_bundle()
    evidence = m3.build_evidence("positional_matchup", bundle)
    assert evidence["headline"] == "Baskonia's Forwards Take Center Stage"
    assert evidence["resolved"]["featured_position"] == "forward"
    assert evidence["body_data"]["featured_key"] == "forward"
    assert "points per team possession" in evidence["units"].lower()
    assert "bright spot" in evidence["body_data"]["takeaway"]
    assert "edge" not in evidence["body_data"]["takeaway"].lower()


def test_recent_form_g5_labels_are_individual_game_values_not_averages():
    bundle = synthetic_bundle()
    evidence = m3.build_evidence("recent_form", bundle)
    assert evidence["headline"] == "Dubai and ASVEL: A 38.1-Point Gap per 100"
    html = m3.render_evidence_html(evidence, evidence["headline"], evidence["subtitle"])
    assert "G5 ASV -37.8" in html
    assert "G5 DUB +28.1" in html
    assert "Five-game average" in html
    assert "-28.1" in html
    assert "+10.0" in html


def test_recent_form_window_change_updates_labels_and_requires_full_window():
    bundle = synthetic_bundle()
    evidence = m3.build_evidence("recent_form", bundle, {"form_window": 3})
    assert evidence["available"] is True
    html = m3.render_evidence_html(evidence, evidence["headline"], evidence["subtitle"])
    assert "G3 ASV" in html and "G3 DUB" in html
    short_bundle = deepcopy(bundle)
    short_bundle["form"]["by_team_id"]["10"] = short_bundle["form"]["by_team_id"]["10"][:2]
    unavailable = m3.build_evidence("recent_form", short_bundle, {
        "week_start": "2026-12-14", "game_id": 968, "form_window": 5,
    })
    assert unavailable["available"] is False
    assert "needs 5 completed games" in " ".join(unavailable["warnings"])


def test_config_normalization_clamps_and_filters_invalid_ids():
    bundle = synthetic_bundle()
    config = m3.normalize_config("pace_vs_ppp", bundle, {
        "min_games": 999,
        "highlight_team_ids": [12, 12, 999, 13, 9, 15],
        "show_median": "false",
    })
    assert config["min_games"] == 30
    assert config["highlight_team_ids"] == [12, 13, 9]
    assert config["show_median"] is False


def test_default_fixture_selection_is_role_specific():
    bundle = synthetic_bundle()
    assert m3.pick_default_game(bundle, "2026-12-14", "team_matchup") == 965
    assert m3.pick_default_game(bundle, "2026-12-14", "positional_matchup") == 963
    assert m3.pick_default_game(bundle, "2026-12-14", "recent_form") == 968


def test_captions_are_deterministic_and_traceable():
    bundle = synthetic_bundle()
    evidence = m3.build_evidence("usage_vs_ts", bundle)
    first = m3.generate_captions(evidence)
    second = m3.generate_captions(evidence)
    assert first == second
    assert "Source: Catch & Stats" in first["instagram"]
    assert "Filters:" in first["instagram"]
    assert first["instagram"] != first["facebook"]
    changed = m3.generate_captions(evidence, "A custom headline")
    assert "A custom headline" in changed["instagram"]
    assert changed["instagram"] != first["instagram"]


def test_evidence_signature_changes_when_inputs_change():
    bundle = synthetic_bundle()
    base = m3.build_evidence("team_matchup", bundle)
    changed = m3.build_evidence("team_matchup", bundle, {"metrics": ["ppp", "efg"]})
    assert base["signature"] != changed["signature"]


@pytest.mark.django_db
def test_m3_project_api_create_preview_save_and_render(monkeypatch):
    snapshot = DataSnapshot.objects.create(
        season_title="2026-2027", season_api_id=6, is_current=True,
        status="success", counts={"teams": 8}, quality={},
    )
    bundle = synthetic_bundle(snapshot_id=snapshot.id)
    monkeypatch.setattr("analytics.m3_api.m3.get_current_bundle", lambda: bundle)
    monkeypatch.setattr("analytics.m3_api._api_connected", lambda: (False, "offline test"))
    client = Client()

    options = client.get("/studio-api/v1/m3/options/")
    assert options.status_code == 200
    payload = options.json()
    assert len(payload["templates"]) == 6
    assert payload["weeks"][0]["is_double_round"] is True
    assert payload["status"]["api"]["connected"] is False

    created = client.post(
        "/studio-api/v1/m3/projects/",
        data=json.dumps({"template_key": "team_matchup"}),
        content_type="application/json",
    )
    assert created.status_code == 201, created.content
    project = created.json()["project"]
    assert project["headline"] == "Olympiacos vs Partizan: The Efficiency Gap"
    assert project["snapshot_id"] == snapshot.id
    assert project["options"]["teams"]
    project_id = project["id"]

    listing = client.get("/studio-api/v1/m3/projects/")
    assert listing.status_code == 200
    assert listing.json()["results"][0]["id"] == project_id

    preview = client.post(
        f"/studio-api/v1/m3/projects/{project_id}/preview/",
        data=json.dumps({"headline": "Olympiacos Control the Glass", "config": {"metrics": ["ppp", "efg"]}}),
        content_type="application/json",
    )
    assert preview.status_code == 200, preview.content
    preview_payload = preview.json()
    assert "Olympiacos Control the Glass" in preview_payload["html"]
    assert preview_payload["custom"]["headline"] is True
    assert preview_payload["evidence"]["config"]["metrics"] == ["ppp", "efg"]

    saved = client.post(
        f"/studio-api/v1/m3/projects/{project_id}/save/",
        data=json.dumps({"headline": "Olympiacos Control the Glass", "config": {"metrics": ["ppp", "efg"]}}),
        content_type="application/json",
    )
    assert saved.status_code == 200, saved.content
    saved_project = saved.json()["project"]
    assert saved_project["headline"] == "Olympiacos Control the Glass"
    assert saved_project["claims_stale"] is True

    reset = client.post(
        f"/studio-api/v1/m3/projects/{project_id}/save/",
        data=json.dumps({"headline": "", "config": {"metrics": ["ppp", "efg"]}}),
        content_type="application/json",
    )
    assert reset.status_code == 200
    assert reset.json()["project"]["claims_stale"] is False
    assert reset.json()["project"]["headline"] == "Olympiacos vs Partizan: The Efficiency Gap"

    detail = client.get(f"/studio-api/v1/m3/projects/{project_id}/")
    assert detail.status_code == 200
    assert detail.json()["project"]["exports"] == []

    render = client.get(f"/studio/render/{project_id}/")
    assert render.status_code == 200
    assert b"Olympiacos vs Partizan" in render.content


@pytest.mark.django_db
def test_m3_saved_project_does_not_change_after_global_snapshot_refresh(monkeypatch):
    first = DataSnapshot.objects.create(
        season_title="2026-2027", season_api_id=6, is_current=True,
        status="success", counts={}, quality={},
    )
    bundle = synthetic_bundle(snapshot_id=first.id)
    monkeypatch.setattr("analytics.m3_api.m3.get_current_bundle", lambda: bundle)
    client = Client()
    created = client.post(
        "/studio-api/v1/m3/projects/",
        data=json.dumps({"template_key": "pace_vs_ppp"}),
        content_type="application/json",
    )
    assert created.status_code == 201
    project = created.json()["project"]
    original_headline = project["headline"]
    original_signature = project["evidence_signature"]

    DataSnapshot.objects.create(
        season_title="2026-2027", season_api_id=6, is_current=True,
        status="success", counts={}, quality={},
    )
    detail = client.get(f"/studio-api/v1/m3/projects/{project['id']}/").json()["project"]
    assert detail["headline"] == original_headline
    assert detail["evidence_signature"] == original_signature
    assert detail["stale"]["snapshot_changed"] is True
    assert detail["stale"]["is_stale"] is True


@pytest.mark.django_db
def test_m3_export_uses_saved_renderer_and_blocks_unavailable_evidence(monkeypatch):
    snapshot = DataSnapshot.objects.create(
        season_title="2026-2027", season_api_id=6, is_current=True,
        status="success", counts={}, quality={},
    )
    bundle = synthetic_bundle(snapshot_id=snapshot.id)
    monkeypatch.setattr("analytics.m3_api.m3.get_current_bundle", lambda: bundle)
    captured = {}

    def fake_export(project, evidence, html):
        captured["html"] = html
        captured["headline"] = project.headline
        return {
            "ok": True,
            "export": {
                "id": 77, "url": "/studio-exports/m3/test.png", "path": "test.png",
                "phone_url": "/studio-exports/m3/test_390.png", "phone_path": "test_390.png",
                "html_path": "test.html", "width": 1080, "height": 1350,
                "created_at": "2026-12-14T12:00:00+02:00", "metadata": {},
            },
        }

    monkeypatch.setattr("analytics.m3_api._export_png", fake_export)
    client = Client()
    created = client.post(
        "/studio-api/v1/m3/projects/",
        data=json.dumps({"template_key": "team_matchup"}),
        content_type="application/json",
    )
    project_id = created.json()["project"]["id"]
    exported = client.post(
        f"/studio-api/v1/m3/projects/{project_id}/export/",
        data=json.dumps({"headline": "A Custom Export Headline"}),
        content_type="application/json",
    )
    assert exported.status_code == 200, exported.content
    assert captured["headline"] == "A Custom Export Headline"
    assert "A Custom Export Headline" in captured["html"]

    unavailable = client.post(
        f"/studio-api/v1/m3/projects/{project_id}/save/",
        data=json.dumps({"config": {"min_games": 40}}),
        content_type="application/json",
    )
    assert unavailable.status_code == 200
    blocked = client.post(
        f"/studio-api/v1/m3/projects/{project_id}/export/",
        data=json.dumps({}),
        content_type="application/json",
    )
    assert blocked.status_code == 422
    assert "at least 40 completed games" in blocked.json()["error"].lower()


@pytest.mark.django_db
def test_m3_mutations_require_csrf():
    client = Client(enforce_csrf_checks=True)
    response = client.post(
        "/studio-api/v1/m3/projects/",
        data=json.dumps({"template_key": "pace_vs_ppp"}),
        content_type="application/json",
    )
    assert response.status_code == 403
