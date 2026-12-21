"""M9.4 compact pinned evidence datasets and template controls.

Each editable video composition pins a small, template-specific dataset built
from the validated Studio bundle. No runtime render depends on live project
rows, archived assets or external endpoints. All subjects, fixtures, dates and
values are derived from the validated bundle.

The same module owns strict control validation and exact insufficient-data
messages shared by preview, save, autosave, refresh and export.
"""
from __future__ import annotations

import hashlib
import json
import math
from datetime import datetime
from statistics import mean
from zoneinfo import ZoneInfo

from analytics.services import m5_matchups, m9_components
from analytics.services.m9_evidence import (
    LAST_FIVE_WINDOW,
    MIN_PLAYER_MINUTES,
    MIN_THREE_ATTEMPTS,
    POSITION_KEYS,
    TOP_SHOOTERS,
    TOP_TEAMS,
    _fmt_date,
    _pct_display,
    _snapshot_meta,
)
from analytics.services.m9_storyboards import anchor_date, source_footer
from analytics.services.schedule import next_week_range

TZ = ZoneInfo("Europe/Athens")
DATASET_SCHEMA = 1


class StudioDataError(ValueError):
    """The pinned/current evidence cannot support the requested composition."""

    code = "insufficient_data"

    def __init__(self, message: str, *, details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}


class StudioConfigError(ValueError):
    """A control or style value is outside the supported, meaning-preserving range."""

    code = "invalid_config"

    def __init__(self, message: str, *, field: str = "", details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.field = field
        self.details = details or {}


TEMPLATES: dict[str, dict] = {
    "V01": {
        "key": "V01",
        "series": "wednesday",
        "title": "Who Makes Every Possession Count?",
        "short_title": "Possession Efficiency",
        "workflow": "V01 possession efficiency",
        "description": "Scored vs allowed points per possession dumbbell or paired bars, sorted by net differential per 100.",
        "filename_base": "V01_possession_efficiency",
        "default_durations": {"hook": 4.2, "data": 14.4, "close": 6.4},
        "chart_types": [("dumbbell", "Dumbbell expansion"), ("paired_bars", "Paired bars")],
        "controls": [
            {"key": "max_rows", "label": "Teams shown", "type": "int", "min": 3, "max": 10, "step": 1, "default": TOP_TEAMS},
            {"key": "sort_by", "label": "Sort rows by", "type": "select", "default": "net_per_100", "options": [
                {"value": "net_per_100", "label": "Net differential per 100"},
                {"value": "scored", "label": "Scored per possession"},
                {"value": "allowed", "label": "Allowed per possession"},
            ]},
            {"key": "highlight_team_id", "label": "Highlight team", "type": "team_select", "default": "auto"},
            {"key": "chart_type", "label": "Chart type", "type": "select", "default": "dumbbell", "options": [
                {"value": "dumbbell", "label": "Dumbbell expansion"},
                {"value": "paired_bars", "label": "Paired bars"},
            ]},
        ],
        "metric_options": [
            {"value": "net_per_100", "label": "Net per 100"},
            {"value": "scored", "label": "Scored per possession"},
            {"value": "allowed", "label": "Allowed per possession"},
        ],
    },
    "V02": {
        "key": "V02",
        "series": "wednesday",
        "title": "Usage vs True Shooting",
        "short_title": "Usage vs True Shooting",
        "workflow": "V02 usage vs true shooting",
        "description": "Qualified-player scatter/bubble with pool-median usage and true-shooting reference lines and highlighted players.",
        "filename_base": "V02_usage_vs_true_shooting",
        "default_durations": {"hook": 4.4, "data": 15.6, "close": 6.0},
        "chart_types": [("scatter", "Scatter reveal"), ("bubble", "Bubble reveal (bubble size = minutes)")],
        "controls": [
            {"key": "min_minutes", "label": "Minimum minutes per game", "type": "number", "min": 10, "max": 25, "step": 1, "default": MIN_PLAYER_MINUTES},
            {"key": "highlight_player_id", "label": "Additional highlighted player", "type": "player_select", "default": "auto"},
            {"key": "chart_type", "label": "Chart type", "type": "select", "default": "scatter", "options": [
                {"value": "scatter", "label": "Scatter reveal"},
                {"value": "bubble", "label": "Bubble reveal (bubble size = minutes)"},
            ]},
        ],
        "metric_options": [
            {"value": "usage_pct", "label": "Usage %"},
            {"value": "ts_pct", "label": "True shooting %"},
        ],
    },
    "V03": {
        "key": "V03",
        "series": "wednesday",
        "title": "EuroLeague's Best Shooters",
        "short_title": "Shooting Ranking",
        "workflow": "V03 shooting ranking",
        "description": "Qualified three-point shooters above an explicit attempts threshold, with observed volume-to-accuracy ranking reorder.",
        "filename_base": "V03_shooting_ranking",
        "default_durations": {"hook": 4.4, "data": 15.6, "close": 6.0},
        "chart_types": [("ranked_reorder", "Ranking reorder (3PA order to 3P% order)"), ("ranked_bars", "Ranked bars (3P% order)")],
        "controls": [
            {"key": "min_attempts", "label": "Minimum three-point attempts", "type": "int", "min": 10, "max": 120, "step": 5, "default": MIN_THREE_ATTEMPTS},
            {"key": "top_n", "label": "Shooters shown", "type": "int", "min": 3, "max": 10, "step": 1, "default": TOP_SHOOTERS},
            {"key": "highlight_player_id", "label": "Highlight shooter", "type": "player_select", "default": "auto"},
            {"key": "chart_type", "label": "Chart type", "type": "select", "default": "ranked_reorder", "options": [
                {"value": "ranked_reorder", "label": "Ranking reorder (3PA order to 3P% order)"},
                {"value": "ranked_bars", "label": "Ranked bars (3P% order)"},
            ]},
        ],
        "metric_options": [
            {"value": "three_pct", "label": "Three-point %"},
            {"value": "attempts", "label": "Three-point attempts"},
        ],
    },
    "V04": {
        "key": "V04",
        "series": "sunday",
        "title": "Game of the Week",
        "short_title": "Game of the Week",
        "workflow": "V04 game of the week",
        "description": "Top-ranked verified upcoming fixture with actual opponent names, Athens date, tempo and per-possession comparisons.",
        "filename_base": "V04_game_of_the_week",
        "default_durations": {"hook": 4.0, "data": 14.0, "close": 6.0},
        "chart_types": [("head_to_head", "Head-to-head panels"), ("metric_focus", "Head-to-head with selected metric first")],
        "controls": [
            {"key": "fixture_id", "label": "Verified upcoming fixture", "type": "fixture_select", "default": "auto"},
            {"key": "highlight_metric", "label": "Emphasised metric", "type": "select", "default": "net_per_100", "options": [
                {"value": "net_per_100", "label": "Net per 100"},
                {"value": "ppp", "label": "Points per possession"},
                {"value": "allowed_ppp", "label": "Allowed per possession"},
                {"value": "pace", "label": "Pace (possessions per 40)"},
            ]},
            {"key": "chart_type", "label": "Chart type", "type": "select", "default": "head_to_head", "options": [
                {"value": "head_to_head", "label": "Head-to-head panels"},
                {"value": "metric_focus", "label": "Head-to-head with selected metric first"},
            ]},
        ],
        "metric_options": [
            {"value": "ppp", "label": "Points per possession"},
            {"value": "allowed_ppp", "label": "Allowed per possession"},
            {"value": "net_per_100", "label": "Net per 100"},
            {"value": "pace", "label": "Pace"},
        ],
    },
    "V05": {
        "key": "V05",
        "series": "sunday",
        "title": "Where the Matchup Changes",
        "short_title": "Positional Matchup",
        "workflow": "V05 positional matchup",
        "description": "Positional scoring vs opponent allowance for both teams on one shared team-possession scale; descriptive, not predictive.",
        "filename_base": "V05_positional_matchup",
        "default_durations": {"hook": 4.0, "data": 14.0, "close": 6.0},
        "chart_types": [("positional_pairs", "Paired scoring vs allowance bars"), ("gap_bars", "Scoring-minus-allowance gap bars")],
        "controls": [
            {"key": "fixture_id", "label": "Verified upcoming fixture", "type": "fixture_select", "default": "auto"},
            {"key": "highlight_position", "label": "Emphasised position", "type": "select", "default": "auto", "options": [
                {"value": "auto", "label": "Auto (largest positive gap)"},
                {"value": "Guard", "label": "Guard"},
                {"value": "Forward", "label": "Forward"},
                {"value": "Center", "label": "Center"},
            ]},
            {"key": "highlight_team", "label": "Emphasised offense", "type": "select", "default": "auto", "options": [
                {"value": "auto", "label": "Auto (largest selected gap)"},
                {"value": "home", "label": "Home team offense"},
                {"value": "away", "label": "Away team offense"},
            ]},
            {"key": "chart_type", "label": "Chart type", "type": "select", "default": "positional_pairs", "options": [
                {"value": "positional_pairs", "label": "Paired scoring vs allowance bars"},
                {"value": "gap_bars", "label": "Scoring-minus-allowance gap bars"},
            ]},
        ],
        "metric_options": [
            {"value": "offense", "label": "Positional scoring"},
            {"value": "allowance", "label": "Opponent positional allowance"},
            {"value": "gap", "label": "Scoring minus allowance"},
        ],
    },
    "V06": {
        "key": "V06",
        "series": "sunday",
        "title": "The Last Five Games",
        "short_title": "Recent Form",
        "workflow": "V06 recent form",
        "description": "Each team's own recent completed games with distinct opponents, final values and separate averages; never merged histories.",
        "filename_base": "V06_recent_form",
        "default_durations": {"hook": 4.0, "data": 14.0, "close": 6.0},
        "chart_types": [("lines", "Split-panel line draw"), ("points", "Split-panel observed points")],
        "controls": [
            {"key": "fixture_id", "label": "Verified upcoming fixture", "type": "fixture_select", "default": "auto"},
            {"key": "window", "label": "Recent games window", "type": "int", "min": 3, "max": 5, "step": 1, "default": LAST_FIVE_WINDOW},
            {"key": "highlight_game", "label": "Highlight game on each line", "type": "select", "default": "latest", "options": [
                {"value": "latest", "label": "Latest completed game"},
                {"value": "best", "label": "Best differential"},
                {"value": "worst", "label": "Lowest differential"},
            ]},
            {"key": "chart_type", "label": "Chart type", "type": "select", "default": "lines", "options": [
                {"value": "lines", "label": "Split-panel line draw"},
                {"value": "points", "label": "Split-panel observed points"},
            ]},
        ],
        "metric_options": [
            {"value": "off_rating_minus_def_rating", "label": "Offensive rating minus defensive rating"},
            {"value": "average", "label": "Window average"},
        ],
    },
}

TEMPLATE_ORDER = ["V01", "V02", "V03", "V04", "V05", "V06"]


def get_template(key: str) -> dict:
    key = str(key or "").upper()
    if key not in TEMPLATES:
        raise StudioConfigError(f"Unknown video template: {key or '(empty)'}", field="template_key")
    return TEMPLATES[key]


def template_public_meta(key: str) -> dict:
    t = get_template(key)
    return {
        "key": t["key"],
        "series": t["series"],
        "title": t["title"],
        "short_title": t["short_title"],
        "workflow": t["workflow"],
        "description": t["description"],
        "default_durations": t["default_durations"],
        "chart_types": [{"value": v, "label": l} for v, l in t["chart_types"]],
        "controls": t["controls"],
        "metric_options": t["metric_options"],
        "approved_example": {
            "mp4_url": f"/studio-exports/m9/prototypes/M9_2026-12-21_prototypes_v2/{t['series']}/{_example_filename(t['key'])}",
            "thumbnail_url": f"/studio-exports/m9/prototypes/M9_2026-12-21_prototypes_v2/thumbnails/{t['key']}_thumbnail.png",
            "storyboard_url": f"/studio-exports/m9/prototypes/M9_2026-12-21_prototypes_v2/storyboards/{t['key']}_storyboard.png",
            "gallery_url": "/studio-exports/m9/prototypes/M9_2026-12-21_prototypes_v2/gallery.html",
        },
    }


def _example_filename(key: str) -> str:
    return {
        "V01": "V01_who_makes_every_possession_count.mp4",
        "V02": "V02_usage_vs_true_shooting.mp4",
        "V03": "V03_euroleagues_best_shooters.mp4",
        "V04": "V04_game_of_the_week.mp4",
        "V05": "V05_where_the_matchup_changes.mp4",
        "V06": "V06_the_last_five_games.mp4",
    }[key]


def _num(value, default=None):
    if value is None or isinstance(value, bool):
        return default
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(number):
        return default
    return number


def _team_rows(bundle: dict) -> list[dict]:
    rows = []
    for team in bundle.get("teams") or []:
        scored = _num(team.get("ppp"))
        allowed = _num(team.get("allowed_ppp"))
        if scored is None or allowed is None:
            continue
        rows.append({
            "id": str(team["id"]),
            "team_id": team["id"],
            "name": team.get("name") or team.get("short") or str(team["id"]),
            "short": team.get("short") or team.get("name") or str(team["id"]),
            "mark": team.get("mark"),
            "games_played": team.get("games_played"),
            "wins": team.get("wins"),
            "losses": team.get("losses"),
            "scored": round(scored, 4),
            "allowed": round(allowed, 4),
            "net_per_100": round((scored - allowed) * 100, 2),
            "pace": round(_num(team.get("pace"), 0.0) or 0.0, 2),
        })
    rows.sort(key=lambda r: (-r["net_per_100"], r["short"], str(r["team_id"])))
    return rows


def _player_rows_v02(bundle: dict) -> list[dict]:
    rows = []
    for player in bundle.get("players") or []:
        if not player.get("qualified"):
            continue
        stats = player.get("stats") or {}
        usage = _num(stats.get("usage_pct"))
        ts = _pct_display(stats.get("ts_pct"))
        minutes = _num(stats.get("time_played"))
        if usage is None or ts is None or minutes is None:
            continue
        rows.append({
            "id": str(player["id"]),
            "player_id": player.get("player_id"),
            "name": player.get("name") or player.get("last") or str(player["id"]),
            "last": player.get("last") or player.get("name") or str(player["id"]),
            "team": player.get("team") or player.get("team_short") or "",
            "team_short": player.get("team_short") or "",
            "team_id": player.get("team_id"),
            "games_played": player.get("games_played"),
            "minutes": round(minutes, 2),
            "usage_pct": round(usage, 3),
            "ts_pct": round(ts, 3),
            "points_per_game": _num(stats.get("score")),
        })
    rows.sort(key=lambda r: (-r["usage_pct"], -r["ts_pct"], r["name"], r["id"]))
    return rows


def _player_rows_v03(bundle: dict) -> list[dict]:
    rows = []
    for player in bundle.get("players") or []:
        if not player.get("qualified"):
            continue
        stats = player.get("stats") or {}
        attempts = _num(stats.get("field_goals_three_attempted"))
        pct = _num(stats.get("field_goals_three_percent"))
        if attempts is None or pct is None or attempts < 0 or pct <= 0 or pct > 100:
            continue
        rows.append({
            "id": str(player["id"]),
            "player_id": player.get("player_id"),
            "name": player.get("name") or player.get("last") or str(player["id"]),
            "last": player.get("last") or player.get("name") or str(player["id"]),
            "team": player.get("team") or player.get("team_short") or "",
            "team_short": player.get("team_short") or "",
            "games_played": player.get("games_played"),
            "attempts": round(attempts, 2),
            "three_pct": round(pct, 4),
            "three_made": _num(stats.get("field_goals_three_made_avg")),
        })
    rows.sort(key=lambda r: (-r["three_pct"], -r["attempts"], r["name"], r["id"]))
    return rows


def _recent_games(team_id, bundle: dict, limit: int = 5) -> list[dict]:
    logs = list((bundle.get("team_game_logs") or {}).get(str(team_id)) or [])
    logs.sort(key=lambda row: (str(row.get("date") or ""), int(row.get("game_api_id") or row.get("game_id") or 0)))
    out = []
    for log in logs[-limit:]:
        stats = log.get("stats") or {}
        off = _num(stats.get("offensive_rating"))
        deff = _num(stats.get("defensive_rating"))
        if off is not None and deff is not None:
            value = off - deff
            formula = "offensive_rating - defensive_rating"
        else:
            points = _num(log.get("points"), 0.0) or 0.0
            allowed = _num(log.get("allowed"), 0.0) or 0.0
            possessions = _num(stats.get("possessions"), 0.0) or 0.0
            if possessions <= 0:
                continue
            value = (points - allowed) / possessions * 100
            formula = "(points - allowed) / possessions * 100"
        out.append({
            "game_id": log.get("game_id"),
            "game_api_id": log.get("game_api_id"),
            "date": log.get("date"),
            "round": log.get("round"),
            "opponent": log.get("opponent") or log.get("opponent_short") or "Opponent",
            "opponent_short": log.get("opponent_short") or log.get("opponent") or "Opponent",
            "opponent_id": log.get("opponent_id"),
            "is_home": bool(log.get("is_home")),
            "points": _num(log.get("points")),
            "allowed": _num(log.get("allowed")),
            "offensive_rating": off,
            "defensive_rating": deff,
            "value": round(value, 3),
            "formula": formula,
        })
    return out


def _team_side(team: dict, bundle: dict) -> dict:
    season_team = next((t for t in bundle.get("teams") or [] if t.get("id") == team.get("id")), {})
    return {
        "id": team.get("id"),
        "name": team.get("name") or "",
        "short": team.get("short") or team.get("name") or "",
        "record": team.get("record") or "",
        "games_played": season_team.get("games_played"),
        "pace": _num(team.get("pace")),
        "ppp": _num(team.get("ppp")),
        "allowed_ppp": _num(team.get("allowed_ppp")),
        "net_per_100": _num(team.get("ppp_diff_per100")),
        "efg": _num(team.get("efg")),
        "ts_pct": _num(team.get("ts_pct")),
        "tov_pct": _num(team.get("tov_pct")),
        "orb_pct": _num(team.get("orb_pct")),
        "positional": team.get("positional") or {},
        "recent_games": _recent_games(team.get("id"), bundle, limit=5),
    }


def _fixture_records(bundle: dict) -> tuple[list[dict], dict]:
    anchor = anchor_date(bundle)
    week_start = next_week_range(anchor)[0].isoformat()
    ranking = m5_matchups.rank_week(bundle, week_start)
    week = ranking.get("week") or {}
    fixtures = []
    for f in ranking.get("fixtures") or []:
        date_value = f.get("date")
        if not date_value or date_value < week_start:
            continue
        analysis = m5_matchups.analysis(bundle, f["id"])
        if not analysis.get("ok"):
            continue
        home = analysis["teams"]["home"]
        away = analysis["teams"]["away"]
        fixture = analysis.get("fixture") or {}
        fixtures.append({
            "id": f["id"],
            "fixture": {
                "id": fixture.get("id") or f["id"],
                "api_id": fixture.get("api_id") or f.get("api_id"),
                "date": fixture.get("date") or date_value,
                "date_label": _fmt_date(fixture.get("date") or date_value),
                "round": fixture.get("round") or f.get("round"),
                "time_label": fixture.get("time_label", "Time TBC"),
                "status": fixture.get("status") or f.get("status") or "confirmed upcoming",
                "home_name": home.get("name"),
                "away_name": away.get("name"),
            },
            "ranking_score": _num((f.get("ranking") or {}).get("score")),
            "home": _team_side(home, bundle),
            "away": _team_side(away, bundle),
        })
    fixtures.sort(key=lambda r: (-(r["ranking_score"] or 0.0), r["fixture"].get("date") or "", int(r["fixture"]["id"])))
    context = {
        "anchor_date": anchor.isoformat(),
        "week_start": week_start,
        "week_end": week.get("end"),
        "week_label": week.get("label"),
        "week_fixture_count": len(fixtures),
        "rule": "Verified upcoming fixtures in the next Europe/Athens Monday-Sunday week ranked by the existing M5 ranking.",
    }
    return fixtures, context


def build_dataset(bundle: dict, template_key: str) -> dict:
    """Build the compact pinned dataset for one template from a validated bundle."""
    key = get_template(template_key)["key"]
    base = {"schema": DATASET_SCHEMA, "template": key}
    if key == "V01":
        rows = _team_rows(bundle)
        if not rows:
            raise StudioDataError("V01 possession efficiency needs teams with scored and allowed points per possession, but none are available in the validated snapshot.", details={"template": key, "available": 0})
        return {**base, "rows": rows}
    if key == "V02":
        rows = _player_rows_v02(bundle)
        if not rows:
            raise StudioDataError("V02 usage vs true shooting needs source-qualified players with usage %, true shooting % and minutes, but none are available in the validated snapshot.", details={"template": key, "available": 0})
        return {**base, "players": rows}
    if key == "V03":
        rows = _player_rows_v03(bundle)
        if not rows:
            raise StudioDataError("V03 shooting ranking needs source-qualified players with three-point attempts and accuracy, but none are available in the validated snapshot.", details={"template": key, "available": 0})
        return {**base, "players": rows}
    if key in ("V04", "V05", "V06"):
        fixtures, context = _fixture_records(bundle)
        if not fixtures:
            raise StudioDataError(f"{key} requires at least one verified upcoming fixture in the next Athens week ({context['week_start']} to {context.get('week_end') or 'TBC'}), but the validated snapshot has none.", details={"template": key, **context})
        if key == "V06":
            usable = [r for r in fixtures if len(r["home"].get("recent_games") or []) >= 3 and len(r["away"].get("recent_games") or []) >= 3]
            if not usable:
                raise StudioDataError("V06 recent form needs a verified upcoming fixture where both teams have at least 3 completed game logs, but the validated snapshot has none.", details={"template": key, "fixture_count": len(fixtures)})
            fixtures = usable
        return {**base, "context": context, "fixtures": fixtures}
    raise StudioConfigError(f"Unsupported template: {key}", field="template_key")


def dataset_fingerprint(dataset: dict) -> str:
    payload = json.dumps(dataset, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def dataset_source(bundle: dict) -> dict:
    meta = _snapshot_meta(bundle)
    meta["footer_source"] = source_footer(bundle)
    meta["season_code"] = (bundle.get("season") or {}).get("code")
    return meta


# ---------------------------------------------------------------------------
# Controls
# ---------------------------------------------------------------------------

def _bool(value) -> bool:
    return value if isinstance(value, bool) else str(value).strip().lower() in ("1", "true", "yes", "on")


def _schema_controls(key: str) -> dict[str, dict]:
    return {c["key"]: c for c in get_template(key)["controls"]}


def control_options(template_key: str, dataset: dict) -> dict:
    key = get_template(template_key)["key"]
    options: dict = {}
    if key == "V01":
        options["teams"] = [{"value": "auto", "label": "Auto (top-ranked team)"}] + [
            {"value": r["id"], "label": f"{r['short']} ({r['net_per_100']:+.1f} net / 100)"} for r in dataset.get("rows") or []
        ]
    elif key == "V02":
        options["players"] = [{"value": "auto", "label": "Auto (max usage, max TS, high-usage efficiency)"}] + [
            {"value": p["id"], "label": f"{p['name']} · {p['team_short']} ({p['usage_pct']:.1f}% usage, {p['ts_pct']:.1f}% TS, {p['minutes']:.1f} MPG)"}
            for p in dataset.get("players") or []
        ]
    elif key == "V03":
        options["players"] = [{"value": "auto", "label": "Auto (top-ranked shooter)"}] + [
            {"value": p["id"], "label": f"{p['name']} · {p['team_short']} ({p['three_pct']:.1f}% on {int(round(p['attempts']))} 3PA)"}
            for p in dataset.get("players") or []
        ]
    elif key in ("V04", "V05"):
        options["fixtures"] = [{"value": "auto", "label": "Auto (top-ranked verified fixture)"}] + [
            {"value": str(r["fixture"]["id"]), "label": f"{r['home']['short']} vs {r['away']['short']} · {r['fixture']['date_label']} · Round {r['fixture'].get('round') or 'TBC'} · {r['fixture'].get('time_label') or 'Time TBC'}"}
            for r in dataset.get("fixtures") or []
        ]
    elif key == "V06":
        options["fixtures"] = [{"value": "auto", "label": "Auto (top-ranked verified fixture with recent logs)"}] + [
            {"value": str(r["fixture"]["id"]), "label": f"{r['home']['short']} vs {r['away']['short']} · {r['fixture']['date_label']} · {len(r['home'].get('recent_games') or [])} / {len(r['away'].get('recent_games') or [])} recent games"}
            for r in dataset.get("fixtures") or []
        ]
    return options


def default_controls(template_key: str) -> dict:
    return {c["key"]: c["default"] for c in get_template(template_key)["controls"]}


def normalize_controls(template_key: str, dataset: dict, raw: dict | None) -> dict:
    """Validate and normalize template controls; reject meaning-breaking values."""
    key = get_template(template_key)["key"]
    schema = _schema_controls(key)
    raw = raw if isinstance(raw, dict) else {}
    unknown = [k for k in raw if k not in schema]
    if unknown:
        raise StudioConfigError(f"Unknown control for {key}: {unknown[0]}", field=unknown[0])
    out: dict = {}
    for ckey, spec in schema.items():
        value = raw.get(ckey, spec["default"])
        ctype = spec["type"]
        if ctype == "int":
            if isinstance(value, bool):
                raise StudioConfigError(f"{spec['label']} must be a whole number between {spec['min']} and {spec['max']}.", field=ckey)
            try:
                parsed = int(value)
            except (TypeError, ValueError) as exc:
                raise StudioConfigError(f"{spec['label']} must be a whole number between {spec['min']} and {spec['max']}.", field=ckey) from exc
            if isinstance(value, float) and not value.is_integer():
                raise StudioConfigError(f"{spec['label']} must be a whole number between {spec['min']} and {spec['max']}.", field=ckey)
            if parsed < spec["min"] or parsed > spec["max"]:
                raise StudioConfigError(f"{spec['label']} must be between {spec['min']} and {spec['max']} (got {parsed}).", field=ckey)
            out[ckey] = parsed
        elif ctype == "number":
            number = _num(value)
            if number is None:
                raise StudioConfigError(f"{spec['label']} must be a number between {spec['min']} and {spec['max']}.", field=ckey)
            if number < spec["min"] or number > spec["max"]:
                raise StudioConfigError(f"{spec['label']} must be between {spec['min']:g} and {spec['max']:g} (got {number:g}).", field=ckey)
            out[ckey] = round(number, 2)
        elif ctype == "select":
            allowed = [o["value"] for o in spec["options"]]
            if value not in allowed:
                raise StudioConfigError(f"{spec['label']} must be one of: {', '.join(allowed)} (got {value!r}).", field=ckey)
            out[ckey] = value
        elif ctype == "team_select":
            text = "auto" if value in (None, "", "auto") else str(value)
            if text != "auto":
                ids = {str(r["id"]) for r in dataset.get("rows") or []}
                if text not in ids:
                    raise StudioConfigError(f"Highlight team is not available in the pinned teams dataset (id {text}). Choose Auto or another team.", field=ckey)
            out[ckey] = text
        elif ctype == "player_select":
            text = "auto" if value in (None, "", "auto") else str(value)
            if text != "auto":
                ids = {str(p["id"]) for p in dataset.get("players") or []}
                if text not in ids:
                    raise StudioConfigError(f"Highlighted player is not in the pinned {key} player pool (id {text}). Choose Auto or another player.", field=ckey)
            out[ckey] = text
        elif ctype == "fixture_select":
            text = "auto" if value in (None, "", "auto") else str(value)
            if text != "auto":
                ids = {str(r["fixture"]["id"]) for r in dataset.get("fixtures") or []}
                if text not in ids:
                    raise StudioConfigError(f"Fixture {text} is not a verified upcoming fixture in the pinned next-week dataset. Choose Auto or another verified fixture.", field=ckey)
            out[ckey] = text
        else:
            out[ckey] = value
    return out


def resolve_template_data(template_key: str, dataset: dict, controls: dict) -> dict:
    """Derive the exact rows/points/fixture slices for the selected controls.

    Raises ``StudioDataError`` with an exact explanation when the pinned/current
    evidence is insufficient for the requested configuration.
    """
    key = get_template(template_key)["key"]
    c = normalize_controls(key, dataset, controls)
    if key == "V01":
        rows = list(dataset.get("rows") or [])
        if len(rows) < 2:
            raise StudioDataError(f"V01 possession efficiency needs at least 2 teams with scored and allowed points per possession; the pinned dataset has {len(rows)}.", details={"available_teams": len(rows), "template": key})
        max_rows = c["max_rows"]
        if max_rows > len(rows):
            raise StudioDataError(f"V01 is configured to show {max_rows} teams, but only {len(rows)} teams have scored and allowed points-per-possession values in the pinned dataset. Reduce 'Teams shown' to {len(rows)} or fewer.", details={"available_teams": len(rows), "requested_rows": max_rows, "field": "max_rows"})
        sort_key = c["sort_by"]
        if sort_key == "scored":
            ordered = sorted(rows, key=lambda r: (-r["scored"], -r["net_per_100"], r["short"], str(r["team_id"])))
            sort_note = "Sorted by points scored per possession"
        elif sort_key == "allowed":
            ordered = sorted(rows, key=lambda r: (r["allowed"], -r["net_per_100"], r["short"], str(r["team_id"])))
            sort_note = "Sorted by points allowed per possession"
        else:
            ordered = sorted(rows, key=lambda r: (-r["net_per_100"], -r["scored"], r["short"], str(r["team_id"])))
            sort_note = "Sorted by net differential per 100"
        shown = ordered[:max_rows]
        highlight_id = shown[0]["id"] if c["highlight_team_id"] == "auto" else c["highlight_team_id"]
        highlighted = next((r for r in shown if r["id"] == highlight_id), None)
        if highlighted is None:
            team = next((r for r in rows if r["id"] == highlight_id), None)
            label = team["short"] if team else highlight_id
            raise StudioDataError(f"Highlighted team {label} is not among the displayed top {max_rows} rows under the current sort. Increase 'Teams shown' or choose another team.", details={"field": "highlight_team_id", "available_ids": [r["id"] for r in shown]})
        return {"kind": "V01", "rows": shown, "pool_size": len(rows), "highlight_id": highlight_id, "sort_note": sort_note, "leader": highlighted, "controls": c}
    if key == "V02":
        all_players = list(dataset.get("players") or [])
        min_minutes = float(c["min_minutes"])
        pool = [p for p in all_players if float(p["minutes"]) >= min_minutes]
        if len(pool) < 10:
            raise StudioDataError(f"V02 usage vs true shooting needs at least 10 qualified players with at least {min_minutes:g} minutes per game for a meaningful scatter; the pinned dataset has {len(pool)}. Lower the minutes threshold or refresh the data.", details={"pool_size": len(pool), "min_minutes": min_minutes, "field": "min_minutes"})
        import statistics
        pool_sorted = sorted(pool, key=lambda p: (-p["usage_pct"], -p["ts_pct"], p["name"], p["id"]))
        median_usage = float(statistics.median(p["usage_pct"] for p in pool))
        median_ts = float(statistics.median(p["ts_pct"] for p in pool))
        usage_leader = max(pool, key=lambda p: (p["usage_pct"], -p["ts_pct"], p["name"], p["id"]))
        ts_leader = max(pool, key=lambda p: (p["ts_pct"], -p["usage_pct"], p["name"], p["id"]))
        high_usage = [p for p in pool if p["usage_pct"] >= 30.0] or pool
        high_usage_sorted = sorted(high_usage, key=lambda p: (-p["ts_pct"], -p["usage_pct"], p["name"], p["id"]))
        highlight_ids = {usage_leader["id"], ts_leader["id"]}
        balanced = next((p for p in high_usage_sorted if p["id"] not in highlight_ids), high_usage_sorted[0])
        highlights = [("Top usage", usage_leader), ("Top TS", ts_leader), ("High-usage efficiency", balanced)]
        if c["highlight_player_id"] != "auto":
            extra = next((p for p in pool if p["id"] == c["highlight_player_id"]), None)
            if extra is None:
                raise StudioDataError(f"The highlighted player is not in the qualified pool at {min_minutes:g}+ minutes per game. Raise or lower the minutes threshold, choose another player, or select Auto.", details={"field": "highlight_player_id", "pool_size": len(pool)})
            if extra["id"] not in highlight_ids:
                # Keep exactly three callout cards: the selected highlight replaces
                # the automatic third highlight while top usage and top TS remain.
                highlights[2] = ("Selected highlight", extra)
        return {"kind": "V02", "pool": pool_sorted, "pool_size": len(pool), "median_usage": median_usage, "median_ts": median_ts, "highlights": highlights, "controls": c}
    if key == "V03":
        all_players = list(dataset.get("players") or [])
        threshold = int(c["min_attempts"])
        top_n = int(c["top_n"])
        pool = [p for p in all_players if float(p["attempts"]) >= threshold]
        if len(pool) < 2:
            raise StudioDataError(f"V03 shooting ranking needs at least 2 qualified players with at least {threshold} three-point attempts; the pinned dataset has {len(pool)}. Lower the attempts threshold or refresh the data.", details={"pool_size": len(pool), "min_attempts": threshold, "field": "min_attempts"})
        if top_n > len(pool):
            raise StudioDataError(f"V03 is configured to show the top {top_n} shooters, but only {len(pool)} qualified players meet the {threshold}+ three-point attempts threshold. Lower 'Shooters shown' to {len(pool)} or fewer, or lower the attempts threshold.", details={"pool_size": len(pool), "requested_top_n": top_n, "field": "top_n"})
        pool_sorted = sorted(pool, key=lambda p: (-p["three_pct"], -p["attempts"], p["name"], p["id"]))
        shown = pool_sorted[:top_n]
        highlight_id = shown[0]["id"] if c["highlight_player_id"] == "auto" else c["highlight_player_id"]
        hi = next((p for p in shown if p["id"] == highlight_id), None)
        if hi is None:
            in_pool = next((p for p in pool_sorted if p["id"] == highlight_id), None)
            if in_pool is not None:
                raise StudioDataError(f"Highlighted shooter {in_pool['name']} is qualified but ranks outside the top {top_n}. Increase 'Shooters shown' or choose another shooter.", details={"field": "highlight_player_id", "rank": pool_sorted.index(in_pool) + 1})
            raise StudioDataError(f"The highlighted shooter is not in the qualified pool at {threshold}+ three-point attempts. Lower the attempts threshold, choose another shooter, or select Auto.", details={"field": "highlight_player_id", "pool_size": len(pool)})
        return {"kind": "V03", "pool": pool, "pool_size": len(pool), "pool_sorted": pool_sorted, "shown": shown, "highlight_id": highlight_id, "controls": c}
    if key in ("V04", "V05", "V06"):
        fixtures = list(dataset.get("fixtures") or [])
        if not fixtures:
            raise StudioDataError(f"{key} needs a verified upcoming fixture in the pinned next-week dataset, but none are available. Refresh data or choose another template.", details={"template": key})
        fixture_id = fixtures[0]["fixture"]["id"] if c["fixture_id"] == "auto" else int(c["fixture_id"])
        record = next((r for r in fixtures if int(r["fixture"]["id"]) == int(fixture_id)), None)
        if record is None:
            raise StudioDataError(f"Fixture {fixture_id} is not in the pinned verified-upcoming-fixture dataset. Refresh data or choose Auto.", details={"field": "fixture_id"})
        ctx = dataset.get("context") or {}
        if key == "V06":
            window = int(c["window"])
            home_games = list(record["home"].get("recent_games") or [])
            away_games = list(record["away"].get("recent_games") or [])
            for side, team, games in (("home", record["home"], home_games), ("away", record["away"], away_games)):
                if len(games) < window:
                    raise StudioDataError(f"V06 recent form needs {window} completed games for {team['short']}, but only {len(games)} are available in the pinned dataset. Reduce the window to {len(games)} or fewer, choose another fixture, or refresh data.", details={"field": "window", "side": side, "available": len(games), "requested": window})
            return {"kind": "V06", "fixture_record": record, "fixture": record["fixture"], "home": record["home"], "away": record["away"], "home_games": home_games[-window:], "away_games": away_games[-window:], "window": window, "context": ctx, "controls": c, "ranking_score": record.get("ranking_score")}
        return {"kind": key, "fixture_record": record, "fixture": record["fixture"], "home": record["home"], "away": record["away"], "context": ctx, "controls": c, "ranking_score": record.get("ranking_score")}
    raise StudioConfigError(f"Unsupported template: {key}", field="template_key")


# ---------------------------------------------------------------------------
# Refresh comparison
# ---------------------------------------------------------------------------

def _flatten_dataset(dataset: dict) -> dict[str, dict]:
    """Flatten dataset facts into comparable entities for refresh before/after diffs."""
    key = dataset.get("template")
    items: dict[str, dict] = {}
    if key == "V01":
        for r in dataset.get("rows") or []:
            label = r.get("short") or r.get("name") or "Team"
            items[f"team:{r['id']}"] = {"entity": "Team", "label": label, **{k: r.get(k) for k in ("games_played", "wins", "losses", "scored", "allowed", "net_per_100", "pace")}}
    elif key == "V02":
        for p in dataset.get("players") or []:
            items[f"player:{p['id']}"] = {"entity": "Player", "label": f"{p['name']} · {p['team_short']}", **{k: p.get(k) for k in ("games_played", "minutes", "usage_pct", "ts_pct", "points_per_game")}}
    elif key == "V03":
        for p in dataset.get("players") or []:
            items[f"player:{p['id']}"] = {"entity": "Player", "label": f"{p['name']} · {p['team_short']}", **{k: p.get(k) for k in ("games_played", "attempts", "three_pct", "three_made")}}
    elif key in ("V04", "V05", "V06"):
        for rec in dataset.get("fixtures") or []:
            fx = rec["fixture"]
            for side in ("home", "away"):
                team = rec[side]
                base = {"entity": "Team fixture", "label": f"{fx['date_label']} · {team['short']} ({'home' if side == 'home' else 'away'})"}
                for field in ("pace", "ppp", "allowed_ppp", "net_per_100", "record", "games_played"):
                    base[field] = team.get(field)
                if key == "V05":
                    for pos_key, (_off, _def, label, _plural) in POSITION_KEYS.items():
                        pass
                    for pk, (off_key, def_key, label, _plural) in POSITION_KEYS.items():
                        base[f"{label} scoring"] = (team.get("positional") or {}).get(off_key)
                        base[f"{label} allowed"] = (team.get("positional") or {}).get(def_key)
                if key == "V06":
                    games = team.get("recent_games") or []
                    base["recent_games"] = " | ".join(f"{g['date']} {g['opponent_short']} {g['value']:+.1f}" for g in games[-5:])
                    base["last_5_average"] = round(mean([g["value"] for g in games[-5:]]), 3) if games else None
                items[f"fixture:{fx['id']}:{side}"] = base
    return items


def diff_datasets(template_key: str, before: dict, after: dict) -> dict:
    key = get_template(template_key)["key"]
    a = _flatten_dataset(before)
    b = _flatten_dataset(after)
    changes = []
    for entity_id in sorted(set(a) | set(b)):
        left, right = a.get(entity_id), b.get(entity_id)
        if left is None:
            changes.append({"entity": b[entity_id]["entity"], "key": entity_id, "label": right["label"], "field": "row", "before": None, "after": "added"})
            continue
        if right is None:
            changes.append({"entity": left["entity"], "key": entity_id, "label": left["label"], "field": "row", "before": "present", "after": None})
            continue
        for field in sorted(set(left) | set(right)):
            if field in ("entity", "label"):
                continue
            lv, rv = left.get(field), right.get(field)
            if isinstance(lv, (int, float)) and isinstance(rv, (int, float)):
                if abs(float(lv) - float(rv)) < 1e-9:
                    continue
            elif lv == rv:
                continue
            changes.append({"entity": left["entity"], "key": entity_id, "label": left["label"], "field": field, "before": lv, "after": rv})
    return {
        "template": key,
        "changed": bool(changes),
        "change_count": len(changes),
        "changes": changes[:80],
        "truncated": len(changes) > 80,
        "before_fingerprint": dataset_fingerprint(before),
        "after_fingerprint": dataset_fingerprint(after),
    }
