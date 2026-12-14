"""M4 idea calculations, filters, evidence and project integration.

Every canonical idea has a calculator or an explicit blocked status. Calculators
never substitute a different metric silently: partial coverage is labelled and
blocked ideas return their missing-data reason.
"""
from __future__ import annotations

import math
from statistics import mean, median, pstdev

from analytics.services import m3, m4_catalog, m4_charts
from analytics.services.metrics import safe_float
from content.models import ContentIdea
from django.core.cache import cache
from django.db.models import Count, Max

esc = m4_charts.esc
REGISTRY = None


def registry() -> list[dict]:
    global REGISTRY
    if REGISTRY is None:
        REGISTRY = m4_catalog.load_registry()
    return REGISTRY


def registry_map() -> dict[int, dict]:
    return {item["id"]: item for item in registry()}


def _custom_row(permanent_id: int) -> ContentIdea | None:
    try:
        return ContentIdea.objects.filter(permanent_id=permanent_id, is_custom=True).select_related("base_idea").first()
    except Exception:
        return None


def get_spec(permanent_id: int) -> dict:
    base_map = registry_map()
    row = _custom_row(permanent_id)
    if row and row.base_idea:
        base = base_map.get(row.base_idea.permanent_id)
        if not base:
            raise ValueError(f"Custom idea {permanent_id} points to a missing base idea")
        spec = dict(base)
        spec["id"] = permanent_id
        spec["title"] = row.title
        spec["is_custom"] = True
        spec["base_id"] = base["id"]
        spec["metric"] = row.metric or base["metric"]
        spec["description"] = row.description or base["description"]
        return spec
    spec = base_map.get(permanent_id)
    if not spec:
        raise ValueError(f"Unknown idea id {permanent_id}")
    spec = dict(spec)
    spec["is_custom"] = False
    spec["base_id"] = None
    return spec


def all_specs() -> list[dict]:
    specs = [get_spec(item["id"]) for item in registry()]
    for row in ContentIdea.objects.filter(is_custom=True, base_idea__isnull=False).select_related("base_idea"):
        try:
            specs.append(get_spec(row.permanent_id))
        except ValueError:
            continue
    return sorted(specs, key=lambda item: item["id"])


def parse_template_key(template_key: str) -> int:
    if not template_key.startswith("idea:"):
        raise ValueError(f"Not an idea template: {template_key}")
    return int(template_key.split(":", 1)[1])


def template_key(permanent_id: int) -> str:
    return f"idea:{permanent_id}"


def template_def(permanent_id: int) -> dict:
    spec = get_spec(permanent_id)
    return {
        "key": template_key(permanent_id),
        "name": spec["title"],
        "series": spec["series"],
        "issue": spec["issue"],
        "kicker": _sanitize_text(spec["metric"].upper())[:64],
        "description": spec["metric"],
        "controls": spec["filters"],
        "idea_id": permanent_id,
        "chart_type": spec["chart_type"],
        "data_status": spec["data_status"],
    }


def _first_week(bundle: dict) -> dict | None:
    weeks = bundle.get("weeks") or []
    return weeks[0] if weeks else None


def _week_by_start(bundle: dict, start: str) -> dict | None:
    for week in bundle.get("weeks") or []:
        if week["start"] == start:
            return week
    return None


def _team_map(bundle: dict) -> dict[int, dict]:
    return {team["id"]: team for team in bundle.get("teams") or []}


def _game_by_id(bundle: dict, game_id: int) -> dict | None:
    for game in bundle.get("fixtures") or []:
        if game["id"] == game_id:
            return game
    return None


def _week_of_game(bundle: dict, game_id: int) -> dict | None:
    for week in bundle.get("weeks") or []:
        for game in week.get("games") or []:
            if game["id"] == game_id:
                return week
    return None


def pick_best_fixture(bundle: dict, week_start: str = "") -> int:
    week = _week_by_start(bundle, week_start) or _first_week(bundle)
    if not week:
        return 0
    teams = _team_map(bundle)
    scored = []
    for game in week.get("games") or []:
        home = teams.get(game["home_id"])
        away = teams.get(game["away_id"])
        if not home or not away:
            continue
        home_strength = (home.get("win_pct") or 0)
        away_strength = (away.get("win_pct") or 0)
        diff_gap = abs((home.get("ppp_diff") or 0) - (away.get("ppp_diff") or 0))
        combined = abs((home.get("ppp_diff") or 0) + (away.get("ppp_diff") or 0))
        score = home_strength + away_strength + diff_gap * 2 + combined * 0.5
        scored.append((score, game["id"]))
    if not scored:
        return (week.get("games") or [{}])[0].get("id", 0)
    scored.sort(key=lambda item: (item[0], -item[1]), reverse=True)
    return scored[0][1]


def _default_for_control(control: dict, bundle: dict, week_start: str) -> tuple[str, object]:
    key = control["key"]
    kind = control["type"]
    if kind == "week":
        return key, week_start
    if kind == "fixture":
        return key, pick_best_fixture(bundle, week_start)
    if kind in ("team_multi", "player_multi"):
        return key, []
    if kind == "boolean":
        return key, bool(control.get("default", True))
    if kind == "number":
        return key, control.get("default", 0)
    if kind == "select":
        return key, control.get("default", "")
    return key, control.get("default")


def default_config(permanent_id: int, bundle: dict) -> dict:
    spec = get_spec(permanent_id)
    week = _first_week(bundle)
    week_start = week["start"] if week else ""
    config = {}
    for control in spec["filters"]:
        key, value = _default_for_control(control, bundle, week_start)
        config[key] = value
    if any(control["type"] == "fixture" for control in spec["filters"]):
        # Recompute after week_start is present.
        config["week_start"] = week_start
        config["game_id"] = pick_best_fixture(bundle, week_start)
    return config


def _clamp_number(value, control: dict):
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = float(control.get("default", 0))
    low = control.get("min")
    high = control.get("max")
    if low is not None:
        number = max(float(low), number)
    if high is not None:
        number = min(float(high), number)
    return int(number) if float(number).is_integer() else number


def normalize_config(permanent_id: int, bundle: dict, config: dict | None) -> dict:
    base = default_config(permanent_id, bundle)
    if not isinstance(config, dict):
        return base
    spec = get_spec(permanent_id)
    controls = {control["key"]: control for control in spec["filters"]}
    out = dict(base)
    week_start = str(config.get("week_start") or base.get("week_start") or "")
    week = _week_by_start(bundle, week_start) or _first_week(bundle)
    if week:
        out["week_start"] = week["start"]
    else:
        out["week_start"] = ""
    for key, control in controls.items():
        if key == "week_start":
            continue
        if key == "game_id":
            try:
                game_id = int(config.get("game_id") or 0)
            except (TypeError, ValueError):
                game_id = 0
            week_game_ids = {game["id"] for game in (week or {}).get("games", [])}
            if game_id not in week_game_ids:
                game_id = pick_best_fixture(bundle, out.get("week_start", ""))
            out["game_id"] = game_id
            continue
        if key not in config:
            continue
        value = config[key]
        if control["type"] == "boolean":
            out[key] = bool(value)
        elif control["type"] == "number":
            out[key] = _clamp_number(value, control)
        elif control["type"] == "select":
            choices = {choice[0] for choice in control.get("choices", [])}
            out[key] = value if value in choices else control.get("default")
        elif control["type"] == "team_multi":
            allowed = {team["id"] for team in bundle.get("teams") or []}
            ids = []
            for item in value if isinstance(value, list) else []:
                try:
                    number = int(item)
                except (TypeError, ValueError):
                    continue
                if number in allowed and number not in ids:
                    ids.append(number)
                if len(ids) >= int(control.get("max", 1)):
                    break
            out[key] = ids
        elif control["type"] == "player_multi":
            allowed = {player["id"] for player in bundle.get("players") or []}
            ids = []
            for item in value if isinstance(value, list) else []:
                try:
                    number = int(item)
                except (TypeError, ValueError):
                    continue
                if number in allowed and number not in ids:
                    ids.append(number)
                if len(ids) >= int(control.get("max", 1)):
                    break
            out[key] = ids
    return out


def _fixture(bundle: dict, config: dict):
    game = _game_by_id(bundle, config.get("game_id") or 0)
    teams = _team_map(bundle)
    if not game:
        return None, None, None
    return game, teams.get(game["home_id"]), teams.get(game["away_id"])


def _fixture_label(game: dict | None) -> str:
    if not game:
        return "No confirmed fixture"
    return f"{game.get('home_short') or game.get('home')} vs {game.get('away_short') or game.get('away')} · {game.get('date')} · R{game.get('round') or '—'}"


def _team_metric(team: dict, key: str):
    if key == "ppp_diff_per100":
        value = team.get("ppp_diff")
        return value * 100 if value is not None else None
    if key == "three_pct":
        key = "fg3_pct"
    if key in team:
        return team.get(key)
    if key in ("efg", "ts_pct", "tov_pct", "orb_pct", "ft_rate", "fg2_pct", "fg3_pct", "three_rate",
               "ast_per_fgm", "ppg", "opp_ppg", "avg_margin", "scoring_sd", "scoring_cv", "win_pct",
               "apg", "spg", "bpg", "topg"):
        return (team.get("aggregate") or {}).get(key)
    if key in ("guard_share", "forward_share", "center_share", "allowed_guard_share",
               "allowed_forward_share", "allowed_center_share"):
        return (team.get("shares") or {}).get(key)
    if key == "position_spread":
        return team.get("position_spread")
    return None


def _team_fmt(key: str) -> str:
    if key in ("ppp", "allowed_ppp"):
        return "dec3"
    if key in ("pace",):
        return "dec1"
    if key in ("ppp_diff_per100", "avg_margin", "scoring_sd"):
        return "signed1"
    if key in ("win_pct", "efg", "ts_pct", "tov_pct", "orb_pct", "ft_rate", "fg3_pct", "three_pct",
               "three_rate", "guard_share", "forward_share", "center_share",
               "allowed_guard_share", "allowed_forward_share", "allowed_center_share",
               "position_spread", "scoring_cv"):
        return "pct1"
    if key in ("ast_per_fgm", "spg", "bpg", "topg"):
        return "dec2"
    return "dec1"


def _title_label(text: str) -> str:
    keep = {"PPP", "PPG", "PTS", "FG", "FGA", "3P", "3PA", "FT", "FTA", "FTM", "EFG", "TS",
            "TOV", "ORB", "DRB", "AST", "STL", "BLK", "GP", "MPG", "NBA", "DNA", "Q1", "Q4"}
    small = {"of", "per", "and", "the", "to", "vs", "for", "in", "on", "a", "an"}
    words = []
    for word in (text or "").replace("_", " ").split():
        if "/" in word:
            parts = []
            for part in word.split("/"):
                core = part.strip(".,%")
                if core.upper() in keep and (core.isupper() or len(core) <= 4):
                    parts.append(part.upper() if part == part.lower() else part)
                elif part:
                    parts.append(part[:1].upper() + part[1:].lower())
                else:
                    parts.append(part)
            words.append("/".join(parts))
            continue
        if "-" in word:
            parts = word.split("-")
            rebuilt = []
            for index, part in enumerate(parts):
                if part and part.lower() in small and index > 0:
                    rebuilt.append(part.lower())
                elif part:
                    rebuilt.append(part[:1].upper() + part[1:].lower())
                else:
                    rebuilt.append(part)
            words.append("-".join(rebuilt))
            continue
        core = word.strip(".,/%")
        if core.upper() in keep and (core.isupper() or len(core) <= 4):
            words.append(word.upper() if word == word.lower() else word)
        elif word.lower() in small and words:
            words.append(word.lower())
        elif word in ("/", "&", "·"):
            words.append(word)
        else:
            words.append(word[:1].upper() + word[1:].lower() if word else word)
    return " ".join(words)


PUBLIC_REPLACEMENTS = (
    ("PPP DIFF. / 100", "Points per Possession Diff. / 100"),
    ("PPP DIFFERENTIAL", "Points-per-Possession Differential"),
    ("PPP", "Points per Possession"),
    ("PPG", "Points per Game"),
    ("ORTG", "Offensive Rating"),
    ("DRTG", "Defensive Rating"),
)


def _sanitize_text(text):
    if not isinstance(text, str):
        return text
    out = text
    for old, new in PUBLIC_REPLACEMENTS:
        out = out.replace(old, new)
    return out


def _sanitize_value(value):
    if isinstance(value, str):
        return _sanitize_text(value)
    if isinstance(value, list):
        return [_sanitize_value(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_sanitize_value(item) for item in value)
    if isinstance(value, dict):
        return {key: _sanitize_value(item) for key, item in value.items()}
    return value


def _sanitize_result(result: dict) -> dict:
    for key in ("headline", "subtitle", "findings", "units", "qualifications", "warnings", "chart_data"):
        result[key] = _sanitize_value(result.get(key))
    return result


def _player_metric(player: dict, key: str):
    stats = player.get("stats") or {}
    if key == "assists":
        return safe_float(stats.get("assistances"))
    if key == "turnovers":
        return safe_float(stats.get("turnovers"))
    if key == "minutes":
        return safe_float(stats.get("time_played"))
    if key == "three_rate":
        return safe_float(stats.get("three_p_rate"))
    if key == "three_attempts":
        return safe_float(stats.get("field_goals_three_attempted"))
    if key == "three_pct":
        return safe_float(stats.get("field_goals_three_percent"))
    if key == "two_attempts":
        return safe_float(stats.get("field_goals_two_attempted_avg"))
    if key == "two_pct":
        return safe_float(stats.get("field_goals_two_percent"))
    if key == "free_throw_pct":
        return safe_float(stats.get("free_throws_percent"))
    return safe_float(stats.get(key))


def _player_fmt(key: str) -> str:
    if key in ("ts_pct", "efg_pct", "tov_pct", "share_points_from_three",
               "team_scoring_share", "team_assist_share", "three_p_rate"):
        return "pct1"
    if key in ("three_pct", "two_pct", "free_throw_pct", "usage_pct"):
        return "raw1"
    if key in ("score", "points_per_40", "points_per_30", "assists_per_40", "minutes",
               "points_excluding_ft", "scoring_sd", "rebounds_per_40", "stocks_per_40"):
        return "dec1"
    if key in ("pps", "ast_to_ratio", "free_throw_rate"):
        return "dec2"
    if key in ("assists", "turnovers"):
        return "dec2"
    if key == "three_attempts":
        return "int"
    return "dec1"


def _filter_teams(bundle: dict, config: dict) -> list[dict]:
    min_games = int(config.get("min_games", 5) or 0)
    return [team for team in bundle.get("teams") or [] if (team.get("games_played") or 0) >= min_games]


def _filter_players(bundle: dict, config: dict, *, team_ids: set[int] | None = None,
                    position: str | None = None, attempt_key: str | None = None) -> list[dict]:
    qualified_only = bool(config.get("qualified_only", True))
    min_minutes = float(config.get("min_minutes", 0) or 0)
    min_attempts = float(config.get("min_attempts", 0) or 0)
    out = []
    for player in bundle.get("players") or []:
        if qualified_only and not player.get("qualified"):
            continue
        if team_ids is not None and player.get("team_id") not in team_ids:
            continue
        player_position = (player.get("position") or (player.get("stats") or {}).get("position_title") or "").lower()
        if position and position.lower() not in player_position:
            continue
        stats = player.get("stats") or {}
        minutes = safe_float(stats.get("time_played"))
        if minutes is None or minutes < min_minutes:
            continue
        if min_attempts:
            attempts = safe_float(stats.get(attempt_key)) if attempt_key else None
            if attempts is None or attempts < min_attempts:
                continue
        out.append(player)
    return out


def _team_window(bundle: dict, team_id: int) -> list[dict]:
    return list((bundle.get("team_game_logs") or {}).get(str(team_id)) or [])


def _pct_rank(values: list[float], value: float, higher_better: bool = True) -> float:
    values = [item for item in values if item is not None]
    if not values or value is None:
        return 50.0
    if higher_better:
        below = sum(1 for item in values if item < value)
    else:
        below = sum(1 for item in values if item > value)
    return round(below / max(1, len(values) - 1) * 100, 1)


def _z_score(values: list[float], value: float) -> float:
    values = [item for item in values if item is not None]
    if not values or value is None:
        return 0.0
    avg = mean(values)
    sd = pstdev(values) if len(values) > 1 else 0
    return (value - avg) / sd if sd else 0.0


def _effect_score(z: float) -> int:
    return int(max(0, min(100, 50 + abs(z) * 18)))


def _reliability(sample: int, target: int = 20, partial: bool = False, cap: int = 100) -> int:
    score = 30 + 70 * min(1.0, sample / max(1, target))
    if partial:
        score -= 12
    return int(max(0, min(cap, score)))


def _highlight_teams(bundle: dict, config: dict, teams: list[dict], game, home, away, default_count=2):
    selected = config.get("highlight_team_ids") or []
    if selected:
        ids = {int(item) for item in selected}
        return [team for team in teams if team["id"] in ids]
    if game and home and away:
        return [team for team in (home, away) if team]
    return teams[:default_count]


def _highlight_players(bundle: dict, config: dict, players: list[dict], default_count=2, y_key=None):
    selected = config.get("highlight_player_ids") or []
    if selected:
        ids = {int(item) for item in selected}
        return [player for player in players if player["id"] in ids]
    if y_key:
        ordered = sorted([player for player in players if _player_metric(player, y_key) is not None],
                         key=lambda player: _player_metric(player, y_key), reverse=True)
        return ordered[:default_count]
    return players[:default_count]


def _filter_items(spec: dict, config: dict, game: dict | None, bundle: dict) -> list[dict]:
    items = [{"label": "Idea", "value": f"{spec['id']:02d} · {spec['title']}"},
             {"label": "Visualization", "value": spec["chart_name"]}]
    for control in spec["filters"]:
        key = control["key"]
        value = config.get(key)
        if key == "week_start":
            week = _week_of_game(bundle, game["id"]) if game else None
            items.append({"label": "Week", "value": week["label"] if week else "No fixture"})
        elif key == "game_id":
            items.append({"label": "Fixture", "value": _fixture_label(game)})
        elif key == "qualified_only":
            items.append({"label": control["label"], "value": "On" if value else "Off"})
        elif key in ("min_games", "min_minutes", "min_attempts"):
            items.append({"label": control["label"], "value": str(value)})
        elif key in ("highlight_team_ids", "highlight_player_ids"):
            items.append({"label": control["label"], "value": "Auto" if not value else str(value)})
        elif key == "position":
            items.append({"label": control["label"], "value": str(value or "All")})
        elif key == "featured_position":
            items.append({"label": control["label"], "value": str(value or "Auto")})
    return items


def _sample_count(n: int, noun: str) -> str:
    return f"{n} {noun}{'' if n == 1 else 's'}"


def _base_qualifications(spec: dict, config: dict, game: dict | None, extra: list[str] | None = None) -> list[str]:
    out = ["Completed games only for performance statistics."]
    if game:
        out.append(f"Confirmed upcoming fixture: {_fixture_label(game)}.")
    if any(control["key"] == "qualified_only" for control in spec["filters"]):
        out.append("Player pool uses the source min-5-GP qualification flag where enabled.")
    if any(control["key"] == "min_games" for control in spec["filters"]):
        out.append(f"Team minimum: {config.get('min_games', 5)} completed games.")
    if spec["data_status"] == "partial":
        out.append(f"Partial data: {spec.get('status_note') or 'see evidence warning.'}")
    return out + (extra or [])


def _make_result(spec: dict, *, headline: str, subtitle: str, findings: list[str],
                 sample_count: str, sample_rest: str, units: str,
                 qualifications: list[str], warnings: list[str], chart_data: dict,
                 distinctiveness: int, reliability: int, game: dict | None = None,
                 extra_resolved: dict | None = None) -> dict:
    return {
        "headline": headline,
        "subtitle": subtitle,
        "findings": findings,
        "sample_count": sample_count,
        "sample_rest": sample_rest,
        "units": units,
        "qualifications": qualifications,
        "warnings": warnings,
        "chart_data": chart_data,
        "distinctiveness": int(max(0, min(100, distinctiveness))),
        "reliability": int(max(0, min(100, reliability))),
        "visual_clarity": int(spec.get("visual_clarity", 80)),
        "game": game,
        "resolved": extra_resolved or {},
    }


def _blocked_result(spec: dict, reason: str, status: str = "blocked_missing_data") -> dict:
    return {
        "available": False,
        "status": status,
        "reason": reason,
        "headline": spec["title"],
        "subtitle": reason,
        "findings": [reason],
        "sample_count": "Not applicable",
        "sample_rest": "No calculation performed",
        "units": spec["metric"],
        "qualifications": spec.get("required_data") or [],
        "warnings": [reason],
        "chart_data": {},
        "distinctiveness": 0,
        "reliability": 0,
        "visual_clarity": spec.get("visual_clarity", 80),
        "game": None,
        "resolved": {"status": status, "blocked": True},
    }


def _available_result(spec: dict, result: dict) -> dict:
    result["available"] = True
    result["status"] = spec["data_status"] if spec["data_status"] == "partial" else "available"
    result["reason"] = ""
    return result


# ---------------------------------------------------------------------------
# Team calculators
# ---------------------------------------------------------------------------

def calc_team_scatter(spec: dict, bundle: dict, config: dict) -> dict:
    params = spec["params"]
    teams = _filter_teams(bundle, config)
    game, home, away = _fixture(bundle, config)
    x_key, y_key = params["x"], params["y"]
    scope = params.get("scope", "league")
    rows = []
    for team in teams:
        x, y = _team_metric(team, x_key), _team_metric(team, y_key)
        if x is None or y is None:
            continue
        rows.append({"team": team, "x": x, "y": y})
    if not rows:
        return _blocked_result(spec, "No teams meet the minimum-games filter for this metric.", "blocked_missing_data")
    highlight = _highlight_teams(bundle, config, [row["team"] for row in rows], game, home, away)
    highlight_ids = {team["id"] for team in highlight}
    lower_better = bool(params.get("lower_better"))
    ordered = sorted(rows, key=lambda row: row["y"], reverse=not lower_better)
    best = ordered[0]
    second = ordered[1] if len(ordered) > 1 else best
    headline_label = _title_label(params.get("headline_label") or params["y_label"])
    labels = {}
    for row in rows:
        if row["team"]["id"] in highlight_ids:
            labels[row["team"]["id"]] = f"{row['team']['short']} {m4_charts.fmt_value(row['y'], _team_fmt(y_key))}"
    if not labels:
        for row in ordered[:2]:
            labels[row["team"]["id"]] = f"{row['team']['short']} {m4_charts.fmt_value(row['y'], _team_fmt(y_key))}"
    points = [
        {
            "label": labels.get(row["team"]["id"]),
            "x": row["x"],
            "y": row["y"],
            "highlight": row["team"]["id"] in highlight_ids,
        }
        for row in rows
    ]
    if scope == "matchup" and home and away:
        headline = f"{home['short']} vs {away['short']}: {_title_label(params['y_label'])} Split"
        subtitle = (
            f"{home['short']} {m4_charts.fmt_value(_team_metric(home, y_key), _team_fmt(y_key))}, "
            f"{away['short']} {m4_charts.fmt_value(_team_metric(away, y_key), _team_fmt(y_key))}. "
            f"{params['x_label'].title()}: {m4_charts.fmt_value(_team_metric(home, x_key), _team_fmt(x_key))} vs "
            f"{m4_charts.fmt_value(_team_metric(away, x_key), _team_fmt(x_key))}."
        )
    else:
        headline = f"{best['team']['short']} Leads the {headline_label} Board"
        subtitle = (
            f"{best['team']['short']} {m4_charts.fmt_value(best['y'], _team_fmt(y_key))}; "
            f"{second['team']['short']} {m4_charts.fmt_value(second['y'], _team_fmt(y_key))}. "
            f"Pace range {m4_charts.fmt_value(min(row['x'] for row in rows), 'dec1')}–"
            f"{m4_charts.fmt_value(max(row['x'] for row in rows), 'dec1')}."
        )
    findings = []
    for row in ordered[:3]:
        findings.append(
            f"{row['team']['short']}: {params['y_label'].lower()} {m4_charts.fmt_value(row['y'], _team_fmt(y_key))} "
            f"at {m4_charts.fmt_value(row['x'], _team_fmt(x_key))} {params['x_label'].lower()}."
        )
    z = _z_score([row["y"] for row in rows], best["y"])
    warnings = []
    if spec["data_status"] == "partial":
        warnings.append(spec.get("status_note") or "Partial data coverage.")
    if len(rows) < 10:
        warnings.append("Fewer than ten teams meet the filter; treat the pattern cautiously.")
    return _available_result(spec, _make_result(
        spec,
        headline=headline,
        subtitle=subtitle,
        findings=findings,
        sample_count=f"{len(rows)} teams",
        sample_rest=f"min {config.get('min_games', 5)} completed games · {bundle['source']['season_label']}",
        units=f"{params['y_label'].lower()} vs {params['x_label'].lower()}",
        qualifications=_base_qualifications(spec, config, game),
        warnings=warnings,
        chart_data={
            "points": points,
            "x_label": params["x_label"],
            "y_label": params["y_label"],
            "x_fmt": _team_fmt(x_key),
            "y_fmt": _team_fmt(y_key),
            "quadrant_labels": params.get("quadrant_labels", []),
            "reference_lines": params.get("reference_lines", []),
            "note": spec.get("status_note", ""),
        },
        distinctiveness=_effect_score(z),
        reliability=_reliability(len(rows), 20, spec["data_status"] == "partial"),
        game=game,
        extra_resolved={"highlight_ids": sorted(highlight_ids)},
    ))


def calc_team_paired(spec: dict, bundle: dict, config: dict) -> dict:
    params = spec["params"]
    teams = _filter_teams(bundle, config)
    rows = []
    for team in teams:
        left, right = _team_metric(team, params["left"]), _team_metric(team, params["right"])
        if left is None or right is None:
            continue
        rows.append({"team": team, "left": left, "right": right})
    if not rows:
        return _blocked_result(spec, "No team has both scored and allowed PPP values.", "blocked_missing_data")
    rows.sort(key=lambda row: (row["team"].get("ppp_diff") or 0), reverse=True)
    highlight = _highlight_teams(bundle, config, [row["team"] for row in rows], None, None, None, 3)
    highlight_ids = {team["id"] for team in highlight} or {row["team"]["id"] for row in rows[:3]}
    chart_rows = [
        {
            "label": row["team"]["short"],
            "left": row["left"],
            "right": row["right"],
            "highlight": row["team"]["id"] in highlight_ids,
        }
        for row in rows
    ]
    best = rows[0]
    second = rows[1] if len(rows) > 1 else best
    headline = f"{best['team']['short']} Owns the Best Scored–Allowed Split"
    subtitle = (
        f"{best['team']['short']} score {m4_charts.fmt_value(best['left'], 'dec3')} and allow "
        f"{m4_charts.fmt_value(best['right'], 'dec3')} per possession. "
        f"{second['team']['short']} are next at {m4_charts.fmt_value(second['left'], 'dec3')} / "
        f"{m4_charts.fmt_value(second['right'], 'dec3')}."
    )
    findings = [
        f"{row['team']['short']}: {m4_charts.fmt_value(row['left'], 'dec3')} scored / {m4_charts.fmt_value(row['right'], 'dec3')} allowed."
        for row in rows[:3]
    ]
    z = _z_score([row["left"] - row["right"] for row in rows], best["left"] - best["right"])
    return _available_result(spec, _make_result(
        spec,
        headline=headline,
        subtitle=subtitle,
        findings=findings,
        sample_count=f"{len(rows)} teams",
        sample_rest=f"min {config.get('min_games', 5)} completed games · {bundle['source']['season_label']}",
        units="points per possession scored and allowed",
        qualifications=_base_qualifications(spec, config, None),
        warnings=[],
        chart_data={
            "rows": chart_rows,
            "entity_label": "TEAM",
            "scale_label": "PPP",
            "left_label": params["left_label"],
            "right_label": params["right_label"],
            "fmt": "dec3",
            "note": spec.get("status_note", ""),
        },
        distinctiveness=_effect_score(z),
        reliability=_reliability(len(rows), 20),
    ))


def calc_team_ranked(spec: dict, bundle: dict, config: dict) -> dict:
    params = spec["params"]
    teams = _filter_teams(bundle, config)
    metric = params["metric"]
    rows = []
    for team in teams:
        value = _team_metric(team, metric)
        if value is not None:
            rows.append({"team": team, "value": value})
    if not rows:
        return _blocked_result(spec, f"No team has a valid {params['label'].lower()} value.", "blocked_missing_data")
    direction = params.get("direction", "desc")
    rows.sort(key=lambda row: row["value"], reverse=direction == "desc")
    top_n = int(params.get("top_n", 20))
    rows = rows[:top_n]
    highlight = {team["id"] for team in _highlight_teams(bundle, config, [row["team"] for row in rows], None, None, None, 1)}
    if not highlight:
        highlight = {rows[0]["team"]["id"]}
    fmt = params.get("fmt") or _team_fmt(metric)
    labels = [f"{row['team']['short']}" for row in rows]
    values = [row["value"] for row in rows]
    headline = (
        f"{rows[0]['team']['short']} Leads {_title_label(params['label'])}"
        if direction == "desc" else f"{rows[0]['team']['short']} Sets the Tightest {_title_label(params['label'])}"
    )
    subtitle = (
        f"{rows[0]['team']['short']} {m4_charts.fmt_value(rows[0]['value'], fmt)}; "
        f"league median {m4_charts.fmt_value(mean(values), fmt)} across {len(values)} teams."
    )
    findings = [
        f"{row['team']['short']}: {m4_charts.fmt_value(row['value'], fmt)}."
        for row in rows[:3]
    ]
    z = _z_score(values, rows[0]["value"])
    return _available_result(spec, _make_result(
        spec,
        headline=headline,
        subtitle=subtitle,
        findings=findings,
        sample_count=f"{len(rows)} teams",
        sample_rest=f"min {config.get('min_games', 5)} completed games · {bundle['source']['season_label']}",
        units=params["label"].lower(),
        qualifications=_base_qualifications(spec, config, None),
        warnings=[],
        chart_data={
            "rows": [
                {"label": row["team"]["short"], "value": row["value"], "highlight": row["team"]["id"] in highlight}
                for row in rows
            ],
            "fmt": fmt,
            "diverging": any(value < 0 for value in values),
            "note": spec.get("status_note", ""),
        },
        distinctiveness=_effect_score(z),
        reliability=_reliability(len(rows), 20),
    ))


def _history_payload(bundle: dict) -> dict:
    return bundle.get("history") or {}


def _completed_league_seasons(bundle: dict) -> list[dict]:
    rows = [
        row for row in (_history_payload(bundle).get("seasons") or [])
        if row.get("season") and (row.get("avg_pace") is not None or row.get("avg_ppp") is not None)
    ]
    return sorted(rows, key=lambda row: row.get("season") or "")


def _history_window(bundle: dict, config: dict, default: int = 10, minimum: int = 2) -> list[dict]:
    rows = _completed_league_seasons(bundle)
    if not rows:
        return []
    try:
        count = int(config.get("seasons", default) or default)
    except (TypeError, ValueError):
        count = default
    count = max(minimum, min(count, len(rows)))
    return rows[-count:]


def _history_team_rows(bundle: dict) -> list[dict]:
    return _history_payload(bundle).get("team_seasons") or []


def _history_player_rows(bundle: dict) -> list[dict]:
    return _history_payload(bundle).get("player_seasons") or []


def _history_team_pair(bundle: dict, config: dict) -> tuple[dict, dict, dict, set[int]] | None:
    seasons = _completed_league_seasons(bundle)
    if len(seasons) < 2:
        return None
    first, second = seasons[-2], seasons[-1]
    lookup = {first["season"]: {}, second["season"]: {}}
    min_games = safe_float(config.get("min_games"), 5) or 5
    for entry in _history_team_rows(bundle):
        season = entry.get("season")
        if season in lookup and entry.get("team_id") is not None:
            if (safe_float(entry.get("games")) or 0) < min_games:
                continue
            lookup[season][int(entry["team_id"])] = entry
    common = set(lookup[first["season"]]) & set(lookup[second["season"]])
    return first, second, lookup, common


def _history_team_target(config: dict, lookup: dict, first: dict, second: dict, common: set[int], metric: str = "ppp_diff") -> int | None:
    if not common:
        return None
    selected = config.get("highlight_team_ids") or []
    if selected:
        try:
            team_id = int(selected[0])
        except (TypeError, ValueError):
            team_id = None
        if team_id in common:
            return team_id
    def gap(team_id: int) -> float:
        before = lookup[first["season"]][team_id].get(metric)
        after = lookup[second["season"]][team_id].get(metric)
        if before is None or after is None:
            return -1
        return abs(after - before)
    return max(common, key=gap)


def _history_team_share_shift(lookup: dict, first: dict, second: dict, team_id: int) -> float:
    before = lookup[first["season"]][team_id].get("shares") or {}
    after = lookup[second["season"]][team_id].get("shares") or {}
    return sum(
        abs((after.get(key) or 0) - (before.get(key) or 0))
        for key in ("guard_share", "forward_share", "center_share")
    )


def calc_league_pace_history(spec: dict, bundle: dict, config: dict) -> dict:
    seasons = _history_window(bundle, config, default=10, minimum=8)
    if len(seasons) < 8:
        return _blocked_result(
            spec,
            "A decade-of-pace view requires at least eight completed seasons; fewer are cached.",
            "blocked_missing_ingestion",
        )
    points = [season.get("avg_pace") for season in seasons]
    if any(value is None for value in points):
        return _blocked_result(spec, "At least one completed season has no league pace value.", "blocked_missing_data")
    labels = [season["season_label"] for season in seasons]
    first, last = points[0], points[-1]
    peak = max(seasons, key=lambda season: season.get("avg_pace") or 0)
    low = min(seasons, key=lambda season: season.get("avg_pace") or 999)
    return _available_result(spec, _make_result(
        spec,
        headline=f"A Decade of Pace: {first:.1f} to {last:.1f}",
        subtitle=f"League average pace across {len(seasons)} completed seasons. Fastest: {peak['season_label']} {peak['avg_pace']:.1f}; slowest: {low['season_label']} {low['avg_pace']:.1f}.",
        findings=[
            f"{first_label}: {first:.1f} league average pace." if (first_label := labels[0]) else "",
            f"{labels[-1]}: {last:.1f} league average pace.",
            f"Range: {min(points):.1f} to {max(points):.1f} across {len(seasons)} completed seasons.",
        ],
        sample_count=f"{len(seasons)} seasons",
        sample_rest=f"{labels[0]} to {labels[-1]} | completed seasons",
        units="league average pace",
        qualifications=_base_qualifications(spec, config, None, [
            "Completed seasons only; the active partial season is excluded.",
            "League pace is the mean of imported team-season pace values.",
        ]),
        warnings=[],
        chart_data={
            "band": {"left": labels[0], "middle": "LEAGUE PACE", "right": labels[-1]},
            "x_labels": labels,
            "x_label_step": 2,
            "series": [{"label": "League pace", "color": "var(--primary)", "points": points, "highlight": True}],
            "x_label": "COMPLETED SEASON",
            "y_label": "LEAGUE AVERAGE PACE",
            "fmt": "dec1",
            "note": "Completed seasons only.",
        },
        distinctiveness=_effect_score(abs(last - first) * 2),
        reliability=95,
    ))


def calc_league_three_history(spec: dict, bundle: dict, config: dict) -> dict:
    seasons = _history_window(bundle, config, default=10, minimum=8)
    if len(seasons) < 8:
        return _blocked_result(
            spec,
            "At least eight completed seasons with team-game three-point attempts are required.",
            "blocked_missing_ingestion",
        )
    points = [season.get("three_attempts_per_game") for season in seasons]
    if any(value is None for value in points):
        return _blocked_result(spec, "At least one completed season has no team-game three-point attempts.", "blocked_missing_data")
    labels = [season["season_label"] for season in seasons]
    first, last = points[0], points[-1]
    change = last - first
    return _available_result(spec, _make_result(
        spec,
        headline=f"The Three-Point Revolution: {first:.1f} to {last:.1f} Attempts per Team Game",
        subtitle=f"{labels[0]} to {labels[-1]}; {change:+.1f} three-point attempts per team game across {len(seasons)} completed seasons.",
        findings=[
            f"{labels[0]}: {first:.1f} three-point attempts per team game.",
            f"{labels[-1]}: {last:.1f} three-point attempts per team game.",
            f"League three-point attempt rate: {seasons[0].get('three_rate'):.1%} to {seasons[-1].get('three_rate'):.1%} of field-goal attempts." if seasons[0].get("three_rate") is not None and seasons[-1].get("three_rate") is not None else "Three-point attempt rate is unavailable for at least one season.",
        ],
        sample_count=f"{len(seasons)} seasons",
        sample_rest=f"{labels[0]} to {labels[-1]} | completed seasons",
        units="three-point attempts per team game",
        qualifications=_base_qualifications(spec, config, None, [
            "Completed seasons only; the active partial season is excluded.",
            "Totals are normalized by observed team games so changing team counts do not inflate the trend.",
        ]),
        warnings=[],
        chart_data={
            "band": {"left": labels[0], "middle": "LEAGUE 3PA", "right": labels[-1]},
            "x_labels": labels,
            "x_label_step": 2,
            "series": [{"label": "3PA per team game", "color": "var(--highlight)", "points": points, "highlight": True}],
            "x_label": "COMPLETED SEASON",
            "y_label": "3PA PER TEAM GAME",
            "fmt": "dec1",
            "note": "Completed seasons only; team-game denominator.",
        },
        distinctiveness=_effect_score(abs(change) * 3),
        reliability=95,
    ))


def calc_team_history_slope(spec: dict, bundle: dict, config: dict) -> dict:
    params = spec["params"]
    pair = _history_team_pair(bundle, config)
    if not pair:
        return _blocked_result(spec, "Two completed team seasons are not cached.", "blocked_missing_ingestion")
    first, second, lookup, common = pair
    before_label = first["season_label"]
    after_label = second["season_label"]
    if params.get("mode") == "improvers":
        rows = []
        for team_id in common:
            before_entry = lookup[first["season"]][team_id]
            after_entry = lookup[second["season"]][team_id]
            before = before_entry.get("ppp_diff")
            after = after_entry.get("ppp_diff")
            if before is None or after is None:
                continue
            before_value, after_value = before * 100, after * 100
            rows.append({
                "label": after_entry.get("short") or before_entry.get("short") or str(team_id),
                "before": before_value,
                "after": after_value,
                "change": after_value - before_value,
            })
        rows.sort(key=lambda row: row["change"], reverse=True)
        rows = rows[:10]
        if not rows:
            return _blocked_result(spec, "No team has comparable PPP differentials in both completed seasons.", "blocked_missing_data")
        highlight = {row["label"] for row in rows[:3]}
        top = rows[0]
        second_row = rows[1] if len(rows) > 1 else top
        return _available_result(spec, _make_result(
            spec,
            headline=f"{top['label']} Makes the Biggest PPP Differential Jump",
            subtitle=f"{top['label']} move {top['change']:+.1f} per 100 from {before_label} to {after_label}; next: {second_row['label']} {second_row['change']:+.1f}.",
            findings=[f"{row['label']}: {row['before']:+.1f} to {row['after']:+.1f} ({row['change']:+.1f})." for row in rows[:3]],
            sample_count=f"{len(rows)} teams",
            sample_rest=f"{before_label} vs {after_label} | completed team seasons",
            units="PPP differential per 100 possessions",
            qualifications=_base_qualifications(spec, config, None, [
                "Team-level implementation; player season history is not used.",
                "Completed seasons only; the active partial season is excluded.",
            ]),
            warnings=[spec.get("status_note") or "Team-level implementation across two completed seasons."],
            chart_data={
                "rows": [
                    {"label": row["label"], "before": row["before"], "after": row["after"], "highlight": row["label"] in highlight}
                    for row in rows
                ],
                "before_label": before_label,
                "after_label": after_label,
                "fmt": "signed1",
                "note": "Completed seasons only.",
            },
            distinctiveness=_effect_score(_z_score([row["change"] for row in rows], top["change"])),
            reliability=_reliability(len(rows), 18, True),
        ))
    share_metrics = [metric for metric in params.get("metrics", []) if metric.endswith("_share")]
    if share_metrics:
        selected = config.get("highlight_team_ids") or []
        if selected:
            try:
                target_id = int(selected[0])
            except (TypeError, ValueError):
                target_id = None
        else:
            target_id = None
        if target_id not in common:
            target_id = max(common, key=lambda team_id: _history_team_share_shift(lookup, first, second, team_id)) if common else None
        if target_id is None:
            return _blocked_result(spec, "No team has comparable positional shares in both completed seasons.", "blocked_missing_data")
        before = lookup[first["season"]][target_id].get("shares") or {}
        after = lookup[second["season"]][target_id].get("shares") or {}
        rows = []
        colors = ["var(--primary)", "var(--highlight)", "var(--text)"]
        short_labels = {"guard_share": "GUARDS", "forward_share": "FORWARDS", "center_share": "CENTERS"}
        for index, metric in enumerate(("guard_share", "forward_share", "center_share")):
            before_value, after_value = before.get(metric), after.get(metric)
            if before_value is None or after_value is None:
                continue
            rows.append({
                "label": metric.replace("_", " ").upper(),
                "short_label": short_labels[metric],
                "before": before_value,
                "after": after_value,
                "color": colors[index % len(colors)],
                "highlight": False,
            })
        if not rows:
            return _blocked_result(spec, "No positional share pair is available for the selected team.", "blocked_missing_data")
        target = lookup[second["season"]][target_id]
        change = sum(abs(row["after"] - row["before"]) for row in rows)
        return _available_result(spec, _make_result(
            spec,
            headline=f"{target.get('short')}: Then and Now",
            subtitle=f"{before_label} to {after_label} | {len(rows)} positional shares | {target.get('short')} identity check.",
            findings=[
                f"{row['label']}: {row['before'] * 100:.1f}% to {row['after'] * 100:.1f}%."
                for row in rows
            ],
            sample_count="1 team",
            sample_rest=f"{before_label} vs {after_label} | completed seasons",
            units="share of positional scoring",
            qualifications=_base_qualifications(spec, config, None, ["Completed seasons only; the active partial season is excluded."]),
            warnings=[],
            chart_data={
                "rows": rows,
                "before_label": before_label,
                "after_label": after_label,
                "fmt": "pct1",
                "label_all": True,
                "note": "Completed seasons only; values are shares of team positional scoring.",
            },
            distinctiveness=_effect_score(change * 100),
            reliability=80,
        ))
    # Focused team: compare the configured metrics before/after for one team.
    target_id = _history_team_target(config, lookup, first, second, common, "ppp_diff")
    if target_id is None:
        return _blocked_result(spec, "No team has comparable metrics in both completed seasons.", "blocked_missing_data")
    target = lookup[second["season"]][target_id]
    rows = []
    for metric in params.get("metrics", []):
        before_entry = lookup[first["season"]][target_id]
        after_entry = lookup[second["season"]][target_id]
        if metric == "ppp_diff_per100":
            before = before_entry.get("ppp_diff")
            after = after_entry.get("ppp_diff")
            before = before * 100 if before is not None else None
            after = after * 100 if after is not None else None
        elif metric == "pace":
            before, after = before_entry.get("pace"), after_entry.get("pace")
        elif metric == "ppp":
            before, after = before_entry.get("ppp"), after_entry.get("ppp")
        else:
            before, after = None, None
        if before is None or after is None:
            continue
        rows.append({"label": metric.replace("_", " ").upper(), "before": before, "after": after})
    if not rows:
        return _blocked_result(spec, "No comparable completed-season metric is available for this team.", "blocked_missing_data")
    changes = [abs(row["after"] - row["before"]) for row in rows]
    return _available_result(spec, _make_result(
        spec,
        headline=f"{target.get('short')}: A Year Apart",
        subtitle=f"{before_label} to {after_label} | {len(rows)} comparable metrics | {target.get('short')} identity check.",
        findings=[f"{row['label']}: {m4_charts.fmt_value(row['before'], 'dec2')} to {m4_charts.fmt_value(row['after'], 'dec2')}." for row in rows],
        sample_count="1 team",
        sample_rest=f"{before_label} vs {after_label} | completed seasons",
        units="season metrics",
        qualifications=_base_qualifications(spec, config, None, ["Completed seasons only; the active partial season is excluded."]),
        warnings=[],
        chart_data={
            "rows": rows,
            "before_label": before_label,
            "after_label": after_label,
            "fmt": "dec2",
            "note": "Completed seasons only.",
        },
        distinctiveness=_effect_score(max(changes)),
        reliability=80,
    ))


def calc_team_history_table(spec: dict, bundle: dict, config: dict) -> dict:
    pair = _history_team_pair(bundle, config)
    if not pair:
        return _blocked_result(spec, "Two completed team seasons are not cached.", "blocked_missing_ingestion")
    first, second, lookup, common = pair
    if not common:
        return _blocked_result(spec, "No team has matching rows in both completed seasons.", "blocked_missing_data")
    metrics = spec["params"].get("metrics", ["pace", "ppp", "ppp_diff_per100"])
    before_label, after_label = first["season_label"], second["season_label"]

    def value(entry: dict, metric: str):
        if metric == "ppp_diff_per100":
            raw = entry.get("ppp_diff")
            return raw * 100 if raw is not None else None
        if metric == "pace":
            return entry.get("pace")
        if metric == "ppp":
            return entry.get("ppp")
        return None

    def change_size(team_id: int) -> float:
        total = 0.0
        for metric in metrics:
            before = value(lookup[first["season"]][team_id], metric)
            after = value(lookup[second["season"]][team_id], metric)
            if before is not None and after is not None:
                total += abs(after - before)
        return total

    selected = config.get("highlight_team_ids") or []
    target_id = None
    if selected:
        try:
            target_id = int(selected[0])
        except (TypeError, ValueError):
            target_id = None
    if target_id not in common:
        target_id = max(common, key=change_size)
    target = lookup[second["season"]][target_id]
    rows = []
    for metric in metrics:
        before = value(lookup[first["season"]][target_id], metric)
        after = value(lookup[second["season"]][target_id], metric)
        if before is None or after is None:
            continue
        label = "POINTS PER POSSESSION DIFFERENTIAL" if metric == "ppp_diff_per100" else metric.replace("_", " ").upper()
        if metric == "ppp_diff_per100":
            before_text, after_text, change_text = f"{before:+.1f}", f"{after:+.1f}", f"{after - before:+.1f}"
        elif metric == "ppp":
            before_text, after_text, change_text = f"{before:.3f}", f"{after:.3f}", f"{after - before:+.3f}"
        elif metric == "pace":
            before_text, after_text, change_text = f"{before:.1f}", f"{after:.1f}", f"{after - before:+.1f}"
        else:
            before_text, after_text, change_text = f"{before:.3f}", f"{after:.3f}", f"{after - before:+.3f}"
        rows.append({"cells": [label, before_text, after_text, change_text], "highlight": abs(after - before) == max(change_size(target_id), 0.0001)})
    if not rows:
        return _blocked_result(spec, "No comparable completed-season metric is available for this team.", "blocked_missing_data")
    return _available_result(spec, _make_result(
        spec,
        headline=f"{target.get('short')}: A Year Apart",
        subtitle=f"{before_label} to {after_label} | {len(rows)} comparable metrics | {target.get('short')} identity check.",
        findings=[f"{row['cells'][0]}: {row['cells'][1]} to {row['cells'][2]} ({row['cells'][3]})." for row in rows],
        sample_count="1 team",
        sample_rest=f"{before_label} vs {after_label} | completed seasons",
        units="season metrics",
        qualifications=_base_qualifications(spec, config, None, ["Completed seasons only; the active partial season is excluded."]),
        warnings=[],
        chart_data={
            "columns": ["METRIC", before_label, after_label, "CHANGE"],
            "rows": rows,
            "note": "Completed team-seasons only.",
        },
        distinctiveness=_effect_score(change_size(target_id)),
        reliability=80,
    ))


def calc_team_history_position_shares(spec: dict, bundle: dict, config: dict) -> dict:
    pair = _history_team_pair(bundle, config)
    if not pair:
        return _blocked_result(spec, "Two completed team seasons are not cached.", "blocked_missing_ingestion")
    first, second, lookup, common = pair
    if not common:
        return _blocked_result(spec, "No team has matching positional shares in both completed seasons.", "blocked_missing_data")
    selected = config.get("highlight_team_ids") or []
    target_id = None
    if selected:
        try:
            target_id = int(selected[0])
        except (TypeError, ValueError):
            target_id = None
    def complete_shares(team_id: int) -> bool:
        before_row = lookup[first["season"]].get(team_id, {}).get("shares") or {}
        after_row = lookup[second["season"]].get(team_id, {}).get("shares") or {}
        keys = ("guard_share", "forward_share", "center_share")
        return all(before_row.get(key) is not None and after_row.get(key) is not None for key in keys)
    eligible = [team_id for team_id in common if complete_shares(team_id)]
    if not eligible:
        return _blocked_result(spec, "Positional shares are incomplete for every team in the two completed seasons.", "blocked_missing_data")
    if target_id not in eligible:
        target_id = max(eligible, key=lambda team_id: _history_team_share_shift(lookup, first, second, team_id))
    before = lookup[first["season"]][target_id].get("shares") or {}
    after = lookup[second["season"]][target_id].get("shares") or {}
    target = lookup[second["season"]][target_id]
    segments = [
        {"key": "guard_share", "label": "Guards", "color": "var(--primary)"},
        {"key": "forward_share", "label": "Forwards", "color": "var(--highlight)"},
        {"key": "center_share", "label": "Centers", "color": "var(--text)"},
    ]
    rows = [
        {"label": first["season_label"], "values": before},
        {"label": second["season_label"], "values": after, "highlight": True},
    ]
    change = _history_team_share_shift(lookup, first, second, target_id)
    return _available_result(spec, _make_result(
        spec,
        headline=f"{target.get('short')}: A New Identity",
        subtitle=f"Positional shares moved by {change * 100:.1f} percentage points in total from {first['season_label']} to {second['season_label']}.",
        findings=[
            f"Guards: {(before.get('guard_share') or 0) * 100:.1f}% to {(after.get('guard_share') or 0) * 100:.1f}%.",
            f"Forwards: {(before.get('forward_share') or 0) * 100:.1f}% to {(after.get('forward_share') or 0) * 100:.1f}%.",
            f"Centers: {(before.get('center_share') or 0) * 100:.1f}% to {(after.get('center_share') or 0) * 100:.1f}%.",
        ],
        sample_count="1 team",
        sample_rest=f"{first['season_label']} vs {second['season_label']} | completed seasons",
        units="share of positional scoring",
        qualifications=_base_qualifications(spec, config, None, ["Completed seasons only; the active partial season is excluded."]),
        warnings=[],
        chart_data={"rows": rows, "segments": segments, "note": "Completed seasons only."},
        distinctiveness=_effect_score(change * 100),
        reliability=80,
    ))


def calc_team_history_ranked(spec: dict, bundle: dict, config: dict) -> dict:
    entries = []
    selected_team_ids = set()
    for value in config.get("highlight_team_ids") or []:
        try:
            selected_team_ids.add(int(value))
        except (TypeError, ValueError):
            continue
    min_games = safe_float(config.get("min_games"), 5) or 5
    for entry in _history_team_rows(bundle):
        if entry.get("ppp_diff") is None or not entry.get("complete"):
            continue
        if (safe_float(entry.get("games")) or 0) < min_games:
            continue
        entries.append({
            "label": f"{entry.get('short') or entry.get('name')} | {entry.get('season_label')}",
            "value": entry["ppp_diff"] * 100,
            "team_id": entry.get("team_id"),
            "highlight": entry.get("team_id") in selected_team_ids,
            "detail": f"{entry.get('wins', 0):.0f}-{entry.get('losses', 0):.0f} | {entry.get('games', 0):.0f} games" if entry.get("wins") is not None and entry.get("losses") is not None else "",
        })
    if not entries:
        return _blocked_result(spec, "No completed team-season PPP differentials are cached.", "blocked_missing_ingestion")
    entries.sort(key=lambda item: item["value"], reverse=True)
    entries = entries[:12]
    for index, entry in enumerate(entries):
        entry["highlight"] = bool(entry.get("highlight")) or index < 3
        if index >= 3:
            entry["detail"] = ""
    values = [item["value"] for item in entries]
    top = entries[0]
    return _available_result(spec, _make_result(
        spec,
        headline=f"{top['label'].split(' | ')[0]} Owns the Best PPP Differential of the Completed Seasons",
        subtitle=f"{top['label']} {top['value']:+.1f} per 100; {len(entries)} completed team-seasons in view.",
        findings=[f"{item['label']}: {item['value']:+.1f} per 100." for item in entries[:3]],
        sample_count=f"{len(entries)} team-seasons",
        sample_rest="completed team seasons only; active partial season excluded",
        units="PPP differential per 100 possessions",
        qualifications=_base_qualifications(spec, config, None, ["Completed team seasons only; no current partial season is ranked."]),
        warnings=[],
        chart_data={"rows": entries, "fmt": "signed1", "diverging": True, "note": "Completed team seasons only."},
        distinctiveness=_effect_score(_z_score(values, top["value"])),
        reliability=90,
    ))


def calc_league_timeline(spec: dict, bundle: dict, config: dict) -> dict:
    seasons = _history_window(bundle, config, default=10, minimum=4)
    if len(seasons) < 4:
        return _blocked_result(spec, "Fewer than four completed seasons are cached.", "blocked_missing_ingestion")
    metrics = spec["params"].get("metrics", ["pace"])
    labels = [season["season_label"] for season in seasons]
    indexed = len(metrics) > 1 or "three_rate" in metrics
    colors = ["var(--primary)", "var(--highlight)", "var(--text)"]
    series = []
    findings = []
    for index, metric in enumerate(metrics):
        if metric == "three_rate":
            values = [season.get("three_rate") for season in seasons]
        else:
            values = [season.get(f"avg_{metric}") for season in seasons]
        if any(value is None for value in values):
            continue
        if metric == "three_rate":
            label = "League 3PA rate index" if indexed else "League 3PA rate"
        elif metric == "ppp":
            label = "League PPP index" if indexed else "League PPP"
        else:
            label = f"League {metric.upper()} index" if indexed else f"League {metric.upper()}"
        if indexed:
            base = values[0] or 1
            points = [round(value / base * 100, 2) for value in values]
        else:
            points = values
        series.append({
            "label": label,
            "color": colors[index % len(colors)],
            "points": points,
            "highlight": True,
        })
        if metric == "three_rate":
            findings.append(f"League three-point attempt rate: {values[0]:.1%} to {values[-1]:.1%} of field-goal attempts.")
        elif metric == "ppp":
            findings.append(f"League points per possession: {values[0]:.3f} to {values[-1]:.3f}.")
        else:
            findings.append(f"League average pace: {values[0]:.1f} to {values[-1]:.1f}.")
    if not series:
        return _blocked_result(spec, "No configured league metric is available for the completed seasons.", "blocked_missing_data")
    fmt = "dec1" if indexed else "dec3"
    y_label = f"INDEX | {labels[0]} = 100" if indexed else "LEAGUE POINTS PER POSSESSION"
    note = (
        f"Completed seasons only; indexed to {labels[0]} = 100."
        if indexed else "Completed seasons only; active partial season excluded."
    )
    changes = [abs(item["points"][-1] - item["points"][0]) for item in series if len(item["points"]) > 1]
    headline = "How the Game Changed: Pace, Efficiency and the Three" if indexed else "Is Scoring Getting Easier? A Completed-Season View"
    return _available_result(spec, _make_result(
        spec,
        headline=headline,
        subtitle=f"{labels[0]} to {labels[-1]} | {len(seasons)} completed seasons | {'indexed to ' + labels[0] + ' = 100' if indexed else 'league points per possession'}.",
        findings=findings,
        sample_count=f"{len(seasons)} seasons",
        sample_rest=f"{labels[0]} to {labels[-1]} | completed seasons",
        units="indexed league pace, points per possession and three-point rate" if indexed else "league points per possession",
        qualifications=_base_qualifications(spec, config, None, ["Completed seasons only; the active partial season is excluded."]),
        warnings=[],
        chart_data={
            "band": {"left": labels[0], "middle": "COMPLETED SEASONS", "right": labels[-1]},
            "legend": indexed,
            "x_labels": labels,
            "x_label_step": 2,
            "series": series,
            "x_label": "COMPLETED SEASON",
            "y_label": y_label,
            "fmt": fmt,
            "note": note,
        },
        distinctiveness=_effect_score(max(changes) * (1 if indexed else 40)),
        reliability=95,
    ))


# ---------------------------------------------------------------------------
# Player calculators
# ---------------------------------------------------------------------------

def calc_player_scatter(spec: dict, bundle: dict, config: dict) -> dict:
    params = spec["params"]
    matchup_scope = params.get("scope") == "matchup" or spec.get("series") == "sunday"
    game, home, away = _fixture(bundle, config) if matchup_scope else (None, None, None)
    team_ids = {home["id"], away["id"]} if home and away else None
    attempt_key = "field_goals_three_attempted" if params.get("x") == "three_attempts" else "shot_attempts"
    players = _filter_players(bundle, config, team_ids=team_ids, position=params.get("position"),
                              attempt_key=attempt_key)
    x_key, y_key = params["x"], params["y"]
    rows = []
    for player in players:
        x, y = _player_metric(player, x_key), _player_metric(player, y_key)
        if x is None or y is None:
            continue
        rows.append({"player": player, "x": x, "y": y})
    if not rows:
        return _blocked_result(spec, "No player meets the filters for both metrics.", "blocked_missing_data")
    highlight = _highlight_players(bundle, config, [row["player"] for row in rows], 2, y_key)
    highlight_ids = {player["id"] for player in highlight}
    ordered = sorted(rows, key=lambda row: row["y"], reverse=True)
    top = ordered[0]
    second = ordered[1] if len(ordered) > 1 else top
    labels = {
        row["player"]["id"]: f"{row['player']['last']} {m4_charts.fmt_value(row['y'], _player_fmt(y_key))}"
        for row in rows if row["player"]["id"] in highlight_ids
    }
    if not labels:
        for row in ordered[:2]:
            labels[row["player"]["id"]] = f"{row['player']['last']} {m4_charts.fmt_value(row['y'], _player_fmt(y_key))}"
    mode = params.get("mode")
    if mode == "high_usage":
        high = [row for row in rows if row["x"] >= 30]
        ts_leader = max(high, key=lambda row: row["y"]) if high else top
        load_leader = max(rows, key=lambda row: row["x"])
        highlight_ids = {ts_leader["player"]["id"], load_leader["player"]["id"]}
        labels = {
            ts_leader["player"]["id"]: f"{ts_leader['player']['last']} {ts_leader['y']*100:.1f}% TS",
            load_leader["player"]["id"]: f"{load_leader['player']['last']} {load_leader['x']:.1f}% usage",
        }
        headline = f"{ts_leader['player']['last']} Leads High-Usage True Shooting"
        subtitle = (
            f"Highest true shooting among {len(high)} players at 30%+ usage. "
            f"{load_leader['player']['last']} carries the heaviest load: {load_leader['x']:.1f}% usage."
        )
        findings = [
            f"{ts_leader['player']['last']} {ts_leader['y']*100:.1f}% TS at {ts_leader['x']:.1f}% usage.",
            f"{load_leader['player']['last']} carries the heaviest load at {load_leader['x']:.1f}% usage.",
            f"{len(high)} players reach 30%+ usage in the current pool.",
        ]
    elif mode == "volume":
        leaders = sorted(rows, key=lambda row: row["x"], reverse=True)[:3]
        highlight_ids = {row["player"]["id"] for row in leaders}
        labels = {row["player"]["id"]: f"{row['player']['last']} {row['x']:.1f} PPG" for row in leaders}
        headline = f"{leaders[0]['player']['last']} Leads Scoring Volume at {leaders[0]['x']:.1f} PPG"
        subtitle = f"Top three scorers highlighted; true shooting is the vertical axis. {leaders[0]['player']['last']} {leaders[0]['x']:.1f} PPG."
        findings = [f"{row['player']['last']}: {row['x']:.1f} PPG, {row['y']*100:.1f}% TS." for row in leaders]
    elif mode == "careful_usage":
        high = [row for row in rows if row["x"] >= 25]
        careful = min(high, key=lambda row: row["y"]) if high else min(rows, key=lambda row: row["y"])
        load = max(rows, key=lambda row: row["x"])
        highlight_ids = {careful["player"]["id"], load["player"]["id"]}
        labels = {
            careful["player"]["id"]: f"{careful['player']['last']} {careful['y']*100:.1f}% TOV",
            load["player"]["id"]: f"{load['player']['last']} {load['x']:.1f}% usage",
        }
        headline = f"{careful['player']['last']} Handles High Usage With the Fewest Turnovers"
        subtitle = (
            f"{careful['player']['last']} {careful['x']:.1f}% usage and {careful['y']*100:.1f}% turnover rate. "
            f"{load['player']['last']} carries the heaviest usage at {load['x']:.1f}%."
        )
        findings = [
            f"{careful['player']['last']}: {careful['x']:.1f}% usage, {careful['y']*100:.1f}% TOV.",
            f"{load['player']['last']}: {load['x']:.1f}% usage.",
            f"{len(high)} players reach 25%+ usage in this pool.",
        ]
    elif mode == "snipers":
        accuracy = max(rows, key=lambda row: row["y"])
        volume = max(rows, key=lambda row: row["x"])
        highlight_ids = {accuracy["player"]["id"], volume["player"]["id"]}
        labels = {
            accuracy["player"]["id"]: f"{accuracy['player']['last']} {accuracy['y']:.1f}%",
            volume["player"]["id"]: f"{volume['player']['last']} {volume['x']:.0f} 3PA",
        }
        headline = f"{accuracy['player']['last']} Leads Accuracy; {volume['player']['last']} Brings the Volume"
        subtitle = (
            f"{accuracy['player']['last']} {accuracy['y']:.1f}% on {accuracy['x']:.0f} 3PA. "
            f"{volume['player']['last']} has the most attempts: {volume['x']:.0f} at {volume['y']:.1f}%."
        )
        findings = [
            f"{accuracy['player']['last']}: {accuracy['y']:.1f}% on {accuracy['x']:.0f} 3PA.",
            f"{volume['player']['last']}: {volume['x']:.0f} 3PA at {volume['y']:.1f}%.",
            f"{len(rows)} players clear the attempt floor.",
        ]
    elif mode == "floor_generals":
        top_assists = max(rows, key=lambda row: row["x"])
        high_assists = [row for row in rows if row["x"] >= 3]
        clean = min(high_assists, key=lambda row: row["y"]) if high_assists else min(rows, key=lambda row: row["y"])
        highlight_ids = {top_assists["player"]["id"], clean["player"]["id"]}
        labels = {
            top_assists["player"]["id"]: f"{top_assists['player']['last']} {top_assists['x']:.1f} AST",
            clean["player"]["id"]: f"{clean['player']['last']} {clean['y']:.2f} TOV",
        }
        headline = f"{clean['player']['last']} Runs the Cleanest Offense at {clean['x']:.1f} Assists"
        subtitle = (
            f"{clean['player']['last']} {clean['x']:.1f} AST and {clean['y']:.2f} TOV per game. "
            f"{top_assists['player']['last']} leads the pool with {top_assists['x']:.1f} assists."
        )
        findings = [
            f"{clean['player']['last']}: {clean['x']:.1f} AST, {clean['y']:.2f} TOV.",
            f"{top_assists['player']['last']}: {top_assists['x']:.1f} AST.",
            f"{len(rows)} players qualify for the assist comparison.",
        ]
    points = [
        {
            "label": labels.get(row["player"]["id"]),
            "x": row["x"],
            "y": row["y"],
            "highlight": row["player"]["id"] in highlight_ids,
        }
        for row in rows
    ]
    if mode:
        pass
    elif game and home and away:
        headline = f"{home['short']} vs {away['short']}: {_title_label(params['y_label'])} Check"
        subtitle = f"{len(rows)} players from the two confirmed opponents; top: {top['player']['last']} {m4_charts.fmt_value(top['y'], _player_fmt(y_key))}."
        findings = [
            f"{row['player']['last']} ({row['player']['team_short']}): {m4_charts.fmt_value(row['y'], _player_fmt(y_key))} "
            f"{params['y_label'].lower()}, {m4_charts.fmt_value(row['x'], _player_fmt(x_key))} {params['x_label'].lower()}."
            for row in ordered[:3]
        ]
    else:
        headline = f"{top['player']['last']} Leads the {_title_label(params['y_label'])} Board"
        subtitle = (
            f"{top['player']['last']} {m4_charts.fmt_value(top['y'], _player_fmt(y_key))} vs "
            f"{second['player']['last']} {m4_charts.fmt_value(second['y'], _player_fmt(y_key))}. "
            f"{len(rows)} qualified players in the pool."
        )
        findings = [
            f"{row['player']['last']} ({row['player']['team_short']}): {m4_charts.fmt_value(row['y'], _player_fmt(y_key))} "
            f"{params['y_label'].lower()}, {m4_charts.fmt_value(row['x'], _player_fmt(x_key))} {params['x_label'].lower()}."
            for row in ordered[:3]
        ]
    z = _z_score([row["y"] for row in rows], top["y"])
    warnings = []
    if len(rows) < 10:
        warnings.append("Fewer than ten players meet the current filters.")
    return _available_result(spec, _make_result(
        spec,
        headline=headline,
        subtitle=subtitle,
        findings=findings,
        sample_count=f"{len(rows)} players",
        sample_rest=f"min {config.get('min_minutes', 0)} MPG · {bundle['source']['season_label']}",
        units=f"{params['y_label'].lower()} vs {params['x_label'].lower()}",
        qualifications=_base_qualifications(spec, config, game),
        warnings=warnings,
        chart_data={
            "points": points,
            "x_label": params["x_label"],
            "y_label": params["y_label"],
            "x_fmt": _player_fmt(x_key),
            "y_fmt": _player_fmt(y_key),
            "note": params.get("note", ""),
        },
        distinctiveness=_effect_score(z),
        reliability=_reliability(len(rows), 190, False, 95),
        game=game,
    ))


def calc_player_ranked(spec: dict, bundle: dict, config: dict) -> dict:
    params = spec["params"]
    metric = params["metric"]
    if metric in ("team_scoring_share", "team_assist_share"):
        return _blocked_result(
            spec,
            "Share in games played requires exact player participation and team totals in those games. "
            "Those game logs exist upstream but are not ingested; the Studio does not multiply per-game averages "
            "by estimated games played.",
            "blocked_missing_ingestion",
        )
    players = _filter_players(bundle, config, position=params.get("position"), attempt_key="shot_attempts")
    rows = []
    for player in players:
        value = _player_metric(player, metric)
        if value is not None:
            rows.append({"player": player, "value": value})
    if not rows:
        return _blocked_result(spec, f"No qualifying player has a valid {params['label'].lower()} value.", "blocked_missing_data")
    direction = params.get("direction", "desc")
    rows.sort(key=lambda row: row["value"], reverse=direction == "desc")
    top_n = min(10, int(params.get("top_n", 12)))
    rows = rows[:top_n]
    highlight_ids = {row["player"]["id"] for row in rows[:3]}
    fmt = params.get("fmt") or _player_fmt(metric)
    top = rows[0]
    second = rows[1] if len(rows) > 1 else top
    headline = f"{top['player']['last']} Leads {_title_label(params['label'])}"
    subtitle = (
        f"{top['player']['last']} ({top['player']['team_short']}) {m4_charts.fmt_value(top['value'], fmt)}; "
        f"{second['player']['last']} {m4_charts.fmt_value(second['value'], fmt)}."
    )
    findings = [
        f"{row['player']['last']} ({row['player']['team_short']}): {m4_charts.fmt_value(row['value'], fmt)}."
        for row in rows[:3]
    ]
    z = _z_score([row["value"] for row in rows], top["value"])
    warnings = []
    if spec["data_status"] == "partial":
        warnings.append(spec.get("status_note") or "Partial derived data.")
    return _available_result(spec, _make_result(
        spec,
        headline=headline,
        subtitle=subtitle,
        findings=findings,
        sample_count=f"{len(rows)} players",
        sample_rest=f"min {config.get('min_minutes', 0)} MPG · {bundle['source']['season_label']}",
        units=params["label"].lower(),
        qualifications=_base_qualifications(spec, config, None),
        warnings=warnings,
        chart_data={
            "rows": [
                {"label": row["player"]["last"], "value": row["value"],
                 "detail": row["player"]["team_short"], "highlight": row["player"]["id"] in highlight_ids}
                for row in rows
            ],
            "fmt": fmt,
            "diverging": any(row["value"] < 0 for row in rows),
            "note": spec.get("status_note", ""),
        },
        distinctiveness=_effect_score(z),
        reliability=_reliability(len(rows), 50, spec["data_status"] == "partial"),
    ))


def calc_player_vs_team_ts(spec: dict, bundle: dict, config: dict) -> dict:
    players = _filter_players(bundle, config, attempt_key="shot_attempts")
    teams = _team_map(bundle)
    rows = []
    for player in players:
        team = teams.get(player.get("team_id"))
        team_ts = ((team or {}).get("aggregate") or {}).get("ts_pct")
        player_ts = _player_metric(player, "ts_pct")
        if player_ts is not None and team_ts is not None:
            rows.append({"player": player, "team": team, "player_ts": player_ts, "team_ts": team_ts})
    if not rows:
        return _blocked_result(spec, "No player and team true-shooting pair is available.", "blocked_missing_data")
    highlight = _highlight_players(bundle, config, [row["player"] for row in rows], 2, "ts_pct")
    highlight_ids = {player["id"] for player in highlight}
    ordered = sorted(rows, key=lambda row: row["player_ts"] - row["team_ts"], reverse=True)
    top = ordered[0]
    labels = {row["player"]["id"]: f"{row['player']['last']} {row['player_ts']*100:.1f}%" for row in rows if row["player"]["id"] in highlight_ids}
    return _available_result(spec, _make_result(
        spec,
        headline=f"{top['player']['last']} Outshoots Their Team Context",
        subtitle=f"{top['player']['last']} {top['player_ts']*100:.1f}% TS vs {top['team']['short']} {top['team_ts']*100:.1f}% team TS.",
        findings=[f"{row['player']['last']}: {row['player_ts']*100:.1f}% player / {row['team_ts']*100:.1f}% team." for row in ordered[:3]],
        sample_count=f"{len(rows)} players",
        sample_rest=f"min {config.get('min_minutes', 0)} MPG · {bundle['source']['season_label']}",
        units="true shooting % (player versus team)",
        qualifications=_base_qualifications(spec, config, None),
        warnings=[],
        chart_data={
            "points": [
                {"label": labels.get(row["player"]["id"]), "x": row["player_ts"] * 100, "y": row["team_ts"] * 100,
                 "highlight": row["player"]["id"] in highlight_ids}
                for row in rows
            ],
            "x_label": "PLAYER TRUE SHOOTING %",
            "y_label": "TEAM TRUE SHOOTING %",
            "x_fmt": "raw1",
            "y_fmt": "raw1",
            "diagonal": True,
            "note": "Above the diagonal: player TS above team TS.",
        },
        distinctiveness=_effect_score(_z_score([row["player_ts"] - row["team_ts"] for row in rows], top["player_ts"] - top["team_ts"])),
        reliability=_reliability(len(rows), 100),
    ))


def calc_player_shot_table(spec: dict, bundle: dict, config: dict) -> dict:
    params = spec["params"]
    players = _filter_players(bundle, config, attempt_key="shot_attempts")
    rows = []
    for player in players:
        two = _player_metric(player, "two_pct")
        three = _player_metric(player, "three_pct")
        ft = _player_metric(player, "free_throw_pct")
        attempts = _player_metric(player, "shot_attempts")
        if two is None or three is None or ft is None or not attempts:
            continue
        rows.append({"player": player, "two": two, "three": three, "ft": ft, "attempts": attempts})
    if not rows:
        return _blocked_result(spec, "No player has complete 2P/3P/FT splits.", "blocked_missing_data")
    rows.sort(key=lambda row: (row["two"] + row["three"] + row["ft"]), reverse=True)
    rows = rows[: int(params.get("top_n", 8))]
    return _available_result(spec, _make_result(
        spec,
        headline=f"{rows[0]['player']['last']} Leads the Complete Scoring Profile",
        subtitle=f"2P / 3P / FT splits with a {config.get('min_attempts', 0)} shot-attempt floor.",
        findings=[f"{row['player']['last']}: {row['two']:.1f}% / {row['three']:.1f}% / {row['ft']:.1f}%." for row in rows[:3]],
        sample_count=f"{len(rows)} players",
        sample_rest=f"min {config.get('min_attempts', 0)} attempts · {bundle['source']['season_label']}",
        units="2P%, 3P%, FT%",
        qualifications=_base_qualifications(spec, config, None),
        warnings=[],
        chart_data={
            "columns": ["PLAYER", "2P%", "3P%", "FT%", "ATTEMPTS"],
            "rows": [
                {"cells": [row["player"]["last"], f"{row['two']:.1f}", f"{row['three']:.1f}", f"{row['ft']:.1f}", f"{row['attempts']:.0f}"],
                 "highlight": index < 3}
                for index, row in enumerate(rows)
            ],
            "note": "",
        },
        distinctiveness=_effect_score((rows[0]["two"] + rows[0]["three"] + rows[0]["ft"] - mean([row["two"] + row["three"] + row["ft"] for row in rows])) / 10),
        reliability=_reliability(len(rows), 40),
    ))


def calc_player_50_40_90(spec: dict, bundle: dict, config: dict) -> dict:
    params = spec["params"]
    players = _filter_players(bundle, config)
    rows = []
    for player in players:
        stats = player["stats"]
        two_att = safe_float(stats.get("field_goals_two_attempted"), 0) or 0
        three_att = safe_float(stats.get("field_goals_three_attempted"), 0) or 0
        ft_att = safe_float(stats.get("free_throws_attempted"), 0) or 0
        if two_att < params.get("min_2pa", 0) or three_att < params.get("min_3pa", 0) or ft_att < params.get("min_fta", 0):
            continue
        fg = safe_float(stats.get("fg_pct"))
        three = safe_float(stats.get("field_goals_three_percent"))
        ft = safe_float(stats.get("free_throws_percent"))
        if fg is None or three is None or ft is None:
            continue
        if fg >= params.get("fg_min", 50) and three >= params.get("three_min", 40) and ft >= params.get("ft_min", 90):
            rows.append({"player": player, "fg": fg, "three": three, "ft": ft})
    if not rows:
        return _available_result(spec, _make_result(
            spec,
            headline="No Qualified Player Hits 50 / 40 / 90",
            subtitle=f"No player clears 50% FG, 40% 3P and 90% FT with the {config.get('min_minutes', 0)} MPG and attempt floors.",
            findings=["The threshold table is empty for this snapshot; the qualification floors are shown."],
            sample_count="0 players",
            sample_rest=f"min {config.get('min_minutes', 0)} MPG · {bundle['source']['season_label']}",
            units="FG%, 3P%, FT%",
            qualifications=_base_qualifications(spec, config, None),
            warnings=["No player clears all three thresholds under the current floors."],
            chart_data={"columns": ["PLAYER", "FG%", "3P%", "FT%"], "rows": [], "note": ""},
            distinctiveness=20,
            reliability=40,
        ))
    rows.sort(key=lambda row: (row["three"] + row["ft"] + row["fg"]), reverse=True)
    return _available_result(spec, _make_result(
        spec,
        headline=f"{rows[0]['player']['last']} Head the 50 / 40 / 90 Shortlist",
        subtitle=f"{len(rows)} qualified players clear 50% FG, 40% 3P and 90% FT under the attempt floors.",
        findings=[f"{row['player']['last']}: {row['fg']:.1f}% / {row['three']:.1f}% / {row['ft']:.1f}%." for row in rows[:3]],
        sample_count=f"{len(rows)} players",
        sample_rest=f"min {config.get('min_minutes', 0)} MPG · thresholds 50/40/90 · {bundle['source']['season_label']}",
        units="FG%, 3P%, FT%",
        qualifications=_base_qualifications(spec, config, None),
        warnings=[],
        chart_data={
            "columns": ["PLAYER", "FG%", "3P%", "FT%"],
            "rows": [{"cells": [row["player"]["last"], f"{row['fg']:.1f}", f"{row['three']:.1f}", f"{row['ft']:.1f}"], "highlight": index < 3} for index, row in enumerate(rows[:12])],
            "note": "",
        },
        distinctiveness=80,
        reliability=_reliability(len(rows), 10),
    ))


def _history_player_groups(bundle: dict) -> dict[int, list[dict]]:
    groups: dict[int, list[dict]] = {}
    for row in _history_player_rows(bundle):
        if row.get("player_id") is None or not row.get("season"):
            continue
        groups.setdefault(int(row["player_id"]), []).append(row)
    for rows in groups.values():
        rows.sort(key=lambda row: row.get("season") or "")
    return groups


def _current_players_by_api(bundle: dict) -> dict[int, dict]:
    return {
        int(player["player_id"]): player
        for player in bundle.get("players") or []
        if player.get("player_id") is not None
    }


def _target_history_player(bundle: dict, config: dict) -> tuple[dict | None, list[dict], int | None]:
    groups = _history_player_groups(bundle)
    current_by_api = _current_players_by_api(bundle)
    selected = config.get("highlight_player_ids") or []
    if selected:
        try:
            current_id = int(selected[0])
        except (TypeError, ValueError):
            current_id = None
        current = next(
            (player for player in bundle.get("players") or [] if player.get("id") == current_id),
            None,
        )
        api_id = current.get("player_id") if current else None
        if api_id is None:
            return None, [], None
        return current, groups.get(int(api_id), []), int(api_id)
    candidates = []
    for api_id, rows in groups.items():
        if len(rows) < 2:
            continue
        current = current_by_api.get(api_id)
        score = safe_float(((current or {}).get("stats") or {}).get("score"), 0) or 0
        candidates.append((1 if current else 0, len(rows), score, api_id, current, rows))
    if not candidates:
        return None, [], None
    candidates.sort(key=lambda item: (item[0], item[1], item[2]), reverse=True)
    _, _, _, api_id, current, rows = candidates[0]
    return current, rows, api_id


def _history_player_name(current: dict | None, rows: list[dict]) -> str:
    if current:
        return current.get("name") or current.get("last") or "Player"
    if rows:
        return rows[-1].get("name") or rows[-1].get("last") or "Player"
    return "Player"


def _history_player_series(rows: list[dict], key: str, *, min_games: float = 5, scale: float = 1.0, min_attempts: float = 0, min_minutes: float = 0) -> list[dict]:
    # A player can appear on two source team-season rows in the same season
    # (mid-season transfer/return). Combine those rows weighted by games played
    # instead of emitting duplicate season points or picking an arbitrary team.
    grouped: dict[str, dict] = {}
    for row in rows:
        season = row.get("season")
        if not season:
            continue
        games = safe_float(row.get("games"))
        if games is None or games <= 0:
            continue
        value = safe_float(row.get(key))
        if value is None:
            continue
        bucket = grouped.setdefault(season, {
            "season": season,
            "season_label": row.get("season_label"),
            "games": 0.0,
            "minutes_weighted": 0.0,
            "attempts": 0.0,
            "value_weighted": 0.0,
            "rows": [],
        })
        bucket["games"] += games
        bucket["minutes_weighted"] += (safe_float(row.get("minutes"), 0) or 0) * games
        bucket["attempts"] += safe_float(row.get("shot_attempts"), 0) or 0
        bucket["value_weighted"] += value * scale * games
        bucket["rows"].append(row)
    out = []
    for season in sorted(grouped):
        bucket = grouped[season]
        games = bucket["games"]
        if games < min_games:
            continue
        if min_attempts and bucket["attempts"] < min_attempts:
            continue
        minutes = bucket["minutes_weighted"] / games if games else None
        if min_minutes and (minutes is None or minutes < min_minutes):
            continue
        out.append({
            "season": bucket["season"],
            "season_label": bucket["season_label"],
            "value": bucket["value_weighted"] / games if games else None,
            "games": games,
            "minutes": minutes,
            "row": bucket["rows"][0],
            "teams": sorted({str(row.get("team_short") or row.get("team") or "") for row in bucket["rows"]}),
        })
    return out


def _history_line_result(
    spec: dict,
    bundle: dict,
    config: dict,
    *,
    key: str,
    label: str,
    fmt: str,
    y_label: str,
    headline_text: str,
    note: str,
    size_scale: float = 1.0,
    min_games: float = 5,
    min_attempts: float = 0,
    extra_findings: list[str] | None = None,
    extra_series: list[dict] | None = None,
    units: str | None = None,
    legend: bool = False,
) -> dict:
    current, rows, _ = _target_history_player(bundle, config)
    name = _history_player_name(current, rows)
    if not rows:
        return _blocked_result(
            spec,
            f"No completed historical seasons are cached for {name}. The upstream player-season list exists; this selection has no ingested history.",
            "blocked_missing_ingestion",
        )
    min_minutes = safe_float(config.get("min_minutes"), 0) or 0
    effective_min_games = min_games if bool(config.get("qualified_only", True)) else 1
    series = _history_player_series(rows, key, min_games=effective_min_games, scale=size_scale, min_attempts=min_attempts, min_minutes=min_minutes)
    if len(series) < 2:
        return _blocked_result(
            spec,
            f"Fewer than two completed seasons with a valid {label.lower()} value are cached for {name}.",
            "blocked_missing_ingestion",
        )
    labels = [item["season_label"] for item in series]
    points = [item["value"] for item in series]
    values = [point for point in points if point is not None]
    first, last = values[0], values[-1]
    peak = max(values)
    trough = min(values)
    findings = [
        f"{labels[0]}: {m4_charts.fmt_value(first, fmt)} {label.lower()}.",
        f"{labels[-1]}: {m4_charts.fmt_value(last, fmt)} {label.lower()}.",
        f"Peak: {m4_charts.fmt_value(peak, fmt)}; low: {m4_charts.fmt_value(trough, fmt)} across {len(series)} completed seasons.",
    ] + (extra_findings or [])
    mean_value = mean(values) if values else None
    chart_series = [{
        "label": f"{name} | {label}",
        "color": "var(--primary)",
        "points": points,
        "highlight": True,
    }]
    for extra in extra_series or []:
        extra_key = extra.get("key")
        extra_label = extra.get("label") or str(extra_key)
        extra_scale = float(extra.get("scale", 1.0) or 1.0)
        if not extra_key:
            continue
        extra_values = {
            item["season_label"]: item["value"]
            for item in _history_player_series(
                rows, extra_key, min_games=effective_min_games, scale=extra_scale,
                min_attempts=min_attempts, min_minutes=min_minutes,
            )
        }
        extra_points = [extra_values.get(season_label) for season_label in labels]
        if any(point is not None for point in extra_points):
            chart_series.append({
                "label": f"{name} | {extra_label}",
                "color": extra.get("color", "var(--highlight)"),
                "points": extra_points,
                "highlight": True,
            })
    trajectory_labels = [label.lower()] + [
        str(extra.get("label") or "").lower()
        for extra in (extra_series or [])
        if extra.get("label")
    ]
    trajectory = " and ".join(trajectory_labels)
    return _available_result(spec, _make_result(
        spec,
        headline=f"{name}: {headline_text}",
        subtitle=f"{labels[0]} to {labels[-1]} | {len(series)} completed seasons | {trajectory} trajectory.",
        findings=findings,
        sample_count=f"{len(series)} seasons",
        sample_rest=f"{labels[0]} to {labels[-1]} | completed seasons",
        units=units or label.lower(),
        qualifications=_base_qualifications(spec, config, None, [
            "Completed seasons only; the active partial season is excluded.",
        ]),
        warnings=["Small career sample; treat the shape cautiously."] if len(series) < 3 else [],
        chart_data={
            "x_labels": labels,
            "series": chart_series,
            "legend": bool(legend or extra_series),
            "references": [{"value": mean_value, "label": "Career average", "color": "var(--muted)"}] if mean_value is not None and not extra_series else [],
            "x_label": "COMPLETED SEASON",
            "x_label_step": 2 if len(labels) > 8 else 1,
            "y_label": y_label,
            "fmt": fmt,
            "note": note,
        },
        distinctiveness=_effect_score(abs(last - first) * (10 if size_scale < 10 else 2)),
        reliability=_reliability(len(series), 6, False, 90),
    ))


def calc_player_career_ast(spec: dict, bundle: dict, config: dict) -> dict:
    current, rows, _ = _target_history_player(bundle, config)
    latest = rows[-1] if rows else {}
    extra = []
    if latest.get("assists") is not None:
        extra.append(f"{latest.get('season_label')}: {latest.get('assists'):.1f} assists per game.")
    return _history_line_result(
        spec, bundle, config,
        key="ast_pct", label="Assist %", fmt="dec1", y_label="ASSIST %",
        headline_text="A Playmaking Arc",
        note="Completed seasons only; historical assist percentage from the public player-season analytics. The active season's assist-rate field is zero in the source and is excluded.",
        extra_findings=extra,
    )


def calc_player_career_minutes(spec: dict, bundle: dict, config: dict) -> dict:
    _, rows, _ = _target_history_player(bundle, config)
    latest = rows[-1] if rows else {}
    extra = []
    if latest.get("score") is not None:
        extra.append(f"{latest.get('season_label')}: {latest.get('score'):.1f} points per game, {latest.get('usage_pct') or 0:.1f}% usage.")
    return _history_line_result(
        spec, bundle, config,
        key="minutes", label="Minutes per game", fmt="dec1", y_label="MINUTES AND POINTS PER GAME",
        headline_text="Minutes and Scoring Through the Years",
        note="Completed seasons only; minutes and points per game share the per-game axis, not an estimate of games missed.",
        extra_findings=extra,
        extra_series=[{"key": "score", "label": "Points per game", "color": "var(--highlight)", "scale": 1.0}],
        units="minutes per game and points per game",
        legend=True,
    )


def calc_player_career_ts(spec: dict, bundle: dict, config: dict) -> dict:
    _, rows, _ = _target_history_player(bundle, config)
    latest = rows[-1] if rows else {}
    extra = []
    if latest.get("usage_pct") is not None:
        extra.append(f"{latest.get('season_label')}: {latest.get('usage_pct'):.1f}% usage.")
    return _history_line_result(
        spec, bundle, config,
        key="ts_pct", label="True shooting %", fmt="dec1", y_label="TRUE SHOOTING %",
        headline_text="True Shooting Through the Years",
        note="Completed seasons only; true-shooting progression. The current partial season is excluded.",
        size_scale=100.0,
        extra_findings=extra,
    )


def calc_player_career_scoring(spec: dict, bundle: dict, config: dict) -> dict:
    _, rows, _ = _target_history_player(bundle, config)
    latest = rows[-1] if rows else {}
    extra = []
    if latest.get("ts_pct") is not None:
        extra.append(f"{latest.get('season_label')}: {latest.get('ts_pct') * 100:.1f}% true shooting, {latest.get('usage_pct') or 0:.1f}% usage.")
    return _history_line_result(
        spec, bundle, config,
        key="score", label="Points per game", fmt="dec1", y_label="POINTS PER GAME",
        headline_text="A Ten-Season Scoring Arc",
        note="Completed seasons only; per-game scoring arc. No career points total is inferred from a rounded average.",
        extra_findings=extra,
    )


def _profile_payload(peak: dict, all_rows: list[dict], label: str = "") -> dict:
    season_rows = [
        row for row in all_rows
        if row.get("season") == peak.get("season") and (safe_float(row.get("games")) or 0) >= 5
    ]

    def percentile(key: str) -> float:
        values = [safe_float(row.get(key)) for row in season_rows if safe_float(row.get(key)) is not None]
        return _pct_rank(values, safe_float(peak.get(key)))

    stats = []
    for stat_label, key, fmt in (
        ("POINTS PER GAME", "score", "dec1"),
        ("TRUE SHOOTING %", "ts_pct", "pct1"),
        ("USAGE %", "usage_pct", "raw1"),
        ("MINUTES PER GAME", "minutes", "dec1"),
    ):
        value = safe_float(peak.get(key))
        if value is None:
            continue
        stats.append({
            "label": stat_label,
            "value": m4_charts.fmt_value(value, fmt),
            "percentile": percentile(key),
        })
    return {
        "mark": peak.get("mark"),
        "name": peak.get("name"),
        "subtitle": f"{peak.get('season_label')} | {peak.get('team_short')}",
        "stats": stats,
        "label": label,
    }


def calc_player_peak_profile(spec: dict, bundle: dict, config: dict) -> dict:
    current, rows, api_id = _target_history_player(bundle, config)
    name = _history_player_name(current, rows)
    min_minutes = safe_float(config.get("min_minutes"), 0) or 0
    min_games = 5 if bool(config.get("qualified_only", True)) else 1
    qualified = [
        row for row in rows
        if (safe_float(row.get("games")) or 0) >= min_games
        and safe_float(row.get("score")) is not None
        and (not min_minutes or (safe_float(row.get("minutes")) or 0) >= min_minutes)
    ]
    if not qualified:
        return _blocked_result(
            spec,
            f"No completed season with at least five games is cached for {name}.",
            "blocked_missing_ingestion",
        )
    target_peak = max(qualified, key=lambda row: safe_float(row.get("score")) or 0)
    target_vector = [
        safe_float(target_peak.get("ts_pct")),
        safe_float(target_peak.get("usage_pct")),
        safe_float(target_peak.get("score")),
        safe_float(target_peak.get("assists")),
        safe_float(target_peak.get("minutes")),
    ]
    if any(value is None for value in target_vector):
        return _blocked_result(spec, "The target peak season has incomplete comparison metrics.", "blocked_missing_data")

    candidates = []
    for player_api, player_rows in _history_player_groups(bundle).items():
        if player_api == api_id:
            continue
        valid = [
            row for row in player_rows
            if (safe_float(row.get("games")) or 0) >= 5
            and all(safe_float(row.get(key)) is not None for key in ("ts_pct", "usage_pct", "score", "assists", "minutes"))
        ]
        if not valid:
            continue
        peak = max(valid, key=lambda row: safe_float(row.get("score")) or 0)
        vector = [
            safe_float(peak.get("ts_pct")),
            safe_float(peak.get("usage_pct")),
            safe_float(peak.get("score")),
            safe_float(peak.get("assists")),
            safe_float(peak.get("minutes")),
        ]
        candidates.append((peak, vector))
    if not candidates:
        return _blocked_result(spec, "No comparison peak seasons are cached.", "blocked_missing_ingestion")
    spreads = []
    for index in range(len(target_vector)):
        column = [vector[index] for _, vector in candidates if vector[index] is not None]
        spreads.append(pstdev(column) if len(column) > 1 else 0)
    peer_peak, distance = min(
        ((peak, _standardized_distance(target_vector, vector, spreads)) for peak, vector in candidates),
        key=lambda item: item[1],
    )
    target_profile = _profile_payload(target_peak, _history_player_rows(bundle), "Peak season")
    peer_profile = _profile_payload(peer_peak, _history_player_rows(bundle), "Closest peak")
    if len(target_profile["stats"]) < 3 or len(peer_profile["stats"]) < 3:
        return _blocked_result(spec, "One of the peak seasons has too few complete profile metrics.", "blocked_missing_data")
    return _available_result(spec, _make_result(
        spec,
        headline=f"{target_peak.get('name')} vs {peer_peak.get('name')}: Prime vs Prime",
        subtitle=(
            f"{target_peak.get('season_label')} vs {peer_peak.get('season_label')} | "
            f"closest peak-season profile by standardized per-game distance."
        ),
        findings=[
            f"{target_peak.get('name')} {target_peak.get('season_label')}: {target_peak.get('score'):.1f} points, "
            f"{target_peak.get('ts_pct') * 100:.1f}% true shooting, {target_peak.get('usage_pct') or 0:.1f}% usage.",
            f"{peer_peak.get('name')} {peer_peak.get('season_label')}: {peer_peak.get('score'):.1f} points, "
            f"{peer_peak.get('ts_pct') * 100:.1f}% true shooting, {peer_peak.get('usage_pct') or 0:.1f}% usage.",
            f"Peak seasons selected by points per game; distance {distance:.2f}.",
        ],
        sample_count="2 peak seasons",
        sample_rest="completed seasons only; minimum 5 games",
        units="points per game, true shooting %, usage %, minutes per game",
        qualifications=_base_qualifications(spec, config, None, [
            "Completed seasons only; peak ranked by points per game.",
            "Percentile bars rank qualified players within each peak season, not across eras.",
        ]),
        warnings=[],
        chart_data={
            "profiles": [target_profile, peer_profile],
            "note": "Two peak seasons side by side; percentile bars are season-relative.",
        },
        distinctiveness=_effect_score(distance * 25),
        reliability=85,
    ))


def calc_player_age_similarity(spec: dict, bundle: dict, config: dict) -> dict:
    current, rows, api_id = _target_history_player(bundle, config)
    name = _history_player_name(current, rows)
    target_row = rows[-1] if rows else None
    age = safe_float((current or {}).get("stats", {}).get("age")) if current else None
    if age is None and target_row:
        age = safe_float(target_row.get("age"))
    if age is None:
        return _blocked_result(spec, f"No age is available for {name}.", "blocked_missing_data")

    def current_vector(player: dict) -> list[float | None]:
        stats = player.get("stats") or {}
        return [
            safe_float(stats.get("ts_pct")),
            safe_float(stats.get("usage_pct")),
            safe_float(stats.get("score")),
            safe_float(stats.get("assistances")),
            safe_float(stats.get("time_played")),
        ]

    def history_vector(row: dict) -> list[float | None]:
        return [
            safe_float(row.get("ts_pct")),
            safe_float(row.get("usage_pct")),
            safe_float(row.get("score")),
            safe_float(row.get("assists")),
            safe_float(row.get("minutes")),
        ]

    target_vector = current_vector(current) if current else history_vector(target_row or {})
    if any(value is None for value in target_vector):
        return _blocked_result(spec, f"The current profile for {name} is incomplete.", "blocked_missing_data")
    min_minutes = safe_float(config.get("min_minutes"), 0) or 0
    peers = []
    for row in _history_player_rows(bundle):
        if api_id is not None and row.get("player_id") == api_id:
            continue
        if abs((safe_float(row.get("age")) or -99) - age) > 0.01:
            continue
        if (safe_float(row.get("games")) or 0) < (5 if bool(config.get("qualified_only", True)) else 1):
            continue
        if min_minutes and (safe_float(row.get("minutes")) or 0) < min_minutes:
            continue
        vector = history_vector(row)
        if any(value is None for value in vector):
            continue
        peers.append({"row": row, "vector": vector})
    if len(peers) < 3:
        return _blocked_result(spec, f"Fewer than three historical player-seasons at age {age:.0f} are cached.", "blocked_missing_ingestion")
    spreads = []
    for index in range(len(target_vector)):
        column = [peer["vector"][index] for peer in peers if peer["vector"][index] is not None]
        spreads.append(pstdev(column) if len(column) > 1 else 0)
    ranked = []
    for peer in peers:
        ranked.append({
            **peer,
            "distance": _standardized_distance(target_vector, peer["vector"], spreads),
        })
    ranked.sort(key=lambda item: item["distance"])
    matches = []
    for item in ranked[:5]:
        row = item["row"]
        matches.append({
            "name": f"{row.get('name')} | {row.get('season_label')}",
            "score": f"{max(0, 100 - item['distance'] * 35):.0f}%",
            "shared": [
                {"label": "TS%", "value": f"{(safe_float(row.get('ts_pct')) or 0) * 100:.1f}%"},
                {"label": "USG%", "value": f"{safe_float(row.get('usage_pct')) or 0:.1f}%"},
                {"label": "PPG", "value": f"{safe_float(row.get('score')) or 0:.1f}"},
            ],
        })
    target_stats = [
        {"label": "TRUE SHOOTING", "value": f"{target_vector[0] * 100:.1f}%"},
        {"label": "USAGE", "value": f"{target_vector[1]:.1f}%"},
        {"label": "POINTS", "value": f"{target_vector[2]:.1f}"},
        {"label": "ASSISTS", "value": f"{target_vector[3]:.1f}"},
        {"label": "MINUTES", "value": f"{target_vector[4]:.1f}"},
    ]
    target_mark = (current or {}).get("mark") or (target_row or {}).get("mark") or ""
    return _available_result(spec, _make_result(
        spec,
        headline=f"{name} at {age:.0f}: Same Age, Different Eras",
        subtitle=f"Nearest completed-season peers at age {age:.0f}; standardized across true shooting, usage, points, assists and minutes.",
        findings=[
            f"Closest peer: {matches[0]['name']} ({matches[0]['score']} similarity)." if matches else "",
            f"Second: {matches[1]['name']}." if len(matches) > 1 else "",
            f"{len(peers)} historical player-seasons at age {age:.0f} form the peer pool.",
        ],
        sample_count=f"{len(peers)} peer seasons",
        sample_rest=f"completed seasons only; age {age:.0f}; current player {name}",
        units="standardized distance across per-game player metrics",
        qualifications=_base_qualifications(spec, config, None, ["Completed seasons only; peers at the same age; descriptive similarity."]),
        warnings=[],
        chart_data={
            "target": {
                "mark": target_mark,
                "name": name,
                "subtitle": f"{age:.0f} years old | {'current season' if current else target_row.get('season_label') if target_row else ''}",
                "stats": target_stats,
            },
            "matches": matches,
            "note": "Distance is standardized; lower distance means a closer statistical peer.",
        },
        distinctiveness=70,
        reliability=_reliability(len(peers), 20),
    ))


def calc_player_history_ts_ranked(spec: dict, bundle: dict, config: dict) -> dict:
    min_attempts = safe_float(config.get("min_attempts"), spec.get("params", {}).get("min_attempts", 150)) or 150
    min_minutes = safe_float(config.get("min_minutes"), 0) or 0
    min_games = 5 if bool(config.get("qualified_only", True)) else 1
    rows = []
    for row in _history_player_rows(bundle):
        if (safe_float(row.get("games")) or 0) < min_games:
            continue
        if min_minutes and (safe_float(row.get("minutes")) or 0) < min_minutes:
            continue
        attempts = safe_float(row.get("shot_attempts"))
        ts = safe_float(row.get("ts_pct"))
        if attempts is None or attempts < min_attempts or ts is None:
            continue
        rows.append((row, ts))
    if not rows:
        return _blocked_result(spec, "No completed player-season clears the shooting-attempt floor.", "blocked_missing_ingestion")
    rows.sort(key=lambda item: item[1], reverse=True)
    rows = rows[: int(spec.get("params", {}).get("top_n", 12))]
    entries = []
    for index, (row, ts) in enumerate(rows):
        entries.append({
            "label": f"{row.get('last')} | {row.get('season_label')}",
            "value": ts,
            "detail": row.get("team_short") or "",
            "highlight": index < 3,
        })
    top = entries[0]
    return _available_result(spec, _make_result(
        spec,
        headline=f"{top['label'].split(' | ')[0]} Owns the Best Historical Shooting Season",
        subtitle=f"{top['label']} at {top['value'] * 100:.1f}% true shooting; minimum {min_attempts:.0f} shot attempts and {min_games} games.",
        findings=[f"{entry['label']}: {entry['value'] * 100:.1f}% true shooting." for entry in entries[:3]],
        sample_count=f"{len(entries)} player-seasons",
        sample_rest=f"completed seasons only; min {min_attempts:.0f} shot attempts and {min_games} games",
        units="true shooting %",
        qualifications=_base_qualifications(spec, config, None, [f"Completed seasons only; minimum {min_attempts:.0f} shot attempts and {min_games} games."]),
        warnings=[],
        chart_data={"rows": entries, "fmt": "pct1", "note": "Completed seasons only."},
        distinctiveness=_effect_score(_z_score([entry["value"] for entry in entries], top["value"])),
        reliability=90,
    ))


def calc_player_ast_usage_history(spec: dict, bundle: dict, config: dict) -> dict:
    seasons = _completed_league_seasons(bundle)
    if not seasons:
        return _blocked_result(spec, "No completed season is cached for the assist-rate fallback.", "blocked_missing_ingestion")
    season = seasons[-1]
    min_minutes = safe_float(config.get("min_minutes"), 12) or 12
    min_games = 5 if bool(config.get("qualified_only", True)) else 1
    rows = []
    for player in _history_player_rows(bundle):
        if player.get("season") != season.get("season"):
            continue
        if (safe_float(player.get("games")) or 0) < min_games:
            continue
        minutes = safe_float(player.get("minutes"))
        ast_pct = safe_float(player.get("ast_pct"))
        usage = safe_float(player.get("usage_pct"))
        if minutes is None or minutes < min_minutes or ast_pct is None or usage is None:
            continue
        rows.append((player, ast_pct, usage))
    if not rows:
        return _blocked_result(spec, "No completed-season player has both assist rate and usage.", "blocked_missing_data")
    selected = config.get("highlight_player_ids") or []
    focus_api = None
    if selected:
        try:
            selected_id = int(selected[0])
        except (TypeError, ValueError):
            selected_id = None
        current = next((player for player in bundle.get("players") or [] if player.get("id") == selected_id), None)
        focus_api = current.get("player_id") if current else None
    highlights = {row[0].get("player_id") for row in rows if row[0].get("player_id") == focus_api}
    if not highlights:
        highlights = {row[0].get("player_id") for row in sorted(rows, key=lambda item: item[2], reverse=True)[:2]}
    labels = {
        row[0].get("player_id"): f"{row[0].get('last')} {row[1]:.1f}% AST"
        for row in rows if row[0].get("player_id") in highlights
    }
    top = max(rows, key=lambda item: item[2])
    return _available_result(spec, _make_result(
        spec,
        headline=f"Assist Rate vs Usage in {season.get('season_label')}",
        subtitle=f"Latest completed season. {top[0].get('last')} carries {top[2]:.1f}% usage at {top[1]:.1f}% assist rate.",
        findings=[
            f"{row[0].get('last')}: {row[1]:.1f}% assist rate, {row[2]:.1f}% usage."
            for row in sorted(rows, key=lambda item: item[1], reverse=True)[:3]
        ],
        sample_count=f"{len(rows)} players",
        sample_rest=f"{season.get('season_label')} completed season; min {min_games} games and {min_minutes:.0f} MPG",
        units="assist % vs usage %",
        qualifications=_base_qualifications(spec, config, None, [
            "The active season's ast_pct is zero for every player in the source; this uses the latest completed season with a real field.",
        ]),
        warnings=[],
        chart_data={
            "points": [
                {
                    "label": labels.get(row[0].get("player_id")),
                    "x": row[1],
                    "y": row[2],
                    "highlight": row[0].get("player_id") in highlights,
                }
                for row in rows
            ],
            "x_label": "ASSIST %",
            "y_label": "USAGE %",
            "x_fmt": "dec1",
            "y_fmt": "dec1",
            "note": "Completed season only; zero assist-rate values are kept as real zeroes, not treated as missing.",
        },
        distinctiveness=_effect_score(_z_score([row[2] for row in rows], top[2])),
        reliability=_reliability(len(rows), 200),
    ))


# ---------------------------------------------------------------------------
# M8 exact player game-log calculators (bounded cached ingestion)
# ---------------------------------------------------------------------------

def _player_game_logs(bundle: dict) -> dict[str, list[dict]]:
    raw = bundle.get("player_game_logs") or {}
    out: dict[str, list[dict]] = {}
    for key, rows in raw.items():
        clean = [row for row in (rows or []) if isinstance(row, dict)]
        clean.sort(key=lambda row: (str(row.get("date") or ""), int(row.get("game_api_id") or 0)))
        out[str(key)] = clean
    return out


def _game_log_player_rows(bundle: dict, config: dict) -> tuple[list[tuple[dict, list[dict]]], bool]:
    logs = _player_game_logs(bundle)
    if not logs:
        return [], False
    players = _filter_players(bundle, config)
    rows = []
    for player in players:
        player_logs = logs.get(str(player.get("id"))) or []
        if player_logs:
            rows.append((player, player_logs))
    return rows, True


def _game_log_scoring(logs: list[dict]) -> tuple[float | None, float | None, float | None]:
    scores = [safe_float(log.get("score")) for log in logs]
    scores = [value for value in scores if value is not None]
    if not scores:
        return None, None, None
    avg = mean(scores)
    sd = pstdev(scores) if len(scores) > 1 else 0.0
    cv = (sd / avg) if avg else None
    return avg, sd, cv


def _game_log_ts(logs: list[dict]) -> float | None:
    points = sum(safe_float(log.get("score"), 0) or 0 for log in logs)
    fga = sum(safe_float(log.get("fga"), 0) or 0 for log in logs)
    fta = sum(safe_float(log.get("fta"), 0) or 0 for log in logs)
    denom = 2 * (fga + 0.44 * fta)
    return (points / denom) if denom else None


def calc_player_scoring_sd(spec: dict, bundle: dict, config: dict) -> dict:
    players_logs, has_logs = _game_log_player_rows(bundle, config)
    if not has_logs:
        return _blocked_result(
            spec,
            "Exact player game logs are not cached. Run manage.py sync_game_logs; the source cv is never used as scoring variation.",
            "blocked_missing_ingestion",
        )
    rows = []
    for player, logs in players_logs:
        scores = [safe_float(log.get("score")) for log in logs if safe_float(log.get("score")) is not None]
        if len(scores) < 2:
            continue
        avg = mean(scores)
        sd = pstdev(scores)
        x = _player_metric(player, "score")
        if x is None:
            x = avg
        rows.append({"player": player, "x": x, "y": sd, "games": len(scores), "mean": avg})
    if not rows:
        return _blocked_result(spec, "No filtered player has two or more completed game logs.", "blocked_missing_data")
    ordered = sorted(rows, key=lambda row: row["x"], reverse=True)
    top = ordered[0]
    top_ten = ordered[:10]
    steadiest = min(top_ten, key=lambda row: row["y"])
    selected = config.get("highlight_player_ids") or []
    highlight_ids = {int(item) for item in selected}
    if not highlight_ids:
        highlight_ids = {top["player"]["id"], steadiest["player"]["id"]}
    labels = {
        row["player"]["id"]: f"{row['player']['last']} {row['y']:.1f} SD"
        for row in rows if row["player"]["id"] in highlight_ids
    }
    points = [{
        "label": labels.get(row["player"]["id"]),
        "x": row["x"],
        "y": row["y"],
        "highlight": row["player"]["id"] in highlight_ids,
    } for row in rows]
    second = ordered[1] if len(ordered) > 1 else top
    return _available_result(spec, _make_result(
        spec,
        headline=f"{steadiest['player']['last']} Delivers Every Night at {steadiest['y']:.1f} SD",
        subtitle=(
            f"{steadiest['player']['last']} averages {steadiest['x']:.1f} points with {steadiest['y']:.1f} game-score SD. "
            f"{top['player']['last']} leads scoring at {top['x']:.1f} PPG with {top['y']:.1f} SD."
        ),
        findings=[
            f"{row['player']['last']} ({row['player']['team_short']}): {row['x']:.1f} PPG, {row['y']:.1f} game-score SD across {row['games']} games."
            for row in ordered[:3]
        ],
        sample_count=f"{len(rows)} players",
        sample_rest=f"min {config.get('min_minutes', 0)} MPG · {bundle['source']['season_label']} · completed games only",
        units="points per game vs game-score standard deviation",
        qualifications=_base_qualifications(spec, config, None, [
            "Scoring SD uses exact completed-game player scoring logs; zero-minute DNP rows are excluded; the source cv is never used.",
        ]),
        warnings=["Fewer than ten filtered players; treat the pattern cautiously."] if len(rows) < 10 else [],
        chart_data={
            "points": points,
            "x_label": "POINTS PER GAME",
            "y_label": "SCORING STANDARD DEVIATION",
            "x_fmt": "dec1",
            "y_fmt": "dec1",
            "note": "Population standard deviation of game-by-game scoring from ingested completed-game logs; source cv is not used.",
        },
        distinctiveness=_effect_score(_z_score([row["x"] for row in rows], top["x"])),
        reliability=_reliability(len(rows), 180),
    ))


def _game_log_share_calculator(spec: dict, bundle: dict, config: dict, *, kind: str) -> dict:
    players_logs, has_logs = _game_log_player_rows(bundle, config)
    if not has_logs:
        return _blocked_result(
            spec,
            "Exact player game logs are not cached. Run manage.py sync_game_logs; derived games played is not used as a share denominator.",
            "blocked_missing_ingestion",
        )
    is_points = kind == "points"
    label = "share of team points in games played (%)" if is_points else "share of team assists in games played (%)"
    rows = []
    for player, logs in players_logs:
        numerator = sum((safe_float(log.get("score"), 0) or 0) if is_points else (safe_float(log.get("assists"), 0) or 0) for log in logs)
        denominator = sum((safe_float(log.get("team_points"), 0) or 0) if is_points else (safe_float(log.get("team_assists"), 0) or 0) for log in logs)
        if denominator <= 0:
            continue
        rows.append({
            "player": player,
            "games": len(logs),
            "numerator": numerator,
            "denominator": denominator,
            "value": numerator / denominator * 100,
        })
    if not rows:
        return _blocked_result(spec, f"No filtered player has exact participating-game team {'points' if is_points else 'assists'}.", "blocked_missing_data")
    rows.sort(key=lambda row: row["value"], reverse=True)
    top_n = min(10, int(spec["params"].get("top_n", 12)))
    shown = rows[:top_n]
    top = shown[0]
    second = shown[1] if len(shown) > 1 else top
    highlight_ids = {row["player"]["id"] for row in shown[:3]}
    selected = config.get("highlight_player_ids") or []
    if selected:
        try:
            highlight_ids.add(int(selected[0]))
        except (TypeError, ValueError):
            pass
    noun = "points" if is_points else "assists"
    stat_word = "scoring" if is_points else "passing"
    return _available_result(spec, _make_result(
        spec,
        headline=f"{top['player']['last']} Leads {_title_label(spec['params']['label'])}",
        subtitle=(
            f"{top['player']['last']} ({top['player']['team_short']}) accounts for {top['value']:.1f}% of team {noun} "
            f"in {top['games']} games played; {second['player']['last']} is next at {second['value']:.1f}%."
        ),
        findings=[
            f"{row['player']['last']} ({row['player']['team_short']}): {row['value']:.1f}% of team {noun} across {row['games']} games played."
            for row in shown[:3]
        ],
        sample_count=f"{len(shown)} of {len(rows)} players",
        sample_rest=f"min {config.get('min_minutes', 0)} MPG · {bundle['source']['season_label']} · completed games only",
        units=label,
        qualifications=_base_qualifications(spec, config, None, [
            f"Exact player participation and team {noun} from ingested game logs; zero-minute DNP rows are excluded; derived games played is not used.",
        ]),
        warnings=["Fewer than ten filtered players; the ranking is short."] if len(rows) < 10 else [],
        chart_data={
            "rows": [{
                "label": row["player"]["last"],
                "value": row["value"],
                "detail": f"{row['player']['team_short']} · {row['games']} GP",
                "highlight": row["player"]["id"] in highlight_ids,
            } for row in shown],
            "fmt": "raw1",
            "diverging": False,
            "note": f"Share of team {noun} summed across the exact games in which the player recorded minutes.",
        },
        distinctiveness=_effect_score(_z_score([row["value"] for row in rows], top["value"])),
        reliability=_reliability(len(rows), 120),
    ))


def calc_player_game_points_share(spec: dict, bundle: dict, config: dict) -> dict:
    return _game_log_share_calculator(spec, bundle, config, kind="points")


def calc_player_game_assists_share(spec: dict, bundle: dict, config: dict) -> dict:
    return _game_log_share_calculator(spec, bundle, config, kind="assists")


def calc_player_last5_scoring(spec: dict, bundle: dict, config: dict) -> dict:
    players_logs, has_logs = _game_log_player_rows(bundle, config)
    if not has_logs:
        return _blocked_result(
            spec,
            "Exact player game logs are not cached. Run manage.py sync_game_logs; the min-5-GP flag cannot substitute for actual game scores.",
            "blocked_missing_ingestion",
        )
    window = int(config.get("window", 5) or 5)
    rows = []
    for player, logs in players_logs:
        if len(logs) < window:
            continue
        season_avg, _sd, _cv = _game_log_scoring(logs)
        recent = logs[-window:]
        recent_avg = mean([safe_float(log.get("score"), 0) or 0 for log in recent])
        if season_avg is None:
            continue
        rows.append({
            "player": player,
            "season": season_avg,
            "last": recent_avg,
            "delta": recent_avg - season_avg,
            "games": len(logs),
        })
    if not rows:
        return _blocked_result(spec, f"No filtered player has at least {window} completed game logs.", "blocked_missing_data")
    rows.sort(key=lambda row: row["delta"], reverse=True)
    selected = config.get("highlight_player_ids") or []
    focus = None
    if selected:
        try:
            focus_id = int(selected[0])
        except (TypeError, ValueError):
            focus_id = None
        focus = next((row for row in rows if row["player"]["id"] == focus_id), None)
    top = focus or rows[0]
    second = rows[1] if len(rows) > 1 else top
    shown = rows[:5]
    if focus and all(row["player"]["id"] != focus["player"]["id"] for row in shown):
        shown = shown[:4] + [focus]
    colors = ["var(--primary)", "var(--highlight)", "var(--secondary)", "var(--text)", "var(--muted)"]
    last_counts: dict[str, int] = {}
    for row in rows:
        last_counts[row["player"]["last"]] = last_counts.get(row["player"]["last"], 0) + 1
    series = []
    for index, row in enumerate(shown):
        label = row["player"]["last"] if last_counts.get(row["player"]["last"], 0) == 1 else f"{row['player']['last']} ({row['player']['team_short']})"
        series.append({
            "label": label,
            "color": colors[index % len(colors)],
            "points": [row["season"], row["last"]],
            "highlight": row["player"]["id"] == top["player"]["id"],
        })
    return _available_result(spec, _make_result(
        spec,
        headline=f"{top['player']['last']} Is Heating Up: {top['last']:.1f} vs {top['season']:.1f} PPG",
        subtitle=(
            f"{top['player']['last']} scores {top['last']:.1f} per game over the last {window}, "
            f"{top['delta']:+.1f} vs the season average of {top['season']:.1f}. Next: {second['player']['last']} {second['delta']:+.1f}."
        ),
        findings=[
            f"{row['player']['last']} ({row['player']['team_short']}): last {window} {row['last']:.1f} PPG vs season {row['season']:.1f} ({row['delta']:+.1f})."
            for row in rows[:3]
        ],
        sample_count=f"{len(rows)} players",
        sample_rest=f"last {window} completed games · min {config.get('min_minutes', 0)} MPG · {bundle['source']['season_label']}",
        units="points per game (last window vs season)",
        qualifications=_base_qualifications(spec, config, None, [
            "Exact completed-game scoring logs; zero-minute DNP rows are excluded; players need at least the window number of games.",
        ]),
        warnings=["Small recent window; treat one-game swings cautiously."] if window <= 3 else [],
        chart_data={
            "x_labels": ["SEASON AVERAGE", f"LAST {window} GAMES"],
            "series": series,
            "legend": True,
            "x_label": "SCORING BASELINE",
            "x_label_step": 1,
            "y_label": "POINTS PER GAME",
            "fmt": "dec1",
            "note": "Top five risers by last-window scoring minus season average; completed games only.",
        },
        distinctiveness=_effect_score(_z_score([row["delta"] for row in rows], top["delta"])),
        reliability=_reliability(len(rows), 140),
    ))


def calc_player_last5_ts(spec: dict, bundle: dict, config: dict) -> dict:
    players_logs, has_logs = _game_log_player_rows(bundle, config)
    if not has_logs:
        return _blocked_result(
            spec,
            "Exact player game logs are not cached. Run manage.py sync_game_logs; last-five true shooting cannot be derived from season aggregates.",
            "blocked_missing_ingestion",
        )
    window = int(config.get("window", 5) or 5)
    rows = []
    for player, logs in players_logs:
        if len(logs) <= window:
            continue
        earlier = logs[:-window]
        recent = logs[-window:]
        earlier_ts = _game_log_ts(earlier)
        recent_ts = _game_log_ts(recent)
        if earlier_ts is None or recent_ts is None:
            continue
        rows.append({
            "player": player,
            "earlier": earlier_ts * 100,
            "last": recent_ts * 100,
            "delta": (recent_ts - earlier_ts) * 100,
            "games": len(logs),
        })
    if not rows:
        return _blocked_result(spec, f"No filtered player has earlier games plus {window} recent games with shot attempts.", "blocked_missing_data")
    rows.sort(key=lambda row: row["delta"])
    selected = config.get("highlight_player_ids") or []
    focus = None
    if selected:
        try:
            focus_id = int(selected[0])
        except (TypeError, ValueError):
            focus_id = None
        focus = next((row for row in rows if row["player"]["id"] == focus_id), None)
    top = focus or rows[0]
    second = rows[1] if len(rows) > 1 else top
    shown = rows[:5]
    if focus and all(row["player"]["id"] != focus["player"]["id"] for row in shown):
        shown = shown[:4] + [focus]
    colors = ["var(--primary)", "var(--highlight)", "var(--secondary)", "var(--text)", "var(--muted)"]
    last_counts: dict[str, int] = {}
    for row in rows:
        last_counts[row["player"]["last"]] = last_counts.get(row["player"]["last"], 0) + 1
    series = [{
        "label": row["player"]["last"] if last_counts.get(row["player"]["last"], 0) == 1 else f"{row['player']['last']} ({row['player']['team_short']})",
        "color": colors[index % len(colors)],
        "points": [row["earlier"], row["last"]],
        "highlight": row["player"]["id"] == top["player"]["id"],
    } for index, row in enumerate(shown)]
    return _available_result(spec, _make_result(
        spec,
        headline=f"{top['player']['last']} Is Cooling Down: {top['last']:.1f}% vs {top['earlier']:.1f}% TS",
        subtitle=(
            f"{top['player']['last']} shoots {top['last']:.1f}% true shooting over the last {window}, "
            f"{top['delta']:+.1f} points vs earlier games ({top['earlier']:.1f}%). Next: {second['player']['last']} {second['delta']:+.1f}."
        ),
        findings=[
            f"{row['player']['last']} ({row['player']['team_short']}): earlier {row['earlier']:.1f}% TS, last {window} {row['last']:.1f}% ({row['delta']:+.1f})."
            for row in rows[:3]
        ],
        sample_count=f"{len(rows)} players",
        sample_rest=f"last {window} vs earlier completed games · min {config.get('min_minutes', 0)} MPG · {bundle['source']['season_label']}",
        units="true shooting % (last window vs earlier games)",
        qualifications=_base_qualifications(spec, config, None, [
            "Exact completed-game shooting totals; true shooting = PTS / (2 * (FGA + 0.44 * FTA)); players need earlier games plus the recent window.",
        ]),
        warnings=[],
        chart_data={
            "x_labels": ["EARLIER GAMES", f"LAST {window} GAMES"],
            "series": series,
            "legend": True,
            "x_label": "TRUE-SHOOTING BASELINE",
            "x_label_step": 1,
            "y_label": "TRUE SHOOTING %",
            "fmt": "raw1",
            "note": "Top five decliners by last-window minus earlier true shooting; totals-derived TS%, completed games only.",
        },
        distinctiveness=_effect_score(_z_score([row["delta"] for row in rows], top["delta"])),
        reliability=_reliability(len(rows), 140),
    ))


def calc_player_scoring_cv(spec: dict, bundle: dict, config: dict) -> dict:
    players_logs, has_logs = _game_log_player_rows(bundle, config)
    if not has_logs:
        return _blocked_result(
            spec,
            "Exact player game logs are not cached. Run manage.py sync_game_logs; the source cv is never used for a scoring histogram.",
            "blocked_missing_ingestion",
        )
    rows = []
    for player, logs in players_logs:
        if len(logs) < 5:
            continue
        avg, sd, cv = _game_log_scoring(logs)
        if avg is None or cv is None:
            continue
        rows.append({"player": player, "avg": avg, "sd": sd, "cv": cv, "games": len(logs)})
    if not rows:
        return _blocked_result(spec, "No filtered player has five completed scoring logs.", "blocked_missing_data")
    rows.sort(key=lambda row: row["cv"])
    values = [row["cv"] for row in rows]
    lo, hi = min(values), max(values)
    if hi - lo < 1e-9:
        hi = lo + 0.01
    bins_count = int(spec["params"].get("bins", 8) or 8)
    width = (hi - lo) / bins_count
    bins = [{"label": f"{lo + index * width:.2f}–{lo + (index + 1) * width:.2f}", "count": 0, "highlight": False, "lo": lo + index * width, "hi": lo + (index + 1) * width} for index in range(bins_count)]
    def bin_for(value):
        index = min(bins_count - 1, max(0, int((value - lo) / width)))
        return bins[index]
    for row in rows:
        bin_for(row["cv"])["count"] += 1
    selected = config.get("highlight_player_ids") or []
    focus = None
    if selected:
        try:
            focus_id = int(selected[0])
        except (TypeError, ValueError):
            focus_id = None
        focus = next((row for row in rows if row["player"]["id"] == focus_id), None)
    if focus is None:
        med = median(values)
        focus = min(rows, key=lambda row: abs(row["cv"] - med))
    bin_for(focus["cv"])["highlight"] = True
    clean_med = median(values)
    steadiest = rows[0]
    wildest = rows[-1]
    return _available_result(spec, _make_result(
        spec,
        headline=f"Scoring Consistency: {steadiest['player']['last']} Leads at {steadiest['cv']:.2f} CV",
        subtitle=(
            f"Median scoring CV {clean_med:.2f} across {len(rows)} qualified players. "
            f"{steadiest['player']['last']} is steadiest at {steadiest['cv']:.2f}; {wildest['player']['last']} is most variable at {wildest['cv']:.2f}."
        ),
        findings=[
            f"Median scoring CV: {clean_med:.2f} across {len(rows)} players.",
            f"Most consistent: {steadiest['player']['last']} ({steadiest['avg']:.1f} PPG, SD {steadiest['sd']:.1f}, CV {steadiest['cv']:.2f}).",
            f"Most variable: {wildest['player']['last']} ({wildest['avg']:.1f} PPG, SD {wildest['sd']:.1f}, CV {wildest['cv']:.2f}).",
        ],
        sample_count=f"{len(rows)} players",
        sample_rest=f"min {config.get('min_minutes', 0)} MPG · {bundle['source']['season_label']} · completed games only",
        units="scoring coefficient of variation (game-score SD / mean)",
        qualifications=_base_qualifications(spec, config, None, [
            "Scoring CV uses exact completed-game scoring logs (population SD / scoring average); the source cv is not used.",
        ]),
        warnings=[],
        chart_data={
            "bins": [{"label": item["label"], "count": item["count"], "highlight": item["highlight"]} for item in bins],
            "x_label": "SCORING COEFFICIENT OF VARIATION (SD / MEAN)",
            "y_label": "PLAYERS",
            "note": "Distribution across filtered players with at least five completed game logs; lower CV is more consistent.",
        },
        distinctiveness=_effect_score(_z_score([row["cv"] for row in rows], wildest["cv"])),
        reliability=_reliability(len(rows), 180),
    ))


def calc_player_game_scoring(spec: dict, bundle: dict, config: dict) -> dict:
    players_logs, has_logs = _game_log_player_rows(bundle, config)
    if not has_logs:
        return _blocked_result(
            spec,
            "Exact player game logs are not cached. Run manage.py sync_game_logs; season totals and averages are not expanded into game-by-game series.",
            "blocked_missing_ingestion",
        )
    candidates = [(player, logs) for player, logs in players_logs if len(logs) >= 5]
    if not candidates:
        return _blocked_result(spec, "No filtered player has five completed game logs.", "blocked_missing_data")
    selected = config.get("highlight_player_ids") or []
    focus = None
    if selected:
        try:
            focus_id = int(selected[0])
        except (TypeError, ValueError):
            focus_id = None
        focus = next(((player, logs) for player, logs in players_logs if player["id"] == focus_id), None)
        if focus and len(focus[1]) < 1:
            focus = None
    if focus is None:
        def spread(item):
            scores = [safe_float(log.get("score"), 0) or 0 for log in item[1]]
            return max(scores) - min(scores)
        focus = max(candidates, key=spread)
    player, all_logs = focus
    window = int(config.get("window", 10) or 10)
    logs = all_logs[-window:]
    scores = [safe_float(log.get("score"), 0) or 0 for log in logs]
    avg, sd, cv = _game_log_scoring(all_logs)
    x_labels = [str(log.get("date") or "")[5:10] or f"G{index + 1}" for index, log in enumerate(logs)]
    recent = logs[-1]
    high_game = max(logs, key=lambda log: safe_float(log.get("score"), 0) or 0)
    low_game = min(logs, key=lambda log: safe_float(log.get("score"), 0) or 0)
    return _available_result(spec, _make_result(
        spec,
        headline=f"{player['last']} Rides the Roller Coaster at {avg or 0:.1f} PPG",
        subtitle=(
            f"{len(all_logs)} completed games; game-score SD {sd or 0:.1f}, range {min(scores):.0f}–{max(scores):.0f}. "
            f"Most recent: {recent.get('score', 0):.0f} vs {recent.get('opponent_short') or 'opponent'}."
        ),
        findings=[
            f"{player['last']} ({player['team_short']}): {len(all_logs)} games, {avg or 0:.1f} PPG, SD {sd or 0:.1f}, CV {cv or 0:.2f}.",
            f"High: {high_game.get('score', 0):.0f} vs {high_game.get('opponent_short') or 'opponent'} ({high_game.get('date')}).",
            f"Low: {low_game.get('score', 0):.0f} vs {low_game.get('opponent_short') or 'opponent'} ({low_game.get('date')}).",
        ],
        sample_count=f"{len(all_logs)} games",
        sample_rest=f"showing last {len(logs)} completed games · {bundle['source']['season_label']}",
        units="points per game",
        qualifications=_base_qualifications(spec, config, None, [
            "Exact completed-game player scoring logs; zero-minute DNP rows are excluded; no value is inferred from season averages.",
        ]),
        warnings=[],
        chart_data={
            "x_labels": x_labels,
            "series": [{
                "label": f"{player['last']} scoring",
                "color": "var(--primary)",
                "points": scores,
                "highlight": True,
            }],
            "legend": False,
            "references": [{"value": avg or 0, "label": f"Season average {avg or 0:.1f}", "color": "var(--highlight)"}],
            "x_label": "GAME DATE (MM-DD)",
            "x_label_step": 1,
            "y_label": "POINTS",
            "fmt": "dec1",
            "note": f"Most recent {len(logs)} completed games for {player['last']}; exact game-by-game scoring.",
        },
        distinctiveness=_effect_score(_z_score([safe_float(log.get("score"), 0) or 0 for log in all_logs], max(scores))),
        reliability=_reliability(len(all_logs), 14),
    ))


def calc_player_ast_usage_current(spec: dict, bundle: dict, config: dict) -> dict:
    players = bundle.get("players") or []
    has_active = any(
        (player.get("stats") or {}).get("active_analytics_id") is not None
        or (safe_float((player.get("stats") or {}).get("ast_pct")) or 0) > 0
        for player in players
    )
    if not has_active:
        fallback_spec = {
            **spec,
            "data_status": "partial",
            "status_note": "Active-season player analytics are not cached; using the latest completed season with a real assist-rate field.",
        }
        result = calc_player_ast_usage_history(fallback_spec, bundle, config)
        if result.get("available"):
            result.setdefault("warnings", []).append(
                "Active-season analytics cache unavailable; using the latest completed season with a real assist-rate field."
            )
        return result
    min_minutes = safe_float(config.get("min_minutes"), 12) or 12
    min_games = 5 if bool(config.get("qualified_only", True)) else 1
    rows = []
    for player in players:
        stats = player.get("stats") or {}
        ast_pct = safe_float(stats.get("ast_pct"))
        usage = safe_float(stats.get("usage_pct"))
        minutes = safe_float(stats.get("time_played"))
        if ast_pct is None or usage is None or minutes is None or minutes < min_minutes:
            continue
        games = safe_float(stats.get("games"))
        if games is not None and games < min_games:
            continue
        if games is None and bool(config.get("qualified_only", True)) and not player.get("qualified"):
            continue
        rows.append((player, ast_pct, usage))
    if not rows:
        return _blocked_result(spec, "No current-season player has both assist rate and usage under the filters.", "blocked_missing_data")
    selected = config.get("highlight_player_ids") or []
    highlight_ids = set()
    if selected:
        try:
            highlight_ids.add(int(selected[0]))
        except (TypeError, ValueError):
            pass
    usage_leader = max(rows, key=lambda row: row[2])
    ast_leader = max(rows, key=lambda row: row[1])
    if not highlight_ids:
        highlight_ids = {usage_leader[0]["id"], ast_leader[0]["id"]}
    labels = {
        row[0]["id"]: f"{row[0]['last']} {row[1]:.1f}% AST"
        for row in rows if row[0]["id"] in highlight_ids
    }
    ordered = sorted(rows, key=lambda row: row[1], reverse=True)
    return _available_result(spec, _make_result(
        spec,
        headline=f"Assist Rate vs Usage in {bundle['source']['season_label']}",
        subtitle=(
            f"{usage_leader[0]['last']} carries {usage_leader[2]:.1f}% usage at {usage_leader[1]:.1f}% assist rate; "
            f"{ast_leader[0]['last']} leads assist rate at {ast_leader[1]:.1f}%."
        ),
        findings=[
            f"{row[0]['last']} ({row[0]['team_short']}): {row[1]:.1f}% assist rate, {row[2]:.1f}% usage."
            for row in ordered[:3]
        ],
        sample_count=f"{len(rows)} players",
        sample_rest=f"min {min_games} games and {min_minutes:.0f} MPG · {bundle['source']['season_label']}",
        units="assist % vs usage %",
        qualifications=_base_qualifications(spec, config, None, [
            "Current-season assist percentage and usage come from the active-season player analytics endpoint; zero values are kept as real zeroes, not treated as missing.",
        ]),
        warnings=[],
        chart_data={
            "points": [{
                "label": labels.get(row[0]["id"]),
                "x": row[1],
                "y": row[2],
                "highlight": row[0]["id"] in highlight_ids,
            } for row in rows],
            "x_label": "ASSIST %",
            "y_label": "USAGE %",
            "x_fmt": "dec1",
            "y_fmt": "dec1",
            "note": "Current season; active-season player analytics; zero assist-rate values are real zeroes, not missing.",
        },
        distinctiveness=_effect_score(_z_score([row[2] for row in rows], usage_leader[2])),
        reliability=_reliability(len(rows), 200),
    ))


def calc_player_history_improvers(spec: dict, bundle: dict, config: dict) -> dict:
    seasons = _completed_league_seasons(bundle)
    if len(seasons) < 2:
        return _blocked_result(spec, "Two completed player seasons are not cached.", "blocked_missing_ingestion")
    first, second = seasons[-2], seasons[-1]
    min_games = 5 if bool(config.get("qualified_only", True)) else 1
    min_minutes = safe_float(config.get("min_minutes"), 0) or 0
    lookup = {first["season"]: {}, second["season"]: {}}
    grouped: dict[tuple[str, int], dict] = {}
    for row in _history_player_rows(bundle):
        season = row.get("season")
        if season not in lookup or row.get("player_id") is None:
            continue
        games = safe_float(row.get("games")) or 0
        if games <= 0:
            continue
        score = safe_float(row.get("score"))
        minutes = safe_float(row.get("minutes")) or 0
        key = (season, int(row["player_id"]))
        bucket = grouped.setdefault(key, {
            "games": 0.0,
            "score_weighted": 0.0,
            "minutes_weighted": 0.0,
            "name": row.get("name"),
            "last": row.get("last"),
            "team": row.get("team_short") or row.get("team") or "",
            "team_games": 0.0,
            "teams": [],
            "has_score": True,
        })
        bucket["games"] += games
        bucket["minutes_weighted"] += minutes * games
        if score is None:
            bucket["has_score"] = False
        else:
            bucket["score_weighted"] += score * games
        team_label = row.get("team_short") or row.get("team") or ""
        if team_label:
            bucket["teams"].append(team_label)
            if games > bucket["team_games"]:
                bucket["team_games"] = games
                bucket["team"] = team_label
                bucket["name"] = row.get("name") or bucket["name"]
                bucket["last"] = row.get("last") or bucket["last"]
        lookup[season][key[1]] = {
            "score": (bucket["score_weighted"] / bucket["games"]) if bucket["has_score"] and bucket["games"] else None,
            "games": bucket["games"],
            "minutes": bucket["minutes_weighted"] / bucket["games"] if bucket["games"] else None,
            "name": bucket["name"],
            "last": bucket["last"],
            "team": bucket["team"],
            "teams": sorted(set(bucket["teams"])),
        }
    # Rebuild normalized lookup rows after all team rows for a player-season are combined.
    lookup = {first["season"]: {}, second["season"]: {}}
    for (season, player_key), bucket in grouped.items():
        if (bucket["games"] or 0) < min_games:
            continue
        minutes = bucket["minutes_weighted"] / bucket["games"] if bucket["games"] else None
        if min_minutes and (minutes is None or minutes < min_minutes):
            continue
        if not bucket["has_score"] or not bucket["games"]:
            continue
        lookup[season][player_key] = {
            "score": bucket["score_weighted"] / bucket["games"],
            "games": bucket["games"],
            "minutes": minutes,
            "name": bucket["name"],
            "last": bucket["last"],
            "team": bucket["team"],
            "teams": sorted(set(bucket["teams"])),
        }
    common = set(lookup[first["season"]]) & set(lookup[second["season"]])
    rows = []
    for player_id in common:
        before_row = lookup[first["season"]][player_id]
        after_row = lookup[second["season"]][player_id]
        before = safe_float(before_row.get("score"))
        after = safe_float(after_row.get("score"))
        if before is None or after is None:
            continue
        rows.append({
            "player_id": player_id,
            "name": after_row.get("name") or before_row.get("name") or "Player",
            "last": after_row.get("last") or before_row.get("last") or "Player",
            "team": after_row.get("team") or "",
            "before": before,
            "after": after,
            "change": after - before,
            "multi_team": len(before_row.get("teams") or []) > 1 or len(after_row.get("teams") or []) > 1,
        })
    if not rows:
        return _blocked_result(spec, "No player has comparable scoring in both completed seasons.", "blocked_missing_data")
    rows.sort(key=lambda row: row["change"], reverse=True)
    selected = config.get("highlight_player_ids") or []
    focus_api = None
    if selected:
        try:
            current_id = int(selected[0])
        except (TypeError, ValueError):
            current_id = None
        current = next((player for player in bundle.get("players") or [] if player.get("id") == current_id), None)
        focus_api = current.get("player_id") if current else None
    top_n = int(spec["params"].get("top_n", 10) or 10)
    shown = rows[:top_n]
    focus_row = next((row for row in rows if row["player_id"] == focus_api), None) if focus_api else None
    if focus_row and all(row["player_id"] != focus_row["player_id"] for row in shown):
        shown = shown + [focus_row]
    highlight_ids = {row["player_id"] for row in rows[:3]}
    if focus_api:
        highlight_ids.add(int(focus_api))
    top = rows[0]
    second_row = rows[1] if len(rows) > 1 else top
    before_label = first["season_label"]
    after_label = second["season_label"]
    return _available_result(spec, _make_result(
        spec,
        headline=f"{top['name']} Makes the Biggest Scoring Jump",
        subtitle=(
            f"{top['name']} rises {top['change']:+.1f} points per game from {before_label} to {after_label}; "
            f"next: {second_row['name']} {second_row['change']:+.1f}."
        ),
        findings=[
            f"{row['name']} ({row['team']}): {row['before']:.1f} to {row['after']:.1f} PPG ({row['change']:+.1f})."
            for row in rows[:3]
        ],
        sample_count=f"{len(rows)} players",
        sample_rest=f"{before_label} vs {after_label} · completed player seasons",
        units="points per game (season-over-season change)",
        qualifications=_base_qualifications(spec, config, None, [
            "Completed seasons only; the active partial season is excluded; players are matched by source player id across teams and seasons.",
            "Seasons with multiple source team rows are combined weighted by games played; no arbitrary team row is chosen.",
        ]),
        warnings=[],
        chart_data={
            "rows": [{
                "label": row["last"],
                "before": row["before"],
                "after": row["after"],
                "highlight": row["player_id"] in highlight_ids,
            } for row in shown],
            "before_label": before_label,
            "after_label": after_label,
            "fmt": "dec1",
            "note": "Completed seasons only; points per game before and after; player matched by source player id.",
        },
        distinctiveness=_effect_score(_z_score([row["change"] for row in rows], top["change"])),
        reliability=_reliability(len(rows), 150),
    ))


def calc_league_center_history(spec: dict, bundle: dict, config: dict) -> dict:
    window = _history_window(bundle, config, default=10)
    if not window:
        return _blocked_result(spec, "No completed seasons are cached for center history.", "blocked_missing_ingestion")
    rows = _history_player_rows(bundle)
    centers = [
        row for row in rows
        if "center" in str(row.get("position") or "").lower()
        and (safe_float(row.get("games")) or 0) > 0
    ]
    if not centers:
        return _blocked_result(spec, "No historical player-season rows with Center position are cached.", "blocked_missing_ingestion")
    labels = []
    three_points = []
    assist_points = []
    details = []
    for season in window:
        season_name = season["season"]
        label = season.get("season_label") or season_name
        team_three: dict[str, list[float]] = {}
        team_assist: dict[str, list[float]] = {}
        for row in centers:
            if row.get("season") != season_name:
                continue
            team_key = str(row.get("team") or row.get("team_short") or "team")
            three = safe_float(row.get("three_attempts_per_game"))
            assists = safe_float(row.get("assists"))
            if three is not None:
                team_three.setdefault(team_key, []).append(three)
            if assists is not None:
                team_assist.setdefault(team_key, []).append(assists)
        teams = sorted(set(team_three) | set(team_assist))
        if not teams:
            labels.append(label)
            three_points.append(None)
            assist_points.append(None)
            continue
        three_value = mean([sum(team_three.get(team, [])) for team in teams])
        assist_value = mean([sum(team_assist.get(team, [])) for team in teams])
        labels.append(label)
        three_points.append(round(three_value, 2))
        assist_points.append(round(assist_value, 2))
        details.append({
            "season": label,
            "teams": len(teams),
            "center_three": round(three_value, 2),
            "center_assists": round(assist_value, 2),
        })
    valid_labels = [label for label, value in zip(labels, three_points) if value is not None]
    if len(valid_labels) < 2:
        return _blocked_result(spec, "Fewer than two completed seasons have center three-point and assist rows.", "blocked_missing_data")
    first = details[0]
    last = details[-1]
    return _available_result(spec, _make_result(
        spec,
        headline=f"Centers Now Average {last['center_three']:.2f} Three-Point Attempts and {last['center_assists']:.2f} Assists",
        subtitle=(
            f"{first['season']} to {last['season']}: center 3PA per team game {first['center_three']:.2f} to {last['center_three']:.2f}; "
            f"assists {first['center_assists']:.2f} to {last['center_assists']:.2f}."
        ),
        findings=[
            f"{first['season']}: {first['center_three']:.2f} center 3PA and {first['center_assists']:.2f} center assists per team game.",
            f"{last['season']}: {last['center_three']:.2f} center 3PA and {last['center_assists']:.2f} center assists per team game.",
            f"Change: {last['center_three'] - first['center_three']:+.2f} 3PA and {last['center_assists'] - first['center_assists']:+.2f} assists per team game.",
        ],
        sample_count=f"{len(details)} completed seasons",
        sample_rest=f"{first['season']} to {last['season']} · centers only",
        units="three-point attempts and assists per team game",
        qualifications=_base_qualifications(spec, config, None, [
            "Completed seasons only; the active partial season is excluded; center rows use the source position_title.",
            "Each season sums center player per-game averages within each team, then averages across teams; no missing center split is invented.",
        ]),
        warnings=[],
        chart_data={
            "x_labels": labels,
            "series": [
                {"label": "Center 3PA per team game", "color": "var(--primary)", "points": three_points, "highlight": True},
                {"label": "Center assists per team game", "color": "var(--highlight)", "points": assist_points, "highlight": True},
            ],
            "legend": True,
            "x_label": "COMPLETED SEASON",
            "x_label_step": 2 if len(labels) > 8 else 1,
            "y_label": "PER TEAM GAME",
            "fmt": "dec2",
            "note": "Completed seasons only; per-team game averages across teams with center rows.",
        },
        distinctiveness=_effect_score(abs(last["center_three"] - first["center_three"]) * 10 + abs(last["center_assists"] - first["center_assists"]) * 10),
        reliability=90,
    ))


# ---------------------------------------------------------------------------
# Matchup / split / record calculators
# ---------------------------------------------------------------------------

def _matchup_teams(spec: dict, bundle: dict, config: dict):
    game, home, away = _fixture(bundle, config)
    if not game or not home or not away:
        return None
    return game, home, away


def _matchup_players(bundle: dict, home: dict, away: dict, config: dict):
    return _filter_players(bundle, config, team_ids={home["id"], away["id"]})


def calc_matchup_player_scatter(spec: dict, bundle: dict, config: dict) -> dict:
    return calc_player_scatter(spec, bundle, config)


def calc_matchup_position_shares(spec: dict, bundle: dict, config: dict) -> dict:
    game, home, away = _matchup_teams(spec, bundle, config)
    if not game:
        return _blocked_result(spec, "No confirmed fixture is available for this Sunday idea.", "blocked_missing_data")
    segments = [
        {"key": "guard_share", "label": "Guards", "color": "var(--primary)"},
        {"key": "forward_share", "label": "Forwards", "color": "var(--highlight)"},
        {"key": "center_share", "label": "Centers", "color": "var(--secondary)"},
    ]
    rows = [
        {"label": home["short"], "values": home.get("shares") or {}, "highlight": True},
        {"label": away["short"], "values": away.get("shares") or {}},
    ]
    home_guard = (home.get("shares") or {}).get("guard_share") or 0
    away_guard = (away.get("shares") or {}).get("guard_share") or 0
    return _available_result(spec, _make_result(
        spec,
        headline=f"{home['short']} vs {away['short']}: Where the Points Come From",
        subtitle=f"Guard scoring share: {home_guard*100:.1f}% vs {away_guard*100:.1f}%.",
        findings=[
            f"{home['short']}: G {(home['shares'].get('guard_share') or 0)*100:.1f}% · F {(home['shares'].get('forward_share') or 0)*100:.1f}% · C {(home['shares'].get('center_share') or 0)*100:.1f}%.",
            f"{away['short']}: G {(away['shares'].get('guard_share') or 0)*100:.1f}% · F {(away['shares'].get('forward_share') or 0)*100:.1f}% · C {(away['shares'].get('center_share') or 0)*100:.1f}%.",
        ],
        sample_count="2 teams",
        sample_rest=f"confirmed fixture · {bundle['source']['season_label']}",
        units="share of positional scoring",
        qualifications=_base_qualifications(spec, config, game),
        warnings=[],
        chart_data={"rows": rows, "segments": segments, "note": ""},
        distinctiveness=_effect_score(abs(home_guard - away_guard) * 10),
        reliability=85,
        game=game,
    ))


def calc_league_position_shares(spec: dict, bundle: dict, config: dict) -> dict:
    game, home, away = _matchup_teams(spec, bundle, config)
    teams = _filter_teams(bundle, config)
    segments = [
        {"key": "guard_share", "label": "Guards", "color": "var(--primary)"},
        {"key": "forward_share", "label": "Forwards", "color": "var(--highlight)"},
        {"key": "center_share", "label": "Centers", "color": "var(--secondary)"},
    ]
    rows = []
    for team in teams:
        rows.append({"label": team["short"], "values": team.get("shares") or {},
                     "highlight": bool(game and team["id"] in (home["id"], away["id"]))})
    if not rows:
        return _blocked_result(spec, "No team positional shares are available.", "blocked_missing_data")
    return _available_result(spec, _make_result(
        spec,
        headline="Where the League's Points Come From",
        subtitle=f"{len(rows)} teams · positional scoring shares · selected matchup highlighted.",
        findings=[f"{row['label']}: G {(row['values'].get('guard_share') or 0)*100:.1f}% · F {(row['values'].get('forward_share') or 0)*100:.1f}% · C {(row['values'].get('center_share') or 0)*100:.1f}%." for row in rows[:3]],
        sample_count=f"{len(rows)} teams",
        sample_rest=f"min 5 completed games · {bundle['source']['season_label']}",
        units="share of positional scoring",
        qualifications=_base_qualifications(spec, config, game),
        warnings=[],
        chart_data={"rows": rows, "segments": segments, "note": ""},
        distinctiveness=70,
        reliability=_reliability(len(rows), 20),
        game=game,
    ))


def calc_matchup_allowed_position_shares(spec: dict, bundle: dict, config: dict) -> dict:
    game, home, away = _matchup_teams(spec, bundle, config)
    if not game:
        return _blocked_result(spec, "No confirmed fixture is available for this Sunday idea.", "blocked_missing_data")
    segments = [
        {"key": "allowed_guard_share", "label": "Guards", "color": "var(--primary)"},
        {"key": "allowed_forward_share", "label": "Forwards", "color": "var(--highlight)"},
        {"key": "allowed_center_share", "label": "Centers", "color": "var(--secondary)"},
    ]
    rows = [
        {"label": home["short"], "values": home.get("shares") or {}, "highlight": True},
        {"label": away["short"], "values": away.get("shares") or {}},
    ]
    return _available_result(spec, _make_result(
        spec,
        headline=f"{home['short']} vs {away['short']}: Where They Can Be Hurt",
        subtitle=f"Opponent scoring shares by position; guard allowance {((home['shares'].get('allowed_guard_share') or 0)*100):.1f}% vs {((away['shares'].get('allowed_guard_share') or 0)*100):.1f}%.",
        findings=[
            f"{home['short']} allow G {(home['shares'].get('allowed_guard_share') or 0)*100:.1f}% · F {(home['shares'].get('allowed_forward_share') or 0)*100:.1f}% · C {(home['shares'].get('allowed_center_share') or 0)*100:.1f}%.",
            f"{away['short']} allow G {(away['shares'].get('allowed_guard_share') or 0)*100:.1f}% · F {(away['shares'].get('allowed_forward_share') or 0)*100:.1f}% · C {(away['shares'].get('allowed_center_share') or 0)*100:.1f}%.",
        ],
        sample_count="2 teams",
        sample_rest=f"confirmed fixture · {bundle['source']['season_label']}",
        units="share of opponent positional scoring; team-possession denominator",
        qualifications=_base_qualifications(spec, config, game),
        warnings=[],
        chart_data={"rows": rows, "segments": segments, "note": ""},
        distinctiveness=75,
        reliability=85,
        game=game,
    ))


def calc_matchup_position_edge(spec: dict, bundle: dict, config: dict) -> dict:
    game, home, away = _matchup_teams(spec, bundle, config)
    if not game:
        return _blocked_result(spec, "No confirmed fixture is available for this Sunday idea.", "blocked_missing_data")
    position = spec["params"]["position"]
    key = f"{position}_points_per_possession"
    allowed_key = f"allowed_{position}_points_per_possession"
    home_off = safe_float((home.get("positional") or {}).get(key))
    away_allow = safe_float((away.get("positional") or {}).get(allowed_key))
    away_off = safe_float((away.get("positional") or {}).get(key))
    home_allow = safe_float((home.get("positional") or {}).get(allowed_key))
    if any(value is None for value in (home_off, away_allow, away_off, home_allow)):
        return _blocked_result(spec, f"The confirmed fixture is missing one of the {position} positional values.", "blocked_missing_data")
    label = position.title()
    date_label = m3._date_label(game.get("date"))
    fixture_label = f"{home['short']} vs {away['short']} · {date_label} · Round {game.get('round')}"
    rows = [
        {
            "label": home["short"],
            "mark": home["mark"],
            "meta": f"HOME vs {away['short']} · {date_label}",
            "left": home_off,
            "right": away_allow,
            "highlight": True,
        },
        {
            "label": away["short"],
            "mark": away["mark"],
            "meta": f"AWAY at {home['short']} · {date_label}",
            "left": away_off,
            "right": home_allow,
            "highlight": True,
        },
    ]
    return _available_result(spec, _make_result(
        spec,
        headline=f"{home['short']} vs {away['short']}: The {label} Matchup",
        subtitle=(
            f"{home['short']} score {m4_charts.fmt_value(home_off, 'dec3')} {label.lower()} points per possession; "
            f"{away['short']} allow {m4_charts.fmt_value(away_allow, 'dec3')}. "
            f"{away['short']} score {m4_charts.fmt_value(away_off, 'dec3')}; {home['short']} allow {m4_charts.fmt_value(home_allow, 'dec3')}."
        ),
        findings=[
            f"{fixture_label}.",
            f"{home['short']} {label.lower()} offense: {m4_charts.fmt_value(home_off, 'dec3')}; {away['short']} allow {m4_charts.fmt_value(away_allow, 'dec3')}.",
            f"{away['short']} {label.lower()} offense: {m4_charts.fmt_value(away_off, 'dec3')}; {home['short']} allow {m4_charts.fmt_value(home_allow, 'dec3')}.",
        ],
        sample_count="2 teams",
        sample_rest=f"completed games only · confirmed fixture {date_label}",
        units="points per team possession; positional denominator",
        qualifications=_base_qualifications(spec, config, game),
        warnings=[],
        chart_data={
            "rows": rows,
            "fixture": fixture_label.upper(),
            "large": True,
            "scale_label": f"{label.upper()} POINTS PER POSSESSION",
            "left_label": f"OWN {label.upper()}",
            "right_label": f"OPPONENT {label.upper()} ALLOWS",
            "fmt": "dec3",
            "note": "Points per team possession; both teams use the same scale.",
        },
        distinctiveness=_effect_score(abs(home_off - away_allow) * 40),
        reliability=85,
        game=game,
    ))


def calc_matchup_team_radar(spec: dict, bundle: dict, config: dict) -> dict:
    game, home, away = _matchup_teams(spec, bundle, config)
    if not game:
        return _blocked_result(spec, "No confirmed fixture is available for this Sunday idea.", "blocked_missing_data")
    metrics = [
        ("ppp", "PTS/POSS", True), ("allowed_ppp", "ALLOWED/POSS", False), ("efg", "EFG%", True),
        ("tov_pct", "TOV%", False), ("orb_pct", "ORB%", True), ("three_rate", "3PA share", True),
    ]
    teams = bundle.get("teams") or []
    values = {key: [_team_metric(team, key) for team in teams] for key, _, _ in metrics}
    profiles = []
    for team, color in ((home, "var(--primary)"), (away, "var(--highlight)")):
        profiles.append({
            "label": team["short"],
            "color": color,
            "values": [_pct_rank([value for value in values[key] if value is not None], _team_metric(team, key), higher) for key, _, higher in metrics],
        })
    return _available_result(spec, _make_result(
        spec,
        headline=f"{home['short']} vs {away['short']}: The DNA Test",
        subtitle=f"Percentile profiles across six team traits · {home['short']} vs {away['short']}.",
        findings=[f"{profile['label']}: " + ", ".join(f"{label} {value:.0f}" for (_, label, _), value in zip(metrics, profile["values"])) for profile in profiles],
        sample_count="2 teams",
        sample_rest=f"percentile ranks among {len(teams)} teams · {bundle['source']['season_label']}",
        units="percentile (0–100; higher is better)",
        qualifications=_base_qualifications(spec, config, game),
        warnings=[],
        chart_data={"axes": [label for _, label, _ in metrics], "profiles": profiles, "note": "Percentiles rank the 20 current teams; higher is better."},
        distinctiveness=_effect_score(_z_score([team.get("ppp_diff") or 0 for team in teams], (home.get("ppp_diff") or 0) - (away.get("ppp_diff") or 0))),
        reliability=88,
        game=game,
    ))


def calc_matchup_quadrant(spec: dict, bundle: dict, config: dict) -> dict:
    game, home, away = _matchup_teams(spec, bundle, config)
    params = spec["params"]
    teams = _filter_teams(bundle, config)
    rows = [{"team": team, "x": _team_metric(team, params["x"]), "y": _team_metric(team, params["y"])} for team in teams]
    rows = [row for row in rows if row["x"] is not None and row["y"] is not None]
    if not rows:
        return _blocked_result(spec, "No team has both PPP differential and win percentage.", "blocked_missing_data")
    xs = [row["x"] for row in rows]
    ys = [row["y"] for row in rows]
    x_med = sorted(xs)[len(xs) // 2]
    y_med = sorted(ys)[len(ys) // 2]
    highlight_ids = {home["id"], away["id"]} if home and away else set()
    labels = {row["team"]["id"]: row["team"]["short"] for row in rows if row["team"]["id"] in highlight_ids}
    points = [
        {"label": labels.get(row["team"]["id"]), "x": row["x"], "y": row["y"] * 100 if params["y"] == "win_pct" else row["y"], "highlight": row["team"]["id"] in highlight_ids}
        for row in rows
    ]
    y_key = params["y"]
    y_multiplier = 100 if y_key == "win_pct" else 1
    x_multiplier = 1
    return _available_result(spec, _make_result(
        spec,
        headline=f"{home['short']} vs {away['short']}: Beyond the Standings",
        subtitle=f"PPP differential per 100 vs win %; median lines at {x_med:+.1f} and {y_med*100:.1f}%.",
        findings=[f"{row['team']['short']}: {row['x']:+.1f} per 100, {row['y']*100:.1f}% wins." for row in sorted(rows, key=lambda row: row["x"], reverse=True)[:3]],
        sample_count=f"{len(rows)} teams",
        sample_rest=f"{bundle['source']['season_label']} · completed games only",
        units="PPP differential per 100; win %",
        qualifications=_base_qualifications(spec, config, game),
        warnings=[],
        chart_data={
            "points": points,
            "x_label": params["x_label"],
            "y_label": params["y_label"],
            "x_fmt": "signed1",
            "y_fmt": "raw1",
            "reference_lines": [{"axis": "x", "value": x_med}, {"axis": "y", "value": y_med * y_multiplier}],
            "quadrant_labels": [
                {"text": "Efficient winners", "side": "right", "corner": "top"},
                {"text": "Winning without efficiency", "side": "left", "corner": "top"},
                {"text": "Efficient, still losing", "side": "right", "corner": "bottom"},
                {"text": "Rebuild zone", "side": "left", "corner": "bottom"},
            ],
            "note": "Median lines split the league into four quadrants.",
        },
        distinctiveness=_effect_score(abs((home.get("ppp_diff") or 0) - (away.get("ppp_diff") or 0)) * 10),
        reliability=_reliability(len(rows), 20),
        game=game,
    ))


def calc_matchup_rolling(spec: dict, bundle: dict, config: dict, metric: str, reference_key: str, label: str) -> dict:
    game, home, away = _matchup_teams(spec, bundle, config)
    if not game:
        return _blocked_result(spec, "No confirmed fixture is available for this Sunday idea.", "blocked_missing_data")
    series = []
    references = []
    for team, color in ((home, "var(--primary)"), (away, "var(--highlight)")):
        logs = _team_window(bundle, team["id"])[-5:]
        points = []
        for log in logs:
            off = log["stats"].get("offensive_rating")
            deff = log["stats"].get("defensive_rating")
            if metric == "ppp" and off is not None:
                points.append(off / 100)
            elif metric == "allowed_ppp" and deff is not None:
                points.append(deff / 100)
            elif metric == "ppp_diff" and off is not None and deff is not None:
                points.append((off - deff) / 100)
            else:
                points.append(None)
        series.append({"label": team["short"], "color": color, "points": points, "highlight": True})
        reference = _team_metric(team, reference_key)
        if reference is not None:
            references.append({"value": reference, "label": f"{team['short']} season", "color": color})
    if not any(any(value is not None for value in item["points"]) for item in series):
        return _blocked_result(spec, "No completed game logs are available for the selected teams.", "blocked_missing_data")
    latest_home = next((value for value in reversed(series[0]["points"]) if value is not None), None)
    latest_away = next((value for value in reversed(series[1]["points"]) if value is not None), None)
    return _available_result(spec, _make_result(
        spec,
        headline=f"{home['short']} vs {away['short']}: {label}",
        subtitle=f"Last five completed games: {home['short']} {m4_charts.fmt_value(latest_home, 'dec2')}, {away['short']} {m4_charts.fmt_value(latest_away, 'dec2')}.",
        findings=[f"{home['short']} last five: {', '.join(m4_charts.fmt_value(v, 'dec2') for v in series[0]['points'] if v is not None)}.", f"{away['short']} last five: {', '.join(m4_charts.fmt_value(v, 'dec2') for v in series[1]['points'] if v is not None)}."],
        sample_count="5 games each",
        sample_rest=f"completed games only · {bundle['source']['season_label']}",
        units="PPP; PPP allowed; PPP differential per 100",
        qualifications=_base_qualifications(spec, config, game),
        warnings=[],
        chart_data={
            "x_labels": ["G1", "G2", "G3", "G4", "G5"],
            "series": series,
            "references": references,
            "x_label": "GAME ORDER · OLDEST → NEWEST",
            "y_label": label.upper(),
            "fmt": "dec2",
            "note": "Dashed lines are season references.",
        },
        distinctiveness=_effect_score(abs((latest_home or 0) - (latest_away or 0)) * 30),
        reliability=82,
        game=game,
    ))


def calc_matchup_form_vs_season(spec: dict, bundle: dict, config: dict) -> dict:
    return calc_matchup_rolling(spec, bundle, config, "ppp", "ppp", "Two Offenses in Form?")


def calc_matchup_rolling_allowed_ppp(spec: dict, bundle: dict, config: dict) -> dict:
    return calc_matchup_rolling(spec, bundle, config, "allowed_ppp", "allowed_ppp", "A Defense on the Rise?")


def calc_matchup_rolling_ppp_diff(spec: dict, bundle: dict, config: dict) -> dict:
    return calc_matchup_rolling(spec, bundle, config, "ppp_diff", "ppp_diff_per100", "Momentum Shift")


def calc_team_quarter_range(spec: dict, bundle: dict, config: dict) -> dict:
    game, home, away = _matchup_teams(spec, bundle, config)
    if not game:
        return _blocked_result(spec, "No confirmed fixture is available for this Sunday idea.", "blocked_missing_data")
    quarter = int(spec["params"].get("quarter", 4))
    rows = []
    for team in (home, away):
        margins = [log["quarter_margins"][quarter - 1] for log in _team_window(bundle, team["id"]) if log.get("quarter_margins")]
        if not margins:
            continue
        rows.append({"label": team["short"], "mean": mean(margins), "low": min(margins), "high": max(margins), "highlight": True})
    if not rows:
        return _blocked_result(spec, "No quarter splits are available for the selected teams.", "blocked_missing_data")
    quarter_label = {1: "First", 4: "Fourth"}.get(quarter, f"Q{quarter}")
    return _available_result(spec, _make_result(
        spec,
        headline=f"{home['short']} vs {away['short']}: Who Wins the {quarter_label}?",
        subtitle=f"Average Q{quarter} margin: {home['short']} {rows[0]['mean']:+.1f}, {away['short']} {rows[1]['mean']:+.1f}.",
        findings=[f"{row['label']}: {row['mean']:+.1f} average, range {row['low']:+.0f} to {row['high']:+.0f}." for row in rows],
        sample_count=f"{len(_team_window(bundle, home['id']))} games each",
        sample_rest=f"completed games only · {bundle['source']['season_label']}",
        units="quarter scoring margin (points)",
        qualifications=_base_qualifications(spec, config, game),
        warnings=[],
        chart_data={"rows": rows, "fmt": "signed1", "note": "Bars show the regulation game-level range; the dot is the mean. Overtime points are excluded from quarter margins."},
        distinctiveness=_effect_score(abs(rows[0]["mean"] - rows[1]["mean"]) / 3),
        reliability=80,
        game=game,
    ))


def calc_team_half_split(spec: dict, bundle: dict, config: dict) -> dict:
    game, home, away = _matchup_teams(spec, bundle, config)
    if not game:
        return _blocked_result(spec, "No confirmed fixture is available for this Sunday idea.", "blocked_missing_data")
    groups = []
    for team in (home, away):
        logs = _team_window(bundle, team["id"])
        first = [log["half_margins"][0] for log in logs if log.get("half_margins")]
        second = [log["half_margins"][1] for log in logs if log.get("half_margins")]
        groups.append({"label": team["short"], "bars": [
            {"label": "1st half", "value": mean(first) if first else 0},
            {"label": "2nd half", "value": mean(second) if second else 0},
        ]})
    return _available_result(spec, _make_result(
        spec,
        headline=f"{home['short']} vs {away['short']}: After the Break",
        subtitle=f"Average half margins: {home['short']} {groups[0]['bars'][0]['value']:+.1f} / {groups[0]['bars'][1]['value']:+.1f}; {away['short']} {groups[1]['bars'][0]['value']:+.1f} / {groups[1]['bars'][1]['value']:+.1f}.",
        findings=[f"{group['label']}: first half {group['bars'][0]['value']:+.1f}, second half {group['bars'][1]['value']:+.1f}." for group in groups],
        sample_count=f"{len(_team_window(bundle, home['id']))} games each",
        sample_rest=f"completed games only · {bundle['source']['season_label']}",
        units="average half scoring margin (points)",
        qualifications=_base_qualifications(spec, config, game),
        warnings=[],
        chart_data={"groups": groups, "fmt": "signed1", "note": "Halves are Q1+Q2 and Q3+Q4 (regulation only); overtime points are excluded."},
        distinctiveness=_effect_score(abs(groups[0]["bars"][1]["value"] - groups[1]["bars"][1]["value"]) / 3),
        reliability=82,
        game=game,
    ))


def _record_rows(rows: list[dict], columns: list[str]) -> dict:
    return {
        "columns": columns,
        "rows": [{"cells": row["cells"], "highlight": row.get("highlight", False)} for row in rows],
        "note": "",
    }


def calc_team_home_away_records(spec: dict, bundle: dict, config: dict) -> dict:
    game, home, away = _matchup_teams(spec, bundle, config)
    if not game:
        return _blocked_result(spec, "No confirmed fixture is available for this Sunday idea.", "blocked_missing_data")
    def record(team, is_home):
        logs = [log for log in _team_window(bundle, team["id"]) if log.get("is_home") == is_home]
        wins = sum(1 for log in logs if log["win"])
        return wins, len(logs) - wins, len(logs)
    hw, hl, hg = record(home, True)
    aw, al, ag = record(away, False)
    rows = [
        {"cells": [home["short"], "Home", str(hw), str(hl), f"{hw/hg*100:.0f}%" if hg else "—"], "highlight": True},
        {"cells": [away["short"], "Road", str(aw), str(al), f"{aw/ag*100:.0f}%" if ag else "—"], "highlight": True},
    ]
    return _available_result(spec, _make_result(
        spec,
        headline=f"{home['short']} vs {away['short']}: Home Advantage",
        subtitle=f"{home['short']} are {hw}–{hl} at home; {away['short']} are {aw}–{al} on the road.",
        findings=[f"{home['short']} home record: {hw}–{hl}.", f"{away['short']} road record: {aw}–{al}."],
        sample_count=f"{hg} home / {ag} road games",
        sample_rest=f"completed games only · {bundle['source']['season_label']}",
        units="wins, losses, win %",
        qualifications=_base_qualifications(spec, config, game),
        warnings=[],
        chart_data=_record_rows(rows, ["TEAM", "SPLIT", "W", "L", "WIN%"]),
        distinctiveness=60,
        reliability=_reliability(min(hg, ag), 10),
        game=game,
    ))


def calc_team_home_away_ppp(spec: dict, bundle: dict, config: dict) -> dict:
    game, home, away = _matchup_teams(spec, bundle, config)
    if not game:
        return _blocked_result(spec, "No confirmed fixture is available for this Sunday idea.", "blocked_missing_data")
    visitor = away
    logs = _team_window(bundle, visitor["id"])
    home_logs = [log for log in logs if log.get("is_home")]
    road_logs = [log for log in logs if not log.get("is_home")]
    home_ppp = mean([log["stats"]["offensive_rating"] / 100 for log in home_logs if log["stats"].get("offensive_rating") is not None]) if home_logs else None
    road_ppp = mean([log["stats"]["offensive_rating"] / 100 for log in road_logs if log["stats"].get("offensive_rating") is not None]) if road_logs else None
    groups = [{"label": visitor["short"], "bars": [{"label": "Home PPP", "value": home_ppp or 0}, {"label": "Road PPP", "value": road_ppp or 0}]}]
    return _available_result(spec, _make_result(
        spec,
        headline=f"{visitor['short']}: Can Their Offense Travel?",
        subtitle=f"Home PPP {m4_charts.fmt_value(home_ppp, 'dec3')} vs road PPP {m4_charts.fmt_value(road_ppp, 'dec3')}.",
        findings=[f"{visitor['short']} home PPP: {m4_charts.fmt_value(home_ppp, 'dec3')}.", f"Road PPP: {m4_charts.fmt_value(road_ppp, 'dec3')}."],
        sample_count=f"{len(home_logs)} home / {len(road_logs)} road games",
        sample_rest=f"completed games only · {bundle['source']['season_label']}",
        units="points per possession",
        qualifications=_base_qualifications(spec, config, game),
        warnings=[],
        chart_data={"groups": groups, "fmt": "dec3", "note": "Visitor offense split by venue."},
        distinctiveness=_effect_score(abs((home_ppp or 0) - (road_ppp or 0)) * 20),
        reliability=_reliability(min(len(home_logs), len(road_logs)), 8),
        game=game,
    ))


def calc_team_home_away_allowed_ppp(spec: dict, bundle: dict, config: dict) -> dict:
    game, home, away = _matchup_teams(spec, bundle, config)
    if not game:
        return _blocked_result(spec, "No confirmed fixture is available for this Sunday idea.", "blocked_missing_data")
    host = home
    logs = _team_window(bundle, host["id"])
    home_logs = [log for log in logs if log.get("is_home")]
    road_logs = [log for log in logs if not log.get("is_home")]
    def avg_allowed(rows):
        values = [log["stats"]["defensive_rating"] / 100 for log in rows if log["stats"].get("defensive_rating") is not None]
        return mean(values) if values else None
    home_allowed = avg_allowed(home_logs)
    road_allowed = avg_allowed(road_logs)
    groups = [{"label": host["short"], "bars": [{"label": "Home allowed", "value": home_allowed or 0}, {"label": "Road allowed", "value": road_allowed or 0}]}]
    return _available_result(spec, _make_result(
        spec,
        headline=f"{host['short']}: Fortress or Illusion?",
        subtitle=f"Home allowed PPP {m4_charts.fmt_value(home_allowed, 'dec3')} vs road {m4_charts.fmt_value(road_allowed, 'dec3')}.",
        findings=[f"{host['short']} home allowed PPP: {m4_charts.fmt_value(home_allowed, 'dec3')}.", f"Road allowed: {m4_charts.fmt_value(road_allowed, 'dec3')}."],
        sample_count=f"{len(home_logs)} home / {len(road_logs)} road games",
        sample_rest=f"completed games only · {bundle['source']['season_label']}",
        units="points allowed per possession",
        qualifications=_base_qualifications(spec, config, game),
        warnings=[],
        chart_data={"groups": groups, "fmt": "dec3", "note": "Lower is better."},
        distinctiveness=_effect_score(abs((home_allowed or 0) - (road_allowed or 0)) * 20),
        reliability=_reliability(min(len(home_logs), len(road_logs)), 8),
        game=game,
    ))


def calc_team_close_game_records(spec: dict, bundle: dict, config: dict) -> dict:
    game, home, away = _matchup_teams(spec, bundle, config)
    if not game:
        return _blocked_result(spec, "No confirmed fixture is available for this Sunday idea.", "blocked_missing_data")
    rows = []
    for team in (home, away):
        logs = [log for log in _team_window(bundle, team["id"]) if abs(log["margin"]) <= int(spec["params"].get("max_margin", 5))]
        wins = sum(1 for log in logs if log["win"])
        rows.append({"cells": [team["short"], str(wins), str(len(logs) - wins), f"{wins/len(logs)*100:.0f}%" if logs else "—"], "highlight": True})
    return _available_result(spec, _make_result(
        spec,
        headline=f"{home['short']} vs {away['short']}: Down to the Wire",
        subtitle="Records in games decided by five points or fewer.",
        findings=[f"{row['cells'][0]}: {row['cells'][1]}–{row['cells'][2]} in close games." for row in rows],
        sample_count="games decided by ≤5",
        sample_rest=f"completed games only · {bundle['source']['season_label']}",
        units="wins, losses, win %",
        qualifications=_base_qualifications(spec, config, game),
        warnings=[] if all(int(row["cells"][1]) + int(row["cells"][2]) >= 3 for row in rows) else ["Small close-game sample for at least one team."],
        chart_data=_record_rows(rows, ["TEAM", "W", "L", "WIN%"]),
        distinctiveness=55,
        reliability=60,
        game=game,
    ))


def calc_team_comeback_records(spec: dict, bundle: dict, config: dict) -> dict:
    game, home, away = _matchup_teams(spec, bundle, config)
    if not game:
        return _blocked_result(spec, "No confirmed fixture is available for this Sunday idea.", "blocked_missing_data")
    rows = []
    for team in (home, away):
        logs = _team_window(bundle, team["id"])
        trailing = [log for log in logs if (log.get("half_margins") or [0])[0] < 0]
        wins = sum(1 for log in trailing if log["win"])
        rows.append({"cells": [team["short"], str(wins), str(len(trailing) - wins), f"{wins/len(trailing)*100:.0f}%" if trailing else "—"], "highlight": True})
    return _available_result(spec, _make_result(
        spec,
        headline=f"{home['short']} vs {away['short']}: Comeback Kings",
        subtitle="Wins after trailing at halftime.",
        findings=[f"{row['cells'][0]}: {row['cells'][1]} comeback wins from {int(row['cells'][1]) + int(row['cells'][2])} trailing-at-half games." for row in rows],
        sample_count="halftime splits",
        sample_rest=f"completed games only · {bundle['source']['season_label']}",
        units="wins, losses, comeback rate",
        qualifications=_base_qualifications(spec, config, game),
        warnings=["Comeback samples are naturally small; read the rate with the count.", "Halftime margins use regulation halves; final win/loss includes overtime."],
        chart_data=_record_rows(rows, ["TEAM", "W", "L", "RATE"]),
        distinctiveness=55,
        reliability=55,
        game=game,
    ))


def calc_team_lead_loss_records(spec: dict, bundle: dict, config: dict) -> dict:
    game, home, away = _matchup_teams(spec, bundle, config)
    if not game:
        return _blocked_result(spec, "No confirmed fixture is available for this Sunday idea.", "blocked_missing_data")
    rows = []
    for team in (home, away):
        logs = _team_window(bundle, team["id"])
        ahead = [log for log in logs if sum((log.get("quarter_margins") or [0, 0, 0, 0])[:3]) > 0]
        losses = sum(1 for log in ahead if not log["win"])
        rows.append({"cells": [team["short"], str(losses), str(len(ahead) - losses), f"{losses/len(ahead)*100:.0f}%" if ahead else "—"], "highlight": True})
    return _available_result(spec, _make_result(
        spec,
        headline=f"{home['short']} vs {away['short']}: Can They Hold a Lead?",
        subtitle="Losses when ahead after three quarters.",
        findings=[f"{row['cells'][0]}: {row['cells'][1]} losses from {int(row['cells'][1]) + int(row['cells'][2])} leads after three." for row in rows],
        sample_count="three-quarter splits",
        sample_rest=f"completed games only · {bundle['source']['season_label']}",
        units="losses, wins, loss rate",
        qualifications=_base_qualifications(spec, config, game),
        warnings=["Lead-loss samples are small; the count is shown with the rate.", "Three-quarter margins use regulation quarters; final win/loss includes overtime."],
        chart_data=_record_rows(rows, ["TEAM", "L", "W", "LOSS RATE"]),
        distinctiveness=55,
        reliability=55,
        game=game,
    ))


# ---------------------------------------------------------------------------
# Similarity / profile / quiz / composite calculators
# ---------------------------------------------------------------------------

def _standardized_distance(target_values: list[float], candidate_values: list[float], spreads: list[float]) -> float:
    total = 0.0
    count = 0
    for target, candidate, spread in zip(target_values, candidate_values, spreads):
        if target is None or candidate is None:
            continue
        total += ((target - candidate) / spread) ** 2 if spread else 0
        count += 1
    return math.sqrt(total / count) if count else 999


def calc_team_similarity(spec: dict, bundle: dict, config: dict) -> dict:
    metrics = spec["params"].get("metrics", [])
    teams = _filter_teams(bundle, config)
    if len(teams) < 3:
        return _blocked_result(spec, "Fewer than three teams are available for similarity.", "blocked_missing_data")
    values = [(team, [_team_metric(team, metric) for metric in metrics]) for team in teams]
    valid = [(team, vector) for team, vector in values if any(value is not None for value in vector)]
    if len(valid) < 3:
        return _blocked_result(spec, "Team vectors are incomplete for similarity.", "blocked_missing_data")
    spreads = []
    for index in range(len(metrics)):
        col = [vector[index] for _, vector in valid if vector[index] is not None]
        spreads.append(pstdev(col) if len(col) > 1 else 0)
    selected = config.get("highlight_team_ids") or []
    if selected:
        target = next((team for team, _ in valid if team["id"] == int(selected[0])), None)
    else:
        target = max(valid, key=lambda item: sum(abs(_z_score([v[index] for _, v in valid if v[index] is not None], item[1][index])) for index in range(len(metrics))))[0]
    target_vector = next(vector for team, vector in valid if team["id"] == target["id"])
    ranked = []
    for team, vector in valid:
        if team["id"] == target["id"]:
            continue
        ranked.append({"team": team, "distance": _standardized_distance(target_vector, vector, spreads), "vector": vector})
    ranked.sort(key=lambda item: item["distance"])
    matches = []
    for item in ranked[:5]:
        matches.append({
            "name": f"{item['team']['short']} · {item['team']['mark']}",
            "score": f"{max(0, 100 - item['distance'] * 35):.0f}%",
            "shared": [
                {"label": metrics[index].replace("_", " ").upper(), "value": m4_charts.fmt_value(item["vector"][index], _team_fmt(metrics[index]))}
                for index in range(min(3, len(metrics)))
            ],
        })
    outlier = sum(abs(value) for value in target_vector if value is not None)
    return _available_result(spec, _make_result(
        spec,
        headline=f"{target['short']} and {ranked[0]['team']['short']}: The Closest Team Twins",
        subtitle=f"Standardized distance across {len(metrics)} team metrics; nearest match {ranked[0]['team']['short']}.",
        findings=[f"{target['short']} twin: {ranked[0]['team']['short']} (distance {ranked[0]['distance']:.2f}).", f"Second: {ranked[1]['team']['short']} ({ranked[1]['distance']:.2f})." if len(ranked) > 1 else ""],
        sample_count=f"{len(valid)} teams",
        sample_rest=f"min {config.get('min_games', 5)} completed games · {bundle['source']['season_label']}",
        units="standardized Euclidean distance across team metrics",
        qualifications=_base_qualifications(spec, config, None),
        warnings=[],
        chart_data={
            "target": {
                "mark": target["mark"],
                "name": target["short"],
                "subtitle": target["name"],
                "stats": [
                    {"label": metrics[index].replace("_", " ").upper(), "value": m4_charts.fmt_value(_team_metric(target, metrics[index]), _team_fmt(metrics[index]))}
                    for index in range(min(5, len(metrics)))
                ],
            },
            "matches": matches,
            "note": "Distance is standardized; lower distance means a closer statistical twin.",
        },
        distinctiveness=_effect_score(outlier),
        reliability=_reliability(len(valid), 20),
    ))


def calc_player_similarity(spec: dict, bundle: dict, config: dict) -> dict:
    metrics = spec["params"].get("metrics", [])
    players = _filter_players(bundle, config)
    if len(players) < 3:
        return _blocked_result(spec, "Fewer than three players are available for similarity.", "blocked_missing_data")
    valid = [(player, [_player_metric(player, metric) for metric in metrics]) for player in players]
    valid = [(player, vector) for player, vector in valid if sum(1 for value in vector if value is not None) >= max(3, len(metrics) // 2)]
    if len(valid) < 3:
        return _blocked_result(spec, "Player vectors are incomplete for similarity.", "blocked_missing_data")
    spreads = []
    for index in range(len(metrics)):
        col = [vector[index] for _, vector in valid if vector[index] is not None]
        spreads.append(pstdev(col) if len(col) > 1 else 0)
    selected = config.get("highlight_player_ids") or []
    if selected:
        target = next((player for player, _ in valid if player["id"] == int(selected[0])), None)
    else:
        target = max(valid, key=lambda item: sum(abs(_z_score([v[index] for _, v in valid if v[index] is not None], item[1][index])) for index in range(len(metrics))))[0]
    target_vector = next(vector for player, vector in valid if player["id"] == target["id"])
    ranked = []
    for player, vector in valid:
        if player["id"] == target["id"]:
            continue
        ranked.append({"player": player, "distance": _standardized_distance(target_vector, vector, spreads), "vector": vector})
    ranked.sort(key=lambda item: item["distance"])
    matches = []
    for item in ranked[:5]:
        matches.append({
            "name": f"{item['player']['name']} · {item['player']['team_short']}",
            "score": f"{max(0, 100 - item['distance'] * 35):.0f}%",
            "shared": [
                {"label": metrics[index].replace("_", " ").upper(), "value": m4_charts.fmt_value(item["vector"][index], _player_fmt(metrics[index]))}
                for index in range(min(3, len(metrics)))
            ],
        })
    return _available_result(spec, _make_result(
        spec,
        headline=f"{target['last']} and {ranked[0]['player']['last']}: The Closest Player Twins",
        subtitle=f"Standardized distance across {len(metrics)} player metrics; nearest match {ranked[0]['player']['last']}.",
        findings=[f"{target['last']} twin: {ranked[0]['player']['last']} ({ranked[0]['player']['team_short']}).", f"Second: {ranked[1]['player']['last']} ({ranked[1]['player']['team_short']})." if len(ranked) > 1 else ""],
        sample_count=f"{len(valid)} players",
        sample_rest=f"min {config.get('min_minutes', 0)} MPG · {bundle['source']['season_label']}",
        units="standardized Euclidean distance across player metrics",
        qualifications=_base_qualifications(spec, config, None),
        warnings=[],
        chart_data={
            "target": {
                "mark": target["mark"],
                "name": target["last"],
                "subtitle": target["name"],
                "stats": [
                    {"label": metrics[index].replace("_", " ").upper(), "value": m4_charts.fmt_value(_player_metric(target, metrics[index]), _player_fmt(metrics[index]))}
                    for index in range(min(5, len(metrics)))
                ],
            },
            "matches": matches,
            "note": "Distance is standardized; lower distance means a closer statistical twin.",
        },
        distinctiveness=70,
        reliability=_reliability(len(valid), 150),
    ))


def calc_matchup_player_quiz(spec: dict, bundle: dict, config: dict) -> dict:
    game, home, away = _matchup_teams(spec, bundle, config)
    if not game:
        return _blocked_result(spec, "No confirmed fixture is available for this Sunday idea.", "blocked_missing_data")
    players = _matchup_players(bundle, home, away, config)
    if len(players) < 2:
        return _blocked_result(spec, "Fewer than two qualified players are available in this fixture.", "blocked_missing_data")
    metrics = ["usage_pct", "ts_pct", "score", "assists", "minutes"]
    best_pair = None
    best_distance = None
    spreads = []
    for index in range(len(metrics)):
        col = [_player_metric(player, metrics[index]) for player in players if _player_metric(player, metrics[index]) is not None]
        spreads.append(pstdev(col) if len(col) > 1 else 1)
    for index, left in enumerate(players):
        for right in players[index + 1:]:
            if left["team_id"] == right["team_id"]:
                continue
            lv = [_player_metric(left, metric) for metric in metrics]
            rv = [_player_metric(right, metric) for metric in metrics]
            if any(value is None for value in lv + rv):
                continue
            distance = _standardized_distance(lv, rv, spreads)
            if best_distance is None or distance < best_distance:
                best_distance = distance
                best_pair = (left, right)
    if not best_pair:
        return _blocked_result(spec, "No two players from the fixture have complete comparison stats.", "blocked_missing_data")
    left, right = best_pair

    def card(player, label):
        return {
            "label": label,
            "stats": [
                {"label": "Usage", "value": f"{_player_metric(player, 'usage_pct'):.1f}%"},
                {"label": "True shooting", "value": f"{_player_metric(player, 'ts_pct')*100:.1f}%"},
                {"label": "Points", "value": f"{_player_metric(player, 'score'):.1f}"},
                {"label": "Assists", "value": f"{_player_metric(player, 'assists'):.1f}"},
                {"label": "Minutes", "value": f"{_player_metric(player, 'minutes'):.1f}"},
            ],
        }

    answer = f"<b>{esc(left['name'])}</b> ({esc(left['team_short'])}) and <b>{esc(right['name'])}</b> ({esc(right['team_short'])})."
    reveal = bool(config.get("reveal_answer"))
    note = (
        "Answer revealed."
        if reveal else
        "Answer hidden until revealed."
    )
    return _available_result(spec, _make_result(
        spec,
        headline=f"{home['short']} vs {away['short']}: Blind Player Comparison",
        subtitle="Two players with similar statistical fingerprints. Read the numbers, then reveal.",
        findings=[
            f"Player A: {left['team_short']} - {_player_metric(left, 'usage_pct'):.1f}% usage.",
            f"Player B: {right['team_short']} - {_player_metric(right, 'usage_pct'):.1f}% usage.",
            "The reveal control shows the identities; the default preview hides them.",
        ],
        sample_count="2 players",
        sample_rest=f"qualified players from the confirmed fixture - {bundle['source']['season_label']}",
        units="usage %, true shooting %, points, assists, minutes",
        qualifications=_base_qualifications(spec, config, game),
        warnings=[],
        chart_data={
            "left": card(left, "Player A"),
            "right": card(right, "Player B"),
            "answer": answer,
            "reveal": reveal,
            "note": note,
        },
        distinctiveness=75,
        reliability=70,
        game=game,
    ))


def calc_team_clue_reveal(spec: dict, bundle: dict, config: dict) -> dict:
    teams = _filter_teams(bundle, config)
    if not teams:
        return _blocked_result(spec, "No team data is available for clues.", "blocked_missing_data")
    selected = config.get("highlight_team_ids") or []
    target = next((team for team in teams if team["id"] == int(selected[0])), None) if selected else max(
        teams, key=lambda team: abs(team.get("ppp_diff") or 0)
    )
    all_ppp = [_team_metric(team, "ppp_diff_per100") for team in teams if _team_metric(team, "ppp_diff_per100") is not None]
    all_pace = [_team_metric(team, "pace") for team in teams if _team_metric(team, "pace") is not None]
    all_three = [_team_metric(team, "three_rate") for team in teams if _team_metric(team, "three_rate") is not None]
    ppp = _team_metric(target, "ppp_diff_per100")
    pace = _team_metric(target, "pace")
    three = _team_metric(target, "three_rate")
    def ordinal(value: float) -> str:
        number = int(round(value))
        if number <= 0:
            return "lowest"
        if 10 <= number % 100 <= 20:
            suffix = "th"
        else:
            suffix = {1: "st", 2: "nd", 3: "rd"}.get(number % 10, "th")
        return f"{number}{suffix}"

    clues = [
        f"This team's points-per-possession differential is {ppp:+.1f} per 100 - {ordinal(_pct_rank(all_ppp, ppp))} percentile.",
        f"They play at {pace:.1f} pace - {ordinal(_pct_rank(all_pace, pace))} percentile.",
        f"{three*100:.1f}% of their field-goal attempts come from three - {ordinal(_pct_rank(all_three, three))} percentile.",
    ]
    reveal = bool(config.get("reveal_answer"))
    return _available_result(spec, _make_result(
        spec,
        headline="Guess the Team: Three Clues",
        subtitle="Three percentile clues from the current season. The team identity stays hidden until you reveal it.",
        findings=clues,
        sample_count=f"{len(teams)} teams",
        sample_rest=f"min {config.get('min_games', 5)} completed games - {bundle['source']['season_label']}",
        units="percentiles among current teams",
        qualifications=_base_qualifications(spec, config, None),
        warnings=[],
        chart_data={
            "clues": clues,
            "answer": f"<b>{esc(target['name'])}</b>",
            "reveal": reveal,
            "note": (
                "Answer revealed."
                if reveal else
                "Answer hidden until revealed."
            ),
        },
        distinctiveness=_effect_score(_z_score(all_ppp, ppp)),
        reliability=85,
    ))


def calc_team_outlier_profile(spec: dict, bundle: dict, config: dict) -> dict:
    teams = _filter_teams(bundle, config)
    metrics = ["ppp", "allowed_ppp", "pace", "efg", "tov_pct", "orb_pct", "three_rate"]
    columns = {metric: [_team_metric(team, metric) for team in teams if _team_metric(team, metric) is not None] for metric in metrics}
    def distance(team):
        total = 0
        for metric in metrics:
            value = _team_metric(team, metric)
            total += abs(_z_score(columns[metric], value))
        return total
    target = max(teams, key=distance)
    stats = []
    for metric in metrics:
        value = _team_metric(target, metric)
        higher = metric not in ("allowed_ppp", "tov_pct")
        stats.append({
            "label": metric.replace("_", " ").upper(),
            "value": m4_charts.fmt_value(value, _team_fmt(metric)),
            "percentile": _pct_rank(columns[metric], value, higher),
        })
    return _available_result(spec, _make_result(
        spec,
        headline=f"{target['short']} Is the League's Biggest Outlier",
        subtitle=f"Largest standardized distance from the league average across {len(metrics)} team traits.",
        findings=[f"{target['short']} {stat['label'].lower()}: {stat['value']} ({stat['percentile']:.0f}th percentile)." for stat in stats[:3]],
        sample_count=f"{len(teams)} teams",
        sample_rest=f"{bundle['source']['season_label']} · completed games only",
        units="percentile ranks",
        qualifications=_base_qualifications(spec, config, None),
        warnings=[],
        chart_data={"mark": target["mark"], "name": target["short"], "subtitle": target["name"], "stats": stats, "note": "Percentile bars rank the 20 current teams."},
        distinctiveness=_effect_score(distance(target) / 2),
        reliability=_reliability(len(teams), 20),
    ))


def calc_team_perfect_player(spec: dict, bundle: dict, config: dict) -> dict:
    players = _filter_players(bundle, config)
    categories = [
        ("True shooting", "ts_pct", lambda player: _player_metric(player, "ts_pct") * 100, "raw1"),
        ("Usage", "usage_pct", lambda player: _player_metric(player, "usage_pct"), "raw1"),
        ("Assists / 40", "assists_per_40", lambda player: _player_metric(player, "assists_per_40"), "dec1"),
        ("Rebounds / 40", "rebounds_per_40", lambda player: _player_metric(player, "rebounds_per_40"), "dec1"),
        ("Stocks / 40", "stocks_per_40", lambda player: _player_metric(player, "stocks_per_40"), "dec1"),
    ]
    rows = []
    for label, key, getter, fmt in categories:
        eligible = [player for player in players if getter(player) is not None]
        if not eligible:
            continue
        winner = max(eligible, key=getter)
        rows.append({"label": label, "winner": winner["last"], "team": winner["team_short"], "value": m4_charts.fmt_value(getter(winner), fmt)})
    if not rows:
        return _blocked_result(spec, "No player qualifies for the composite categories.", "blocked_missing_data")
    return _available_result(spec, _make_result(
        spec,
        headline="Build the Perfect Player",
        subtitle="Category leaders combined into one fictional profile. No player is claimed to be this composite.",
        findings=[f"{row['label']}: {row['winner']} ({row['team']}) {row['value']}." for row in rows],
        sample_count=f"{len(players)} players",
        sample_rest=f"min {config.get('min_minutes', 0)} MPG · {bundle['source']['season_label']}",
        units="mixed category units shown per card",
        qualifications=_base_qualifications(spec, config, None, ["Fictional composite; category leaders are real."]),
        warnings=["The composite profile is fictional by design; each category winner is real."],
        chart_data={"categories": rows, "note": "A fictional composite assembled from real category leaders."},
        distinctiveness=78,
        reliability=_reliability(len(players), 100),
    ))


def calc_team_one_stat(spec: dict, bundle: dict, config: dict) -> dict:
    teams = _filter_teams(bundle, config)
    metrics = spec["params"].get("metrics", [])
    columns = {metric: [_team_metric(team, metric) for team in teams if _team_metric(team, metric) is not None] for metric in metrics}
    cards = []
    for team in teams:
        best_metric, best_value, best_z = None, None, 0
        for metric in metrics:
            value = _team_metric(team, metric)
            z = abs(_z_score(columns[metric], value))
            if value is not None and z > best_z:
                best_metric, best_value, best_z = metric, value, z
        if best_metric is None:
            continue
        cards.append({
            "team": team["short"],
            "value": m4_charts.fmt_value(best_value, _team_fmt(best_metric)),
            "label": best_metric.replace("_", " ").upper(),
            "highlight": best_z >= 1.2,
        })
    if not cards:
        return _blocked_result(spec, "No team has a distinctive metric.", "blocked_missing_data")
    return _available_result(spec, _make_result(
        spec,
        headline="One Stat per Team",
        subtitle=f"Each team's largest standardized deviation across {len(metrics)} team metrics.",
        findings=[f"{card['team']}: {card['label']} {card['value']}." for card in cards[:4]],
        sample_count=f"{len(cards)} teams",
        sample_rest=f"{bundle['source']['season_label']} · completed games only",
        units="metric shown per card",
        qualifications=_base_qualifications(spec, config, None),
        warnings=[],
        chart_data={"cards": cards, "note": "One distinctive team stat per card; highlight marks a ≥1.2 SD deviation."},
        distinctiveness=75,
        reliability=_reliability(len(cards), 20),
    ))


# ---------------------------------------------------------------------------
# Dispatch and evidence
# ---------------------------------------------------------------------------

CALCULATORS = {
    "team_scatter": calc_team_scatter,
    "team_paired": calc_team_paired,
    "team_ranked": calc_team_ranked,
    "team_history_slope": calc_team_history_slope,
    "team_history_table": calc_team_history_table,
    "team_history_position_shares": calc_team_history_position_shares,
    "team_history_ranked": calc_team_history_ranked,
    "league_pace_history": calc_league_pace_history,
    "league_three_history": calc_league_three_history,
    "league_timeline": calc_league_timeline,
    "league_ppp_history": calc_league_timeline,
    "player_scatter": calc_player_scatter,
    "matchup_player_scatter": calc_matchup_player_scatter,
    "player_ranked": calc_player_ranked,
    "player_vs_team_ts": calc_player_vs_team_ts,
    "player_ast_usage_history": calc_player_ast_usage_history,
    "player_career_ast": calc_player_career_ast,
    "player_career_minutes": calc_player_career_minutes,
    "player_career_ts": calc_player_career_ts,
    "player_career_scoring": calc_player_career_scoring,
    "player_peak_profile": calc_player_peak_profile,
    "player_age_similarity": calc_player_age_similarity,
    "player_history_ts_ranked": calc_player_history_ts_ranked,
    "player_shot_table": calc_player_shot_table,
    "player_50_40_90": calc_player_50_40_90,
    "matchup_position_shares": calc_matchup_position_shares,
    "league_position_shares": calc_league_position_shares,
    "matchup_allowed_position_shares": calc_matchup_allowed_position_shares,
    "matchup_position_edge": calc_matchup_position_edge,
    "matchup_form_vs_season": calc_matchup_form_vs_season,
    "matchup_rolling_allowed_ppp": calc_matchup_rolling_allowed_ppp,
    "matchup_rolling_ppp_diff": calc_matchup_rolling_ppp_diff,
    "matchup_team_radar": calc_matchup_team_radar,
    "matchup_quadrant": calc_matchup_quadrant,
    "team_quarter_range": calc_team_quarter_range,
    "team_half_split": calc_team_half_split,
    "team_home_away_records": calc_team_home_away_records,
    "team_home_away_ppp": calc_team_home_away_ppp,
    "team_home_away_allowed_ppp": calc_team_home_away_allowed_ppp,
    "team_close_game_records": calc_team_close_game_records,
    "team_comeback_records": calc_team_comeback_records,
    "team_lead_loss_records": calc_team_lead_loss_records,
    "team_similarity": calc_team_similarity,
    "player_similarity": calc_player_similarity,
    "player_scoring_sd": calc_player_scoring_sd,
    "player_game_points_share": calc_player_game_points_share,
    "player_game_assists_share": calc_player_game_assists_share,
    "player_last5_scoring": calc_player_last5_scoring,
    "player_last5_ts": calc_player_last5_ts,
    "player_scoring_cv": calc_player_scoring_cv,
    "player_game_scoring": calc_player_game_scoring,
    "player_ast_usage_current": calc_player_ast_usage_current,
    "player_history_improvers": calc_player_history_improvers,
    "league_center_history": calc_league_center_history,
    "matchup_player_quiz": calc_matchup_player_quiz,
    "team_clue_reveal": calc_team_clue_reveal,
    "team_outlier_profile": calc_team_outlier_profile,
    "team_perfect_player": calc_team_perfect_player,
    "team_one_stat": calc_team_one_stat,
}


def build_evidence(permanent_id: int, bundle: dict, config: dict | None = None) -> dict:
    spec = get_spec(permanent_id)
    config = normalize_config(permanent_id, bundle, config)
    game, home, away = _fixture(bundle, config)
    if spec["data_status"].startswith("blocked"):
        result = _blocked_result(spec, spec.get("blocked_reason") or "Missing required dataset.", spec["data_status"])
    elif any(control["type"] == "fixture" for control in spec["filters"]) and not game:
        result = _blocked_result(spec, "No confirmed upcoming fixture is available in the frozen bundle.", "blocked_missing_data")
    else:
        calculator = CALCULATORS.get(spec["calculation"])
        if not calculator:
            result = _blocked_result(
                spec,
                f"No calculator is implemented for '{spec['calculation']}'.",
                "blocked_implementation_gap",
            )
        else:
            result = calculator(spec, bundle, config)
    result = _sanitize_result(result)
    filters_items = _filter_items(spec, config, result.get("game") or game, bundle)
    filters_items = _sanitize_value(filters_items)
    body_data = {
        "status": result.get("status", "available"),
        "status_note": spec.get("status_note", ""),
        "idea_id": permanent_id,
        "base_id": spec.get("base_id"),
        "chart_type": spec["chart_type"],
        "chart_name": spec["chart_name"],
        "chart_data": result.get("chart_data") or {},
        "required_data": spec.get("required_data") or [],
        "data_notes": bundle.get("data_notes") or {},
    }
    evidence = m3._finish_evidence(
        bundle,
        template_key(permanent_id),
        config,
        available=bool(result.get("available")),
        headline=result.get("headline") or spec["title"],
        subtitle=result.get("subtitle") or "",
        findings=result.get("findings") or [],
        body_data=body_data,
        sample_count=result.get("sample_count") or "",
        sample_rest=result.get("sample_rest") or "",
        units=result.get("units") or spec["metric"],
        qualifications=result.get("qualifications") or [],
        warnings=result.get("warnings") or [],
        filters_items=filters_items,
        resolved={
            "status": result.get("status"),
            "idea_id": permanent_id,
            "base_id": spec.get("base_id"),
            "selected_fixture": (result.get("game") or game),
            "distinctiveness": result.get("distinctiveness"),
            "reliability": result.get("reliability"),
            "visual_clarity": result.get("visual_clarity"),
        },
        unavailable_message=result.get("reason") or "",
    )
    evidence["status"] = result.get("status", "available")
    evidence["distinctiveness"] = result.get("distinctiveness", 0)
    evidence["reliability"] = result.get("reliability", 0)
    evidence["visual_clarity"] = result.get("visual_clarity", spec.get("visual_clarity", 80))
    return evidence


def render_body(evidence: dict) -> str:
    if not evidence.get("available"):
        return m3._unavailable_html(evidence)
    body = evidence.get("body_data") or {}
    chart_type = body.get("chart_type") or "scatter"
    chart_data = body.get("chart_data") or {}
    return m4_charts.render_chart(chart_type, chart_data, evidence)


def availability_for(permanent_id: int, bundle: dict) -> dict:
    spec = get_spec(permanent_id)
    if spec["data_status"].startswith("blocked"):
        return {
            "id": permanent_id,
            "status": spec["data_status"],
            "reason": spec.get("blocked_reason") or "Missing required dataset.",
            "headline": spec["title"],
            "sample_text": "No calculation performed",
        }
    try:
        evidence = build_evidence(permanent_id, bundle, default_config(permanent_id, bundle))
        return {
            "id": permanent_id,
            "status": evidence.get("status", "available"),
            "reason": evidence.get("unavailable_message") or "",
            "headline": evidence.get("headline"),
            "sample_text": evidence.get("sample_text"),
            "warning": (evidence.get("warnings") or [None])[0],
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "id": permanent_id,
            "status": "blocked_implementation_gap",
            "reason": f"Calculation error: {exc}",
            "headline": spec["title"],
            "sample_text": "No calculation performed",
        }


def matrix_rows(bundle: dict) -> list[dict]:
    """Cached availability + compact evidence for every canonical/custom idea."""
    snapshot_id = (bundle.get("snapshot") or {}).get("id")
    custom_stats = ContentIdea.objects.filter(is_custom=True).aggregate(
        count=Count("id"), updated=Max("updated_at")
    )
    updated_stamp = int(custom_stats["updated"].timestamp()) if custom_stats.get("updated") else 0
    history = bundle.get("history") or {}
    history_size = len(history.get("team_seasons") or []) + len(history.get("player_seasons") or [])
    key = f"m4:matrix:{snapshot_id}:{custom_stats['count']}:{updated_stamp}:{history_size}"
    cached = cache.get(key)
    if cached is not None:
        return cached
    db_rows = {row.permanent_id: row for row in ContentIdea.objects.all()}
    rows = []
    for spec in all_specs():
        db_row = db_rows.get(spec["id"])
        row = {
            "id": spec["id"],
            "db_id": db_row.id if db_row else None,
            "title": spec["title"],
            "series": spec["series"],
            "metric": spec["metric"],
            "chart_type": spec["chart_type"],
            "chart_name": spec["chart_name"],
            "entity_type": spec["entity_type"],
            "required_data": spec.get("required_data") or [],
            "filters": spec.get("filters") or [],
            "data_status": spec.get("data_status"),
            "status_note": spec.get("status_note") or "",
            "blocked_reason": spec.get("blocked_reason") or "",
            "visual_clarity": spec.get("visual_clarity", 80),
            "temporal_scope": spec.get("temporal_scope", "current"),
            "is_custom": bool(spec.get("is_custom")),
            "base_id": spec.get("base_id"),
            "available": False,
            "status": spec.get("data_status", "blocked_missing_data"),
            "reason": spec.get("blocked_reason") or "",
            "headline": spec["title"],
            "subtitle": "",
            "findings": [],
            "sample_text": "No calculation performed",
            "units": spec["metric"],
            "warnings": [spec.get("blocked_reason")] if spec.get("blocked_reason") else [],
            "config": {},
            "selected_fixture": None,
            "distinctiveness": 0,
            "reliability": 0,
        }
        if spec["data_status"].startswith("blocked"):
            row["reason"] = spec.get("blocked_reason") or "Missing required dataset."
            row["warnings"] = [row["reason"]]
            rows.append(row)
            continue
        try:
            config = default_config(spec["id"], bundle)
            evidence = build_evidence(spec["id"], bundle, config)
            row.update({
                "available": bool(evidence.get("available")),
                "status": evidence.get("status", "available"),
                "reason": evidence.get("unavailable_message") or "",
                "headline": evidence.get("headline") or spec["title"],
                "subtitle": evidence.get("subtitle") or "",
                "findings": evidence.get("findings") or [],
                "sample_text": evidence.get("sample_text") or "",
                "units": evidence.get("units") or spec["metric"],
                "warnings": evidence.get("warnings") or [],
                "config": config,
                "selected_fixture": (evidence.get("resolved") or {}).get("selected_fixture"),
                "distinctiveness": evidence.get("distinctiveness", 0),
                "reliability": evidence.get("reliability", 0),
            })
        except Exception as exc:  # noqa: BLE001
            row.update({
                "status": "blocked_implementation_gap",
                "reason": f"Calculation error: {exc}",
                "warnings": [f"Calculation error: {exc}"],
            })
        rows.append(row)
    cache.set(key, rows, 300)
    return rows
