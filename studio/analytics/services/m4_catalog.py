"""Canonical M4 90-idea catalog and visualization taxonomy.

Titles and metric descriptions are parsed from ``data/social-series.html`` when
the registry is generated. This module supplies the calculation/chart/data
metadata keyed by the exact canonical permanent id (1-90).
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

from django.conf import settings

CHART_TYPES = {
    "scatter": {"name": "Scatter comparison", "clarity": 85, "description": "Two metrics on one board with direct labels."},
    "ranked_bar": {"name": "Ranked bar", "clarity": 90, "description": "One metric ranked across the qualifying pool."},
    "paired_bar": {"name": "Paired comparison bar", "clarity": 88, "description": "Two comparable values per entity on a shared scale."},
    "stacked_share": {"name": "Stacked share", "clarity": 84, "description": "How a total splits across categories."},
    "line_series": {"name": "Line series", "clarity": 82, "description": "A metric changing across an ordered series."},
    "slope": {"name": "Slope comparison", "clarity": 86, "description": "Two periods or states connected per entity."},
    "radar": {"name": "Radar / percentile profile", "clarity": 82, "description": "A multi-axis profile with percentile context."},
    "similarity": {"name": "Similarity twin", "clarity": 86, "description": "Standardized nearest-neighbour comparison."},
    "quiz_reveal": {"name": "Blind quiz / reveal", "clarity": 94, "description": "Compare hidden identities, then reveal them."},
    "clue_reveal": {"name": "Clue reveal", "clarity": 90, "description": "Three evidence clues, then the answer."},
    "profile_card": {"name": "Profile card", "clarity": 88, "description": "A single entity's distinctive statistical profile."},
    "histogram": {"name": "Distribution histogram", "clarity": 80, "description": "The shape of a metric across the league."},
    "range_bar": {"name": "Range bar", "clarity": 82, "description": "Mean performance with the game-level range."},
    "quadrant": {"name": "Quadrant map", "clarity": 86, "description": "Two metrics with median reference lines and quadrant labels."},
    "record_table": {"name": "Record table", "clarity": 76, "description": "A compact record or threshold table."},
    "rolling_lines": {"name": "Rolling form lines", "clarity": 82, "description": "Recent-game form over an ordered window."},
    "split_bars": {"name": "Split bars", "clarity": 84, "description": "Performance split by half, venue or period."},
    "timeline": {"name": "Historical timeline", "clarity": 80, "description": "A metric across available seasons with explicit coverage."},
    "category_combo": {"name": "Category composite", "clarity": 88, "description": "Category leaders combined into a labelled fictional profile."},
    "small_multiple": {"name": "Small multiples", "clarity": 84, "description": "One distinct finding per team in a grid."},
}

WEEK_FIXTURE_FILTERS = [
    {"key": "week_start", "type": "week", "label": "Fixture week", "default": ""},
    {"key": "game_id", "type": "fixture", "label": "Confirmed fixture", "default": 0},
]
TEAM_FILTERS = [
    {"key": "min_games", "type": "number", "label": "Min completed games", "min": 1, "max": 40, "step": 1, "default": 5},
]
PLAYER_FILTERS = [
    {"key": "qualified_only", "type": "boolean", "label": "Min 5 GP qualification", "default": True},
    {"key": "min_minutes", "type": "number", "label": "Min minutes per game", "min": 0, "max": 40, "step": 1, "default": 12},
]
SHOT_FILTERS = [
    {"key": "min_attempts", "type": "number", "label": "Min shot attempts (2PA+3PA)", "min": 0, "max": 500, "step": 5, "default": 75},
]
THREE_FILTERS = [
    {"key": "min_attempts", "type": "number", "label": "Min three-point attempts", "min": 0, "max": 300, "step": 1, "default": 25},
]
HISTORY_FILTERS = [
    {"key": "seasons", "type": "number", "label": "Seasons in view", "min": 2, "max": 20, "step": 1, "default": 10,
     "help": "Limit the completed-season window; the active partial season is excluded."},
]
HISTORY_PLAYER_FILTERS = [
    {"key": "qualified_only", "type": "boolean", "label": "Min 5 GP qualification", "default": True},
    {"key": "min_minutes", "type": "number", "label": "Min minutes per game", "min": 0, "max": 40, "step": 1, "default": 0},
    {"key": "highlight_player_ids", "type": "player_multi", "label": "Focus player", "max": 1,
     "help": "Leave empty for the data-driven historical target."},
]
LOG_FILTERS = [
    {"key": "window", "type": "number", "label": "Games in window", "min": 3, "max": 20, "step": 1, "default": 5,
     "help": "Filter retained for the missing player game-log dataset."},
]
TEAM_FOCUS = [
    {"key": "highlight_team_ids", "type": "team_multi", "label": "Focus team", "max": 1, "help": "Leave empty for the data-driven default."},
]
PLAYER_FOCUS = [
    {"key": "highlight_player_ids", "type": "player_multi", "label": "Focus player", "max": 1, "help": "Leave empty for the data-driven default."},
]


def _filters(base, extra=None):
    return [dict(item) for item in (base + (extra or []))]


HISTORY_PLAYER_WINDOW = _filters(HISTORY_PLAYER_FILTERS + HISTORY_FILTERS)
HISTORY_SHOT_WINDOW = _filters(HISTORY_PLAYER_FILTERS + [
    {"key": "min_attempts", "type": "number", "label": "Min shot attempts", "min": 0, "max": 600, "step": 10, "default": 150},
] + HISTORY_FILTERS)


def meta(permanent_id, chart_type, entity, calculation, params=None, required=None,
         filters=None, status="available", note="", visual=None, temporal="current",
         blocked_reason=""):
    return {
        "id": permanent_id,
        "chart_type": chart_type,
        "entity_type": entity,
        "calculation": calculation,
        "params": params or {},
        "required_data": required or [],
        "filters": filters or [],
        "data_status": status,
        "status_note": note,
        "blocked_reason": blocked_reason,
        "visual_clarity": visual if visual is not None else CHART_TYPES[chart_type]["clarity"],
        "temporal_scope": temporal,
    }


SUNDAY_TEAM = _filters(WEEK_FIXTURE_FILTERS + TEAM_FILTERS)
SUNDAY_PLAYER = _filters(WEEK_FIXTURE_FILTERS + PLAYER_FILTERS)
SUNDAY_SHOT = _filters(WEEK_FIXTURE_FILTERS + PLAYER_FILTERS + SHOT_FILTERS)
WED_TEAM = _filters(TEAM_FILTERS + TEAM_FOCUS)
WED_PLAYER = _filters(PLAYER_FILTERS + PLAYER_FOCUS)
WED_SHOT = _filters(PLAYER_FILTERS + SHOT_FILTERS + PLAYER_FOCUS)
WED_THREE = _filters(PLAYER_FILTERS + THREE_FILTERS + PLAYER_FOCUS)
REVEAL_CONTROL = [
    {"key": "reveal_answer", "type": "boolean", "label": "Reveal answer in this slide", "default": False,
     "help": "Default hides the answer. A single-slide PNG cannot show both question and answer; a two-slide reveal is M5."},
]
QUIZ_SUNDAY_FILTERS = _filters(SUNDAY_PLAYER + REVEAL_CONTROL)
QUIZ_WED_FILTERS = _filters(WED_TEAM + REVEAL_CONTROL)


META = [
    meta(1, "scatter", "team", "team_scatter", {"x": "pace", "y": "ppp", "x_label": "PACE", "y_label": "POINTS PER POSSESSION", "scope": "matchup"}, ["team_season.pace", "team_season.ppp"], SUNDAY_TEAM),
    meta(2, "scatter", "team", "team_scatter", {"x": "pace", "y": "allowed_ppp", "x_label": "PACE", "y_label": "POINTS ALLOWED PER POSSESSION", "scope": "matchup", "lower_better": True}, ["team_season.pace", "team_season.allowed_ppp"], SUNDAY_TEAM),
    meta(3, "paired_bar", "team", "team_paired", {"left": "ppp", "right": "allowed_ppp", "left_label": "Scored per Possession", "right_label": "Allowed per Possession"}, ["team_season.ppp", "team_season.allowed_ppp"], WED_TEAM, "available"),
    meta(4, "scatter", "team", "team_scatter", {"x": "pace", "y": "ppp_diff_per100", "x_label": "PACE", "y_label": "POINTS PER POSSESSION DIFF. / 100", "headline_label": "POINTS-PER-POSSESSION DIFFERENTIAL", "scope": "league"}, ["team_season.pace", "team_season.ppp_diff"], WED_TEAM),
    meta(5, "scatter", "team", "team_scatter", {"x": "pace", "y": "tov_pct", "x_label": "PACE", "y_label": "TURNOVER RATE", "scope": "matchup"}, ["team_season.pace", "team_game.turnovers", "team_game.fga", "team_game.fta"], SUNDAY_TEAM),
    meta(6, "scatter", "team", "team_scatter", {"x": "pace", "y": "efg", "x_label": "PACE", "y_label": "EFFECTIVE FG %", "scope": "league"}, ["team_season.pace", "team_game.field_goals"], WED_TEAM),
    meta(7, "scatter", "team", "team_scatter", {"x": "pace", "y": "three_rate", "x_label": "PACE", "y_label": "3PA SHARE OF FGA", "scope": "matchup"}, ["team_season.pace", "team_game.three_point_attempts"], SUNDAY_TEAM),
    meta(8, "scatter", "team", "team_scatter", {"x": "pace", "y": "orb_pct", "x_label": "PACE", "y_label": "OFFENSIVE REBOUND %", "scope": "matchup"}, ["team_season.pace", "team_game.rebounds"], SUNDAY_TEAM),
    meta(9, "scatter", "team", "team_scatter", {"x": "pace", "y": "win_pct", "x_label": "PACE", "y_label": "WIN %", "scope": "league"}, ["team_season.pace", "team_season.wins", "team_season.games_played"], WED_TEAM),
    meta(10, "timeline", "league", "league_pace_history", {"metrics": ["pace"], "seasons": 10},
         ["historical_team_season.avg_pace"], _filters(HISTORY_FILTERS), "available",
         note="Completed seasons only; league average pace from imported historical team-season rows.",
         temporal="historical"),
    meta(11, "scatter", "player", "player_scatter", {"x": "usage_pct", "y": "ts_pct", "x_label": "USAGE %", "y_label": "TRUE SHOOTING %", "mode": "high_usage"}, ["player_season.usage_pct", "player_season.ts_pct"], WED_PLAYER),
    meta(12, "scatter", "player", "player_scatter", {"x": "score", "y": "ts_pct", "x_label": "POINTS PER GAME", "y_label": "TRUE SHOOTING %", "mode": "volume"}, ["player_season.score", "player_season.ts_pct"], WED_PLAYER),
    meta(13, "ranked_bar", "player", "player_ranked", {"metric": "ts_pct", "label": "TRUE SHOOTING %", "direction": "desc", "top_n": 15, "min_attempts_key": "min_attempts"}, ["player_season.ts_pct", "player_season.shot_attempts"], WED_SHOT),
    meta(14, "scatter", "player", "player_scatter", {"x": "minutes", "y": "points_per_40", "x_label": "MINUTES PER GAME", "y_label": "POINTS PER 40"}, ["player_season.time_played", "player_season.score"], WED_PLAYER),
    meta(15, "scatter", "player", "blocked_player_scoring_sd", {"x": "score", "y": "scoring_sd", "x_label": "POINTS PER GAME", "y_label": "SCORING STANDARD DEVIATION"},
         ["player_game_logs.scoring", "player_season.score"], WED_PLAYER, "blocked_missing_ingestion",
         blocked_reason="The source cv is an undocumented consistency coefficient, not verified as scoring variation. Exact scoring game logs exist upstream but are not ingested; no scoring SD is estimated.",
         temporal="historical"),
    meta(16, "ranked_bar", "player", "blocked_team_points_share_games", {"metric": "team_scoring_share", "label": "SHARE OF TEAM POINTS IN GAMES PLAYED", "direction": "desc", "top_n": 15},
         ["player_game_logs.participation", "team_game.points"], WED_PLAYER, "blocked_missing_ingestion",
         blocked_reason="Share in games played requires exact player participation and team points in those games. The upstream game logs exist but are not ingested; derived games played is not used as an exact denominator.",
         temporal="historical"),
    meta(17, "scatter", "player", "player_scatter", {"x": "usage_pct", "y": "minutes", "x_label": "USAGE %", "y_label": "MINUTES PER GAME"}, ["player_season.usage_pct", "player_season.time_played"], WED_PLAYER),
    meta(18, "ranked_bar", "player", "player_ranked", {"metric": "points_excluding_ft", "label": "PTS/G EXCLUDING FREE THROWS", "direction": "desc", "top_n": 15}, ["player_season.score", "player_season.free_throws_made_avg"], WED_PLAYER),
    meta(19, "scatter", "player", "player_vs_team_ts", {"x": "player_ts", "y": "team_ts", "x_label": "PLAYER TRUE SHOOTING %", "y_label": "TEAM TRUE SHOOTING %", "diagonal": True}, ["player_season.ts_pct", "team_game.true_shooting"], WED_PLAYER, "available", visual=78),
    meta(20, "scatter", "player", "matchup_player_scatter", {"x": "usage_pct", "y": "tov_pct", "x_label": "USAGE %", "y_label": "TURNOVER RATE", "mode": "careful_usage"}, ["player_season.usage_pct", "player_season.tov_pct", "fixture"], SUNDAY_PLAYER),
    meta(21, "scatter", "player", "player_scatter", {"x": "three_attempts", "y": "three_pct", "x_label": "THREE-POINT ATTEMPTS", "y_label": "THREE-POINT %", "mode": "snipers"}, ["player_season.three_attempts", "player_season.three_pct"], WED_THREE),
    meta(22, "scatter", "team", "team_scatter", {"x": "three_rate", "y": "three_pct", "x_label": "3PA SHARE OF FGA", "y_label": "TEAM 3P %", "scope": "matchup"}, ["team_game.three_point_attempts", "team_game.three_point_makes"], SUNDAY_TEAM),
    meta(23, "ranked_bar", "player", "player_ranked", {"metric": "share_points_from_three", "label": "SHARE OF POINTS FROM THREES", "direction": "desc", "top_n": 15}, ["player_season.three_point_made_avg", "player_season.score"], WED_PLAYER),
    meta(24, "scatter", "player", "player_scatter", {"x": "two_attempts", "y": "two_pct", "x_label": "TWO-POINT ATTEMPTS / GAME", "y_label": "TWO-POINT %"}, ["player_season.two_attempts", "player_season.two_pct"], WED_SHOT),
    meta(25, "ranked_bar", "player", "player_ranked", {"metric": "free_throw_rate", "label": "FTA PER FGA", "direction": "desc", "top_n": 15}, ["player_season.free_throws_attempted_avg", "player_season.shot_attempts"], WED_PLAYER),
    meta(26, "record_table", "player", "player_shot_table", {"metrics": ["two_pct", "three_pct", "free_throw_pct"], "top_n": 8}, ["player_season.two_pct", "player_season.three_pct", "player_season.free_throw_pct"], WED_SHOT, "available", visual=78),
    meta(27, "record_table", "player", "player_50_40_90", {"fg_min": 50, "three_min": 40, "ft_min": 90, "min_2pa": 50, "min_3pa": 25, "min_fta": 30}, ["player_season.field_goals", "player_season.three_point", "player_season.free_throws"], WED_PLAYER, "available", visual=76),
    meta(28, "scatter", "player", "player_scatter", {"x": "three_rate", "y": "efg_pct", "x_label": "3PA SHARE OF FGA", "y_label": "EFFECTIVE FG %"}, ["player_season.three_p_rate", "player_season.efg_pct"], WED_PLAYER),
    meta(29, "ranked_bar", "player", "player_ranked", {"metric": "pps", "label": "POINTS PER SHOT", "direction": "desc", "top_n": 15}, ["player_season.pps", "player_season.shot_attempts"], WED_SHOT),
    meta(30, "timeline", "league", "league_three_history", {"metrics": ["three_attempts_per_game"], "seasons": 10},
         ["historical_team_game.three_attempts"], _filters(HISTORY_FILTERS), "available",
         note="Completed seasons only; league three-point attempts per team game from historical team-game totals.",
         temporal="historical"),
    meta(31, "scatter", "player", "matchup_player_scatter", {"x": "assists", "y": "turnovers", "x_label": "ASSISTS PER GAME", "y_label": "TURNOVERS PER GAME", "mode": "floor_generals"}, ["player_season.assists", "player_season.turnovers", "fixture"], SUNDAY_PLAYER),
    meta(32, "scatter", "player", "player_ast_usage_history", {"x": "ast_pct", "y": "usage_pct", "x_label": "ASSIST %", "y_label": "USAGE %"},
         ["historical_player_season.ast_pct", "historical_player_season.usage_pct"], WED_PLAYER, "partial",
         note="The active season's ast_pct is zero in the source. This view uses the latest completed season with a real assist-rate field and labels that season; no zero value is treated as missing.",
         temporal="historical"),
    meta(33, "ranked_bar", "player", "player_ranked", {"metric": "ast_to_ratio", "label": "ASSIST-TO-TURNOVER RATIO", "direction": "desc", "top_n": 15}, ["player_season.assistances", "player_season.turnovers"], WED_PLAYER),
    meta(34, "scatter", "player", "player_scatter", {"x": "score", "y": "assists", "x_label": "POINTS PER GAME", "y_label": "ASSISTS PER GAME"}, ["player_season.score", "player_season.assistances"], WED_PLAYER),
    meta(35, "ranked_bar", "player", "blocked_team_assists_share_games", {"metric": "team_assist_share", "label": "SHARE OF TEAM ASSISTS IN GAMES PLAYED", "direction": "desc", "top_n": 15},
         ["player_game_logs.participation", "team_game.assists"], WED_PLAYER, "blocked_missing_ingestion",
         blocked_reason="Share in games played requires exact player participation and team assists in those games. The upstream game logs exist but are not ingested; derived games played is not used as an exact denominator.",
         temporal="historical"),
    meta(36, "ranked_bar", "team", "team_ranked", {"metric": "ast_per_fgm", "label": "ASSISTS PER MADE FIELD GOAL", "direction": "desc", "top_n": 20}, ["team_game.assists", "team_game.field_goals_made"], WED_TEAM),
    meta(37, "scatter", "team", "team_scatter", {"x": "tov_pct", "y": "ppp", "x_label": "TURNOVER RATE", "y_label": "POINTS PER POSSESSION", "scope": "matchup"}, ["team_game.turnovers", "team_season.ppp"], SUNDAY_TEAM),
    meta(38, "scatter", "player", "player_scatter", {"x": "points_per_40", "y": "assists_per_40", "x_label": "POINTS PER 40", "y_label": "ASSISTS PER 40", "position": "Guard"}, ["player_season.score", "player_season.assistances", "player_season.position"], WED_PLAYER),
    meta(39, "ranked_bar", "player", "player_ranked", {"metric": "assists_per_40", "label": "ASSISTS PER 40", "direction": "desc", "top_n": 12, "position": "Center"}, ["player_season.assistances", "player_season.time_played", "player_season.position"], WED_PLAYER),
    meta(40, "line_series", "player", "player_career_ast", {"metrics": ["ast_pct"], "seasons": 6},
         ["historical_player_season.ast_pct"], HISTORY_PLAYER_WINDOW, "available",
         note="Completed seasons only; historical assist percentage from the public player-season analytics.",
         temporal="historical"),
    meta(41, "stacked_share", "team", "matchup_position_shares", {"segments": ["guard_share", "forward_share", "center_share"]}, ["team_season.positional_points", "fixture"], SUNDAY_TEAM),
    meta(42, "ranked_bar", "team", "team_ranked", {"metric": "guard_share", "label": "GUARD SHARE OF POINTS", "direction": "desc", "top_n": 20}, ["team_season.guard_points"], WED_TEAM),
    meta(43, "ranked_bar", "team", "team_ranked", {"metric": "center_share", "label": "CENTER SHARE OF POINTS", "direction": "desc", "top_n": 20}, ["team_season.center_points"], WED_TEAM),
    meta(44, "ranked_bar", "team", "team_ranked", {"metric": "forward_share", "label": "FORWARD SHARE OF POINTS", "direction": "desc", "top_n": 20}, ["team_season.forward_points"], WED_TEAM),
    meta(45, "ranked_bar", "team", "team_ranked", {"metric": "position_spread", "label": "SPREAD OF POSITIONAL SHARES", "direction": "asc", "top_n": 20}, ["team_season.positional_points"], WED_TEAM),
    meta(46, "stacked_share", "team", "league_position_shares", {"segments": ["guard_share", "forward_share", "center_share"], "scope": "matchup"}, ["team_season.positional_points", "fixture"], SUNDAY_TEAM),
    meta(47, "stacked_share", "team", "matchup_allowed_position_shares", {"segments": ["allowed_guard_share", "allowed_forward_share", "allowed_center_share"]}, ["team_season.allowed_positional_points", "fixture"], SUNDAY_TEAM),
    meta(48, "paired_bar", "team", "matchup_position_edge", {"position": "guard", "left": "own_offense", "right": "opponent_allowed"}, ["team_season.guard_points", "team_season.allowed_guard_points", "fixture"], SUNDAY_TEAM),
    meta(49, "paired_bar", "team", "matchup_position_edge", {"position": "center", "left": "own_offense", "right": "opponent_allowed"}, ["team_season.center_points", "team_season.allowed_center_points", "fixture"], SUNDAY_TEAM),
    meta(50, "stacked_share", "team", "team_history_position_shares", {"segments": ["guard_share", "forward_share", "center_share"]}, ["team_season_prior.positional_shares", "team_season_current.positional_shares"], WED_TEAM, "available", visual=86, temporal="historical"),
    meta(51, "line_series", "player", "blocked_player_last5_scoring", {"metrics": ["scoring_last5", "scoring_season"]},
         ["player_game_logs.last5"], _filters(WED_PLAYER + LOG_FILTERS), "blocked_missing_ingestion",
         blocked_reason="The public player game-log endpoint exists, but bounded ingestion is not enabled in M4.1. The min-5-GP flag cannot substitute for five actual game scores.",
         temporal="recent"),
    meta(52, "line_series", "player", "blocked_player_last5_ts", {"metrics": ["ts_last5", "ts_earlier"]},
         ["player_game_logs.last5"], _filters(WED_PLAYER + LOG_FILTERS), "blocked_missing_ingestion",
         blocked_reason="The public player game-log endpoint exists, but bounded ingestion is not enabled in M4.1; last-five true shooting cannot be derived from season aggregates.",
         temporal="recent"),
    meta(53, "rolling_lines", "team", "matchup_form_vs_season", {"metric": "ppp", "window": 5}, ["team_game.offensive_rating", "team_season.ppp", "fixture"], SUNDAY_TEAM, "available", visual=84),
    meta(54, "rolling_lines", "team", "matchup_rolling_allowed_ppp", {"metric": "allowed_ppp", "window": 5}, ["team_game.defensive_rating", "fixture"], SUNDAY_TEAM, "available", visual=82),
    meta(55, "histogram", "player", "blocked_player_scoring_cv", {"metric": "cv", "bins": 8},
         ["player_game_logs.scoring"], WED_PLAYER, "blocked_missing_ingestion",
         blocked_reason="The source cv is an undocumented consistency coefficient, not verified as scoring variation. Exact scoring game logs exist upstream but are not ingested; no scoring histogram is fabricated.",
         temporal="historical"),
    meta(56, "line_series", "player", "blocked_player_game_scoring", {"metrics": ["game_scoring"]},
         ["player_game_logs"], _filters(WED_PLAYER + LOG_FILTERS), "blocked_missing_ingestion",
         blocked_reason="The public player game-log endpoint exists, but bounded ingestion is not enabled in M4.1; season totals and averages cannot become a real game-by-game series.",
         temporal="historical"),
    meta(57, "slope", "team", "team_history_slope", {"metrics": ["ppp_diff_per100"], "top_n": 10, "mode": "improvers"}, ["historical_team_season.ppp_diff"], WED_TEAM, "partial", note="Team-level implementation: player season history is unavailable, so improvers are ranked on team points-per-possession differential change across the two latest completed seasons.", temporal="historical"),
    meta(58, "line_series", "player", "player_career_minutes", {"metrics": ["minutes"], "seasons": 6},
         ["historical_player_season.minutes", "historical_player_season.games"], HISTORY_PLAYER_WINDOW, "available",
         note="Completed seasons only; per-game minutes with the source game count.",
         temporal="historical"),
    meta(59, "line_series", "player", "player_career_ts", {"metrics": ["ts_pct"], "seasons": 6},
         ["historical_player_season.ts_pct"], HISTORY_PLAYER_WINDOW, "available",
         note="Completed seasons only; true-shooting progression.",
         temporal="historical"),
    meta(60, "line_series", "team", "matchup_rolling_ppp_diff", {"metric": "ppp_diff", "window": 5}, ["team_game.offensive_rating", "team_game.defensive_rating", "fixture"], SUNDAY_TEAM, "available", visual=86),
    meta(61, "range_bar", "team", "team_quarter_range", {"quarter": 4, "metric": "margin"}, ["team_game.quarter_scores", "fixture"], SUNDAY_TEAM, "available", visual=82),
    meta(62, "range_bar", "team", "team_quarter_range", {"quarter": 1, "metric": "margin"}, ["team_game.quarter_scores", "fixture"], SUNDAY_TEAM, "available", visual=82),
    meta(63, "split_bars", "team", "team_half_split", {"metric": "margin"}, ["team_game.half_scores", "fixture"], SUNDAY_TEAM, "available", visual=84),
    meta(64, "record_table", "team", "team_comeback_records", {"metric": "comeback_wins"}, ["team_game.half_scores", "team_game.result"], SUNDAY_TEAM, "available", visual=78),
    meta(65, "record_table", "team", "team_lead_loss_records", {"metric": "lead_losses"}, ["team_game.quarter_scores", "team_game.result"], SUNDAY_TEAM, "available", visual=78),
    meta(66, "record_table", "team", "team_home_away_records", {"metric": "record"}, ["team_game.home_away", "team_game.result", "fixture"], SUNDAY_TEAM, "available", visual=80),
    meta(67, "split_bars", "team", "team_home_away_ppp", {"metric": "ppp", "side": "visitor"}, ["team_game.home_away", "team_game.offensive_rating", "fixture"], SUNDAY_TEAM, "available", visual=82),
    meta(68, "split_bars", "team", "team_home_away_allowed_ppp", {"metric": "allowed_ppp", "side": "host"}, ["team_game.home_away", "team_game.defensive_rating", "fixture"], SUNDAY_TEAM, "available", visual=82),
    meta(69, "record_table", "team", "team_close_game_records", {"max_margin": 5}, ["team_game.result", "team_game.margin"], SUNDAY_TEAM, "available", visual=80),
    meta(70, "scatter", "team", "team_scatter", {"x": "win_pct", "y": "avg_margin", "x_label": "WIN %", "y_label": "AVERAGE MARGIN", "scope": "matchup"}, ["team_season.wins", "team_game.margin"], SUNDAY_TEAM),
    meta(71, "record_table", "team", "team_history_table", {"metrics": ["pace", "ppp", "ppp_diff_per100"], "top_n": 12}, ["historical_team_season"], WED_TEAM, "available", visual=84, temporal="historical"),
    meta(72, "profile_card", "player", "player_peak_profile", {"metrics": ["peak_seasons"]},
         ["historical_player_season.peak"], HISTORY_PLAYER_WINDOW, "available",
         note="Peak completed season by points per game; the current season is compared in findings, not used to rank the peak.",
         temporal="historical"),
    meta(73, "similarity", "player", "player_age_similarity", {"metrics": ["ts_pct", "usage_pct", "score", "assists", "minutes"]},
         ["historical_player_season.age", "current_player.age"], HISTORY_PLAYER_WINDOW, "available",
         note="Compares a selected current player with historical player-seasons at the same age; completed seasons only.",
         temporal="historical"),
    meta(74, "line_series", "player", "player_career_scoring", {"metrics": ["score"], "seasons": 6},
         ["historical_player_season.score"], HISTORY_PLAYER_WINDOW, "available",
         note="Completed seasons only; per-game scoring arc.",
         temporal="historical"),
    meta(75, "timeline", "league", "league_timeline", {"metrics": ["pace", "ppp", "three_rate"], "seasons": 10},
         ["historical_team_season.avg_pace", "historical_team_game.three_attempts"], _filters(HISTORY_FILTERS), "available",
         note="Completed seasons only; pace, points per possession and three-point attempt rate from historical team statistics.",
         temporal="historical"),
    meta(76, "ranked_bar", "player", "player_history_ts_ranked", {"metric": "ts_pct", "label": "TRUE SHOOTING %", "direction": "desc", "top_n": 12, "min_attempts": 150},
         ["historical_player_season.ts_pct", "historical_player_season.shot_attempts"], HISTORY_SHOT_WINDOW, "available",
         note="Completed seasons only; minimum 150 shot attempts and 5 games.",
         temporal="historical"),
    meta(77, "line_series", "league", "league_ppp_history", {"metrics": ["ppp"], "seasons": 10},
         ["historical_team_season.avg_ppp"], _filters(HISTORY_FILTERS), "available",
         note="Completed seasons only; league points-per-possession trend.",
         temporal="historical"),
    meta(78, "timeline", "league", "blocked_league_center_history", {"metrics": ["center_three", "center_assists"], "seasons": 5},
         ["historical_center_stats"], _filters(HISTORY_FILTERS), "blocked_missing_source",
         blocked_reason="Historical team-season data contains center scoring points per possession, but not center three-point or assist splits. The requested source fields are unavailable; no substitute metric is shown.",
         temporal="historical"),
    meta(79, "slope", "team", "team_history_slope", {"metrics": ["guard_share", "forward_share", "center_share"], "top_n": 20}, ["historical_team_season.shares"], WED_TEAM, "available", visual=84, temporal="historical"),
    meta(80, "ranked_bar", "team", "team_history_ranked", {"metric": "ppp_diff_per100", "label": "PPP DIFFERENTIAL / 100", "direction": "desc", "top_n": 12, "seasons": 10},
         ["historical_team_season.ppp_diff"], WED_TEAM, "available",
         note="Ranks completed team seasons only; the active partial season is excluded.",
         temporal="historical"),
    meta(81, "radar", "team", "matchup_team_radar", {"metrics": ["ppp", "allowed_ppp", "efg", "tov_pct", "orb_pct", "three_rate"], "scope": "matchup"}, ["team_season", "team_game"], SUNDAY_TEAM, "available", visual=88),
    meta(82, "similarity", "team", "team_similarity", {"metrics": ["ppp", "allowed_ppp", "pace", "efg", "tov_pct", "orb_pct", "three_rate"]}, ["team_season", "team_game"], WED_TEAM, "available", visual=88),
    meta(83, "similarity", "player", "player_similarity", {"metrics": ["ts_pct", "usage_pct", "score", "assists", "turnovers", "minutes", "three_pct", "pps"]}, ["player_season"], WED_PLAYER, "available", visual=86),
    meta(84, "quiz_reveal", "player", "matchup_player_quiz", {"scope": "matchup"}, ["player_season", "fixture"], QUIZ_SUNDAY_FILTERS, "available", visual=94),
    meta(85, "clue_reveal", "team", "team_clue_reveal", {"clues": 3}, ["team_season"], QUIZ_WED_FILTERS, "available", visual=90),
    meta(86, "ranked_bar", "player", "player_ranked", {"metric": "points_per_30", "label": "POINTS PER 30 MINUTES", "direction": "desc", "top_n": 15}, ["player_season.score", "player_season.time_played"], WED_PLAYER),
    meta(87, "profile_card", "team", "team_outlier_profile", {"metric_set": ["ppp", "allowed_ppp", "pace", "efg", "tov_pct", "three_rate"]}, ["team_season", "team_game"], WED_TEAM, "available", visual=88),
    meta(88, "quadrant", "team", "matchup_quadrant", {"x": "ppp_diff_per100", "y": "win_pct", "x_label": "POINTS PER POSSESSION DIFF. / 100", "y_label": "WIN %", "scope": "matchup"}, ["team_season.ppp_diff", "team_season.wins"], SUNDAY_TEAM, "available", visual=86),
    meta(89, "category_combo", "player", "team_perfect_player", {"categories": ["ts_pct", "usage_pct", "assists_per_40", "rebounds_per_40", "stocks_per_40"]}, ["player_season"], WED_PLAYER, "available", visual=88),
    meta(90, "small_multiple", "team", "team_one_stat", {"metrics": ["ppp_diff_per100", "efg", "tov_pct", "orb_pct", "three_rate"]}, ["team_season", "team_game"], WED_TEAM, "available", visual=86),
]


def parse_social_series(html_path: Path) -> list[dict]:
    text = html_path.read_text(encoding="utf-8-sig")
    articles = re.findall(
        r'<article class="(wed|sun)"[^>]*>\s*<small>(.*?)</small>\s*<h3>(.*?)</h3>\s*(.*?)\s*</article>',
        text,
        re.S,
    )
    out = []
    for series_code, label, title, metric in articles:
        match = re.search(r"/\s*(\d{1,2})\s*$", html.unescape(re.sub(r"<[^>]+>", "", label)).strip())
        if not match:
            continue
        permanent_id = int(match.group(1))
        out.append({
            "id": permanent_id,
            "series": "wednesday" if series_code == "wed" else "sunday",
            "series_code": series_code,
            "series_label": re.sub(r"<[^>]+>", "", label).strip(),
            "title": html.unescape(re.sub(r"<[^>]+>", "", title)).strip(),
            "metric": html.unescape(re.sub(r"<[^>]+>", "", metric)).strip(),
        })
    out.sort(key=lambda item: item["id"])
    if len(out) != 90 or [item["id"] for item in out] != list(range(1, 91)):
        raise ValueError(f"social-series.html must expose IDs 1-90; found {len(out)}")
    return out


def build_registry(html_path: Path | None = None) -> list[dict]:
    html_path = html_path or (Path(settings.DATA_ROOT) / "social-series.html")
    canonical = parse_social_series(html_path)
    meta_by_id = {item["id"]: item for item in META}
    missing = [item["id"] for item in canonical if item["id"] not in meta_by_id]
    if missing:
        raise ValueError(f"Missing M4 metadata for ids: {missing}")
    registry = []
    for item in canonical:
        extra = meta_by_id[item["id"]]
        chart = CHART_TYPES[extra["chart_type"]]
        registry.append({
            **item,
            **extra,
            "chart_name": chart["name"],
            "chart_description": chart["description"],
            "visualization": extra["chart_type"],
            "issue": (
                f"STAT DROP {item['id']:02d}"
                if item["series"] == "wednesday"
                else f"MATCHUP {item['id']:02d}"
            ),
        })
    return registry


def load_registry() -> list[dict]:
    path = Path(settings.BASE_DIR) / "content" / "idea_registry.json"
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        return data
    # Fallback for development before the seed command has run.
    return build_registry()


def registry_by_id() -> dict[int, dict]:
    return {item["id"]: item for item in load_registry()}


def write_registry(path: Path, registry: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(registry, indent=2, ensure_ascii=False), encoding="utf-8")
