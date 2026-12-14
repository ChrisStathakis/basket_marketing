import pytest

from analytics.services.prototypes_m21 import (
    assign_sunday_numbers,
    line_svg,
    positional_comparison,
    recent_form_alignment,
)


def form_rows(prefix, dates, opponents, values):
    return [
        {"date": d, "round": str(i + 1), "opponent": o, "opponent_mark": o[:3].upper(),
         "points": 80, "allowed": 80, "ppp_diff": v}
        for i, (d, o, v) in enumerate(zip(dates, opponents, values))
    ]


def test_recent_form_aligns_shared_game_order_but_keeps_team_specific_schedules():
    home = form_rows(
        "home",
        ["2026-11-17", "2026-11-20", "2026-11-24", "2026-12-04", "2026-12-10"],
        ["Fenerbahce", "Anadolu Efes", "Milano", "Olympiacos", "Hapoel"],
        [-0.4294, -0.3375, -0.0481, -0.2102, -0.3777],
    )
    away = form_rows(
        "away",
        ["2026-11-17", "2026-11-19", "2026-11-25", "2026-12-04", "2026-12-11"],
        ["Anadolu Efes", "Maccabi", "Partizan", "Zalgiris", "Besiktas"],
        [0.0669, 0.0853, -0.1722, 0.2399, 0.2806],
    )
    aligned = recent_form_alignment(home, away)
    assert len(aligned["rows"]) == 5
    assert [row["game"] for row in aligned["rows"]] == [1, 2, 3, 4, 5]
    assert aligned["different_schedules"] is True
    assert aligned["rows"][1]["home"]["date"] == "2026-11-20"
    assert aligned["rows"][1]["away"]["date"] == "2026-11-19"
    assert aligned["rows"][1]["home"]["opponent"] == "Anadolu Efes"
    assert aligned["rows"][1]["away"]["opponent"] == "Maccabi"
    assert aligned["home_avg"] == pytest.approx(-28.058, abs=0.001)
    assert aligned["away_avg"] == pytest.approx(10.01, abs=0.001)
    assert aligned["home_games"] == 5 and aligned["away_games"] == 5


def test_recent_form_requires_five_completed_games_per_team():
    rows = form_rows("x", ["2026-11-01"], ["A"], [0.1])
    with pytest.raises(ValueError):
        recent_form_alignment(rows, rows)


def test_positional_comparison_pairs_correct_values_and_has_no_edge_claim():
    home = {
        "guard_points_per_possession": 0.240,
        "allowed_guard_points_per_possession": 0.524,
        "forward_points_per_possession": 0.604,
        "allowed_forward_points_per_possession": 0.381,
        "center_points_per_possession": 0.231,
        "allowed_center_points_per_possession": 0.265,
    }
    away = {
        "guard_points_per_possession": 0.696,
        "allowed_guard_points_per_possession": 0.555,
        "forward_points_per_possession": 0.265,
        "allowed_forward_points_per_possession": 0.378,
        "center_points_per_possession": 0.153,
        "allowed_center_points_per_possession": 0.182,
    }
    result = positional_comparison(home, away)
    guard = next(row for row in result["rows"] if row["key"] == "guard")
    forward = next(row for row in result["rows"] if row["key"] == "forward")
    assert guard["home_offense"] == pytest.approx(0.240)
    assert guard["away_allowed"] == pytest.approx(0.555)
    assert guard["away_offense"] == pytest.approx(0.696)
    assert guard["home_allowed"] == pytest.approx(0.524)
    assert forward["home_offense"] == pytest.approx(0.604)
    assert forward["away_allowed"] == pytest.approx(0.378)
    assert "edge" not in " ".join(guard.keys()).lower()
    assert result["max_value"] == pytest.approx(0.696)


def test_recent_form_endpoint_labels_are_g5_values_not_averages():
    home = form_rows(
        "home",
        ["2026-11-17", "2026-11-20", "2026-11-24", "2026-12-04", "2026-12-10"],
        ["Fenerbahce", "Anadolu Efes", "Milano", "Olympiacos", "Hapoel"],
        [-0.4294, -0.3375, -0.0481, -0.2102, -0.3777],
    )
    away = form_rows(
        "away",
        ["2026-11-17", "2026-11-19", "2026-11-25", "2026-12-04", "2026-12-11"],
        ["Anadolu Efes", "Maccabi", "Partizan", "Zalgiris", "Besiktas"],
        [0.0669, 0.0853, -0.1722, 0.2399, 0.2806],
    )
    aligned = recent_form_alignment(home, away)
    svg = line_svg(aligned, "ASV", "DUB")
    assert "G5 ASV -37.8" in svg
    assert "G5 DUB +28.1" in svg
    # The averages must live outside this chart, because G5 != average.
    assert "-28.1" not in svg
    assert "+10.0" not in svg


def test_sunday_numbering_is_dynamic_and_unique():
    payloads = [
        {"slug": "w", "series": "wednesday"},
        {"slug": "s1", "series": "sunday"},
        {"slug": "s2", "series": "sunday"},
        {"slug": "s3", "series": "sunday"},
    ]
    assign_sunday_numbers(payloads)
    sunday = [p for p in payloads if p["series"] == "sunday"]
    assert [p["issue"] for p in sunday] == ["MATCHUP 01", "MATCHUP 02", "MATCHUP 03"]
    assert [p["matchup_number"] for p in sunday] == [1, 2, 3]
    assert "issue" not in payloads[0]
