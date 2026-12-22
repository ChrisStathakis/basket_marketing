"""M8 Phase 14 independent audit tests.

Independent metric/unit/filter verification, quarter/overtime reconciliation,
player-transfer handling, upstream data identity/fixture/date checks and the
machine-readable 90-ID audit matrix. Synthetic edge cases are isolated inside
tests and never modify public validation projects or exports.
"""
from __future__ import annotations

import gzip
import json
import math
from copy import deepcopy
from datetime import date, datetime, timezone
from pathlib import Path
from statistics import mean, pstdev
from zoneinfo import ZoneInfo

import pytest
from django.conf import settings
from django.test import Client

from analytics.models import DataSnapshot
from analytics.services import m3, m4_catalog, m4_ideas, m5_matchups, m7_generate
from content.models import Project

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "m4_bundle.json.gz"
TZ = ZoneInfo("Europe/Athens")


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


def test_ppp_scored_allowed_and_positional_denominators_are_exact(bundle):
    for team in bundle["teams"]:
        aggregate = team["aggregate"]
        assert aggregate["possessions"] > 0
        # Source PPP equals aggregate points / possessions to source precision.
        assert team["ppp"] == pytest.approx(aggregate["points"] / aggregate["possessions"], abs=1e-3)
        assert team["ppp_diff"] == pytest.approx(team["ppp"] - team["allowed_ppp"], abs=1e-6)
        positional = team["positional"]
        off_keys = ("guard_points_per_possession", "forward_points_per_possession", "center_points_per_possession")
        def_keys = ("allowed_guard_points_per_possession", "allowed_forward_points_per_possession", "allowed_center_points_per_possession")
        off_sum = sum(positional[key] for key in off_keys)
        def_sum = sum(positional[key] for key in def_keys)
        assert off_sum == pytest.approx(team["ppp"], abs=1e-3)
        assert def_sum == pytest.approx(team["allowed_ppp"], abs=1e-3)
        shares = team["shares"]
        assert sum(shares[key] for key in ("guard_share", "forward_share", "center_share")) == pytest.approx(1.0, abs=1e-6)
        assert sum(shares[key] for key in ("allowed_guard_share", "allowed_forward_share", "allowed_center_share")) == pytest.approx(1.0, abs=1e-6)
        keys_off = ("guard_share", "forward_share", "center_share")
        for key in keys_off:
            pos_key = key.replace("_share", "_points_per_possession")
            assert shares[key] == pytest.approx(positional[pos_key] / off_sum, abs=1e-9)
    # Units/disclosure: positional PPP is team-possession based, never individual.
    idea48 = m4_ideas.build_evidence(48, bundle)
    assert "team possession" in idea48["units"].lower() or "points per possession" in idea48["units"].lower()
    assert "same scale" in idea48["body_data"]["chart_data"]["note"].lower()
    assert "fixture" in idea48["body_data"]["chart_data"]
    # No ORTG vs DRTG scatter anywhere in the canonical registry.
    banned_axes = {"ortg", "drtg", "offensive_rating", "defensive_rating"}
    for spec in m4_catalog.load_registry():
        params = spec.get("params") or {}
        if spec["chart_type"] in ("scatter", "quadrant"):
            assert params.get("x") not in banned_axes, spec["id"]
            assert params.get("y") not in banned_axes, spec["id"]


def test_shooting_percentages_reconcile_from_completed_game_totals(bundle):
    checked_teams = 0
    for team in bundle["teams"]:
        logs = bundle["team_game_logs"].get(str(team["id"])) or []
        assert logs
        agg = {
            "fgm": sum(log["stats"]["field_goals_made_total"] for log in logs),
            "fga": sum(log["stats"]["field_goals_attempted_total"] for log in logs),
            "fgm3": sum(log["stats"]["field_goals_made_three"] for log in logs),
            "fga3": sum(log["stats"]["field_goals_attempted_three"] for log in logs),
            "fta": sum(log["stats"]["free_throws_attempted"] for log in logs),
            "pts": sum(log["points"] for log in logs),
            "orb": sum(log["stats"]["offensiverebounds"] for log in logs),
            "tov": sum(log["stats"]["turnovers"] for log in logs),
        }
        assert agg["fga"] > 0 and agg["fgm"] > 0
        efg = (agg["fgm"] + 0.5 * agg["fgm3"]) / agg["fga"]
        ts = agg["pts"] / (2 * (agg["fga"] + 0.44 * agg["fta"]))
        tov_pct = agg["tov"] / (agg["fga"] + 0.44 * agg["fta"] + agg["tov"])
        three_rate = agg["fga3"] / agg["fga"]
        assert team["aggregate"]["efg"] == pytest.approx(efg, abs=1e-9)
        assert team["aggregate"]["ts_pct"] == pytest.approx(ts, abs=1e-9)
        assert team["aggregate"]["tov_pct"] == pytest.approx(tov_pct, abs=1e-9)
        assert team["aggregate"]["three_rate"] == pytest.approx(three_rate, abs=1e-9)
        checked_teams += 1
    assert checked_teams == 20
    # Player effective FG% reconciles from source totals and shooting percentages.
    checked_players = 0
    for player in bundle["players"]:
        stats = player["stats"]
        two_a = stats.get("field_goals_two_attempted") or 0
        three_a = stats.get("field_goals_three_attempted") or 0
        if two_a + three_a <= 0 or stats.get("efg_pct") is None:
            continue
        two_pct = stats.get("field_goals_two_percent") or 0
        three_pct = stats.get("field_goals_three_percent") or 0
        makes3 = three_a * three_pct / 100
        makes = two_a * two_pct / 100 + makes3
        calc = (makes + 0.5 * makes3) / (two_a + three_a)
        assert calc == pytest.approx(stats["efg_pct"], abs=0.001)
        # True shooting: derived games from source attempt ratios; source rounded to 4 decimals.
        games = stats.get("derived_games")
        fta = stats.get("free_throws_attempted") or 0
        if games and stats.get("score") is not None and stats.get("ts_pct") is not None and (two_a + three_a + 0.44 * fta) > 0:
            ts_calc = (stats["score"] * games) / (2 * (two_a + three_a + 0.44 * fta))
            assert ts_calc == pytest.approx(stats["ts_pct"], abs=0.01)
        checked_players += 1
    assert checked_players > 250


def test_quarter_and_overtime_splits_reconcile_and_are_disclosed(bundle):
    ot_games = {}
    for team_key, logs in bundle["team_game_logs"].items():
        for log in logs:
            quarters = log["quarters_team"]
            assert len(quarters) == 4
            regulation = sum(quarters)
            assert log["regulation_points"] == pytest.approx(regulation)
            assert log["points"] == pytest.approx(regulation + log["overtime_points"], abs=0.01)
            assert log["overtime_points"] == pytest.approx(max(0.0, log["points"] - regulation), abs=0.01)
            assert log["overtime_detected"] == (log["overtime_points"] > 0.01 or bool(log["extra_periods"]))
            if log["overtime_detected"]:
                ot_games.setdefault(log["game_id"], []).append(log)
            # Half and quarter margins stay in regulation.
            margins = log["quarter_margins"]
            assert sum(log["half_margins"]) == pytest.approx(sum(margins))
    # Source extra_periods is 0 on OT rows; Studio detects them from score/quarter difference.
    assert len(ot_games) >= 9
    for game_id, rows in ot_games.items():
        assert len(rows) == 2
        assert rows[0]["regulation_points"] == pytest.approx(rows[1]["regulation_points"])
        final_margin = rows[0]["points"] - rows[1]["points"]
        ot_margin = rows[0]["overtime_points"] - rows[1]["overtime_points"]
        assert final_margin == pytest.approx(ot_margin)
    # Quarter/half evidence carries explicit regulation/overtime disclosure.
    for idea_id in (61, 62):
        ev = m4_ideas.build_evidence(idea_id, bundle)
        assert "overtime points are excluded" in ev["body_data"]["chart_data"]["note"].lower()
    half = m4_ideas.build_evidence(63, bundle)
    assert "overtime points are excluded" in half["body_data"]["chart_data"]["note"].lower()
    for idea_id in (64, 65):
        ev = m4_ideas.build_evidence(idea_id, bundle)
        joined = " ".join(ev.get("warnings") or []).lower()
        assert "overtime" in joined and "regulation" in joined


def test_rolling_form_uses_last_five_completed_games_only(bundle):
    upcoming_ids = {fixture["id"] for fixture in bundle["fixtures"]}
    log_ids = {log["game_id"] for logs in bundle["team_game_logs"].values() for log in logs}
    assert not (upcoming_ids & log_ids)
    assert len(log_ids) == 160
    form = (bundle.get("form") or {}).get("by_team_id") or {}
    for team_key, rows in form.items():
        assert len(rows) <= 12
        assert all(row["game_id"] not in upcoming_ids for row in rows)
        assert [row["date"] for row in rows] == sorted(row["date"] for row in rows)
        team_logs = bundle["team_game_logs"].get(team_key) or []
        assert len(rows) == min(12, len(team_logs))
    ev = m4_ideas.build_evidence(60, bundle)
    chart = ev["body_data"]["chart_data"]
    assert chart["x_labels"] == ["G1", "G2", "G3", "G4", "G5"]
    assert "completed games only" in ev["sample_text"].lower()
    fixture = m4_ideas._game_by_id(bundle, m4_ideas.default_config(60, bundle)["game_id"])
    teams = m4_ideas._team_map(bundle)
    for series in chart["series"]:
        team = teams[fixture["home_id"]] if series["label"] == teams[fixture["home_id"]]["short"] else teams[fixture["away_id"]]
        logs = sorted(bundle["team_game_logs"][str(team["id"])], key=lambda log: (log["date"], log["game_api_id"]))[-5:]
        expected = [((log["stats"]["offensive_rating"] - log["stats"]["defensive_rating"]) / 100) for log in logs]
        assert series["points"] == pytest.approx(expected, abs=1e-6)


def test_player_transfers_and_multi_team_seasons_are_handled(bundle):
    history = bundle["history"]["player_seasons"]
    multi = {}
    for row in history:
        multi.setdefault((row["player_id"], row["season"]), []).append(row)
    duplicates = [rows for rows in multi.values() if len(rows) > 1]
    assert duplicates, "Expected real multi-team player-season rows in historical data"
    # Line-series aggregation yields one point per season, weighted by games, no duplicate labels.
    first_dup = duplicates[0]
    pid = first_dup[0]["player_id"]
    player_rows = [row for row in history if row["player_id"] == pid]
    series = m4_ideas._history_player_series(player_rows, "score", min_games=1)
    labels = [item["season"] for item in series]
    assert len(labels) == len(set(labels))
    for item in series:
        season_rows = [row for row in player_rows if row["season"] == item["season"]]
        total_games = sum(row["games"] for row in season_rows)
        expected = sum(row["score"] * row["games"] for row in season_rows) / total_games
        assert item["value"] == pytest.approx(expected)
    # #57 matches by source player id across teams and combines multi-team seasons weighted by games.
    seasons = sorted(bundle["history"]["seasons"], key=lambda row: row["season"])
    first_season, second_season = seasons[-2]["season"], seasons[-1]["season"]
    expected = {}
    grouped: dict[int, dict[str, list[dict]]] = {}
    for row in history:
        if row["season"] in (first_season, second_season):
            grouped.setdefault(row["player_id"], {}).setdefault(row["season"], []).append(row)
    for pid, seasons_map in grouped.items():
        if first_season not in seasons_map or second_season not in seasons_map:
            continue
        def weighted(rows):
            games = sum(row["games"] for row in rows)
            return sum(row["score"] * row["games"] for row in rows) / games, games
        before, games_before = weighted(seasons_map[first_season])
        after, games_after = weighted(seasons_map[second_season])
        if games_before >= 5 and games_after >= 5:
            expected[pid] = (after - before, before, after)
    assert len(expected) > 100
    ev = m4_ideas.build_evidence(57, bundle)
    rows = ev["body_data"]["chart_data"]["rows"]
    assert len(rows) == 10
    top_expected = sorted(expected.values(), key=lambda item: item[0], reverse=True)[:10]
    for row, (change, before, after) in zip(rows, top_expected):
        assert row["after"] - row["before"] == pytest.approx(change, abs=0.02)
        assert row["before"] == pytest.approx(before, abs=0.02)
        assert row["after"] == pytest.approx(after, abs=0.02)
    # One transfer player across seasons exists and is matched by id even when team changes.
    transfer_found = False
    for pid, seasons_map in grouped.items():
        if first_season in seasons_map and second_season in seasons_map:
            teams_before = {row["team"] for row in seasons_map[first_season]}
            teams_after = {row["team"] for row in seasons_map[second_season]}
            if teams_before.isdisjoint(teams_after):
                transfer_found = True
                assert pid in expected
    assert transfer_found
    assert "source player id" in " ".join(ev["qualifications"]).lower()
    assert "weighted by games" in " ".join(ev["qualifications"]).lower()


def test_history_completed_only_and_modern_center_aggregation(bundle):
    seasons = bundle["history"]["seasons"]
    assert len(seasons) == 10
    assert all(season["complete"] for season in seasons)
    assert all(season["season"] != "2026-2027" for season in seasons)
    labels = [season["season_label"] for season in seasons]
    for idea_id in (10, 30, 75, 77):
        ev = m4_ideas.build_evidence(idea_id, bundle)
        chart_labels = ev["body_data"]["chart_data"].get("x_labels") or []
        assert chart_labels == labels, idea_id
    centers = m4_ideas.build_evidence(78, bundle)
    assert centers["status"] == "available"
    chart = centers["body_data"]["chart_data"]
    assert chart["x_labels"] == labels
    assert len(chart["series"]) == 2
    # Independently recompute center 3PA and assists per team game for first/last seasons.
    rows = bundle["history"]["player_seasons"]
    for index, season in [(0, seasons[0]["season"]), (-1, seasons[-1]["season"])]:
        season_rows = [row for row in rows if row["season"] == season and "center" in str(row.get("position") or "").lower() and (row.get("games") or 0) > 0]
        teams = sorted({row["team"] for row in season_rows})
        three = mean([sum(row.get("three_attempts_per_game") or 0 for row in season_rows if row["team"] == team) for team in teams])
        assists = mean([sum(row.get("assists") or 0 for row in season_rows if row["team"] == team) for team in teams])
        assert chart["series"][0]["points"][index] == pytest.approx(three, abs=0.02)
        assert chart["series"][1]["points"][index] == pytest.approx(assists, abs=0.02)


def test_fixtures_completion_dedup_athens_dates_and_double_rounds(bundle):
    fixtures = bundle["fixtures"]
    assert len(fixtures) == 220
    keys = [(row["date"], str(row["round"]), row["home_id"], row["away_id"]) for row in fixtures]
    assert len(keys) == len(set(keys))
    assert all(row["status"] == "confirmed upcoming" for row in fixtures)
    completed_ids = {log["game_id"] for logs in bundle["team_game_logs"].values() for log in logs}
    assert not ({row["id"] for row in fixtures} & completed_ids)
    for week in bundle["weeks"]:
        start = date.fromisoformat(week["start"])
        end = date.fromisoformat(week["end"])
        assert start.weekday() == 0 and end.weekday() == 6
        assert (end - start).days == 6
        assert week["game_count"] == len(week["games"])
        assert week["is_double_round"] == (len(week["rounds"]) > 1)
        for game in week["games"]:
            game_date = date.fromisoformat(game["date"])
            assert start <= game_date <= end
    # Double round detected via real two-round Athens Monday-Sunday window.
    week_options = m5_matchups.available_weeks(bundle)
    assert len(week_options) == 18
    double_weeks = [week for week in week_options if week.get("is_double_round")]
    assert double_weeks and any(week["start"] == "2026-12-14" for week in double_weeks)
    assert any(week.get("empty") for week in week_options)
    # Synthetic duplicate/played/ambiguous fixture exclusions are honest and deduplicated.
    synthetic = deepcopy(bundle)
    original = next(row for row in synthetic["fixtures"] if row["date"].startswith("2026-12-14") or row["date"].startswith("2026-12-15"))
    duplicate = {**original, "id": 999901}
    played = {**next(row for row in synthetic["fixtures"] if row["id"] != original["id"]), "id": 999902, "status": "played"}
    ambiguous = {**next(row for row in synthetic["fixtures"] if row["id"] not in (original["id"], played["id"])), "id": 999903, "home_id": None}
    synthetic["fixtures"] = synthetic["fixtures"] + [duplicate, played, ambiguous]
    verified, excluded = m7_generate._verify_week_fixtures(
        synthetic, date(2026, 12, 14), date(2026, 12, 20), date(2026, 12, 14),
    )
    verified_ids = {brief["id"] for brief, _ in verified}
    assert original["id"] in verified_ids
    assert 999901 not in verified_ids and 999902 not in verified_ids and 999903 not in verified_ids
    reasons = {row["id"]: row["reason"].lower() for row in excluded}
    assert "duplicate" in reasons[999901]
    assert "played" in reasons[999902]
    assert "ambiguous" in reasons[999903]
    # Athens date boundary: UTC late evening is already the next day in Athens.
    utc_time = datetime(2026, 12, 15, 22, 30, tzinfo=timezone.utc)
    athens_date = utc_time.astimezone(TZ).date()
    assert athens_date == date(2026, 12, 16)
    assert m7_generate.next_wednesday(date(2026, 12, 15)) == date(2026, 12, 16)
    assert m7_generate.next_wednesday(date(2026, 12, 16)) == date(2026, 12, 16)
    with pytest.raises(m7_generate.M7Error):
        m7_generate._target_wednesday("2026-12-17")
    assert settings.TIME_ZONE == "Europe/Athens"
    assert m7_generate._resolve_publication_week(bundle, "2026-12-13", date(2026, 12, 14))["week_start"] == date(2026, 12, 14)
    assert m7_generate._resolve_publication_week(bundle, "2026-12-20", date(2026, 12, 14))["week_start"] == date(2026, 12, 21)
    with pytest.raises(m7_generate.M7Error):
        m7_generate._resolve_publication_week(bundle, "2026-12-14", date(2026, 12, 14))


def test_qualification_filters_units_and_exact_game_log_formulas(bundle):
    for idea_id in (15, 16, 32, 35, 51, 52, 55, 56):
        ev = m4_ideas.build_evidence(idea_id, bundle)
        assert ev["status"] == "available", idea_id
        assert ev["available"] is True
        assert ev["units"] and ev["sample_text"]
        assert any("completed games" in item.lower() or "completed game" in item.lower() for item in ev["qualifications"])
        labels = [item["label"] for item in ev["filters"]["items"]]
        assert "Min 5 GP qualification" in labels, idea_id
        assert "Min minutes per game" in labels, idea_id
        if idea_id in (51, 52, 56):
            controls = {control["key"]: control for control in m4_ideas.get_spec(idea_id)["filters"]}
            assert "window" in controls
            assert controls["window"]["min"] == 3 and controls["window"]["max"] == 20
    # Synthetic exact formulas from game logs: #15 scoring SD and #51/#52/#56.
    logs = _player_game_logs_for(bundle)
    top = max(
        ((player, rows) for player, rows in logs),
        key=lambda item: (safe_score(item[1])),
    )
    player, player_logs = top
    scores = [log["score"] for log in player_logs]
    sd = pstdev(scores)
    ev15 = m4_ideas.build_evidence(15, bundle)
    points = ev15["body_data"]["chart_data"]["points"]
    point = max(points, key=lambda item: item["x"])
    assert point["x"] == pytest.approx(safe_score(player_logs), abs=0.11)
    assert point["y"] == pytest.approx(sd, abs=1e-6)
    src_player = next(p for p in bundle["players"] if p["id"] == player["id"])
    assert src_player["stats"].get("cv") is not None
    assert point["y"] != pytest.approx((src_player["stats"].get("score") or 0) * (src_player["stats"].get("cv") or 0), abs=1e-6)
    # #16/#35 exact share formulas.
    for idea_id, stat_key, team_key in ((16, "score", "team_points"), (35, "assists", "team_assists")):
        ev = m4_ideas.build_evidence(idea_id, bundle)
        row = ev["body_data"]["chart_data"]["rows"][0]
        candidates = [rows for pl, rows in logs if pl["last"] == row["label"]]
        expected_values = [
            sum(log[stat_key] for log in rows_for_player) / sum(log[team_key] for log in rows_for_player) * 100
            for rows_for_player in candidates
        ]
        assert any(row["value"] == pytest.approx(value, abs=0.05) for value in expected_values)
    # #51 last-window scoring and #52 totals-derived TS.
    ev51 = m4_ideas.build_evidence(51, bundle, {"window": 3, "qualified_only": True, "min_minutes": 12, "highlight_player_ids": []})
    assert "last 3" in ev51["subtitle"].lower()
    assert "last 3 completed games" in ev51["sample_text"]
    lead_label = ev51["body_data"]["chart_data"]["series"][0]["label"]
    lead_rows = _player_for_label(logs, lead_label)
    season_avg = mean(log["score"] for log in lead_rows)
    last_avg = mean(log["score"] for log in lead_rows[-3:])
    assert ev51["body_data"]["chart_data"]["series"][0]["points"] == pytest.approx([season_avg, last_avg], abs=0.06)
    ev52 = m4_ideas.build_evidence(52, bundle, {"window": 4, "qualified_only": True, "min_minutes": 12, "highlight_player_ids": []})
    assert "last 4" in ev52["subtitle"].lower()
    lead52 = ev52["body_data"]["chart_data"]["series"][0]["label"]
    rows52 = _player_for_label(logs, lead52)
    def ts(window):
        pts = sum(log["score"] for log in window)
        fga = sum(log["fga"] for log in window)
        fta = sum(log["fta"] for log in window)
        return pts / (2 * (fga + 0.44 * fta)) * 100 if fga + 0.44 * fta else None
    assert ev52["body_data"]["chart_data"]["series"][0]["points"] == pytest.approx([ts(rows52[:-4]), ts(rows52[-4:])], abs=0.02)
    # Window clamp and focus player controls.
    clamped = m4_ideas.normalize_config(56, bundle, {"window": 99, "qualified_only": True, "min_minutes": 12, "highlight_player_ids": [player["id"]]})
    assert clamped["window"] == 20
    ev56 = m4_ideas.build_evidence(56, bundle, {"window": 5, "qualified_only": False, "min_minutes": 0, "highlight_player_ids": [player["id"]]})
    assert ev56["headline"].startswith(player["last"])
    assert len(ev56["body_data"]["chart_data"]["x_labels"]) == min(5, len(player_logs))
    # Qualified/disabled filter changes the pool.
    loose32 = m4_ideas.build_evidence(32, bundle, {"qualified_only": False, "min_minutes": 0, "highlight_player_ids": []})
    strict32 = m4_ideas.build_evidence(32, bundle, {"qualified_only": True, "min_minutes": 12, "highlight_player_ids": []})
    assert "players" in loose32["sample_text"]
    assert loose32["sample_text"] != strict32["sample_text"]


def _player_for_label(logs, label):
    if " (" in label and label.endswith(")"):
        last, team = label[:-1].split(" (", 1)
        matches = [rows for pl, rows in logs if pl["last"] == last and pl["team_short"] == team]
        if matches:
            return matches[0]
    for pl, rows in logs:
        if pl["last"] == label:
            return rows
    raise AssertionError(f"No player log rows for label {label!r}")


def _player_game_logs_for(bundle):
    players = bundle["players"]
    logs = bundle["player_game_logs"]
    return [(player, logs[str(player["id"])]) for player in players if logs.get(str(player["id"]))]


def safe_score(logs):
    return mean(log["score"] for log in logs)


@pytest.mark.django_db
def test_m7_data_status_distinguishes_local_revalidation_from_live_sync(monkeypatch, bundle):
    snapshot = DataSnapshot.objects.create(
        season_title="2026-2027", season_api_id=6, is_current=True,
        status="success", counts={"teams": 20, "players": 361}, quality={"issues": []},
    )
    bundle["snapshot"]["id"] = snapshot.id
    bundle["source"]["snapshot_id"] = snapshot.id
    status = m7_generate.data_status(bundle, "reused_validated")
    assert status["external_calls"] == 0
    assert status["live_sync"]["path"] == "/data"
    assert status["live_sync"]["action"] == "Sync data"
    assert "live" in status["live_sync"]["description"].lower()
    assert "local" in status["policy"].lower()
    monkeypatch.setattr(m7_generate.m3, "get_current_bundle", lambda: bundle)
    response = Client().get("/studio-api/v1/m7/data-status/")
    assert response.status_code == 200
    body = response.json()
    assert body["external_calls"] == 0
    assert body["live_sync"]["path"] == "/data"
    # Health endpoint advertises service marker + migration readiness for launchers.
    health = Client().get("/health/")
    assert health.status_code == 200
    health_body = health.json()
    assert health_body["service"] == "catch-stats-studio"
    assert health_body["database"]["ok"] is True
    assert "pending_migrations" in health_body["database"]


def test_m8_audit_matrix_and_gallery_account_for_all_90_ids(bundle):
    # Historical audit artifacts live in the real workspace data tree and are
    # read-only; a clean release checkout without them skips this audit test.
    root = Path(settings.VIDEOS_ROOT) / "data" / "exports" / "m8"
    files = sorted(root.glob("*/matrix.json"), key=lambda path: path.stat().st_mtime, reverse=True)
    if not files:
        pytest.skip("Run manage.py export_m8_audit before the M8 audit test suite.")
    payload = json.loads(files[0].read_text(encoding="utf-8"))
    counts = payload["counts"]
    assert counts["registered"] == 90
    assert counts["canonical"] == 90 and counts["custom"] == 0
    assert counts["wednesday"] == 60 and counts["sunday"] == 30
    assert counts["available"] == 90 and counts["partial"] == 0 and counts["blocked"] == 0
    assert counts["blocked_missing_source"] == 0 and counts["blocked_missing_ingestion"] == 0 and counts["blocked_implementation_gap"] == 0
    assert counts["categories"] == {"full": 90, "partial": 0, "missing_source": 0, "missing_ingestion": 0, "implementation_gap": 0}
    assert counts["rendered"] == 90 and counts["rendered_ok"] == 90
    assert counts["render_failures"] == 0 and counts["overflow_failures"] == 0
    assert counts["clipped_svg_text_failures"] == 0 and counts["public_copy_failures"] == 0
    assert counts["families_implemented"] == 20 and counts["families_accessible"] == 20
    assert counts["ortg_drtg_scatter_violations"] == []
    rows = payload["rows"]
    assert [row["id"] for row in rows] == list(range(1, 91))
    assert all(row["status"] == "available" and row["availability_category"] == "full" for row in rows)
    assert all(row["rendered"] and row["overflow_ok"] and row["chart_nodes"] > 0 and row["public_copy_clean"] for row in rows)
    assert all(Path(row["png"]).exists() and Path(row["phone"]).exists() and Path(row["html"]).exists() for row in rows)
    assert all(row["width"] == 1080 and row["height"] == 1350 for row in rows)
    for idea_id in (15, 16, 32, 35, 51, 52, 55, 56, 57, 78):
        row = next(item for item in rows if item["id"] == idea_id)
        assert row["m8_resolution"]
        assert row["m4_1_status"] in ("blocked_missing_ingestion", "blocked_missing_source", "partial")
    assert {row["chart_type"] for row in rows} == set(m4_catalog.CHART_TYPES)
    out_dir = files[0].parent
    gallery_html = (out_dir / "gallery.html").read_text(encoding="utf-8")
    assert gallery_html.count('id="idea-') == 90
    assert "Wednesday · Stat Drop (60 ideas)" in gallery_html and "Sunday · Matchup Watch (30 ideas)" in gallery_html
    summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["ok"] is True
    assert Path(summary["gallery_png"]).exists()
    csv_text = (out_dir / "matrix.csv").read_text(encoding="utf-8")
    assert len(csv_text.strip().splitlines()) == 91
