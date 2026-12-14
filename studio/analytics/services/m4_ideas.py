"""M4 idea calculations, filters, evidence and project integration.

Every canonical idea has a calculator or an explicit blocked status. Calculators
never substitute a different metric silently: partial coverage is labelled and
blocked ideas return their missing-data reason.
"""
from __future__ import annotations

import math
from statistics import mean, pstdev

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


def calc_team_history_slope(spec: dict, bundle: dict, config: dict) -> dict:
    params = spec["params"]
    teams = [team for team in bundle.get("teams") or [] if team.get("previous")]
    metrics = params.get("metrics", [])
    if not teams:
        return _blocked_result(spec, "No team has a matching prior-season row.", "blocked_missing_data")
    if params.get("mode") == "improvers":
        metric_key = metrics[0]
        rows = []
        current_metric = "ppp_diff_per100"
        for team in teams:
            before = _team_metric(team, "ppp_diff_per100")
            prev_diff = team.get("previous", {}).get("ppp_diff")
            after = before
            before = prev_diff * 100 if prev_diff is not None else None
            if before is None or after is None:
                continue
            rows.append({"label": team["short"], "before": before, "after": after,
                         "change": after - before, "team": team})
        rows.sort(key=lambda row: row["change"], reverse=True)
        rows = rows[:10]
        if not rows:
            return _blocked_result(spec, "No team has comparable current and prior PPP differentials.", "blocked_missing_data")
        highlight = {row["label"] for row in rows[:3]}
        top = rows[0]
        z = _z_score([row["change"] for row in rows], top["change"])
        return _available_result(spec, _make_result(
            spec,
            headline=f"{top['label']} Makes the Biggest PPP Differential Jump",
            subtitle=f"{top['label']} move {top['change']:+.1f} per 100 from 2025–26 to 2026–27; next: {rows[1]['label']} {rows[1]['change']:+.1f}.",
            findings=[f"{row['label']}: {row['before']:+.1f} → {row['after']:+.1f} ({row['change']:+.1f})." for row in rows[:3]],
            sample_count=f"{len(rows)} teams",
            sample_rest="2025–26 vs 2026–27 · normalized team seasons",
            units="PPP differential per 100 possessions",
            qualifications=_base_qualifications(spec, config, None, ["Team-level implementation; player season history is unavailable."]),
            warnings=[spec.get("status_note") or "Team-level implementation across two normalized seasons."],
            chart_data={
                "rows": [
                    {"label": row["label"], "before": row["before"], "after": row["after"], "highlight": row["label"] in highlight}
                    for row in rows
                ],
                "before_label": "2025–26",
                "after_label": "2026–27",
                "fmt": "signed1",
                "note": spec.get("status_note", ""),
            },
            distinctiveness=_effect_score(z),
            reliability=_reliability(len(rows), 20, True),
        ))
    # Focused team: compare selected metrics before/after for one team.
    focus = _highlight_teams(bundle, config, teams, None, None, None, 1)
    share_metrics = [metric for metric in metrics if metric.endswith("_share")]

    def previous_share(team, metric):
        pos = (team.get("previous") or {}).get("positional") or {}
        key = {
            "guard_share": "guard_points_per_possession",
            "forward_share": "forward_points_per_possession",
            "center_share": "center_points_per_possession",
        }.get(metric)
        if not key:
            return None
        total = sum((pos.get(item) or 0) for item in (
            "guard_points_per_possession", "forward_points_per_possession", "center_points_per_possession"
        ))
        return (pos.get(key) or 0) / total if total else None

    if focus:
        target = focus[0]
    elif share_metrics:
        target = max(
            teams,
            key=lambda team: sum(
                abs((team.get("shares", {}).get(metric) or 0) - (previous_share(team, metric) or 0))
                for metric in share_metrics
            ),
        )
    else:
        target = max(
            teams,
            key=lambda team: abs((team.get("ppp_diff") or 0) - (team.get("previous", {}).get("ppp_diff") or 0)),
        )
    previous = target.get("previous") or {}
    rows = []
    for metric in metrics:
        before = None
        if metric == "ppp_diff_per100":
            before = (previous.get("ppp_diff") * 100) if previous.get("ppp_diff") is not None else None
        elif metric == "pace":
            before = previous.get("pace")
        elif metric == "ppp":
            before = previous.get("ppp")
        elif metric in ("guard_share", "forward_share", "center_share"):
            before = previous_share(target, metric)
        else:
            before = None
        after = _team_metric(target, metric)
        if before is not None and after is not None:
            rows.append({"label": metric.replace("_", " ").upper(), "before": before, "after": after})
    if not rows:
        return _blocked_result(spec, "No comparable prior-season metric is available for this team.", "blocked_missing_data")
    changes = [abs(row["after"] - row["before"]) for row in rows]
    fmt = "pct1" if all(row["label"].endswith("SHARE") for row in rows) else "dec2"
    headline = f"{target['short']}: Then and Now" if spec["id"] == 79 else f"{target['short']}: A Year Apart"
    subtitle = f"2025-26 to 2026-27 | {len(rows)} comparable metrics | {target['short']} identity check."
    label_all = all(row["label"].endswith("SHARE") for row in rows)
    if label_all:
        colors = ["var(--primary)", "var(--highlight)", "var(--text)", "var(--muted)"]
        short_labels = {"GUARD SHARE": "GUARDS", "FORWARD SHARE": "FORWARDS", "CENTER SHARE": "CENTERS"}
        for index, row in enumerate(rows):
            row["color"] = colors[index % len(colors)]
            row["short_label"] = short_labels.get(row["label"], row["label"])
            row["highlight"] = False
    if spec["params"].get("indexed"):
        indexed_rows = []
        for row in rows:
            raw_before, raw_after = row["before"], row["after"]
            index_after = (raw_after / raw_before * 100) if raw_before else None
            indexed_rows.append({
                "label": row["label"],
                "before": 100.0,
                "after": index_after,
                "raw_before": raw_before,
                "raw_after": raw_after,
            })
        rows = [row for row in indexed_rows if row["after"] is not None]
        fmt = "dec1"
        findings = [
            f"{row['label']}: {m4_charts.fmt_value(row['raw_before'], 'dec2')} to "
            f"{m4_charts.fmt_value(row['raw_after'], 'dec2')} (index {row['after']:.1f})."
            for row in rows
        ]
        note = "Indexed to 2025-26 = 100 so different units share one axis."
    else:
        findings = [f"{row['label']}: {m4_charts.fmt_value(row['before'], fmt)} to {m4_charts.fmt_value(row['after'], fmt)}." for row in rows]
        note = ""
    return _available_result(spec, _make_result(
        spec,
        headline=headline,
        subtitle=subtitle,
        findings=findings,
        sample_count="1 team",
        sample_rest="2025-26 vs 2026-27 | two normalized seasons",
        units="season metrics; indexed to 2025-26 = 100 where units differ",
        qualifications=_base_qualifications(spec, config, None),
        warnings=[],
        chart_data={
            "rows": rows,
            "before_label": "2025-26",
            "after_label": "2026-27",
            "fmt": fmt,
            "label_all": label_all,
            "note": note,
        },
        distinctiveness=_effect_score(max(changes) * (100 if fmt == "pct1" else 1)),
        reliability=_reliability(2, 10, True),
    ))

def calc_team_history_table(spec: dict, bundle: dict, config: dict) -> dict:
    teams = [team for team in bundle.get("teams") or [] if team.get("previous")]
    if not teams:
        return _blocked_result(spec, "No team has a matching prior-season row.", "blocked_missing_data")
    metrics = spec["params"].get("metrics", ["pace", "ppp", "ppp_diff_per100"])

    def previous_value(team, metric):
        previous = team.get("previous") or {}
        if metric == "ppp_diff_per100":
            value = previous.get("ppp_diff")
            return value * 100 if value is not None else None
        if metric == "pace":
            return previous.get("pace")
        if metric == "ppp":
            return previous.get("ppp")
        return None

    def change_size(team):
        total = 0.0
        for metric in metrics:
            before = previous_value(team, metric)
            after = _team_metric(team, metric)
            if before is not None and after is not None:
                total += abs(after - before)
        return total

    focus = _highlight_teams(bundle, config, teams, None, None, None, 1)
    target = focus[0] if focus else max(teams, key=change_size)
    rows = []
    for metric in metrics:
        before = previous_value(target, metric)
        after = _team_metric(target, metric)
        if before is None or after is None:
            continue
        label = "POINTS PER POSSESSION DIFFERENTIAL" if metric == "ppp_diff_per100" else metric.replace("_", " ").upper()
        if metric == "ppp_diff_per100":
            before_text, after_text = f"{before:+.1f}", f"{after:+.1f}"
            change_text = f"{after - before:+.1f}"
        elif metric == "ppp":
            before_text, after_text = f"{before:.3f}", f"{after:.3f}"
            change_text = f"{after - before:+.3f}"
        elif metric == "pace":
            before_text, after_text = f"{before:.1f}", f"{after:.1f}"
            change_text = f"{after - before:+.1f}"
        else:
            before_text, after_text = f"{before:.3f}", f"{after:.3f}"
            change_text = f"{after - before:+.3f}"
        rows.append({"cells": [label, before_text, after_text, change_text], "highlight": abs(after - before) == max(change_size(target), 0.0001)})
    if not rows:
        return _blocked_result(spec, "No comparable prior-season metric is available for this team.", "blocked_missing_data")
    return _available_result(spec, _make_result(
        spec,
        headline=f"{target['short']}: A Year Apart",
        subtitle=f"2025-26 vs 2026-27 | {len(rows)} comparable metrics | {target['short']} identity check.",
        findings=[f"{row['cells'][0]}: {row['cells'][1]} to {row['cells'][2]} ({row['cells'][3]})." for row in rows],
        sample_count="1 team",
        sample_rest="2025-26 vs 2026-27 | two normalized seasons",
        units="season metrics",
        qualifications=_base_qualifications(spec, config, None),
        warnings=[],
        chart_data={
            "columns": ["METRIC", "2025-26", "2026-27", "CHANGE"],
            "rows": rows,
            "note": "Team-level comparison across the two normalized seasons.",
        },
        distinctiveness=_effect_score(change_size(target)),
        reliability=70,
    ))


def calc_team_history_position_shares(spec: dict, bundle: dict, config: dict) -> dict:
    teams = [team for team in bundle.get("teams") or [] if team.get("previous")]
    if not teams:
        return _blocked_result(spec, "No team has a matching prior-season positional row.", "blocked_missing_data")

    def previous_shares(team):
        pos = (team.get("previous") or {}).get("positional") or {}
        total = sum((pos.get(key) or 0) for key in (
            "guard_points_per_possession", "forward_points_per_possession", "center_points_per_possession"
        ))
        return {
            "guard_share": (pos.get("guard_points_per_possession") or 0) / total if total else 0,
            "forward_share": (pos.get("forward_points_per_possession") or 0) / total if total else 0,
            "center_share": (pos.get("center_points_per_possession") or 0) / total if total else 0,
        }

    def shift(team):
        before = previous_shares(team)
        now = team.get("shares") or {}
        return sum(abs((now.get(key) or 0) - before[key]) for key in before)

    focus = _highlight_teams(bundle, config, teams, None, None, None, 1)
    target = focus[0] if focus else max(teams, key=shift)
    previous = target.get("previous") or {}
    before = previous_shares(target)
    now = target.get("shares") or {}
    segments = [
        {"key": "guard_share", "label": "Guards", "color": "var(--primary)"},
        {"key": "forward_share", "label": "Forwards", "color": "var(--highlight)"},
        {"key": "center_share", "label": "Centers", "color": "var(--secondary)"},
    ]
    rows = [
        {"label": "2025–26", "values": before},
        {"label": "2026–27", "values": now, "highlight": True},
    ]
    change = shift(target)
    return _available_result(spec, _make_result(
        spec,
        headline=f"{target['short']}: A New Identity",
        subtitle=f"Scoring mix moved {change * 100:.1f} share points across positions from 2025–26 to 2026–27.",
        findings=[
            f"Guards: {before['guard_share']*100:.1f}% → {(now.get('guard_share') or 0)*100:.1f}%.",
            f"Forwards: {before['forward_share']*100:.1f}% → {(now.get('forward_share') or 0)*100:.1f}%.",
            f"Centers: {before['center_share']*100:.1f}% → {(now.get('center_share') or 0)*100:.1f}%.",
        ],
        sample_count="1 team",
        sample_rest="2025–26 vs 2026–27 · two normalized seasons",
        units="share of positional scoring",
        qualifications=_base_qualifications(spec, config, None),
        warnings=[],
        chart_data={"rows": rows, "segments": segments, "note": ""},
        distinctiveness=_effect_score(change * 4),
        reliability=70,
    ))


def calc_team_history_ranked(spec: dict, bundle: dict, config: dict) -> dict:
    entries = []
    for team in bundle.get("teams") or []:
        current = _team_metric(team, "ppp_diff_per100")
        if current is not None:
            entries.append({"label": f"{team['short']} · 2026–27", "value": current, "highlight": False})
        previous = (team.get("previous") or {}).get("ppp_diff")
        if previous is not None:
            entries.append({"label": f"{team['short']} · 2025–26", "value": previous * 100, "highlight": False})
    if not entries:
        return _blocked_result(spec, "No PPP differential history is available.", "blocked_missing_data")
    entries.sort(key=lambda item: item["value"], reverse=True)
    entries = entries[:15]
    entries[0]["highlight"] = True
    values = [item["value"] for item in entries]
    return _available_result(spec, _make_result(
        spec,
        headline=f"{entries[0]['label'].split(' · ')[0]} Owns the Best PPP Differential of the Two Seasons",
        subtitle=f"{entries[0]['label']} {entries[0]['value']:+.1f} per 100; {len(entries)} team-seasons in view.",
        findings=[f"{item['label']}: {item['value']:+.1f} per 100." for item in entries[:3]],
        sample_count=f"{len(entries)} team-seasons",
        sample_rest="2025–26 and 2026–27 only · normalized team seasons",
        units="PPP differential per 100 possessions",
        qualifications=_base_qualifications(spec, config, None, ["Two normalized seasons; no longer historical span is claimed."]),
        warnings=[spec.get("status_note") or "Two normalized team seasons only."],
        chart_data={"rows": entries, "fmt": "signed1", "diverging": True, "note": spec.get("status_note", "")},
        distinctiveness=_effect_score(_z_score(values, entries[0]["value"])),
        reliability=75,
    ))


def calc_league_timeline(spec: dict, bundle: dict, config: dict) -> dict:
    history = bundle.get("league_history") or []
    metrics = spec["params"].get("metrics", ["pace"])
    if len(history) < 2:
        return _blocked_result(spec, "Fewer than two normalized league seasons are available.", "blocked_missing_data")
    history = history[-2:]
    labels = [
        item["season"].replace("2025-2026", "2025-26").replace("2026-2027", "2026-27")
        for item in history
    ]
    normalized = len(metrics) > 1
    series = []
    for metric in metrics:
        values = [item.get(f"avg_{metric}") for item in history]
        if any(value is None for value in values):
            continue
        if normalized:
            base_value = values[0] or 1
            points = [round(value / base_value * 100, 2) for value in values]
            label = f"League {metric.upper()} index"
        else:
            points = values
            label = f"League {metric.upper()}"
        series.append({
            "label": label,
            "color": "var(--primary)" if metric == "ppp" else "var(--highlight)",
            "points": points,
            "highlight": True,
        })
    if not series:
        return _blocked_result(spec, "No named league metric is available for the two seasons.", "blocked_missing_data")
    if normalized:
        fmt = "dec1"
        y_label = "INDEX · 2025–26 = 100"
        note = "Pace and PPP are indexed to 2025–26 = 100 so different units share one axis. Historical three-point volume is unavailable."
        headline = "League Pace and Efficiency: Two Normalized Seasons"
        subtitle = "2025–26 → 2026–27 · pace and PPP indexed to 100; threes unavailable."
    else:
        fmt = "dec3"
        y_label = "LEAGUE AVERAGE PPP"
        note = "Two normalized seasons only."
        first_value = history[0].get("avg_ppp")
        last_value = history[-1].get("avg_ppp")
        direction = "rose" if last_value is not None and first_value is not None and last_value > first_value else "fell"
        headline = f"League PPP {direction.capitalize()} Across Two Normalized Seasons"
        subtitle = f"2025–26 {first_value:.3f} → 2026–27 {last_value:.3f}." if first_value is not None and last_value is not None else "Two normalized league seasons."
    changes = [abs(item["points"][-1] - item["points"][0]) for item in series if len(item["points"]) > 1]
    findings = [
        f"{item['season_label']}: pace {item.get('avg_pace', 0):.1f}, PPP {item.get('avg_ppp', 0):.3f}."
        for item in history
    ]
    return _available_result(spec, _make_result(
        spec,
        headline=headline,
        subtitle=subtitle,
        findings=findings,
        sample_count="2 seasons",
        sample_rest="20 teams per season · normalized team data",
        units="league average pace and points per possession",
        qualifications=_base_qualifications(spec, config, None, ["Historical three-point volume is unavailable and is not fabricated."]),
        warnings=[spec.get("status_note") or "Two normalized seasons only; three-point history is unavailable."],
        chart_data={
            "band": {"left": labels[0], "middle": "LEAGUE CHANGE", "right": labels[-1]},
            "x_labels": labels,
            "series": series,
            "x_label": "SEASON",
            "y_label": y_label,
            "fmt": fmt,
            "note": note,
        },
        distinctiveness=_effect_score(max(changes) * (1 if normalized else 40)),
        reliability=65,
    ))


# ---------------------------------------------------------------------------
# Player calculators
# ---------------------------------------------------------------------------

def calc_player_scatter(spec: dict, bundle: dict, config: dict) -> dict:
    params = spec["params"]
    game, home, away = _fixture(bundle, config) if params.get("scope") == "matchup" else (None, None, None)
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
    elif mode == "scoring_sd":
        top_scorers = sorted(rows, key=lambda row: row["x"], reverse=True)[: max(8, len(rows) // 4)]
        steadiest = min(top_scorers, key=lambda row: row["y"])
        wildest = max(rows, key=lambda row: row["y"])
        highlight_ids = {steadiest["player"]["id"], wildest["player"]["id"]}
        labels = {
            steadiest["player"]["id"]: f"{steadiest['player']['last']} {steadiest['x']:.1f} PPG",
            wildest["player"]["id"]: f"{wildest['player']['last']} {wildest['y']:.1f} SD",
        }
        headline = f"{steadiest['player']['last']} Delivers Night After Night at {steadiest['x']:.1f} PPG"
        subtitle = (
            f"Lowest scoring standard deviation among the top scoring group. "
            f"{wildest['player']['last']} has the widest game-to-game range at {wildest['y']:.1f} SD."
        )
        findings = [
            f"{steadiest['player']['last']}: {steadiest['x']:.1f} PPG, {steadiest['y']:.1f} SD.",
            f"{wildest['player']['last']}: {wildest['y']:.1f} SD.",
            "SD is derived from the source scoring coefficient of variation.",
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
    players = _filter_players(bundle, config, position=params.get("position"), attempt_key="shot_attempts")
    teams = _team_map(bundle)
    rows = []
    for player in players:
        value = None
        if metric in ("team_scoring_share", "team_assist_share"):
            team = teams.get(player.get("team_id"))
            gp = player.get("games_played")
            agg = (team or {}).get("aggregate") or {}
            games = (team or {}).get("games_played") or 0
            if team and gp and games:
                if metric == "team_scoring_share" and agg.get("ppg"):
                    value = (safe_float(player["stats"].get("score"), 0) * gp) / (agg["ppg"] * games)
                if metric == "team_assist_share" and agg.get("apg"):
                    value = (safe_float(player["stats"].get("assistances"), 0) * gp) / (agg["apg"] * games)
        else:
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


def calc_player_cv_histogram(spec: dict, bundle: dict, config: dict) -> dict:
    players = _filter_players(bundle, config)
    rows = [player for player in players if _player_metric(player, "cv") is not None]
    if not rows:
        return _blocked_result(spec, "No player has a source coefficient-of-variation value.", "blocked_missing_data")
    values = [_player_metric(player, "cv") for player in rows]
    low, high = min(values), max(values)
    bin_count = int(spec["params"].get("bins", 8))
    span = (high - low) or 1
    bins = []
    for index in range(bin_count):
        start = low + span * index / bin_count
        end = low + span * (index + 1) / bin_count
        count = sum(1 for value in values if start <= value < end or (index == bin_count - 1 and value == end))
        bins.append({"label": f"{start:.1f}–{end:.1f}", "count": count, "highlight": index in (0, bin_count - 1)})
    steadiest = min(rows, key=lambda player: _player_metric(player, "cv"))
    wildest = max(rows, key=lambda player: _player_metric(player, "cv"))
    return _available_result(spec, _make_result(
        spec,
        headline=f"{steadiest['last']} Owns the Steadiest Scoring Profile",
        subtitle=f"Source scoring CV ranges {low:.2f}–{high:.2f}; {steadiest['last']} {_player_metric(steadiest, 'cv'):.2f}, {wildest['last']} {_player_metric(wildest, 'cv'):.2f}.",
        findings=[f"{steadiest['last']}: {_player_metric(steadiest, 'cv'):.2f} CV.", f"{wildest['last']}: {_player_metric(wildest, 'cv'):.2f} CV.", f"Median CV: {sorted(values)[len(values)//2]:.2f}."],
        sample_count=f"{len(rows)} players",
        sample_rest=f"min {config.get('min_minutes', 0)} MPG · source CV · {bundle['source']['season_label']}",
        units="scoring coefficient of variation",
        qualifications=_base_qualifications(spec, config, None),
        warnings=[spec.get("status_note") or "Source-provided CV; player game logs are not independently reconstructed."],
        chart_data={"bins": bins, "x_label": "SCORING COEFFICIENT OF VARIATION", "y_label": "PLAYERS", "note": spec.get("status_note", "")},
        distinctiveness=_effect_score(_z_score(values, _player_metric(wildest, "cv"))),
        reliability=_reliability(len(rows), 150, True),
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
    rows = [
        {"label": home["short"], "left": home_off, "right": away_allow, "highlight": True},
        {"label": away["short"], "left": away_off, "right": home_allow, "highlight": True},
    ]
    label = position.title()
    return _available_result(spec, _make_result(
        spec,
        headline=f"{home['short']} vs {away['short']}: The {label} Matchup",
        subtitle=f"{home['short']} {home_off:.3f} {label.lower()} PPP vs {away['short']} allowing {away_allow:.3f}. Reverse: {away_off:.3f} vs {home_allow:.3f}.",
        findings=[f"{home['short']} {label.lower()} offense: {home_off:.3f}.", f"{away['short']} allows {away_allow:.3f}.", f"{away['short']} {label.lower()} offense: {away_off:.3f}; {home['short']} allows {home_allow:.3f}."],
        sample_count="2 teams",
        sample_rest=f"points per team possession · {bundle['source']['season_label']}",
        units="points per team possession; positional denominator",
        qualifications=_base_qualifications(spec, config, game),
        warnings=[],
        chart_data={
            "rows": rows,
            "entity_label": "TEAM",
            "scale_label": f"{label.upper()} PPP",
            "left_label": "OWN OFFENSE",
            "right_label": "OPPONENT ALLOWS",
            "fmt": "dec3",
            "note": "Direct positional values; descriptive comparison only.",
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
        chart_data={"rows": rows, "fmt": "signed1", "note": "Bars show the game-level range; the dot is the mean."},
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
        chart_data={"groups": groups, "fmt": "signed1", "note": "Halves are Q1+Q2 and Q3+Q4."},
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
        warnings=["Comeback samples are naturally small; read the rate with the count."],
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
        warnings=["Lead-loss samples are small; the count is shown with the rate."],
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
    for index, left in enumerate(players):
        for right in players[index + 1:]:
            if left["team_id"] == right["team_id"]:
                continue
            lv = [_player_metric(left, metric) for metric in metrics]
            rv = [_player_metric(right, metric) for metric in metrics]
            if any(value is None for value in lv + rv):
                continue
            spreads = []
            for idx in range(len(metrics)):
                col = [_player_metric(player, metrics[idx]) for player in players if _player_metric(player, metrics[idx]) is not None]
                spreads.append(pstdev(col) if len(col) > 1 else 1)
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
    answer = f"Answer: <b>{esc(left['name'])}</b> ({esc(left['team_short'])}) and <b>{esc(right['name'])}</b> ({esc(right['team_short'])})."
    return _available_result(spec, _make_result(
        spec,
        headline=f"{home['short']} vs {away['short']}: Blind Player Comparison",
        subtitle="Two players with similar statistical fingerprints. Read the numbers, then reveal.",
        findings=[f"Player A: {left['team_short']} · {_player_metric(left, 'usage_pct'):.1f}% usage.", f"Player B: {right['team_short']} · {_player_metric(right, 'usage_pct'):.1f}% usage.", "The identities are revealed under the comparison."],
        sample_count="2 players",
        sample_rest=f"qualified players from the confirmed fixture · {bundle['source']['season_label']}",
        units="usage %, true shooting %, points, assists, minutes",
        qualifications=_base_qualifications(spec, config, game),
        warnings=[],
        chart_data={"left": card(left, "Player A"), "right": card(right, "Player B"), "answer": answer, "note": "The stat cards are blind; the answer is the reveal."},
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
    clues = [
        f"This team's PPP differential is {ppp:+.1f} per 100 — {_pct_rank(all_ppp, ppp):.0f}th percentile.",
        f"They play at {pace:.1f} pace — {_pct_rank(all_pace, pace):.0f}th percentile.",
        f"{three*100:.1f}% of their field-goal attempts come from three — {_pct_rank(all_three, three):.0f}th percentile.",
    ]
    return _available_result(spec, _make_result(
        spec,
        headline="Guess the Team: Three Clues",
        subtitle="Three percentile clues from the current season. The answer is at the bottom.",
        findings=clues,
        sample_count=f"{len(teams)} teams",
        sample_rest=f"min {config.get('min_games', 5)} completed games · {bundle['source']['season_label']}",
        units="percentiles among current teams",
        qualifications=_base_qualifications(spec, config, None),
        warnings=[],
        chart_data={"clues": clues, "answer": f"Answer: <b>{esc(target['name'])}</b>", "note": "Percentiles rank the 20 current teams."},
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
    "league_timeline": calc_league_timeline,
    "player_scatter": calc_player_scatter,
    "matchup_player_scatter": calc_matchup_player_scatter,
    "player_ranked": calc_player_ranked,
    "player_vs_team_ts": calc_player_vs_team_ts,
    "player_shot_table": calc_player_shot_table,
    "player_50_40_90": calc_player_50_40_90,
    "player_cv_histogram": calc_player_cv_histogram,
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
    key = f"m4:matrix:{snapshot_id}:{custom_stats['count']}:{updated_stamp}"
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
