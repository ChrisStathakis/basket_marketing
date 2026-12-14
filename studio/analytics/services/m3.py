"""M3 (Phase 4A): editable, snapshot-bound versions of the six approved templates.

A project freezes a compact data bundle at creation time. Every preview and every
PNG export is rendered from that bundle + the project's saved config, so a global
data refresh never silently changes saved work. The public visual language comes
from the approved M2.2 renderer.
"""
from __future__ import annotations

import hashlib
import html
import json
from datetime import date, datetime, timedelta
from statistics import mean, median, pstdev
from zoneinfo import ZoneInfo

from django.core.cache import cache

from analytics.models import (
    DataSnapshot,
    Game,
    PlayerTeamSeason,
    Season,
    TeamGame,
    TeamSeason,
)
from analytics.services.metrics import safe_float
from analytics.services.prototypes_m21 import _domain, _svg_text, _ticks
from analytics.services.prototypes_m22 import (
    M22_CSS,
    esc,
    page,
    season_short,
)
from analytics.services.schedule import active_season

BUNDLE_SCHEMA = 1
TZ = ZoneInfo("Europe/Athens")
POSITION_KEYS = {
    "guard": (
        "guard_points_per_possession",
        "allowed_guard_points_per_possession",
    ),
    "forward": (
        "forward_points_per_possession",
        "allowed_forward_points_per_possession",
    ),
    "center": (
        "center_points_per_possession",
        "allowed_center_points_per_possession",
    ),
}
POSITION_LABELS = {"guard": "Guards", "forward": "Forwards", "center": "Centers"}
NUMBER_WORDS = {
    3: "three",
    4: "four",
    5: "five",
    6: "six",
    7: "seven",
    8: "eight",
    9: "nine",
    10: "ten",
}
HASHTAGS = {
    "wednesday": {
        "instagram": "#CatchAndStats #EuroLeague #BasketballStats #WednesdayStatDrop #EuroLeagueStats",
        "facebook": "#CatchAndStats #EuroLeague #WednesdayStatDrop",
    },
    "sunday": {
        "instagram": "#CatchAndStats #EuroLeague #BasketballStats #MatchupWatch #EuroLeague",
        "facebook": "#CatchAndStats #EuroLeague #MatchupWatch",
    },
}
SHORT_TEAM_NAMES = {
    "ALBA Berlin": "ALBA",
    "Anadolu Efes Istanbul": "Efes",
    "Armani Olimpia Milan": "Olimpia Milano",
    "AS Monaco": "Monaco",
    "Besiktas Fuzul Istanbul": "Besiktas",
    "Crvena Zvezda Meridianbet Belgrade": "Crvena Zvezda",
    "Dubai Basketball": "Dubai",
    "FC Barcelona": "Barcelona",
    "FC Bayern Munich": "Bayern",
    "Fenerbahce Tarfin Istanbul": "Fenerbahce",
    "Hapoel IBI Tel Aviv": "Hapoel",
    "Kosner Baskonia Vitoria-Gasteiz": "Baskonia",
    "LDLC ASVEL Villeurbanne": "ASVEL",
    "Maccabi Rapyd Tel Aviv": "Maccabi",
    "Olympiacos Piraeus": "Olympiacos",
    "Panathinaikos AKTOR Athens": "Panathinaikos",
    "Paris Basketball": "Paris",
    "Partizan Mozzart Bet Belgrade": "Partizan",
    "Real Madrid": "Real Madrid",
    "Valencia Basket": "Valencia",
    "Virtus Bologna": "Virtus",
    "Zalgiris Kaunas": "Zalgiris",
}
TEAM_METRICS = {
    "ppp": {"label": "Points per possession", "max": 1.2, "kind": "ppp"},
    "allowed_ppp": {"label": "Points allowed per possession", "max": 1.2, "kind": "allowed_ppp"},
    "efg": {"label": "Effective field goal %", "max": 0.65, "kind": "efg"},
    "pace": {"label": "Pace · possessions per 40 min", "max": 100.0, "kind": "pace"},
    "tov_pct": {"label": "Turnover rate", "max": 0.30, "kind": "tov_pct"},
}
M3_CSS = """
.unavailable{border:1px solid var(--grid);background:var(--surface);border-radius:18px;padding:42px 44px;max-width:900px}
.unavailable .u-title{font-family:Bahnschrift,'Arial Narrow',sans-serif;font-size:43px;line-height:1.05;color:var(--highlight);margin-bottom:16px;font-weight:700}
.unavailable p{font-size:25px;line-height:1.38;color:var(--muted);margin:0 0 12px}
.unavailable .u-hint{font-size:18px;line-height:1.35;color:var(--muted);margin:0}
.stat-value.missing{color:var(--muted)}
.pos-note{font-size:18px;color:var(--muted);margin-top:6px}
.chart-note{font-size:19px;color:var(--muted);margin-top:8px;text-align:center}
"""


class BundleError(RuntimeError):
    """The current snapshot cannot supply a usable project bundle."""


# ---------------------------------------------------------------------------
# Template registry
# ---------------------------------------------------------------------------

TEMPLATE_DEFS = {
    "pace_vs_ppp": {
        "key": "pace_vs_ppp",
        "name": "Pace vs PPP Differential",
        "series": "wednesday",
        "issue": "STAT DROP 01",
        "kicker": "PACE AND EFFICIENCY",
        "description": "Where pace meets points-per-possession differential, with direct team labels and a median-pace reference.",
        "controls": [
            {"key": "min_games", "type": "number", "label": "Min completed games", "min": 1, "max": 30, "step": 1, "default": 5},
            {"key": "highlight_team_ids", "type": "team_multi", "label": "Highlight teams", "max": 3, "help": "Leave empty for the data-driven top three."},
            {"key": "show_median", "type": "boolean", "label": "Median pace line", "default": True},
            {"key": "show_labels", "type": "boolean", "label": "Direct team labels", "default": True},
        ],
    },
    "usage_vs_ts": {
        "key": "usage_vs_ts",
        "name": "Usage vs True Shooting",
        "series": "wednesday",
        "issue": "STAT DROP 02",
        "kicker": "HIGH-USAGE SCORING",
        "description": "True shooting across qualified players, with a usage threshold and the heaviest-load leader.",
        "controls": [
            {"key": "qualified_only", "type": "boolean", "label": "Min 5 GP qualification", "default": True},
            {"key": "min_minutes", "type": "number", "label": "Min minutes per game", "min": 0, "max": 40, "step": 1, "default": 15},
            {"key": "usage_threshold", "type": "number", "label": "High-usage threshold %", "min": 5, "max": 60, "step": 1, "default": 30},
            {"key": "highlight_player_ids", "type": "player_multi", "label": "Highlight players", "max": 3, "help": "Leave empty for the evidence leaders."},
            {"key": "show_reference_lines", "type": "boolean", "label": "Median / threshold lines", "default": True},
            {"key": "show_labels", "type": "boolean", "label": "Direct player labels", "default": True},
        ],
    },
    "three_point_snipers": {
        "key": "three_point_snipers",
        "name": "Three-Point Snipers",
        "series": "wednesday",
        "issue": "STAT DROP 03",
        "kicker": "THREE-POINT SHOOTING",
        "description": "Accuracy and volume on one board, with a configurable attempt floor and a volume threshold.",
        "controls": [
            {"key": "qualified_only", "type": "boolean", "label": "Min 5 GP qualification", "default": True},
            {"key": "min_attempts", "type": "number", "label": "Min three-point attempts", "min": 1, "max": 300, "step": 1, "default": 25},
            {"key": "volume_threshold", "type": "number", "label": "Volume scope: 3P% at least", "min": 0, "max": 100, "step": 1, "default": 50},
            {"key": "highlight_player_ids", "type": "player_multi", "label": "Highlight players", "max": 3, "help": "Leave empty for the accuracy and volume leaders."},
            {"key": "show_labels", "type": "boolean", "label": "Direct player labels", "default": True},
        ],
    },
    "team_matchup": {
        "key": "team_matchup",
        "name": "Team Matchup",
        "series": "sunday",
        "issue": "MATCHUP WATCH",
        "kicker": "TEAM EFFICIENCY",
        "description": "Two confirmed opponents, prominent fixture context, and a small set of comparable team metrics.",
        "controls": [
            {"key": "week_start", "type": "week", "label": "Fixture week", "default": ""},
            {"key": "game_id", "type": "fixture", "label": "Confirmed fixture", "default": 0},
            {"key": "min_games", "type": "number", "label": "Min completed games per team", "min": 1, "max": 40, "step": 1, "default": 5},
            {"key": "metrics", "type": "metrics", "label": "Comparison metrics", "max": 4, "default": ["ppp", "allowed_ppp", "efg"]},
            {"key": "show_takeaway", "type": "boolean", "label": "Observational takeaway", "default": True},
        ],
    },
    "positional_matchup": {
        "key": "positional_matchup",
        "name": "Positional Matchup",
        "series": "sunday",
        "issue": "MATCHUP WATCH",
        "kicker": "POSITIONAL SCORING",
        "description": "Guard, forward and center scoring on a common team-possession denominator, with a descriptive focus.",
        "controls": [
            {"key": "week_start", "type": "week", "label": "Fixture week", "default": ""},
            {"key": "game_id", "type": "fixture", "label": "Confirmed fixture", "default": 0},
            {"key": "min_games", "type": "number", "label": "Min completed games per team", "min": 1, "max": 40, "step": 1, "default": 5},
            {"key": "featured_position", "type": "select", "label": "Featured position", "default": "auto",
             "choices": [["auto", "Best scoring contrast"], ["guard", "Guards"], ["forward", "Forwards"], ["center", "Centers"]]},
        ],
    },
    "recent_form": {
        "key": "recent_form",
        "name": "Recent Form Comparison",
        "series": "sunday",
        "issue": "MATCHUP WATCH",
        "kicker": "LAST FIVE",
        "description": "Independent five-game schedules, final-game values at the endpoints, and separate five-game averages.",
        "controls": [
            {"key": "week_start", "type": "week", "label": "Fixture week", "default": ""},
            {"key": "game_id", "type": "fixture", "label": "Confirmed fixture", "default": 0},
            {"key": "form_window", "type": "number", "label": "Recent-form window (games)", "min": 3, "max": 10, "step": 1, "default": 5},
            {"key": "show_details", "type": "boolean", "label": "Opponent schedule detail", "default": True},
        ],
    },
}
TEMPLATE_ORDER = [
    "pace_vs_ppp",
    "usage_vs_ts",
    "three_point_snipers",
    "team_matchup",
    "positional_matchup",
    "recent_form",
]


def template_catalog() -> list[dict]:
    return [dict(TEMPLATE_DEFS[key]) for key in TEMPLATE_ORDER]


def template_def(template_key: str) -> dict:
    if template_key.startswith("idea:"):
        from analytics.services import m4_ideas
        return m4_ideas.template_def(m4_ideas.parse_template_key(template_key))
    try:
        return TEMPLATE_DEFS[template_key]
    except KeyError as exc:
        raise BundleError(f"Unknown template: {template_key}") from exc


def team_short_name(name: str, alias: str = "") -> str:
    if name in SHORT_TEAM_NAMES:
        return SHORT_TEAM_NAMES[name]
    candidate = (alias or "").strip() or (name or "").strip()
    if candidate.endswith(" Basketball"):
        candidate = candidate[: -len(" Basketball")]
    if candidate.endswith(" Istanbul"):
        candidate = candidate[: -len(" Istanbul")]
    if candidate.endswith(" Tel Aviv"):
        candidate = candidate[: -len(" Tel Aviv")]
    return candidate or name or "Team"


def _date_label(value: str | None) -> str:
    if not value:
        return "Date TBC"
    try:
        return datetime.fromisoformat(value).strftime("%d %b %Y")
    except ValueError:
        return value


def _team_short(team: dict) -> str:
    return team.get("short") or team_short_name(team.get("name") or "", team.get("alias") or "")


def _last_name(name: str) -> str:
    parts = (name or "").split()
    while parts and parts[-1].rstrip(".").lower() in ("jr", "sr", "ii", "iii", "iv", "v"):
        parts.pop()
    return parts[-1] if parts else (name or "")


def _week_label(start: date, end: date) -> str:
    if start.month == end.month:
        return f"{start.day}–{end.day} {start.strftime('%b %Y')}"
    return f"{start.day} {start.strftime('%b')} – {end.day} {end.strftime('%b %Y')}"


def _season_label(title: str) -> str:
    return season_short(title or "")


def _athens_date(value) -> str:
    if not value:
        return "Date TBC"
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except ValueError:
            return value
    if value.tzinfo is None:
        value = value.replace(tzinfo=ZoneInfo("UTC"))
    return value.astimezone(TZ).strftime("%d %b %Y")


# ---------------------------------------------------------------------------
# Frozen data bundle
# ---------------------------------------------------------------------------

def _team_aggregates(team_games: list[TeamGame], games_by_id: dict[int, list[TeamGame]]) -> dict[int, dict]:
    acc: dict[int, dict] = {}
    drb: dict[tuple[int, int], float] = {}
    score_values: dict[int, list[float]] = {}
    margin_values: dict[int, list[float]] = {}
    for row in team_games:
        stats = row.stats or {}
        bucket = acc.setdefault(row.team_id, {
            "fgm": 0.0, "fga": 0.0, "fgm2": 0.0, "fga2": 0.0,
            "fgm3": 0.0, "fga3": 0.0, "ftm": 0.0, "fta": 0.0,
            "tov": 0.0, "orb": 0.0, "drb": 0.0, "ast": 0.0,
            "stl": 0.0, "blk": 0.0, "pts": 0.0, "allowed": 0.0,
            "poss": 0.0, "opp_drb": 0.0, "games": 0, "wins": 0, "losses": 0,
        })
        points = safe_float(row.points)
        if points is None:
            points = safe_float(stats.get("standingScore"), 0) or 0
        allowed = safe_float(row.allowed_points)
        bucket["fgm"] += safe_float(stats.get("field_goals_made_total"), 0) or 0
        bucket["fga"] += safe_float(stats.get("field_goals_attempted_total"), 0) or 0
        bucket["fgm2"] += safe_float(stats.get("field_goals_made_two"), 0) or 0
        bucket["fga2"] += safe_float(stats.get("field_goals_attempted_two"), 0) or 0
        bucket["fgm3"] += safe_float(stats.get("field_goals_made_three"), 0) or 0
        bucket["fga3"] += safe_float(stats.get("field_goals_attempted_three"), 0) or 0
        bucket["ftm"] += safe_float(stats.get("free_throws_made"), 0) or 0
        bucket["fta"] += safe_float(stats.get("free_throws_attempted"), 0) or 0
        bucket["tov"] += safe_float(stats.get("turnovers"), 0) or 0
        bucket["orb"] += safe_float(stats.get("offensiverebounds"), 0) or 0
        bucket["drb"] += safe_float(stats.get("defensiverebounds"), 0) or 0
        bucket["ast"] += safe_float(stats.get("assistances"), 0) or 0
        bucket["stl"] += safe_float(stats.get("steal"), 0) or 0
        bucket["blk"] += safe_float(stats.get("blocks_favour"), 0) or 0
        bucket["pts"] += points
        bucket["allowed"] += allowed or 0
        bucket["poss"] += safe_float(stats.get("possessions"), 0) or 0
        bucket["games"] += 1
        if allowed is not None:
            if points > allowed:
                bucket["wins"] += 1
            elif points < allowed:
                bucket["losses"] += 1
            margin_values.setdefault(row.team_id, []).append(points - allowed)
        score_values.setdefault(row.team_id, []).append(points)
        drb[(row.game_id, row.team_id)] = safe_float(stats.get("defensiverebounds"), 0) or 0
    for row in team_games:
        bucket = acc[row.team_id]
        for opponent in games_by_id.get(row.game_id, []):
            if opponent.team_id != row.team_id:
                bucket["opp_drb"] += drb.get((row.game_id, opponent.team_id), 0.0)
    out = {}
    for team_id, bucket in acc.items():
        fga = bucket["fga"]
        games = bucket["games"] or 0
        denom = fga + 0.44 * bucket["fta"] + bucket["tov"]
        orb_denom = bucket["orb"] + bucket["opp_drb"]
        scores = score_values.get(team_id, [])
        margins = margin_values.get(team_id, [])
        score_sd = pstdev(scores) if len(scores) > 1 else None
        avg_score = bucket["pts"] / games if games else None
        out[team_id] = {
            "efg": (bucket["fgm"] + 0.5 * bucket["fgm3"]) / fga if fga else None,
            "ts_pct": (bucket["pts"] / (2 * (fga + 0.44 * bucket["fta"]))) if (fga + 0.44 * bucket["fta"]) else None,
            "tov_pct": bucket["tov"] / denom if denom else None,
            "orb_pct": bucket["orb"] / orb_denom if orb_denom else None,
            "ft_rate": bucket["fta"] / fga if fga else None,
            "fg2_pct": bucket["fgm2"] / bucket["fga2"] if bucket["fga2"] else None,
            "fg3_pct": bucket["fgm3"] / bucket["fga3"] if bucket["fga3"] else None,
            "three_rate": bucket["fga3"] / fga if fga else None,
            "ast_per_fgm": bucket["ast"] / bucket["fgm"] if bucket["fgm"] else None,
            "ppg": avg_score,
            "opp_ppg": bucket["allowed"] / games if games else None,
            "avg_margin": mean(margins) if margins else None,
            "scoring_sd": score_sd,
            "scoring_cv": (score_sd / avg_score) if score_sd is not None and avg_score else None,
            "win_pct": (bucket["wins"] / games) if games else None,
            "apg": bucket["ast"] / games if games else None,
            "spg": bucket["stl"] / games if games else None,
            "bpg": bucket["blk"] / games if games else None,
            "topg": bucket["tov"] / games if games else None,
            "points": bucket["pts"],
            "possessions": bucket["poss"],
            "games": games,
            "wins": bucket["wins"],
            "losses": bucket["losses"],
            "fgm": bucket["fgm"],
            "fga": bucket["fga"],
            "fgm3": bucket["fgm3"],
            "fga3": bucket["fga3"],
            "fta": bucket["fta"],
            "orb": bucket["orb"],
            "drb": bucket["drb"],
            "ast": bucket["ast"],
            "tov": bucket["tov"],
        }
    return out


def _form_rows(team_games: list[TeamGame], db_to_api: dict[int, int]) -> dict[str, list[dict]]:
    rows_by_team: dict[int, list[dict]] = {}
    for row in team_games:
        game = row.game
        opponent = game.away_team if row.is_home else game.home_team
        stats = row.stats or {}
        off = safe_float(stats.get("offensive_rating"))
        deff = safe_float(stats.get("defensive_rating"))
        diff = (off - deff) / 100 if off is not None and deff is not None else None
        rows_by_team.setdefault(row.team_id, []).append({
            "date": game.date_played.isoformat() if game.date_played else "",
            "round": game.round_title,
            "game_id": game.api_id,
            "opponent": opponent.name if opponent else "",
            "opponent_mark": opponent.mark if opponent else "",
            "opponent_short": team_short_name(opponent.name, opponent.alias) if opponent else "",
            "points": row.points,
            "allowed": row.allowed_points,
            "ppp_diff": diff,
        })
    out = {}
    for team_id, rows in rows_by_team.items():
        rows.sort(key=lambda row: (row["date"], row["game_id"]))
        api_id = db_to_api.get(team_id, team_id)
        out[str(api_id)] = rows[-12:]
    return out


def _team_game_logs(team_games: list[TeamGame], games_by_id: dict[int, list[TeamGame]],
                    db_to_api: dict[int, int]) -> dict[str, list[dict]]:
    logs: dict[str, list[dict]] = {}
    for row in team_games:
        game = row.game
        opponent = next((item for item in games_by_id.get(game.id, []) if item.team_id != row.team_id), None)
        opponent_team = game.away_team if row.is_home else game.home_team
        stats = row.stats or {}
        team_partials = list(row.partials or [])
        if len(team_partials) < 4:
            team_partials = [safe_float(stats.get(f"partials{i}"), 0) or 0 for i in range(1, 5)]
        opp_stats = (opponent.stats or {}) if opponent else {}
        opp_partials = list(opponent.partials or []) if opponent else []
        if len(opp_partials) < 4:
            opp_partials = [safe_float(opp_stats.get(f"partials{i}"), 0) or 0 for i in range(1, 5)]
        quarters_team = [safe_float(value, 0) or 0 for value in team_partials[:4]]
        quarters_opp = [safe_float(value, 0) or 0 for value in opp_partials[:4]]
        points = safe_float(row.points)
        allowed = safe_float(row.allowed_points)
        if points is None:
            points = safe_float(stats.get("standingScore"), 0) or 0
        if allowed is None:
            allowed = safe_float(opp_stats.get("standingScore"), 0) or 0
        half1 = sum(quarters_team[:2])
        half2 = sum(quarters_team[2:4])
        opp_half1 = sum(quarters_opp[:2])
        opp_half2 = sum(quarters_opp[2:4])
        regulation_points = sum(quarters_team)
        overtime_points = max(0.0, (points or 0) - regulation_points)
        source_extra = row.extra_periods or game.extra_periods or 0
        overtime_detected = bool(source_extra) or overtime_points > 0.01
        log = {
            "game_id": game.id,
            "game_api_id": game.api_id,
            "date": game.date_played.isoformat() if game.date_played else "",
            "round": game.round_title,
            "opponent": opponent_team.name if opponent_team else "",
            "opponent_id": opponent_team.api_id if opponent_team else None,
            "opponent_mark": opponent_team.mark if opponent_team else "",
            "opponent_short": team_short_name(opponent_team.name, opponent_team.alias) if opponent_team else "",
            "is_home": bool(row.is_home),
            "points": points,
            "allowed": allowed,
            "win": points > allowed,
            "margin": points - allowed,
            "extra_periods": source_extra,
            "regulation_points": regulation_points,
            "overtime_points": round(overtime_points, 2) if overtime_points > 0.01 else 0.0,
            "overtime_detected": overtime_detected,
            "quarters_team": quarters_team,
            "quarters_opponent": quarters_opp,
            "quarter_margins": [quarters_team[index] - quarters_opp[index] for index in range(4)],
            "half1": half1,
            "half2": half2,
            "opp_half1": opp_half1,
            "opp_half2": opp_half2,
            "half_margins": [half1 - opp_half1, half2 - opp_half2],
            "stats": {
                "offensive_rating": safe_float(stats.get("offensive_rating")),
                "defensive_rating": safe_float(stats.get("defensive_rating")),
                "possessions": safe_float(stats.get("possessions")),
                "field_goals_made_total": safe_float(stats.get("field_goals_made_total")),
                "field_goals_attempted_total": safe_float(stats.get("field_goals_attempted_total")),
                "field_goals_made_two": safe_float(stats.get("field_goals_made_two")),
                "field_goals_attempted_two": safe_float(stats.get("field_goals_attempted_two")),
                "field_goals_made_three": safe_float(stats.get("field_goals_made_three")),
                "field_goals_attempted_three": safe_float(stats.get("field_goals_attempted_three")),
                "free_throws_made": safe_float(stats.get("free_throws_made")),
                "free_throws_attempted": safe_float(stats.get("free_throws_attempted")),
                "turnovers": safe_float(stats.get("turnovers")),
                "offensiverebounds": safe_float(stats.get("offensiverebounds")),
                "defensiverebounds": safe_float(stats.get("defensiverebounds")),
                "assistances": safe_float(stats.get("assistances")),
                "steal": safe_float(stats.get("steal")),
                "blocks_favour": safe_float(stats.get("blocks_favour")),
            },
        }
        api_id = db_to_api.get(row.team_id, row.team_id)
        logs.setdefault(str(api_id), []).append(log)
    for rows in logs.values():
        rows.sort(key=lambda item: (item["date"], item["game_api_id"]))
    return logs


def _player_game_logs(season, team_games: list[TeamGame], games_by_id: dict[int, list[TeamGame]]) -> dict[str, list[dict]]:
    """Compact exact player-game rows (completed games, actual participation only)."""
    from analytics.models import PlayerGameLog

    by_game_team = {(row.game_id, row.team_id): row for row in team_games}
    logs: dict[str, list[dict]] = {}
    rows = (
        PlayerGameLog.objects.filter(season=season)
        .select_related("game", "player_season", "team", "game__home_team", "game__away_team")
        .order_by("date_played", "game__api_id", "api_id")
    )
    for row in rows:
        if not row.game or not row.game.is_played:
            continue
        stats = row.stats or {}
        minutes = safe_float(stats.get("time_played"))
        if minutes is None or minutes <= 0:
            continue  # zero-minute DNP rows are not participation
        game = row.game
        team_game = by_game_team.get((row.game_id, row.team_id))
        if team_game is None:
            continue
        opponent_row = next((item for item in games_by_id.get(row.game_id, []) if item.team_id != row.team_id), None)
        opponent_team = game.away_team if team_game.is_home else game.home_team
        team_points = safe_float(team_game.points)
        if team_points is None:
            team_points = safe_float((team_game.stats or {}).get("standingScore"))
        team_assists = safe_float((team_game.stats or {}).get("assistances"))
        score = safe_float(stats.get("score"), 0) or 0
        assists = safe_float(stats.get("assistances"), 0) or 0
        fga = safe_float(stats.get("field_goals_attempted_total"), 0) or 0
        fta = safe_float(stats.get("free_throws_attempted"), 0) or 0
        ts_denom = 2 * (fga + 0.44 * fta)
        log = {
            "game_id": game.id,
            "game_api_id": game.api_id,
            "date": game.date_played.isoformat() if game.date_played else "",
            "round": game.round_title,
            "opponent": opponent_team.name if opponent_team else "",
            "opponent_id": opponent_team.api_id if opponent_team else None,
            "opponent_short": team_short_name(opponent_team.name, opponent_team.alias) if opponent_team else "",
            "opponent_mark": opponent_team.mark if opponent_team else "",
            "is_home": bool(team_game.is_home),
            "team_points": team_points,
            "team_assists": team_assists,
            "score": score,
            "minutes": minutes,
            "assists": assists,
            "turnovers": safe_float(stats.get("turnovers"), 0) or 0,
            "rebounds": safe_float(stats.get("total_rebounds"), 0) or 0,
            "fga": fga,
            "fgm": safe_float(stats.get("field_goals_made_total"), 0) or 0,
            "fg3a": safe_float(stats.get("field_goals_attempted_three"), 0) or 0,
            "fg3m": safe_float(stats.get("field_goals_made_three"), 0) or 0,
            "fta": fta,
            "ftm": safe_float(stats.get("free_throws_made"), 0) or 0,
            "ts_pct": (score / ts_denom) if ts_denom else None,
            "efg_pct": ((safe_float(stats.get("field_goals_made_total"), 0) or 0)
                        + 0.5 * (safe_float(stats.get("field_goals_made_three"), 0) or 0)) / fga if fga else None,
            "usage_rate": safe_float(stats.get("usage_rate")),
            "start": bool(stats.get("startFive")),
            "win": bool(stats.get("win_status")),
        }
        logs.setdefault(str(row.player_season_id), []).append(log)
    return logs


def _prior_team_history() -> dict[str, dict]:
    prior = TeamSeason.objects.filter(season__api_id=5).select_related("team", "season")
    out = {}
    for ts in prior:
        stats = ts.stats or {}
        positional = {}
        for _, (off_key, def_key) in POSITION_KEYS.items():
            positional[off_key] = safe_float(stats.get(off_key))
            positional[def_key] = safe_float(stats.get(def_key))
        out[ts.team.name] = {
            "season": ts.season.title,
            "season_label": _season_label(ts.season.title),
            "games_played": ts.games_played or 0,
            "wins": ts.wins or 0,
            "losses": ts.losses or 0,
            "pace": ts.pace,
            "ppp": ts.ppp,
            "allowed_ppp": ts.allowed_ppp,
            "ppp_diff": ts.ppp_diff,
            "positional": positional,
            "stats": {
                "offensive_rating": safe_float(stats.get("offensive_rating")),
                "defensive_rating": safe_float(stats.get("defensive_rating")),
                "points_per_possession": safe_float(stats.get("points_per_possession")),
                "allowed_points_per_possession": safe_float(stats.get("allowed_points_per_possession")),
            },
        }
    return out


def _season_short(title: str) -> str:
    return _season_label(title)


def _history_team_entry(ts: TeamSeason) -> dict:
    stats = ts.stats or {}
    positional = {}
    for _, (off_key, def_key) in POSITION_KEYS.items():
        positional[off_key] = safe_float(stats.get(off_key))
        positional[def_key] = safe_float(stats.get(def_key))
    guard = safe_float(positional.get("guard_points_per_possession"))
    forward = safe_float(positional.get("forward_points_per_possession"))
    center = safe_float(positional.get("center_points_per_possession"))
    guard_allowed = safe_float(positional.get("allowed_guard_points_per_possession"))
    forward_allowed = safe_float(positional.get("allowed_forward_points_per_possession"))
    center_allowed = safe_float(positional.get("allowed_center_points_per_possession"))
    shares = {key: None for key in (
        "guard_share", "forward_share", "center_share",
        "allowed_guard_share", "allowed_forward_share", "allowed_center_share",
    )}
    if all(value is not None for value in (guard, forward, center)):
        total = guard + forward + center
        if total:
            shares["guard_share"] = guard / total
            shares["forward_share"] = forward / total
            shares["center_share"] = center / total
    if all(value is not None for value in (guard_allowed, forward_allowed, center_allowed)):
        total_allowed = guard_allowed + forward_allowed + center_allowed
        if total_allowed:
            shares["allowed_guard_share"] = guard_allowed / total_allowed
            shares["allowed_forward_share"] = forward_allowed / total_allowed
            shares["allowed_center_share"] = center_allowed / total_allowed
    share_values = [
        value for key, value in shares.items()
        if key in ("guard_share", "forward_share", "center_share") and value is not None
    ]
    title = stats.get("team_title") or ts.team.name
    return {
        "team_id": ts.team.api_id,
        "name": title,
        "short": team_short_name(title, ts.team.alias),
        "mark": ts.team.mark,
        "season": ts.season.title,
        "season_label": _season_short(ts.season.title),
        "season_api_id": ts.season.api_id,
        "games": safe_float(stats.get("games_observed")),
        "wins": safe_float(stats.get("wins_observed")),
        "losses": safe_float(stats.get("losses_observed")),
        "pace": ts.pace,
        "ppp": ts.ppp,
        "allowed_ppp": ts.allowed_ppp,
        "ppp_diff": ts.ppp_diff,
        "positional": positional,
        "shares": shares,
        "position_spread": pstdev(share_values) if len(share_values) > 1 else None,
        "three_attempts": safe_float(stats.get("three_attempts")),
        "three_attempts_per_game": safe_float(stats.get("three_attempts_per_game")),
        "three_rate": safe_float(stats.get("three_rate")),
        "fga": safe_float(stats.get("fga")),
        "complete": bool(stats.get("history_complete")),
    }


def _history_player_entry(row: PlayerTeamSeason) -> dict:
    stats = row.stats or {}
    name = row.player.display_name or row.player.name
    games = safe_float(stats.get("games_played"))
    if games is None:
        games = safe_float(stats.get("games"))
    if games is None:
        games = safe_float(stats.get("total_games"))
    two_att = safe_float(stats.get("field_goals_two_attempted"))
    three_att = safe_float(stats.get("field_goals_three_attempted"))
    shot_attempts = (two_att + three_att) if two_att is not None and three_att is not None else None
    return {
        "player_id": row.player.api_id,
        "name": name,
        "last": _last_name(name),
        "team": row.team.name,
        "team_short": team_short_name(row.team.name, row.team.alias),
        "mark": row.team.mark,
        "season": row.season.title,
        "season_label": _season_short(row.season.title),
        "season_api_id": row.season.api_id,
        "age": safe_float(stats.get("age")),
        "games": games,
        "qualified": games is not None and games >= 5,
        "score": safe_float(stats.get("score")),
        "minutes": safe_float(stats.get("time_played")),
        "ts_pct": safe_float(stats.get("ts_pct")),
        "usage_pct": safe_float(stats.get("usage_pct")),
        "ast_pct": safe_float(stats.get("ast_pct")),
        "assists": safe_float(stats.get("assistances")),
        "turnovers": safe_float(stats.get("turnovers")),
        "rebounds": safe_float(stats.get("total_rebounds")),
        "stocks": safe_float(stats.get("stocks")),
        "three_rate": safe_float(stats.get("three_p_rate")),
        "three_attempts_per_game": (
            safe_float(stats.get("field_goals_three_attempted_avg"))
            if safe_float(stats.get("field_goals_three_attempted_avg")) is not None
            else ((safe_float(stats.get("field_goals_three_attempted"), 0) or 0) / games if games else None)
        ),
        "shot_attempts": shot_attempts,
        "position": row.position or row.player.position,
        "cv": safe_float(stats.get("cv")),
        "std": safe_float(stats.get("std")),
        "fantasy_total_points": safe_float(stats.get("fantasy_total_points")),
        "consistency_score": safe_float(stats.get("consistency_score")),
        "fantasy_consistency_score": safe_float(stats.get("fantasy_consistency_score")),
        "source": "completed season",
    }


def _history_bundle() -> dict:
    seasons = list(Season.objects.filter(is_active=False).order_by("title"))
    team_seasons: list[dict] = []
    player_seasons: list[dict] = []
    league: list[dict] = []
    for season in seasons:
        team_rows = list(
            TeamSeason.objects.filter(season=season).select_related("team", "season")
        )
        if not team_rows:
            continue
        entry_rows = [_history_team_entry(row) for row in team_rows]
        team_seasons.extend(entry_rows)
        player_rows = list(
            PlayerTeamSeason.objects.filter(season=season)
            .select_related("player", "team", "season")
        )
        player_seasons.extend(_history_player_entry(row) for row in player_rows)
        paces = [row["pace"] for row in entry_rows if row["pace"] is not None]
        ppps = [row["ppp"] for row in entry_rows if row["ppp"] is not None]
        allowed = [row["allowed_ppp"] for row in entry_rows if row["allowed_ppp"] is not None]
        diffs = [row["ppp_diff"] for row in entry_rows if row["ppp_diff"] is not None]
        fga3 = sum(row["three_attempts"] for row in entry_rows if row["three_attempts"] is not None)
        fga = sum(row["fga"] for row in entry_rows if row["fga"] is not None)
        team_games = sum(row["games"] for row in entry_rows if row["games"] is not None)
        league.append({
            "season": season.title,
            "season_label": _season_short(season.title),
            "season_api_id": season.api_id,
            "teams": len(entry_rows),
            "team_games": int(team_games) if team_games else 0,
            "avg_pace": mean(paces) if paces else None,
            "avg_ppp": mean(ppps) if ppps else None,
            "avg_allowed_ppp": mean(allowed) if allowed else None,
            "avg_ppp_diff": mean(diffs) if diffs else None,
            "three_attempts": fga3 if fga3 else None,
            "fga": fga if fga else None,
            "three_rate": (fga3 / fga) if fga else None,
            "three_attempts_per_game": (fga3 / team_games) if team_games else None,
            "complete": all(row["complete"] for row in entry_rows),
            "source": "Catch & Stats historical team-season and team-game lists",
        })
    return {
        "seasons": league,
        "team_seasons": team_seasons,
        "player_seasons": player_seasons,
        "team_season_count": len(team_seasons),
        "player_season_count": len(player_seasons),
    }


def _league_history() -> list[dict]:
    return _history_bundle()["seasons"]


PLAYER_BUNDLE_KEYS = (
    "score", "time_played", "usage_pct", "usage_rate", "ts_pct", "efg_pct",
    "field_goals_two_attempted", "field_goals_two_attempted_avg", "field_goals_two_percent",
    "field_goals_three_attempted", "field_goals_three_attempted_avg",
    "field_goals_three_percent", "field_goals_three_made_avg",
    "free_throws_attempted", "free_throws_attempted_avg", "free_throws_made_avg",
    "free_throws_percent", "assistances", "turnovers", "ast_pct", "ast_to_ratio",
    "offensiverebounds", "defensiverebounds", "total_rebounds", "oreb_pct", "drb_pct",
    "trb_pct", "steal", "blocks_favour", "blocks_against", "stocks", "minus_plus",
    "net_rating", "offensive_rating", "defensive_rating", "per", "cv",
    "consistency_score", "age", "position_title", "valuation", "pps", "three_p_rate",
    "tov_pct", "tov_rate", "ast_ratio",
)


def _player_bundle_stats(stats: dict) -> dict:
    values = {key: safe_float(stats.get(key)) for key in PLAYER_BUNDLE_KEYS}
    ratios = []
    for total_key, avg_key in (
        ("field_goals_two_attempted", "field_goals_two_attempted_avg"),
        ("field_goals_three_attempted", "field_goals_three_attempted_avg"),
        ("free_throws_attempted", "free_throws_attempted_avg"),
    ):
        total = safe_float(stats.get(total_key))
        avg = safe_float(stats.get(avg_key))
        if total is not None and avg is not None and total > 0 and avg > 0:
            ratios.append(total / avg)
    if ratios:
        derived = int(round(median(ratios)))
        values["derived_games"] = derived
        values["derived_games_min"] = round(min(ratios), 2)
        values["derived_games_max"] = round(max(ratios), 2)
        values["derived_games_consistent"] = (max(ratios) - min(ratios)) <= 1.0
    else:
        values["derived_games"] = None
        values["derived_games_min"] = None
        values["derived_games_max"] = None
        values["derived_games_consistent"] = None
    two_att = values.get("field_goals_two_attempted") or 0
    three_att = values.get("field_goals_three_attempted") or 0
    two_pct = values.get("field_goals_two_percent") or 0
    three_pct = values.get("field_goals_three_percent") or 0
    ft_att = values.get("free_throws_attempted") or 0
    ft_pct = values.get("free_throws_percent") or 0
    two_made = two_att * two_pct / 100
    three_made = three_att * three_pct / 100
    ft_made = ft_att * ft_pct / 100
    fgm = two_made + three_made
    fga_total = two_att + three_att
    values["two_made"] = two_made
    values["three_made"] = three_made
    values["free_throws_made"] = ft_made
    values["fgm_total"] = fgm
    values["shot_attempts"] = fga_total
    values["shot_attempts_avg"] = (values.get("field_goals_two_attempted_avg") or 0) + (
        values.get("field_goals_three_attempted_avg") or 0
    )
    values["fg_pct"] = (fgm / fga_total * 100) if fga_total else None
    values["points_excluding_ft"] = (
        values["score"] - values["free_throws_made_avg"]
        if values.get("score") is not None and values.get("free_throws_made_avg") is not None
        else None
    )
    values["share_points_from_three"] = (
        3 * values["field_goals_three_made_avg"] / values["score"]
        if values.get("score") and values.get("field_goals_three_made_avg") is not None
        else None
    )
    minutes = values.get("time_played")
    values["points_per_40"] = values["score"] / minutes * 40 if values.get("score") is not None and minutes else None
    values["points_per_30"] = values["score"] / minutes * 30 if values.get("score") is not None and minutes else None
    values["assists_per_40"] = values["assistances"] / minutes * 40 if values.get("assistances") is not None and minutes else None
    values["rebounds_per_40"] = values["total_rebounds"] / minutes * 40 if values.get("total_rebounds") is not None and minutes else None
    values["stocks_per_40"] = values["stocks"] / minutes * 40 if values.get("stocks") is not None and minutes else None
    values["free_throw_rate"] = (
        (values.get("free_throws_attempted_avg") or 0) / values["shot_attempts_avg"]
        if values.get("shot_attempts_avg") else None
    )
    # The source "cv" is documented by the data itself as fantasy-point variation:
    # std / fantasy points per game; consistency_score = 100 / (1 + cv).
    # It is NOT a scoring standard deviation and must never be presented as one.
    values["source_cv_metric"] = "unverified_source_consistency" if values.get("cv") is not None else None
    return values


def build_bundle(snapshot: DataSnapshot | None = None, season=None) -> dict:
    """Freeze the active-season data needed by all six templates."""
    snapshot = snapshot or DataSnapshot.objects.filter(is_current=True).first()
    season = season or active_season()
    if season is None:
        raise BundleError("No active season is available. Sync Catch & Stats data first.")
    team_seasons = list(TeamSeason.objects.filter(season=season).select_related("team"))
    if not team_seasons:
        raise BundleError("The active season has no team rows. Sync Catch & Stats data first.")
    team_games = list(
        TeamGame.objects.filter(game__season=season, game__is_played=True)
        .select_related("game", "game__home_team", "game__away_team", "team")
    )
    games_by_id: dict[int, list[TeamGame]] = {}
    for row in team_games:
        games_by_id.setdefault(row.game_id, []).append(row)
    aggregates = _team_aggregates(team_games, games_by_id)
    db_to_api = {ts.team_id: ts.team.api_id for ts in team_seasons}
    prior_by_name = _prior_team_history()

    teams = []
    for ts in team_seasons:
        team = ts.team
        stats = ts.stats or {}
        positional = {}
        for _, (off_key, def_key) in POSITION_KEYS.items():
            positional[off_key] = safe_float(stats.get(off_key))
            positional[def_key] = safe_float(stats.get(def_key))
        aggregate = aggregates.get(ts.team_id, {})
        guard = safe_float(positional.get("guard_points_per_possession"))
        forward = safe_float(positional.get("forward_points_per_possession"))
        center = safe_float(positional.get("center_points_per_possession"))
        guard_allowed = safe_float(positional.get("allowed_guard_points_per_possession"))
        forward_allowed = safe_float(positional.get("allowed_forward_points_per_possession"))
        center_allowed = safe_float(positional.get("allowed_center_points_per_possession"))
        total_pos = sum(value for value in (guard, forward, center) if value is not None)
        total_allowed = sum(value for value in (guard_allowed, forward_allowed, center_allowed) if value is not None)
        shares = {
            "guard_share": guard / total_pos if total_pos and guard is not None else None,
            "forward_share": forward / total_pos if total_pos and forward is not None else None,
            "center_share": center / total_pos if total_pos and center is not None else None,
            "allowed_guard_share": guard_allowed / total_allowed if total_allowed and guard_allowed is not None else None,
            "allowed_forward_share": forward_allowed / total_allowed if total_allowed and forward_allowed is not None else None,
            "allowed_center_share": center_allowed / total_allowed if total_allowed and center_allowed is not None else None,
        }
        share_values = [value for key, value in shares.items() if key.endswith("_share") and not key.startswith("allowed_") and value is not None]
        position_spread = pstdev(share_values) if len(share_values) > 1 else None
        teams.append({
            "id": team.api_id,
            "team_season_id": ts.id,
            "name": team.name,
            "alias": team.alias or "",
            "mark": team.mark,
            "code": team.code,
            "tv_code": team.tv_code,
            "short": team_short_name(team.name, team.alias),
            "games_played": ts.games_played or 0,
            "wins": ts.wins or 0,
            "losses": ts.losses or 0,
            "pace": ts.pace,
            "ppp": ts.ppp,
            "allowed_ppp": ts.allowed_ppp,
            "ppp_diff": ts.ppp_diff,
            "win_pct": (ts.wins / ts.games_played) if ts.games_played else None,
            "positional": positional,
            "shares": shares,
            "position_spread": position_spread,
            "aggregate": aggregate,
            "previous": prior_by_name.get(team.name),
        })
    teams.sort(key=lambda team: team["name"])

    players = []
    for row in PlayerTeamSeason.objects.filter(season=season).select_related("player", "team"):
        stats = _player_bundle_stats(row.stats or {})
        name = row.player.display_name or row.player.name
        players.append({
            "id": row.id,
            "player_id": row.player.api_id,
            "name": name,
            "last": _last_name(name),
            "team": row.team.name,
            "team_id": row.team.api_id,
            "team_short": team_short_name(row.team.name, row.team.alias),
            "mark": row.team.mark,
            "position": row.position or row.player.position,
            "qualified": bool(row.qualified_min_games),
            "games_played": stats.get("derived_games"),
            "games_played_source": "derived from season total attempts divided by per-game attempts",
            "games_played_consistent": stats.get("derived_games_consistent"),
            "stats": stats,
        })
    players.sort(key=lambda player: (player["name"], player["id"]))

    fixtures = []
    fixture_rows = (
        Game.objects.filter(season=season, is_played=False)
        .exclude(home_team__isnull=True)
        .exclude(away_team__isnull=True)
        .exclude(date_played__isnull=True)
        .select_related("home_team", "away_team")
        .order_by("date_played", "api_id")
    )
    for game in fixture_rows:
        home = game.home_team
        away = game.away_team
        fixtures.append({
            "id": game.id,
            "api_id": game.api_id,
            "date": game.date_played.isoformat(),
            "round": game.round_title,
            "title": game.title,
            "home": home.name,
            "away": away.name,
            "home_id": home.api_id,
            "away_id": away.api_id,
            "home_short": team_short_name(home.name, home.alias),
            "away_short": team_short_name(away.name, away.alias),
            "home_mark": home.mark,
            "away_mark": away.mark,
            "status": "confirmed upcoming",
        })

    weeks_by_start: dict[date, list[dict]] = {}
    for fixture in fixtures:
        fixture_date = date.fromisoformat(fixture["date"])
        start = fixture_date - timedelta(days=fixture_date.weekday())
        weeks_by_start.setdefault(start, []).append(fixture)
    weeks = []
    for start in sorted(weeks_by_start):
        end = start + timedelta(days=6)
        games = sorted(weeks_by_start[start], key=lambda game: (game["date"], game["id"]))
        rounds = sorted({game["round"] for game in games if game["round"]})
        weeks.append({
            "start": start.isoformat(),
            "end": end.isoformat(),
            "label": _week_label(start, end),
            "rounds": rounds,
            "is_double_round": len(rounds) > 1,
            "games": games,
            "game_count": len(games),
        })

    snapshot_payload = None
    source_date = "Date TBC"
    if snapshot:
        source_date = _athens_date(snapshot.created_at)
        snapshot_payload = {
            "id": snapshot.id,
            "created_at": snapshot.created_at.isoformat() if snapshot.created_at else None,
            "season_title": snapshot.season_title,
            "season_api_id": snapshot.season_api_id,
            "status": snapshot.status,
            "counts": snapshot.counts or {},
            "quality": snapshot.quality or {},
            "is_current": snapshot.is_current,
        }
    season_payload = {
        "api_id": season.api_id,
        "title": season.title,
        "code": season.code,
        "label": _season_label(season.title),
    }
    team_game_logs = _team_game_logs(team_games, games_by_id, db_to_api)
    player_game_logs = _player_game_logs(season, team_games, games_by_id)
    history = _history_bundle()
    league_history = history["seasons"]
    return {
        "schema": BUNDLE_SCHEMA,
        "generated_at": datetime.now(TZ).isoformat(),
        "season": season_payload,
        "snapshot": snapshot_payload,
        "source": {
            "label": "Catch & Stats",
            "data_date": source_date,
            "season_label": season_payload["label"],
            "snapshot_id": snapshot.id if snapshot else None,
            "snapshot_created_at": snapshot.created_at.isoformat() if snapshot and snapshot.created_at else None,
        },
        "teams": teams,
        "players": players,
        "fixtures": fixtures,
        "weeks": weeks,
        "form": {"by_team_id": _form_rows(team_games, db_to_api), "window_max": 12},
        "team_game_logs": team_game_logs,
        "player_game_logs": player_game_logs,
        "league_history": league_history,
        "history": history,
        "league_summary": {
            "teams": len(teams),
            "players": len(players),
            "qualified_players": sum(1 for player in players if player.get("qualified")),
            "completed_games": len({row.game_id for row in team_games}),
            "upcoming_games": len(fixtures),
            "team_game_rows": len(team_games),
        },
        "data_notes": {
            "player_games": "Derived from season total attempts divided by per-game attempts; the min-5-GP flag is not used as a game count. Player game-log ideas use exact ingested participation instead.",
            "history": "Completed team seasons 2016-17 through 2025-26 are imported from the public read-only API and cached locally; the active season is excluded from historical aggregates.",
            "player_game_logs": "Completed current-season games only; exact participation excludes zero-minute DNP rows; team points/assists come from the matching team-game row. Bounded cached ingestion via manage.py sync_game_logs; frozen project bundles never change on refresh.",
            "active_analytics": "Current-season ast_pct/usage_pct and related fields come from the read-only active-season player-team-season analytics cache; zero values are preserved as real zeroes.",
        },
    }


def validate_bundle(bundle: dict | None) -> None:
    if not isinstance(bundle, dict) or bundle.get("schema") != BUNDLE_SCHEMA:
        raise BundleError("Project data bundle is missing or has an unsupported schema.")
    if not bundle.get("season"):
        raise BundleError("Project data bundle has no season metadata.")
    if not isinstance(bundle.get("teams"), list) or not isinstance(bundle.get("players"), list):
        raise BundleError("Project data bundle is incomplete.")
    if not isinstance(bundle.get("fixtures"), list) or not isinstance(bundle.get("weeks"), list):
        raise BundleError("Project data bundle has no fixture data.")
    if not isinstance((bundle.get("form") or {}).get("by_team_id"), dict):
        raise BundleError("Project data bundle has no recent-form data.")


def get_current_bundle() -> dict:
    snapshot = DataSnapshot.objects.filter(is_current=True).first()
    season = active_season()
    key = f"m3:bundle:{snapshot.pk if snapshot else 'none'}:{season.pk if season else 'none'}"
    cached = cache.get(key)
    if cached:
        return cached
    bundle = build_bundle(snapshot=snapshot, season=season)
    cache.set(key, bundle, 300)
    return bundle


# ---------------------------------------------------------------------------
# Config helpers
# ---------------------------------------------------------------------------

def _clamp_int(value, default: int, low: int, high: int) -> int:
    try:
        number = int(float(value))
    except (TypeError, ValueError):
        return default
    return max(low, min(high, number))


def _as_bool(value, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.lower() in ("1", "true", "yes", "on")
    return bool(value)


def _as_id_list(value, allowed: set[int], limit: int) -> list[int]:
    if not isinstance(value, (list, tuple)):
        return []
    out = []
    seen = set()
    for item in value:
        try:
            number = int(item)
        except (TypeError, ValueError):
            continue
        if number in allowed and number not in seen:
            seen.add(number)
            out.append(number)
        if len(out) >= limit:
            break
    return out


def _weeks(bundle: dict) -> list[dict]:
    return list(bundle.get("weeks") or [])


def _week_by_start(bundle: dict, week_start: str) -> dict | None:
    for week in _weeks(bundle):
        if week["start"] == week_start:
            return week
    return None


def _fixture_by_id(bundle: dict, game_id: int) -> dict | None:
    for fixture in bundle.get("fixtures") or []:
        if fixture["id"] == game_id:
            return fixture
    return None


def _fixture_week(bundle: dict, game_id: int) -> dict | None:
    for week in _weeks(bundle):
        for game in week.get("games") or []:
            if game["id"] == game_id:
                return week
    return None


def _team_map(bundle: dict) -> dict[int, dict]:
    return {team["id"]: team for team in bundle.get("teams") or []}


def _form_for(bundle: dict, team_id: int) -> list[dict]:
    return list(((bundle.get("form") or {}).get("by_team_id") or {}).get(str(team_id)) or [])


def _fixture_score(bundle: dict, game: dict, template_key: str, min_games: int = 5) -> float | None:
    teams = _team_map(bundle)
    home = teams.get(game.get("home_id"))
    away = teams.get(game.get("away_id"))
    if not home or not away:
        return None
    if template_key in ("team_matchup", "positional_matchup"):
        if (home.get("games_played") or 0) < min_games or (away.get("games_played") or 0) < min_games:
            return None
    if template_key == "team_matchup":
        home_strength = (home.get("wins") or 0) / (home.get("games_played") or 1)
        away_strength = (away.get("wins") or 0) / (away.get("games_played") or 1)
        return home_strength + away_strength + (home.get("ppp_diff") or 0) + (away.get("ppp_diff") or 0)
    if template_key == "positional_matchup":
        score = 0.0
        home_pos = home.get("positional") or {}
        away_pos = away.get("positional") or {}
        for key, (off_key, def_key) in POSITION_KEYS.items():
            home_off = safe_float(home_pos.get(off_key))
            away_def = safe_float(away_pos.get(def_key))
            away_off = safe_float(away_pos.get(off_key))
            home_def = safe_float(home_pos.get(def_key))
            if home_off is not None and away_def is not None:
                score += abs(home_off - away_def)
            if away_off is not None and home_def is not None:
                score += abs(away_off - home_def)
        return score
    if template_key == "recent_form":
        home_form = _form_for(bundle, home["id"])
        away_form = _form_for(bundle, away["id"])
        if len(home_form) < 5 or len(away_form) < 5:
            return None
        home_mean = mean([row["ppp_diff"] or 0 for row in home_form[-5:]])
        away_mean = mean([row["ppp_diff"] or 0 for row in away_form[-5:]])
        return abs(home_mean - away_mean)
    return 0.0


def pick_default_game(bundle: dict, week_start: str, template_key: str, min_games: int = 5) -> int:
    week = _week_by_start(bundle, week_start)
    if week is None:
        week = (_weeks(bundle) or [None])[0]
    if not week:
        return 0
    scored = []
    for game in week.get("games") or []:
        score = _fixture_score(bundle, game, template_key, min_games=min_games)
        if score is not None:
            scored.append((score, game["id"]))
    if scored:
        scored.sort(key=lambda item: (item[0], -item[1]), reverse=True)
        return scored[0][1]
    games = week.get("games") or []
    return games[0]["id"] if games else 0


def default_config(template_key: str, bundle: dict) -> dict:
    if template_key.startswith("idea:"):
        from analytics.services import m4_ideas
        return m4_ideas.default_config(m4_ideas.parse_template_key(template_key), bundle)
    template_def(template_key)
    weeks = _weeks(bundle)
    week_start = weeks[0]["start"] if weeks else ""
    first_game = pick_default_game(bundle, week_start, template_key) if weeks else 0
    if template_key == "pace_vs_ppp":
        return {"min_games": 5, "highlight_team_ids": [], "show_median": True, "show_labels": True}
    if template_key == "usage_vs_ts":
        return {
            "qualified_only": True,
            "min_minutes": 15,
            "usage_threshold": 30,
            "highlight_player_ids": [],
            "show_reference_lines": True,
            "show_labels": True,
        }
    if template_key == "three_point_snipers":
        return {
            "qualified_only": True,
            "min_attempts": 25,
            "volume_threshold": 50,
            "highlight_player_ids": [],
            "show_labels": True,
        }
    if template_key == "team_matchup":
        return {
            "week_start": week_start,
            "game_id": first_game,
            "min_games": 5,
            "metrics": ["ppp", "allowed_ppp", "efg"],
            "show_takeaway": True,
        }
    if template_key == "positional_matchup":
        return {
            "week_start": week_start,
            "game_id": first_game,
            "min_games": 5,
            "featured_position": "auto",
        }
    if template_key == "recent_form":
        return {
            "week_start": week_start,
            "game_id": first_game,
            "form_window": 5,
            "show_details": True,
        }
    raise BundleError(f"Unknown template: {template_key}")


def normalize_config(template_key: str, bundle: dict, config: dict | None) -> dict:
    if template_key.startswith("idea:"):
        from analytics.services import m4_ideas
        return m4_ideas.normalize_config(m4_ideas.parse_template_key(template_key), bundle, config)
    base = default_config(template_key, bundle)
    if not isinstance(config, dict):
        return base
    out = dict(base)

    if template_key == "pace_vs_ppp":
        out["min_games"] = _clamp_int(config.get("min_games"), base["min_games"], 1, 30)
        allowed = {team["id"] for team in bundle.get("teams") or []}
        out["highlight_team_ids"] = _as_id_list(config.get("highlight_team_ids"), allowed, 3)
        out["show_median"] = _as_bool(config.get("show_median"), base["show_median"])
        out["show_labels"] = _as_bool(config.get("show_labels"), base["show_labels"])
        return out

    if template_key == "usage_vs_ts":
        out["qualified_only"] = _as_bool(config.get("qualified_only"), base["qualified_only"])
        out["min_minutes"] = _clamp_int(config.get("min_minutes"), base["min_minutes"], 0, 40)
        out["usage_threshold"] = _clamp_int(config.get("usage_threshold"), base["usage_threshold"], 5, 60)
        allowed = {player["id"] for player in bundle.get("players") or []}
        out["highlight_player_ids"] = _as_id_list(config.get("highlight_player_ids"), allowed, 3)
        out["show_reference_lines"] = _as_bool(config.get("show_reference_lines"), base["show_reference_lines"])
        out["show_labels"] = _as_bool(config.get("show_labels"), base["show_labels"])
        return out

    if template_key == "three_point_snipers":
        out["qualified_only"] = _as_bool(config.get("qualified_only"), base["qualified_only"])
        out["min_attempts"] = _clamp_int(config.get("min_attempts"), base["min_attempts"], 1, 300)
        out["volume_threshold"] = _clamp_int(config.get("volume_threshold"), base["volume_threshold"], 0, 100)
        allowed = {player["id"] for player in bundle.get("players") or []}
        out["highlight_player_ids"] = _as_id_list(config.get("highlight_player_ids"), allowed, 3)
        out["show_labels"] = _as_bool(config.get("show_labels"), base["show_labels"])
        return out

    if template_key in ("team_matchup", "positional_matchup", "recent_form"):
        weeks = _weeks(bundle)
        week_start = str(config.get("week_start") or base["week_start"] or "")
        week = _week_by_start(bundle, week_start)
        game_id = 0
        try:
            game_id = int(config.get("game_id") or 0)
        except (TypeError, ValueError):
            game_id = 0
        if game_id:
            game_week = _fixture_week(bundle, game_id)
            if game_week:
                if week is None or config.get("week_start") in (None, ""):
                    week = game_week
                elif game_id not in {game["id"] for game in week.get("games") or []}:
                    week = game_week
        if week is None:
            week = weeks[0] if weeks else None
        if week:
            out["week_start"] = week["start"]
            if game_id not in {game["id"] for game in week.get("games") or []}:
                min_games = _clamp_int(config.get("min_games"), 5, 1, 40) if template_key in ("team_matchup", "positional_matchup") else 5
                game_id = pick_default_game(bundle, week["start"], template_key, min_games=min_games)
            out["game_id"] = game_id
        else:
            out["week_start"] = ""
            out["game_id"] = 0

        if template_key == "team_matchup":
            out["min_games"] = _clamp_int(config.get("min_games"), base["min_games"], 1, 40)
            metrics = config.get("metrics")
            if not isinstance(metrics, list):
                metrics = base["metrics"]
            clean = []
            for key in metrics:
                if key in TEAM_METRICS and key not in clean:
                    clean.append(key)
            out["metrics"] = clean[:4] or list(base["metrics"])
            out["show_takeaway"] = _as_bool(config.get("show_takeaway"), base["show_takeaway"])
        elif template_key == "positional_matchup":
            out["min_games"] = _clamp_int(config.get("min_games"), base["min_games"], 1, 40)
            position = str(config.get("featured_position") or base["featured_position"])
            if position not in ("auto", "guard", "forward", "center"):
                position = base["featured_position"]
            out["featured_position"] = position
        else:
            out["form_window"] = _clamp_int(config.get("form_window"), base["form_window"], 3, 10)
            out["show_details"] = _as_bool(config.get("show_details"), base["show_details"])
        return out

    return base


# ---------------------------------------------------------------------------
# Evidence
# ---------------------------------------------------------------------------

def _source(bundle: dict) -> dict:
    return dict(bundle.get("source") or {})


def _season_label_for(bundle: dict) -> str:
    return ((bundle.get("source") or {}).get("season_label") or (bundle.get("season") or {}).get("label") or "")


def _finish_evidence(
    bundle: dict,
    template_key: str,
    config: dict,
    *,
    available: bool,
    headline: str,
    subtitle: str,
    findings: list[str],
    body_data: dict,
    sample_count: str,
    sample_rest: str,
    units: str,
    qualifications: list[str],
    warnings: list[str],
    filters_items: list[dict],
    resolved: dict | None = None,
    unavailable_message: str = "",
) -> dict:
    definition = template_def(template_key)
    sample_text = f"{sample_count} · {sample_rest}"
    sample_html = f"<b>{esc(sample_count)}</b> · {esc(sample_rest)}"
    filters_summary = "; ".join(f"{item['label']}: {item['value']}" for item in filters_items)
    evidence = {
        "template_key": template_key,
        "template_name": definition["name"],
        "series": definition["series"],
        "issue": definition["issue"],
        "kicker": definition["kicker"],
        "available": available,
        "headline": headline,
        "subtitle": subtitle,
        "source": _source(bundle),
        "filters": {"items": filters_items, "summary": filters_summary},
        "sample": sample_html,
        "sample_text": sample_text,
        "units": units,
        "qualifications": qualifications,
        "warnings": warnings,
        "findings": findings,
        "body_data": body_data,
        "config": config,
        "resolved": resolved or {},
        "unavailable_message": unavailable_message,
    }
    evidence["captions"] = generate_captions(evidence, headline, subtitle)
    evidence["signature"] = _signature(evidence)
    return evidence


def _signature(evidence: dict) -> str:
    core = {
        key: evidence.get(key)
        for key in (
            "template_key", "available", "headline", "subtitle", "source",
            "sample_text", "units", "qualifications", "warnings", "findings",
            "body_data", "filters", "config", "resolved", "unavailable_message",
        )
    }
    raw = json.dumps(core, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _evidence_pace(bundle: dict, config: dict) -> dict:
    min_games = config["min_games"]
    teams = [
        team for team in bundle.get("teams") or []
        if team.get("pace") is not None
        and team.get("ppp_diff") is not None
        and (team.get("games_played") or 0) >= min_games
    ]
    teams.sort(key=lambda team: (team["ppp_diff"], team["id"]), reverse=True)
    warnings = []
    available = len(teams) >= 3
    if not available:
        warnings.append("Fewer than three teams meet the minimum completed-games filter.")
    top3 = teams[:3]
    median_pace = median(team["pace"] for team in teams) if teams else 0.0
    below = len(top3) == 3 and all(team["pace"] < median_pace for team in top3)
    if len(top3) == 3 and not below:
        warnings.append("The top three are not all below the median pace, so the slower-pace headline is not used.")
    selected_ids = config["highlight_team_ids"]
    selected = [team for team in teams if team["id"] in selected_ids][:3]
    if selected_ids and not selected:
        warnings.append("The selected highlight teams are excluded by the current filters.")
    if not selected:
        selected = top3
    highlight_ids = [team["id"] for team in selected]
    labels = {
        team["id"]: f"{_team_short(team)} {team['ppp_diff'] * 100:+.1f}"
        for team in selected
    } if config["show_labels"] else {}
    rows = [
        {
            "id": team["id"],
            "pace": team["pace"],
            "diff": round(team["ppp_diff"] * 100, 2),
            "name": team["name"],
            "short": _team_short(team),
        }
        for team in teams
    ]
    if below:
        headline = "The Best Differentials Come at a Slower Pace"
        names = ", ".join(f"{_team_short(team)} {team['ppp_diff'] * 100:+.1f}" for team in top3)
        subtitle = (
            f"Top three points-per-possession differentials all sit below the "
            f"{median_pace:.1f} median pace. {names} per 100."
        )
    elif top3:
        headline = f"{_team_short(top3[0])} Leads the Differential Race"
        subtitle = (
            f"Points-per-possession differential per 100 across {len(teams)} qualifying teams. "
            f"{_team_short(top3[0])} leads at {top3[0]['ppp_diff'] * 100:+.1f}."
        )
    else:
        headline = "Pace and Differential Snapshot"
        subtitle = "No teams meet the current minimum-games filter."
    games = sorted({team.get("games_played") or 0 for team in teams})
    if len(games) == 1 and games[0]:
        games_text = f"{games[0]} completed games each"
    elif games:
        games_text = f"min {games[0]} completed games"
    else:
        games_text = "no completed games"
    season_label = _season_label_for(bundle)
    findings = []
    if top3:
        top_pace = mean(team["pace"] for team in top3)
        findings.append(f"{_team_short(top3[0])} leads at {top3[0]['ppp_diff'] * 100:+.1f} per 100.")
        findings.append(f"Median pace is {median_pace:.1f}; the top three average {top_pace:.1f}.")
        findings.append(f"{len(teams)} teams qualify at {games_text}.")
    else:
        findings.append("No teams qualify under the current minimum-games filter.")
    filters_items = [
        {"label": "Min completed games", "value": str(min_games)},
        {"label": "Highlights", "value": "Auto (top three)" if not selected_ids else ", ".join(_team_short(team) for team in selected)},
        {"label": "Median pace line", "value": "On" if config["show_median"] else "Off"},
        {"label": "Team labels", "value": "On" if config["show_labels"] else "Off"},
    ]
    return _finish_evidence(
        bundle,
        "pace_vs_ppp",
        config,
        available=available,
        headline=headline,
        subtitle=subtitle,
        findings=findings,
        body_data={
            "rows": rows,
            "highlights": highlight_ids,
            "labels": labels,
            "median_pace": median_pace,
            "show_median": config["show_median"],
            "show_labels": config["show_labels"],
            "top3": [team["id"] for team in top3],
        },
        sample_count=f"{len(teams)} teams",
        sample_rest=f"{games_text} · {season_label}",
        units="points per possession differential per 100 possessions; pace = possessions per 40 minutes",
        qualifications=["Completed games only.", f"Minimum {min_games} completed games per team."],
        warnings=warnings,
        filters_items=filters_items,
        unavailable_message=warnings[0] if warnings else "",
    )


def _evidence_usage(bundle: dict, config: dict) -> dict:
    rows = []
    for player in bundle.get("players") or []:
        if config["qualified_only"] and not player.get("qualified"):
            continue
        stats = player.get("stats") or {}
        usage = safe_float(stats.get("usage_pct"))
        ts = safe_float(stats.get("ts_pct"))
        minutes = safe_float(stats.get("time_played"))
        if usage is None or ts is None or minutes is None or minutes < config["min_minutes"]:
            continue
        rows.append({
            "id": player["id"],
            "player": player["name"],
            "last": player["last"],
            "team": player["team"],
            "team_short": player["team_short"],
            "mark": player["mark"],
            "usage": usage,
            "ts": ts,
            "minutes": minutes,
        })
    rows.sort(key=lambda row: (row["usage"], row["id"]), reverse=True)
    high = [row for row in rows if row["usage"] >= config["usage_threshold"]]
    high.sort(key=lambda row: (row["ts"], row["usage"]), reverse=True)
    load = max(rows, key=lambda row: row["usage"]) if rows else None
    ts_leader = high[0] if high else None
    warnings = []
    if not rows:
        warnings.append("No players meet the qualification and minutes filters.")
    elif len(rows) < 10:
        warnings.append("Fewer than ten players meet the current filters; treat the chart as a small sample.")
    if not high and rows:
        warnings.append(f"No qualified player reaches {config['usage_threshold']}% usage in this sample.")
    if high and len(high) < 2:
        warnings.append("Only one player reaches the high-usage threshold.")
    selected_ids = config["highlight_player_ids"]
    selected = [row for row in rows if row["id"] in selected_ids][:3]
    if selected_ids and not selected:
        warnings.append("The selected highlight players are excluded by the current filters.")
    if not selected:
        selected = [row for row in (ts_leader, load) if row]
    unique = []
    seen = set()
    for row in selected:
        if row["id"] not in seen:
            seen.add(row["id"])
            unique.append(row)
    labels = {row["id"]: f"{row['last']} {row['ts'] * 100:.1f}%" for row in unique} if config["show_labels"] else {}
    median_ts = median(row["ts"] for row in rows) if rows else 0.0
    if ts_leader:
        headline = f"{ts_leader['last']} Leads High-Usage Scorers in True Shooting"
        subtitle = (
            f"Highest true shooting among {len(high)} qualified players at "
            f"{config['usage_threshold']}%+ usage. {load['last']} carries the heaviest load: "
            f"{load['usage']:.1f}% usage."
        )
    elif rows:
        headline = f"Usage and True Shooting Across {len(rows)} Players"
        subtitle = f"No player reaches {config['usage_threshold']}% usage under the current filters; the full qualifying pool is shown."
    else:
        headline = "Usage and True Shooting"
        subtitle = "No players meet the current qualification, minutes and usage filters."
    findings = []
    if ts_leader:
        findings.append(
            f"{ts_leader['last']} leads high-usage true shooting at {ts_leader['ts'] * 100:.1f}% "
            f"({ts_leader['usage']:.1f}% usage)."
        )
    if load:
        findings.append(f"{load['last']} carries the heaviest load at {load['usage']:.1f}% usage.")
    if rows:
        findings.append(f"{len(high)} of {len(rows)} players reach {config['usage_threshold']}% usage; median true shooting is {median_ts * 100:.1f}%.")
    else:
        findings.append("No player rows meet the current filters.")
    filters_items = [
        {"label": "Min 5 GP qualification", "value": "On" if config["qualified_only"] else "Off"},
        {"label": "Min minutes per game", "value": f"{config['min_minutes']:.0f}"},
        {"label": "High-usage threshold", "value": f"{config['usage_threshold']}%"},
        {"label": "Highlights", "value": "Auto (evidence leaders)" if not selected_ids else ", ".join(row["last"] for row in unique)},
    ]
    sample_count = f"{len(rows)} qualified players" if config["qualified_only"] else f"{len(rows)} players"
    sample_rest = (
        f"min 5 GP, {config['min_minutes']:.0f} MPG · {_season_label_for(bundle)}"
        if config["qualified_only"]
        else f"min {config['min_minutes']:.0f} MPG · {_season_label_for(bundle)}"
    )
    return _finish_evidence(
        bundle,
        "usage_vs_ts",
        config,
        available=bool(rows),
        headline=headline,
        subtitle=subtitle,
        findings=findings,
        body_data={
            "rows": [{**row, "ts": round(row["ts"] * 100, 2)} for row in rows],
            "highlights": [row["id"] for row in unique],
            "labels": labels,
            "median_ts": median_ts * 100,
            "usage_threshold": config["usage_threshold"],
            "show_reference_lines": config["show_reference_lines"],
            "show_labels": config["show_labels"],
        },
        sample_count=sample_count,
        sample_rest=sample_rest,
        units="usage %; true shooting %",
        qualifications=[
            "Min 5 games played where qualification is enabled.",
            f"Minimum {config['min_minutes']:.0f} minutes per game.",
            f"High-usage scope: {config['usage_threshold']}%+ usage.",
        ],
        warnings=warnings,
        filters_items=filters_items,
        unavailable_message=warnings[0] if warnings else "",
    )


def _evidence_three(bundle: dict, config: dict) -> dict:
    rows = []
    for player in bundle.get("players") or []:
        if config["qualified_only"] and not player.get("qualified"):
            continue
        stats = player.get("stats") or {}
        attempts = safe_float(stats.get("field_goals_three_attempted"))
        pct = safe_float(stats.get("field_goals_three_percent"))
        if attempts is None or pct is None or pct <= 0 or attempts < config["min_attempts"]:
            continue
        rows.append({
            "id": player["id"],
            "player": player["name"],
            "last": player["last"],
            "team": player["team"],
            "team_short": player["team_short"],
            "mark": player["mark"],
            "attempts": attempts,
            "pct": pct,
        })
    rows.sort(key=lambda row: (row["pct"], row["attempts"], row["id"]), reverse=True)
    top = rows[0] if rows else None
    at_volume = [row for row in rows if row["pct"] >= config["volume_threshold"]]
    volume = max(at_volume, key=lambda row: (row["attempts"], row["pct"])) if at_volume else None
    warnings = []
    if not rows:
        warnings.append("No players meet the qualification and attempts filters.")
    elif len(rows) < 2:
        warnings.append("Only one player meets the current attempt floor.")
    if rows and not volume:
        warnings.append(f"No qualified shooter reaches {config['volume_threshold']}% from three.")
    selected_ids = config["highlight_player_ids"]
    selected = [row for row in rows if row["id"] in selected_ids][:3]
    if selected_ids and not selected:
        warnings.append("The selected highlight players are excluded by the current filters.")
    if not selected:
        selected = [row for row in (top, volume) if row]
    unique = []
    seen = set()
    for row in selected:
        if row["id"] not in seen:
            seen.add(row["id"])
            unique.append(row)
    labels = {
        row["id"]: f"{row['last']} {row['pct']:.1f}% · {row['attempts']:.0f} 3PA"
        for row in unique
    } if config["show_labels"] else {}
    if top and volume and volume["id"] != top["id"]:
        headline = f"{top['last']} Leads in Accuracy. {volume['last']} Brings the Volume."
        subtitle = (
            f"In the {config['min_attempts']}-attempt sample, {top['last']} leads three-point accuracy. "
            f"Among {config['volume_threshold']}%+ shooters, {volume['last']} has the most attempts."
        )
    elif top and volume:
        headline = f"{top['last']} Leads Accuracy and Volume."
        subtitle = f"{top['last']} leads both accuracy and volume in the {config['min_attempts']}-attempt sample."
    elif top:
        headline = f"{top['last']} Leads Three-Point Accuracy"
        subtitle = (
            f"{top['last']} leads accuracy in the {config['min_attempts']}-attempt sample; "
            f"no shooter at {config['volume_threshold']}%+ has a volume edge."
        )
    else:
        headline = "Three-Point Shooting Snapshot"
        subtitle = "No players meet the current qualification and attempts filters."
    findings = []
    if top:
        findings.append(f"{top['last']} leads three-point accuracy at {top['pct']:.1f}% on {top['attempts']:.0f} attempts.")
    if volume:
        findings.append(f"{volume['last']} has the most attempts among {config['volume_threshold']}%+ shooters: {volume['attempts']:.0f} at {volume['pct']:.1f}%.")
    findings.append(f"{len(rows)} players clear the {config['min_attempts']}-attempt floor.")
    filters_items = [
        {"label": "Min 5 GP qualification", "value": "On" if config["qualified_only"] else "Off"},
        {"label": "Min three-point attempts", "value": str(config["min_attempts"])},
        {"label": "Volume scope", "value": f"{config['volume_threshold']}%+"},
        {"label": "Highlights", "value": "Auto (accuracy / volume)" if not selected_ids else ", ".join(row["last"] for row in unique)},
    ]
    sample_count = f"{len(rows)} players"
    sample_rest = (
        f"min 5 GP, {config['min_attempts']} 3PA · {_season_label_for(bundle)}"
        if config["qualified_only"]
        else f"min {config['min_attempts']} 3PA · {_season_label_for(bundle)}"
    )
    return _finish_evidence(
        bundle,
        "three_point_snipers",
        config,
        available=bool(rows),
        headline=headline,
        subtitle=subtitle,
        findings=findings,
        body_data={
            "rows": rows,
            "highlights": [row["id"] for row in unique],
            "labels": labels,
            "min_attempts": config["min_attempts"],
            "volume_threshold": config["volume_threshold"],
            "show_labels": config["show_labels"],
        },
        sample_count=sample_count,
        sample_rest=sample_rest,
        units="three-point percentage and attempts",
        qualifications=[
            "Min 5 games played where qualification is enabled.",
            f"Minimum {config['min_attempts']} three-point attempts.",
            f"Volume scope: {config['volume_threshold']}%+ accuracy.",
        ],
        warnings=warnings,
        filters_items=filters_items,
        unavailable_message=warnings[0] if warnings else "",
    )


def _fixture_filter_value(game: dict) -> str:
    date_label = ""
    if game.get("date"):
        try:
            date_label = datetime.fromisoformat(game["date"]).strftime("%d %b")
        except ValueError:
            date_label = game["date"]
    return f"{game.get('home_short') or game.get('home')} vs {game.get('away_short') or game.get('away')} · {date_label} · R{game.get('round') or '—'}"


def _fixture_context(bundle: dict, config: dict) -> tuple[dict | None, dict | None, dict | None]:
    game = _fixture_by_id(bundle, config.get("game_id") or 0)
    if not game:
        return None, None, None
    teams = _team_map(bundle)
    return game, teams.get(game["home_id"]), teams.get(game["away_id"])


def _common_fixture_filters(bundle: dict, config: dict, game: dict | None, extra: list[dict] | None = None) -> list[dict]:
    items = []
    if game:
        week = _fixture_week(bundle, game["id"])
        items.append({"label": "Week", "value": week["label"] if week else "—"})
        items.append({"label": "Fixture", "value": _fixture_filter_value(game)})
    if extra:
        items.extend(extra)
    return items


def _evidence_team(bundle: dict, config: dict) -> dict:
    game, home, away = _fixture_context(bundle, config)
    warnings = []
    if game is None:
        warnings.append("The selected confirmed fixture is not available in this project's frozen data bundle.")
        return _finish_evidence(
            bundle, "team_matchup", config, available=False,
            headline="Team Matchup", subtitle="Select a confirmed upcoming fixture.",
            findings=["No fixture available."], body_data={"fixture": None},
            sample_count="0 teams", sample_rest=_season_label_for(bundle),
            units="points per possession; effective field goal %",
            qualifications=["Completed games only."], warnings=warnings,
            filters_items=_common_fixture_filters(bundle, config, None),
            unavailable_message=warnings[0],
        )
    teams = _team_map(bundle)
    if not home or not away:
        warnings.append("One or both teams are missing from the frozen team data.")
        return _finish_evidence(
            bundle, "team_matchup", config, available=False,
            headline=f"{game['home_short']} vs {game['away_short']}: The Efficiency Gap",
            subtitle="Team data is unavailable for this fixture.",
            findings=["Team data is unavailable."], body_data={"fixture": game},
            sample_count="0 teams", sample_rest=_season_label_for(bundle),
            units="points per possession; effective field goal %",
            qualifications=["Completed games only."], warnings=warnings,
            filters_items=_common_fixture_filters(bundle, config, game),
            unavailable_message=warnings[0],
        )
    min_games = config["min_games"]
    if (home.get("games_played") or 0) < min_games or (away.get("games_played") or 0) < min_games:
        warnings.append(
            f"Each team needs at least {min_games} completed games. "
            f"{home['short']} has {home.get('games_played') or 0}; {away['short']} has {away.get('games_played') or 0}."
        )
    if home.get("ppp_diff") is None or away.get("ppp_diff") is None:
        warnings.append("Points-per-possession differential is unavailable for one or both teams.")
    for key in config["metrics"]:
        if _metric_value(home, key) is None or _metric_value(away, key) is None:
            warnings.append(f"{TEAM_METRICS[key]['label']} is unavailable for one or both teams.")
    available = (
        (home.get("games_played") or 0) >= min_games
        and (away.get("games_played") or 0) >= min_games
        and home.get("ppp_diff") is not None
        and away.get("ppp_diff") is not None
    )
    home_diff = (home.get("ppp_diff") or 0) * 100
    away_diff = (away.get("ppp_diff") or 0) * 100
    stronger = home if home_diff >= away_diff else away
    home_efg = (home.get("aggregate") or {}).get("efg")
    away_efg = (away.get("aggregate") or {}).get("efg")
    better_efg = None
    if home_efg is not None and away_efg is not None:
        better_efg = home if home_efg >= away_efg else away
    if better_efg is None:
        takeaway = f"{_team_short(stronger)} owns the stronger points-per-possession differential in this matchup."
    elif stronger["id"] == better_efg["id"]:
        takeaway = f"{_team_short(stronger)} pairs the stronger differential with the better effective field-goal percentage."
    else:
        takeaway = (
            f"{_team_short(stronger)} brings the stronger differential; "
            f"{_team_short(better_efg)} owns the better effective field-goal percentage."
        )
    games = sorted({home.get("games_played") or 0, away.get("games_played") or 0})
    if len(games) == 1:
        games_text = f"{games[0]} completed games each"
    else:
        games_text = f"{home.get('games_played') or 0} vs {away.get('games_played') or 0} completed games"
    findings = [
        f"{home['short']} {home_diff:+.1f} and {away['short']} {away_diff:+.1f} per 100 possessions.",
    ]
    if home_efg is not None and away_efg is not None:
        findings.append(f"Effective field goal: {home['short']} {home_efg * 100:.1f}% vs {away['short']} {away_efg * 100:.1f}%.")
    findings.append(f"{game['home_short']} host {game['away_short']} in Round {game.get('round') or '—'} on {_date_label(game.get('date'))}.")
    metric_labels = ", ".join(TEAM_METRICS[key]["label"] for key in config["metrics"])
    filters_items = _common_fixture_filters(bundle, config, game, [
        {"label": "Min completed games", "value": str(min_games)},
        {"label": "Metrics", "value": metric_labels},
    ])
    return _finish_evidence(
        bundle,
        "team_matchup",
        config,
        available=available,
        headline=f"{home['short']} vs {away['short']}: The Efficiency Gap",
        subtitle=f"Points per possession differential per 100: {home_diff:+.1f} vs {away_diff:+.1f}.",
        findings=findings,
        body_data={
            "fixture": game,
            "home": home,
            "away": away,
            "metric_keys": list(config["metrics"]),
            "takeaway": takeaway,
            "show_takeaway": config["show_takeaway"],
        },
        sample_count=games_text,
        sample_rest=_season_label_for(bundle),
        units="points per possession; points allowed per possession; effective field goal %",
        qualifications=[
            "Completed games only.",
            f"Minimum {min_games} completed games per team.",
            "Descriptive comparison only; no predictive claim.",
        ],
        warnings=warnings,
        filters_items=filters_items,
        unavailable_message=warnings[0] if warnings else "",
    )


def _position_edges(home: dict, away: dict) -> list[dict]:
    home_pos = home.get("positional") or {}
    away_pos = away.get("positional") or {}
    edges = []
    for key, (off_key, def_key) in POSITION_KEYS.items():
        home_off = safe_float(home_pos.get(off_key))
        away_def = safe_float(away_pos.get(def_key))
        away_off = safe_float(away_pos.get(off_key))
        home_def = safe_float(home_pos.get(def_key))
        if home_off is not None and away_def is not None:
            edges.append({"side": "home", "position": key, "edge": home_off - away_def})
        if away_off is not None and home_def is not None:
            edges.append({"side": "away", "position": key, "edge": away_off - home_def})
    return edges


def _evidence_positional(bundle: dict, config: dict) -> dict:
    game, home, away = _fixture_context(bundle, config)
    warnings = []
    if game is None:
        warnings.append("The selected confirmed fixture is not available in this project's frozen data bundle.")
        return _finish_evidence(
            bundle, "positional_matchup", config, available=False,
            headline="Positional Matchup", subtitle="Select a confirmed upcoming fixture.",
            findings=["No fixture available."], body_data={"fixture": None},
            sample_count="0 teams", sample_rest=_season_label_for(bundle),
            units="points per team possession",
            qualifications=["Completed games only."], warnings=warnings,
            filters_items=_common_fixture_filters(bundle, config, None),
            unavailable_message=warnings[0],
        )
    if not home or not away:
        warnings.append("One or both teams are missing from the frozen team data.")
        return _finish_evidence(
            bundle, "positional_matchup", config, available=False,
            headline="Positional Matchup", subtitle="Team data is unavailable for this fixture.",
            findings=["Team data is unavailable."], body_data={"fixture": game},
            sample_count="0 teams", sample_rest=_season_label_for(bundle),
            units="points per team possession",
            qualifications=["Completed games only."], warnings=warnings,
            filters_items=_common_fixture_filters(bundle, config, game),
            unavailable_message=warnings[0],
        )
    min_games = config["min_games"]
    if (home.get("games_played") or 0) < min_games or (away.get("games_played") or 0) < min_games:
        warnings.append(
            f"Each team needs at least {min_games} completed games. "
            f"{home['short']} has {home.get('games_played') or 0}; {away['short']} has {away.get('games_played') or 0}."
        )
    rows = []
    values = []
    for key, label in (("guard", "Guards"), ("forward", "Forwards"), ("center", "Centers")):
        off_key, def_key = POSITION_KEYS[key]
        home_pos = home.get("positional") or {}
        away_pos = away.get("positional") or {}
        row = {
            "key": key,
            "label": label,
            "home_offense": safe_float(home_pos.get(off_key)),
            "away_allowed": safe_float(away_pos.get(def_key)),
            "away_offense": safe_float(away_pos.get(off_key)),
            "home_allowed": safe_float(home_pos.get(def_key)),
        }
        rows.append(row)
        values.extend(value for value in (
            row["home_offense"], row["away_allowed"], row["away_offense"], row["home_allowed"],
        ) if value is not None)
    edges = _position_edges(home, away)
    if not edges:
        warnings.append("Positional scoring splits are unavailable for both teams.")
    featured = None
    if edges:
        if config["featured_position"] == "auto":
            featured = max(edges, key=lambda item: (item["edge"], item["position"]))
        else:
            candidates = [item for item in edges if item["position"] == config["featured_position"]]
            if candidates:
                featured = max(candidates, key=lambda item: item["edge"])
    if featured is None and edges:
        featured = max(edges, key=lambda item: item["edge"])
    if featured is None:
        featured_side = home
        featured_key = "forward"
    else:
        featured_side = home if featured["side"] == "home" else away
        featured_key = featured["position"]
    other = away if featured_side["id"] == home["id"] else home
    featured_row = next((row for row in rows if row["key"] == featured_key), None)
    if featured_row is None:
        featured_row = rows[1]
        featured_key = "forward"
    featured_offense = featured_row["home_offense"] if featured_side["id"] == home["id"] else featured_row["away_offense"]
    other_allowed = featured_row["away_allowed"] if featured_side["id"] == home["id"] else featured_row["home_allowed"]
    plural = POSITION_LABELS[featured_key]
    lower = plural.lower()
    if featured_offense is not None and other_allowed is not None:
        headline = f"{featured_side['short']}'s {plural} Take Center Stage"
        subtitle = (
            f"{featured_side['short']} scores {featured_offense:.3f} points per team possession through its "
            f"{lower}; {other['short']} allows {other_allowed:.3f}."
        )
    else:
        headline = "Positional Matchup"
        subtitle = "Positional scoring values are incomplete for this matchup."
    side_values = []
    for row in rows:
        value = row["home_offense"] if featured_side["id"] == home["id"] else row["away_offense"]
        if value is not None:
            side_values.append((row["key"], value))
    if side_values:
        best_key, best_value = max(side_values, key=lambda item: item[1])
        if best_key == featured_key:
            takeaway = f"{featured_side['short']}'s {lower} are the bright spot in this positional profile."
        else:
            takeaway = (
                f"{featured_side['short']}'s {POSITION_LABELS[best_key].lower()} lead its positional profile "
                f"at {best_value:.3f} points per team possession."
            )
    else:
        takeaway = "Positional scoring values are incomplete for this matchup."
    available = bool(edges) and (home.get("games_played") or 0) >= min_games and (away.get("games_played") or 0) >= min_games
    if not available and not warnings:
        warnings.append("Not enough completed games or positional values for this comparison.")
    max_value = max(values) if values else 1.0
    games = sorted({home.get("games_played") or 0, away.get("games_played") or 0})
    games_text = f"{games[0]} completed games each" if len(games) == 1 else f"{home.get('games_played') or 0} vs {away.get('games_played') or 0} completed games"
    findings = []
    if featured_offense is not None and other_allowed is not None:
        findings.append(f"{featured_side['short']} {lower}: {featured_offense:.3f} points per team possession.")
        findings.append(f"{other['short']} allows {other_allowed:.3f} on the same position.")
    if side_values:
        best_key, best_value = max(side_values, key=lambda item: item[1])
        findings.append(f"{featured_side['short']}'s most productive position is {POSITION_LABELS[best_key].lower()} at {best_value:.3f}.")
    if not findings:
        findings.append("Positional values are incomplete for this matchup.")
    filters_items = _common_fixture_filters(bundle, config, game, [
        {"label": "Min completed games", "value": str(min_games)},
        {"label": "Featured position", "value": "Auto (best contrast)" if config["featured_position"] == "auto" else plural},
    ])
    return _finish_evidence(
        bundle,
        "positional_matchup",
        config,
        available=available,
        headline=headline,
        subtitle=subtitle,
        findings=findings,
        body_data={
            "fixture": game,
            "home": home,
            "away": away,
            "rows": rows,
            "max_value": max_value,
            "featured_key": featured_key,
            "featured_side": "home" if featured_side["id"] == home["id"] else "away",
            "takeaway": takeaway,
        },
        sample_count=games_text,
        sample_rest=f"points per team possession · {_season_label_for(bundle)}",
        units="points per team possession; denominator = team possessions",
        qualifications=[
            "Completed games only.",
            f"Minimum {min_games} completed games per team.",
            "Direct descriptive comparison; no predictive advantage is claimed.",
        ],
        warnings=warnings,
        filters_items=filters_items,
        resolved={"featured_position": featured_key, "featured_side": "home" if featured_side["id"] == home["id"] else "away"},
        unavailable_message=warnings[0] if warnings else "",
    )


def _recent_alignment(home_form: list[dict], away_form: list[dict], window: int) -> dict:
    home_rows = sorted(home_form, key=lambda row: (row.get("date") or "", row.get("game_id") or 0))[-window:]
    away_rows = sorted(away_form, key=lambda row: (row.get("date") or "", row.get("game_id") or 0))[-window:]
    if len(home_rows) != window or len(away_rows) != window:
        raise ValueError("Recent form requires the full window for both teams")
    rows = []
    for index in range(window):
        home = home_rows[index]
        away = away_rows[index]
        rows.append({
            "game": index + 1,
            "home": {
                "date": home.get("date"),
                "opponent": home.get("opponent"),
                "opponent_mark": home.get("opponent_mark"),
                "value": (home.get("ppp_diff") or 0) * 100,
            },
            "away": {
                "date": away.get("date"),
                "opponent": away.get("opponent"),
                "opponent_mark": away.get("opponent_mark"),
                "value": (away.get("ppp_diff") or 0) * 100,
            },
        })
    home_avg = sum(row["home"]["value"] for row in rows) / window
    away_avg = sum(row["away"]["value"] for row in rows) / window
    different_schedules = any(
        row["home"]["date"] != row["away"]["date"]
        or row["home"]["opponent"] != row["away"]["opponent"]
        for row in rows
    )
    return {
        "rows": rows,
        "home_avg": home_avg,
        "away_avg": away_avg,
        "home_games": window,
        "away_games": window,
        "different_schedules": different_schedules,
    }


def _evidence_recent(bundle: dict, config: dict) -> dict:
    game, home, away = _fixture_context(bundle, config)
    window = config["form_window"]
    word = NUMBER_WORDS.get(window, str(window))
    warnings = []
    if game is None:
        warnings.append("The selected confirmed fixture is not available in this project's frozen data bundle.")
        return _finish_evidence(
            bundle, "recent_form", config, available=False,
            headline="Recent Form Comparison", subtitle="Select a confirmed upcoming fixture.",
            findings=["No fixture available."], body_data={"fixture": None, "window": window},
            sample_count=f"0 completed games", sample_rest=_season_label_for(bundle),
            units="points per possession differential per 100 possessions",
            qualifications=["Completed games only."], warnings=warnings,
            filters_items=_common_fixture_filters(bundle, config, None),
            unavailable_message=warnings[0],
        )
    if not home or not away:
        warnings.append("One or both teams are missing from the frozen team data.")
        return _finish_evidence(
            bundle, "recent_form", config, available=False,
            headline="Recent Form Comparison", subtitle="Team data is unavailable for this fixture.",
            findings=["Team data is unavailable."], body_data={"fixture": game, "window": window},
            sample_count="0 completed games", sample_rest=_season_label_for(bundle),
            units="points per possession differential per 100 possessions",
            qualifications=["Completed games only."], warnings=warnings,
            filters_items=_common_fixture_filters(bundle, config, game),
            unavailable_message=warnings[0],
        )
    home_form = _form_for(bundle, home["id"])
    away_form = _form_for(bundle, away["id"])
    if len(home_form) < window or len(away_form) < window:
        warnings.append(
            f"A {window}-game window needs {window} completed games per team. "
            f"{home['short']} has {len(home_form)}; {away['short']} has {len(away_form)}."
        )
        return _finish_evidence(
            bundle, "recent_form", config, available=False,
            headline="Recent Form Comparison", subtitle="Not enough completed games for this window.",
            findings=["Not enough completed games for the selected window."],
            body_data={"fixture": game, "window": window, "home_available": len(home_form), "away_available": len(away_form)},
            sample_count=f"{min(len(home_form), len(away_form))} completed games max",
            sample_rest=f"requested window: {window} · {_season_label_for(bundle)}",
            units="points per possession differential per 100 possessions",
            qualifications=["Completed games only.", f"Full {window}-game window required for both teams."],
            warnings=warnings,
            filters_items=_common_fixture_filters(bundle, config, game, [
                {"label": "Form window", "value": f"{window} games"},
                {"label": "Opponent detail", "value": "On" if config["show_details"] else "Off"},
            ]),
            unavailable_message=warnings[0],
        )
    alignment = _recent_alignment(home_form, away_form, window)
    home_avg = alignment["home_avg"]
    away_avg = alignment["away_avg"]
    gap = abs(away_avg - home_avg)
    leader = home if home_avg >= away_avg else away
    trailer = away if leader["id"] == home["id"] else home
    leader_avg = max(home_avg, away_avg)
    trailer_avg = min(home_avg, away_avg)
    home_latest = alignment["rows"][-1]["home"]["value"]
    away_latest = alignment["rows"][-1]["away"]["value"]
    if gap < 0.05:
        headline = f"{leader['short']} and {trailer['short']}: Level in Recent Form"
    else:
        headline = f"{leader['short']} and {trailer['short']}: A {gap:.1f}-Point Gap per 100"
    subtitle = f"Last {word} completed games · final-game values at the endpoints; {word}-game averages below."
    if window != 5:
        warnings.append(
            f"The approved visual anchor uses a five-game window. Current window: {window}; endpoint labels use G{window}."
        )
    if not alignment["different_schedules"]:
        warnings.append("Both teams share the same opponent order; the independent-schedule detail is identical.")
    findings = [
        f"{leader['short']} average {leader_avg:+.1f} per 100; {trailer['short']} {trailer_avg:+.1f}.",
        f"Final-game values: {home['short']} {home_latest:+.1f}; {away['short']} {away_latest:+.1f}.",
        f"The {window}-game averages are shown separately from the G{window} endpoint values.",
    ]
    filters_items = _common_fixture_filters(bundle, config, game, [
        {"label": "Form window", "value": f"{window} games"},
        {"label": "Opponent detail", "value": "On" if config["show_details"] else "Off"},
    ])
    return _finish_evidence(
        bundle,
        "recent_form",
        config,
        available=True,
        headline=headline,
        subtitle=subtitle,
        findings=findings,
        body_data={
            "fixture": game,
            "home": home,
            "away": away,
            "window": window,
            "alignment": alignment,
            "home_avg": home_avg,
            "away_avg": away_avg,
            "home_latest": home_latest,
            "away_latest": away_latest,
            "gap": gap,
            "show_details": config["show_details"],
        },
        sample_count=f"{window} completed games each",
        sample_rest=f"last-{word} period · {_season_label_for(bundle)}",
        units="points per possession differential per 100 possessions",
        qualifications=[
            "Completed games only.",
            f"Independent {window}-game schedules; G{window} marks the most recent game.",
            f"{window}-game averages are shown separately from endpoint values.",
        ],
        warnings=warnings,
        filters_items=filters_items,
        resolved={"featured_position": None},
        unavailable_message=warnings[0] if warnings else "",
    )


EVIDENCE_BUILDERS = {
    "pace_vs_ppp": _evidence_pace,
    "usage_vs_ts": _evidence_usage,
    "three_point_snipers": _evidence_three,
    "team_matchup": _evidence_team,
    "positional_matchup": _evidence_positional,
    "recent_form": _evidence_recent,
}


def build_evidence(template_key: str, bundle: dict, config: dict | None = None) -> dict:
    if template_key.startswith("idea:"):
        from analytics.services import m4_ideas
        return m4_ideas.build_evidence(m4_ideas.parse_template_key(template_key), bundle, config)
    template_def(template_key)
    validate_bundle(bundle)
    normalized = normalize_config(template_key, bundle, config)
    builder = EVIDENCE_BUILDERS[template_key]
    return builder(bundle, normalized)


# ---------------------------------------------------------------------------
# Captions
# ---------------------------------------------------------------------------

def generate_captions(
    evidence: dict,
    headline: str | None = None,
    subtitle: str | None = None,
    *,
    include_filters: bool = True,
) -> dict:
    headline = (headline if headline is not None else evidence.get("headline") or "").strip()
    subtitle = (subtitle if subtitle is not None else evidence.get("subtitle") or "").strip()
    findings = [str(item).strip() for item in evidence.get("findings") or [] if str(item).strip()]
    source = evidence.get("source") or {}
    source_line = (
        f"Source: Catch & Stats · {source.get('data_date') or 'Date TBC'} · "
        f"{source.get('season_label') or ''}"
    ).strip()
    sample_text = evidence.get("sample_text") or ""
    filters_summary = (evidence.get("filters") or {}).get("summary") or ""
    series = evidence.get("series") or "wednesday"
    tags = HASHTAGS.get(series, HASHTAGS["wednesday"])

    instagram_parts = [headline, subtitle]
    if findings:
        instagram_parts.append("\n".join(f"• {item}" for item in findings[:3]))
    instagram_parts.append(f"{source_line}\n{sample_text}")
    if filters_summary and include_filters:
        instagram_parts.append(f"Filters: {filters_summary}")
    instagram_parts.append(tags["instagram"])
    instagram = "\n\n".join(part for part in instagram_parts if part)
    if len(instagram) > 2190:
        # Deterministic safety trim; the editor still shows the full generated draft.
        instagram = instagram[:2187].rstrip() + "..."

    facebook_parts = [headline, subtitle]
    if findings:
        facebook_parts.append(" ".join(findings[:3]))
    if include_filters:
        facebook_parts.append(f"Data: {sample_text}. {source_line}. Filters: {filters_summary}.")
    else:
        facebook_parts.append(f"Data: {sample_text}. {source_line}.")
    facebook_parts.append(tags["facebook"])
    facebook = "\n\n".join(part for part in facebook_parts if part)
    return {"instagram": instagram, "facebook": facebook}


# ---------------------------------------------------------------------------
# SVG and body rendering
# ---------------------------------------------------------------------------

def _signed(value: float) -> str:
    return f"{value:+.1f}"


def _line_svg_window(alignment: dict, home_mark: str, away_mark: str, window: int) -> str:
    width, height = 952, 470
    left, right, top, bottom = 108, 36, 46, 100
    plot_w, plot_h = width - left - right, height - top - bottom
    values = [row["home"]["value"] for row in alignment["rows"]] + [row["away"]["value"] for row in alignment["rows"]]
    ylo, yhi = _domain(values, 0.18)
    n = max(1, window)

    def sx(index): return left + index / (n - 1) * plot_w if n > 1 else left + plot_w / 2
    def sy(value): return top + plot_h - (value - ylo) / (yhi - ylo) * plot_h

    parts = [
        f'<svg viewBox="0 0 {width} {height}" preserveAspectRatio="xMidYMin meet" role="img" '
        f'aria-label="Last {window} points-per-possession differential per 100">'
    ]
    for tick in _ticks(ylo, yhi, 4):
        y = sy(tick)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_w}" y2="{y:.1f}" stroke="var(--grid)" stroke-width="1"/>')
        parts.append(_svg_text(left - 18, y + 8, f"{tick:+.1f}", size=22, fill="var(--muted)", anchor="end"))
    y0 = sy(0) if ylo < 0 < yhi else None
    if y0 is not None:
        parts.append(f'<line x1="{left}" y1="{y0:.1f}" x2="{left + plot_w}" y2="{y0:.1f}" stroke="var(--text)" stroke-width="2" stroke-dasharray="8 8" opacity=".6"/>')
    for index in range(n):
        x = sx(index)
        parts.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{top + plot_h}" stroke="var(--grid)" stroke-width="1" opacity=".6"/>')
        parts.append(_svg_text(x, height - 56, f"G{index + 1}", size=22, fill="var(--muted)", anchor="middle", weight=700))
    parts.append(_svg_text(left + plot_w / 2, height - 18, "GAME ORDER · OLDEST → NEWEST", size=22, fill="var(--muted)", anchor="middle", weight=700))
    parts.append(
        f'<g transform="translate(28 {top + plot_h / 2}) rotate(-90)">'
        + _svg_text(0, 0, "POINTS PER POSSESSION DIFF. / 100", size=20, fill="var(--muted)", anchor="middle", weight=700)
        + '</g>'
    )
    for key, color, mark in (("home", "var(--primary)", home_mark), ("away", "var(--highlight)", away_mark)):
        points = [(sx(index), sy(row[key]["value"])) for index, row in enumerate(alignment["rows"])]
        path = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in points)
        parts.append(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>')
        for x, y in points:
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="8" fill="{color}" stroke="var(--bg)" stroke-width="4"/>')
        x, y = points[-1]
        lx, anchor = x + 16, "start"
        if x > left + plot_w - 130:
            lx, anchor = x - 16, "end"
        dy = -18 if key == "away" else 40
        latest = alignment["rows"][-1][key]["value"]
        parts.append(_svg_text(lx, y + dy, f"G{window} {mark} {latest:+.1f}", size=26, fill=color, anchor=anchor, weight=800, stroke="var(--bg)"))
    parts.append("</svg>")
    return "".join(parts)


def _fixture_band(game: dict | None) -> str:
    if not game:
        return '<div class="fixture-band"><span class="fixture-date">DATE TBC</span><span class="fixture-round">CONFIRMED FIXTURE</span></div>'
    date_label = "DATE TBC"
    if game.get("date"):
        try:
            date_label = datetime.fromisoformat(game["date"]).strftime("%d %b %Y").upper()
        except ValueError:
            date_label = str(game["date"]).upper()
    return f"""
    <div class="fixture-band">
      <span class="fixture-date">{esc(date_label)}</span>
      <span class="fixture-round">ROUND {esc(game.get('round') or '—')}</span>
    </div>"""


def _team_panel(team: dict, side: str) -> str:
    diff = team.get("ppp_diff")
    diff_text = f"{diff * 100:+.1f}" if diff is not None else "N/A"
    return f"""
    <div class="team-panel {side}">
      <div class="logo-slot">{esc(team.get('mark') or '—')}</div>
      <div class="short-name">{esc(_team_short(team))}</div>
      <div class="full-name">{esc(team.get('name') or 'Unknown')}</div>
      <div class="record">{team.get('wins') or 0}–{team.get('losses') or 0} · {team.get('games_played') or 0} completed games</div>
      <div class="team-diff">{esc(diff_text)}<small> per 100 poss.</small></div>
    </div>"""


def _metric_value(team: dict, key: str):
    if key in ("ppp", "allowed_ppp", "pace"):
        return team.get(key)
    return (team.get("aggregate") or {}).get(key)


def _metric_format(key: str, value) -> str:
    if value is None:
        return "—"
    if key in ("ppp", "allowed_ppp"):
        return f"{value:.3f}"
    if key in ("efg", "tov_pct"):
        return f"{value * 100:.1f}%"
    if key == "pace":
        return f"{value:.1f}"
    return f"{value:.3f}"


def _stat_row(label: str, home_value, away_value, fmt, max_value: float) -> str:
    hv = safe_float(home_value)
    av = safe_float(away_value)
    hw = min(100, abs(hv) / max_value * 100) if max_value and hv is not None else 0
    aw = min(100, abs(av) / max_value * 100) if max_value and av is not None else 0
    home_text = fmt(home_value) if hv is not None else "—"
    away_text = fmt(away_value) if av is not None else "—"
    home_class = "stat-value missing" if hv is None else "stat-value"
    away_class = "stat-value missing" if av is None else "stat-value"
    return f"""
    <div class="stat-row">
      <div class="left"><div class="{home_class}">{esc(home_text)}</div><div class="stat-bar"><i style="width:{hw:.1f}%"></i></div></div>
      <div class="stat-label">{esc(label)}</div>
      <div class="right"><div class="{away_class}">{esc(away_text)}</div><div class="stat-bar"><i style="width:{aw:.1f}%"></i></div></div>
    </div>"""


def _unavailable_html(evidence: dict) -> str:
    message = evidence.get("unavailable_message") or next(iter(evidence.get("warnings") or []), "The current filters do not provide enough data.")
    return f"""
    <div class="unavailable">
      <div class="u-title">Not enough data for this view</div>
      <p>{esc(message)}</p>
      <p class="u-hint">Adjust the filters in Studio, or sync newer Catch &amp; Stats data.</p>
    </div>"""


def _render_pace_body(evidence: dict) -> str:
    from analytics.services.prototypes_m21 import scatter_svg
    data = evidence["body_data"]
    svg = scatter_svg(
        data["rows"], "pace", "diff",
        "PACE · POSSESSIONS PER 40 MIN",
        "POINTS PER POSSESSION DIFF. / 100",
        x_fmt=lambda value: f"{value:.1f}",
        y_fmt=lambda value: f"{value:+.1f}",
        highlights=set(data["highlights"]),
        labels=data["labels"],
        vline=data["median_pace"] if data["show_median"] else None,
        vline_label=None,
        label_size=26,
    )
    return f'<div class="chart">{svg}</div>'


def _render_usage_body(evidence: dict) -> str:
    from analytics.services.prototypes_m21 import scatter_svg
    data = evidence["body_data"]
    svg = scatter_svg(
        data["rows"], "usage", "ts",
        "USAGE %", "TRUE SHOOTING %",
        x_fmt=lambda value: f"{value:.0f}%",
        y_fmt=lambda value: f"{value:.0f}%",
        highlights=set(data["highlights"]),
        labels=data["labels"],
        hline=data["median_ts"] if data["show_reference_lines"] else None,
        hline_label=None,
        vline=data["usage_threshold"] if data["show_reference_lines"] else None,
        vline_label=None,
        label_size=26,
    )
    note = ""
    if data["show_reference_lines"]:
        note = (
            f'<div class="chart-note">Dashed lines: {esc(data["usage_threshold"])}% usage threshold '
            f'· median true shooting {data["median_ts"]:.1f}%</div>'
        )
    return f'<div class="chart">{svg}</div>{note}'


def _render_three_body(evidence: dict) -> str:
    from analytics.services.prototypes_m21 import scatter_svg
    data = evidence["body_data"]
    svg = scatter_svg(
        data["rows"], "attempts", "pct",
        "THREE-POINT ATTEMPTS", "THREE-POINT %",
        x_fmt=lambda value: f"{value:.0f}",
        y_fmt=lambda value: f"{value:.0f}%",
        highlights=set(data["highlights"]),
        labels=data["labels"],
        vline=data["min_attempts"],
        label_size=26,
    )
    return f'<div class="chart">{svg}</div>'


def _render_team_body(evidence: dict) -> str:
    data = evidence["body_data"]
    home = data["home"]
    away = data["away"]
    rows = []
    for key in data["metric_keys"]:
        metric = TEAM_METRICS[key]
        rows.append(_stat_row(
            metric["label"],
            _metric_value(home, key),
            _metric_value(away, key),
            lambda value, key=key: _metric_format(key, value),
            metric["max"],
        ))
    takeaway = f'<div class="takeaway">{esc(data["takeaway"])}</div>' if data.get("show_takeaway") else ""
    return f"""
    {_fixture_band(data.get("fixture"))}
    <div class="team-row">
      {_team_panel(home, "left")}
      <div class="vs">VS</div>
      {_team_panel(away, "right")}
    </div>
    <div class="stat-table">{''.join(rows)}</div>
    {takeaway}
    """


def _render_positional_body(evidence: dict) -> str:
    data = evidence["body_data"]
    home = data["home"]
    away = data["away"]
    home_short = _team_short(home)
    away_short = _team_short(away)
    head = f"""
    <div class="pos-head"><span>POSITION</span><span>{esc(home_short.upper())} OFFENSE</span><span>{esc(away_short.upper())} ALLOWS</span><span>{esc(away_short.upper())} OFFENSE</span><span>{esc(home_short.upper())} ALLOWS</span></div>"""
    rows = []
    for row in data["rows"]:
        highlight = " highlight" if row["key"] == data["featured_key"] else ""
        cells = []
        for value, allow in (
            (row["home_offense"], False), (row["away_allowed"], True),
            (row["away_offense"], False), (row["home_allowed"], True),
        ):
            width = (value or 0) / data["max_value"] * 100 if data["max_value"] and value is not None else 0
            text = f"{value:.3f}" if value is not None else "—"
            cells.append(
                f'<div class="pos-cell {"allow" if allow else ""}"><b>{esc(text)}</b>'
                f'<div class="pos-bar"><i style="width:{width:.1f}%"></i></div></div>'
            )
        rows.append(f'<div class="pos-row{highlight}"><div class="pos-name">{esc(row["label"])}</div>{"".join(cells)}</div>')
    return f"""
    {_fixture_band(data.get("fixture"))}
    <div class="duo-header">
      <div class="duo-panel"><div class="duo-short">{esc(home_short)}</div><div class="duo-full">{esc(home.get("name") or "")}</div></div>
      <div class="duo-panel"><div class="duo-short">{esc(away_short)}</div><div class="duo-full">{esc(away.get("name") or "")}</div></div>
    </div>
    <div class="pos-table">{head}{''.join(rows)}</div>
    <div class="takeaway">{esc(data["takeaway"])}</div>
    """


def _short_day(iso_value: str) -> str:
    if not iso_value:
        return "—"
    try:
        return datetime.fromisoformat(iso_value).strftime("%d %b")
    except ValueError:
        return iso_value


def _render_recent_body(evidence: dict) -> str:
    data = evidence["body_data"]
    home = data["home"]
    away = data["away"]
    window = data["window"]
    home_short = _team_short(home)
    away_short = _team_short(away)
    alignment = data["alignment"]
    svg = _line_svg_window(alignment, home.get("mark") or home_short[:3].upper(), away.get("mark") or away_short[:3].upper(), window)
    word = NUMBER_WORDS.get(window, str(window))
    average_label = "Five-game average" if window == 5 else f"{window}-game average"
    details = ""
    if data.get("show_details"):
        lines = []
        for label, key, team_short in ((home.get("mark") or home_short[:3].upper(), "home", home_short), (away.get("mark") or away_short[:3].upper(), "away", away_short)):
            parts = []
            for row in alignment["rows"]:
                parts.append(f"{_short_day(row[key]['date'])} {row[key]['opponent_mark']}")
            lines.append(f'<div class="form-line"><b>{esc(team_short)}</b><span>{" · ".join(esc(part) for part in parts)}</span></div>')
        details = f'<div class="form-detail">{"".join(lines)}</div>'
    return f"""
    {_fixture_band(data.get("fixture"))}
    <div class="chart">{svg}</div>
    <div class="form-averages">
      <div class="avg-card"><span class="mark">{esc(away_short)}</span><div class="lbl">{esc(average_label)}</div><div class="val">{_signed(data["away_avg"])}<small> / 100</small></div></div>
      <div class="avg-card"><span class="mark">{esc(home_short)}</span><div class="lbl">{esc(average_label)}</div><div class="val">{_signed(data["home_avg"])}<small> / 100</small></div></div>
    </div>
    {details}
    """


BODY_RENDERERS = {
    "pace_vs_ppp": _render_pace_body,
    "usage_vs_ts": _render_usage_body,
    "three_point_snipers": _render_three_body,
    "team_matchup": _render_team_body,
    "positional_matchup": _render_positional_body,
    "recent_form": _render_recent_body,
}


def render_evidence_html(evidence: dict, headline: str | None = None, subtitle: str | None = None) -> str:
    headline = (headline if headline is not None else evidence.get("headline") or "").strip() or "Catch & Stats"
    subtitle = (subtitle if subtitle is not None else evidence.get("subtitle") or "").strip()
    extra_css = M3_CSS
    if not evidence.get("available"):
        body = _unavailable_html(evidence)
    elif evidence["template_key"].startswith("idea:"):
        from analytics.services import m4_charts, m4_ideas
        body = m4_ideas.render_body(evidence)
        extra_css = M3_CSS + m4_charts.M4_CSS
    else:
        renderer = BODY_RENDERERS[evidence["template_key"]]
        body = renderer(evidence)
    source = evidence.get("source") or {}
    footer_source = f"Source: Catch &amp; Stats · {esc(source.get('data_date') or 'Date TBC')}"
    return page(
        series=evidence["series"],
        issue=evidence["issue"],
        date_label=source.get("data_date") or "Date TBC",
        kicker=evidence["kicker"],
        headline=html.escape(headline, quote=False),
        subhead=html.escape(subtitle, quote=False),
        body=body,
        footer_source=footer_source,
        sample=evidence["sample"],
        extra_css=extra_css,
    )


def render_project_html(project, *, config: dict | None = None, headline: str | None = None, subtitle: str | None = None) -> str:
    config = normalize_config(project.template_key, project.data_bundle, config if config is not None else project.config)
    evidence = build_evidence(project.template_key, project.data_bundle, config)
    effective_headline = (headline if headline is not None else project.headline) or evidence["headline"]
    effective_subtitle = (subtitle if subtitle is not None else project.subtitle) or evidence["subtitle"]
    return render_evidence_html(evidence, effective_headline, effective_subtitle)


def public_evidence(evidence: dict) -> dict:
    keys = (
        "template_key", "template_name", "series", "issue", "kicker",
        "available", "headline", "subtitle", "source", "filters", "sample",
        "sample_text", "units", "qualifications", "warnings", "findings",
        "config", "signature", "captions", "resolved", "unavailable_message",
        "status", "distinctiveness", "reliability", "visual_clarity",
    )
    return {key: evidence.get(key) for key in keys}


# ---------------------------------------------------------------------------
# Options for the editor
# ---------------------------------------------------------------------------

def build_options(bundle: dict) -> dict:
    validate_bundle(bundle)
    teams = [
        {
            "id": team["id"],
            "name": team["name"],
            "short": _team_short(team),
            "mark": team["mark"],
            "games_played": team.get("games_played") or 0,
            "wins": team.get("wins") or 0,
            "losses": team.get("losses") or 0,
            "ppp_diff": team.get("ppp_diff"),
        }
        for team in sorted(bundle.get("teams") or [], key=lambda item: item["name"])
    ]
    players = []
    for player in bundle.get("players") or []:
        stats = player.get("stats") or {}
        players.append({
            "id": player["id"],
            "name": player["name"],
            "last": player["last"],
            "team": player["team"],
            "team_id": player["team_id"],
            "team_short": player["team_short"],
            "mark": player["mark"],
            "position": player["position"],
            "qualified": player.get("qualified"),
            "usage": safe_float(stats.get("usage_pct")),
            "ts": safe_float(stats.get("ts_pct")),
            "minutes": safe_float(stats.get("time_played")),
            "attempts": safe_float(stats.get("field_goals_three_attempted")),
            "pct": safe_float(stats.get("field_goals_three_percent")),
        })
    players.sort(key=lambda item: (item["name"], item["id"]))
    weeks = []
    for week in bundle.get("weeks") or []:
        defaults = {
            key: pick_default_game(bundle, week["start"], key)
            for key in ("team_matchup", "positional_matchup", "recent_form")
        }
        weeks.append({
            **week,
            "defaults": defaults,
        })
    return {
        "teams": teams,
        "players": players,
        "weeks": weeks,
        "metrics": [
            {"key": key, "label": value["label"]}
            for key, value in TEAM_METRICS.items()
        ],
        "data": {
            "season": bundle.get("season"),
            "snapshot": bundle.get("snapshot"),
            "source": bundle.get("source"),
            "generated_at": bundle.get("generated_at"),
        },
    }
