from analytics.services.catchstats import _quality_checks


def base_rows():
    seasons = [{"id": 6, "title": "2026-2027", "active": True}]
    teams = [{"id": 1, "name": "A"}, {"id": 2, "name": "B"}]
    team_seasons = [{
        "team": 1, "team_title": "A", "points_per_possession": 1.1,
        "guard_points_per_possession": 0.5,
        "forward_points_per_possession": 0.4,
        "center_points_per_possession": 0.2,
    }]
    players = [{"player_name": "A", "ts_pct": 0.55, "usage_pct": 20}]
    games = [{"id": 10, "is_played": True}]
    team_games = [
        {"id": 100, "game": 10, "standingScore": 80, "team_type": "H"},
        {"id": 101, "game": 10, "standingScore": 70, "team_type": "R"},
    ]
    return seasons, teams, team_seasons, players, games, team_games


def test_quality_accepts_valid_fixture():
    result = _quality_checks(*base_rows())
    assert result["issues"] == []
    assert result["counts"]["completed_games"] == 1


def test_quality_detects_duplicate_game():
    rows = list(base_rows())
    rows[4] = rows[4] + [{"id": 10, "is_played": True}]
    result = _quality_checks(*rows)
    assert any("Duplicate game ids" in issue for issue in result["issues"])


def test_quality_detects_completed_score_conflict():
    rows = list(base_rows())
    rows[4] = [{"id": 10, "is_played": True}]
    rows[5] = [
        {"id": 100, "game": 10, "standingScore": 0, "team_type": "H"},
        {"id": 101, "game": 10, "standingScore": 0, "team_type": "R"},
    ]
    result = _quality_checks(*rows)
    assert any("zero/missing scores" in issue for issue in result["issues"])


def test_quality_detects_positional_sum_difference():
    rows = list(base_rows())
    rows[2] = [{
        "team": 1, "team_title": "A", "points_per_possession": 1.2,
        "guard_points_per_possession": 0.5,
        "forward_points_per_possession": 0.4,
        "center_points_per_possession": 0.2,
    }]
    result = _quality_checks(*rows)
    assert any("positional PPP sum" in issue for issue in result["issues"])
