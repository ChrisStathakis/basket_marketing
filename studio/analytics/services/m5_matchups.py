"""M5 Matchup Center: selectable Monday-Sunday windows, honest ranking and
opponent analysis from the frozen Studio bundle.

Ranking weights are the agreed editorial weights:

- standings strength 30%
- style contrast 25%
- recent form 20%
- positional differences 15%
- verified rivalry/history 10%

A component is included only when its source data exists. The remaining weights
are renormalized; no rivalry metadata is invented when the normalized data has
no verified meeting.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from statistics import mean, pstdev
from zoneinfo import ZoneInfo

from analytics.models import Game
from analytics.services import m3
from analytics.services.schedule import active_season, next_week_range

TZ = ZoneInfo("Europe/Athens")
RANK_WEIGHTS = {
    "standings_strength": 0.30,
    "style_contrast": 0.25,
    "form": 0.20,
    "positional_differences": 0.15,
    "verified_history": 0.10,
}
WEIGHT_LABELS = {
    "standings_strength": "Standings strength",
    "style_contrast": "Style contrast",
    "form": "Recent form",
    "positional_differences": "Positional differences",
    "verified_history": "Verified rivalry / history",
}
WEIGHT_HELP = {
    "standings_strength": "Average percentile of both teams' current-season win percentages.",
    "style_contrast": "Percentile of the pair's standardized pace/efficiency/shooting/rebounding/ball-control distance.",
    "form": "Percentile of the absolute difference in both teams' last-five points-per-possession differential.",
    "positional_differences": "Percentile of the combined guard/forward/center offense-vs-allowance mismatch.",
    "verified_history": "Only verified current-season head-to-head meetings; otherwise this weight is redistributed.",
}
STYLE_KEYS = ("pace", "ppp", "allowed_ppp", "efg", "tov_pct", "orb_pct", "three_rate")
FORM_WINDOW = 5
QUARTERS = 4


def today_athens() -> date:
    return datetime.now(TZ).date()


def _float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _pct_rank(values: list[float], value: float | None) -> float:
    if value is None or not values:
        return 0.0
    ordered = sorted(values)
    below = sum(1 for item in ordered if item < value)
    equal = sum(1 for item in ordered if item == value)
    return round((below + 0.5 * equal) / len(ordered) * 100, 1)


def _date_label(value: str | None) -> str:
    if not value:
        return "Date TBC"
    try:
        return datetime.fromisoformat(value).strftime("%a %d %b %Y")
    except ValueError:
        return value


def _week_label(start: date, end: date) -> str:
    if start.month == end.month:
        return f"{start.day}–{end.day} {start.strftime('%b %Y')}"
    return f"{start.day} {start.strftime('%b')} – {end.day} {start.strftime('%b %Y')}"


def _team_map(bundle: dict) -> dict[int, dict]:
    return {team["id"]: team for team in bundle.get("teams") or []}


def _form(bundle: dict, team_id: int) -> list[dict]:
    return list(((bundle.get("form") or {}).get("by_team_id") or {}).get(str(team_id)) or [])


def _form_mean(form: list[dict]) -> float | None:
    values = [row["ppp_diff"] for row in form if row.get("ppp_diff") is not None]
    return mean(values) if values else None


def _record(team: dict | None) -> str:
    if not team:
        return "—"
    return f"{team.get('wins') or 0}–{team.get('losses') or 0}"


def _result_string(form: list[dict], limit: int = FORM_WINDOW) -> str:
    chars = []
    for row in form[-limit:]:
        chars.append("W" if (row.get("points") or 0) > (row.get("allowed") or 0) else "L")
    return "".join(chars) or "—"


def _fixture_key(fixture: dict) -> tuple:
    return (
        fixture.get("date"),
        fixture.get("round"),
        fixture.get("home_id"),
        fixture.get("away_id"),
    )


def dedupe_fixtures(fixtures: list[dict]) -> tuple[list[dict], int]:
    seen = set()
    kept = []
    removed = 0
    for fixture in fixtures:
        key = _fixture_key(fixture)
        if key in seen:
            removed += 1
            continue
        seen.add(key)
        kept.append(fixture)
    return kept, removed


def available_weeks(bundle: dict, *, today: date | None = None) -> list[dict]:
    weeks = []
    seen = set()
    default_start, _ = next_week_range(today)
    for week in bundle.get("weeks") or []:
        start = week.get("start")
        if not start or start in seen:
            continue
        seen.add(start)
        fixtures, removed = dedupe_fixtures(list(week.get("games") or []))
        weeks.append({
            "start": start,
            "end": week.get("end"),
            "label": week.get("label") or _week_label(date.fromisoformat(start), date.fromisoformat(week.get("end"))),
            "rounds": week.get("rounds") or [],
            "is_double_round": bool(week.get("is_double_round")),
            "game_count": len(fixtures),
            "deduplicated": removed,
            "empty": len(fixtures) == 0,
            "default": start == default_start.isoformat(),
        })
    if default_start.isoformat() not in seen:
        fixtures = fixtures_for_week(bundle, default_start.isoformat(), include_unplaced=False)
        weeks.append({
            "start": default_start.isoformat(),
            "end": (default_start + timedelta(days=6)).isoformat(),
            "label": _week_label(default_start, default_start + timedelta(days=6)),
            "rounds": sorted({fixture.get("round") for fixture in fixtures if fixture.get("round")}),
            "is_double_round": len({fixture.get("round") for fixture in fixtures if fixture.get("round")}) > 1,
            "game_count": len(fixtures),
            "deduplicated": 0,
            "empty": len(fixtures) == 0,
            "default": True,
        })
    weeks.sort(key=lambda row: row["start"])
    if weeks:
        starts = [date.fromisoformat(row["start"]) for row in weeks if row.get("start")]
        first = min(starts + [default_start])
        last = max(starts)
        cursor = first - timedelta(days=first.weekday())
        while cursor <= last:
            key = cursor.isoformat()
            if key not in seen:
                seen.add(key)
                fixture_rows = fixtures_for_week(bundle, key)
                rounds = sorted({fixture.get("round") for fixture in fixture_rows if fixture.get("round")})
                weeks.append({
                    "start": key,
                    "end": (cursor + timedelta(days=6)).isoformat(),
                    "label": _week_label(cursor, cursor + timedelta(days=6)),
                    "rounds": rounds,
                    "is_double_round": len(rounds) > 1,
                    "game_count": len(fixture_rows),
                    "deduplicated": 0,
                    "empty": len(fixture_rows) == 0,
                    "default": key == default_start.isoformat(),
                })
            cursor += timedelta(days=7)
    weeks.sort(key=lambda row: row["start"])
    if not any(row["default"] for row in weeks) and weeks:
        weeks[0]["default"] = True
    return weeks


def fixtures_for_week(bundle: dict, week_start: str, *, include_unplaced: bool = False) -> list[dict]:
    try:
        start = date.fromisoformat(week_start)
    except (TypeError, ValueError):
        start = next_week_range()[0]
    end = start + timedelta(days=6)
    fixtures = []
    for fixture in bundle.get("fixtures") or []:
        try:
            fixture_date = date.fromisoformat(fixture.get("date"))
        except (TypeError, ValueError):
            continue
        if start <= fixture_date <= end:
            fixtures.append(fixture)
    fixtures, _ = dedupe_fixtures(sorted(fixtures, key=lambda row: (row.get("date") or "", row.get("id") or 0)))
    return fixtures


def fixture_brief(fixture: dict, bundle: dict) -> dict:
    teams = _team_map(bundle)
    home = teams.get(fixture.get("home_id"))
    away = teams.get(fixture.get("away_id"))
    home_form = _form(bundle, fixture.get("home_id") or 0)
    away_form = _form(bundle, fixture.get("away_id") or 0)
    return {
        "id": fixture.get("id"),
        "api_id": fixture.get("api_id"),
        "date": fixture.get("date"),
        "date_label": _date_label(fixture.get("date")),
        "weekday": datetime.fromisoformat(fixture["date"]).strftime("%A") if fixture.get("date") else "Date TBC",
        "time": None,
        "time_label": "Time TBC",
        "round": fixture.get("round") or "—",
        "status": "confirmed upcoming",
        "home": {
            "id": fixture.get("home_id"),
            "name": fixture.get("home"),
            "short": fixture.get("home_short"),
            "mark": fixture.get("home_mark"),
            "record": _record(home),
            "form": _result_string(home_form),
            "win_pct": home.get("win_pct") if home else None,
            "ppp_diff": home.get("ppp_diff") if home else None,
        },
        "away": {
            "id": fixture.get("away_id"),
            "name": fixture.get("away"),
            "short": fixture.get("away_short"),
            "mark": fixture.get("away_mark"),
            "record": _record(away),
            "form": _result_string(away_form),
            "win_pct": away.get("win_pct") if away else None,
            "ppp_diff": away.get("ppp_diff") if away else None,
        },
        "notes": ["Tip time is not exposed by the normalized source; shown as Time TBC."],
    }


def unplaced_fixtures(bundle: dict) -> list[dict]:
    season = active_season()
    if not season:
        return []
    rows = (
        Game.objects.filter(season=season, is_played=False)
        .filter(models_q_date_or_team())
        .select_related("home_team", "away_team")
        .order_by("api_id")[:20]
    )
    out = []
    for game in rows:
        out.append({
            "id": game.id,
            "round": game.round_title or "—",
            "home": game.home_team.name if game.home_team else "Home TBC",
            "away": game.away_team.name if game.away_team else "Away TBC",
            "away_mark": game.away_team.mark if game.away_team else "TBC",
            "home_mark": game.home_team.mark if game.home_team else "TBC",
            "reason": "Date not confirmed in the normalized source" if not game.date_played else "Team not confirmed in the normalized source",
            "date": game.date_played.isoformat() if game.date_played else None,
            "postponement_flag": "Source exposes no explicit postponement status; left unplaced rather than guessed.",
        })
    return out


def models_q_date_or_team():
    from django.db.models import Q
    return Q(date_played__isnull=True) | Q(home_team__isnull=True) | Q(away_team__isnull=True)


def _standardized_distance(left: dict, right: dict, spreads: dict[str, float]) -> float:
    total = 0.0
    used = 0
    for key in STYLE_KEYS:
        a = _float(left.get(key))
        b = _float(right.get(key))
        spread = spreads.get(key) or 0
        if a is None or b is None or not spread:
            continue
        total += ((a - b) / spread) ** 2
        used += 1
    return (total / used) ** 0.5 if used else 0.0


def _positional_contrast(left: dict, right: dict) -> float | None:
    left_pos = left.get("positional") or {}
    right_pos = right.get("positional") or {}
    total = 0.0
    used = 0
    for position in ("guard", "forward", "center"):
        for off_key, def_key in (
            (f"{position}_points_per_possession", f"allowed_{position}_points_per_possession"),
        ):
            left_off = _float(left_pos.get(off_key))
            right_def = _float(right_pos.get(def_key))
            right_off = _float(right_pos.get(off_key))
            left_def = _float(left_pos.get(def_key))
            if left_off is not None and right_def is not None:
                total += abs(left_off - right_def)
                used += 1
            if right_off is not None and left_def is not None:
                total += abs(right_off - left_def)
                used += 1
    return total if used else None


def _pair_vectors(bundle: dict) -> tuple[list[dict], dict[str, float], list[float], list[float], list[float]]:
    teams = [team for team in bundle.get("teams") or [] if team.get("games_played")]
    spreads = {}
    for key in STYLE_KEYS:
        values = [_float(team.get(key)) for team in teams if _float(team.get(key)) is not None]
        spreads[key] = pstdev(values) if len(values) > 1 else 0.0
    style_values = []
    form_values = []
    positional_values = []
    for index, left in enumerate(teams):
        for right in teams[index + 1:]:
            style_values.append(_standardized_distance(left, right, spreads))
            left_form = _form_mean(_form(bundle, left["id"]))
            right_form = _form_mean(_form(bundle, right["id"]))
            form_values.append(abs(left_form - right_form) if left_form is not None and right_form is not None else None)
            positional = _positional_contrast(left, right)
            positional_values.append(positional)
    return teams, spreads, [v for v in style_values if v is not None], [v for v in form_values if v is not None], [v for v in positional_values if v is not None]


def _h2h(bundle: dict, home_id: int, away_id: int) -> list[dict]:
    logs = list(((bundle.get("team_game_logs") or {}).get(str(home_id)) or []))
    meetings = []
    seen = set()
    for row in logs:
        if row.get("opponent_id") != away_id:
            continue
        game_id = row.get("game_id")
        if game_id in seen:
            continue
        seen.add(game_id)
        meetings.append({
            "game_id": game_id,
            "date": row.get("date"),
            "date_label": _date_label(row.get("date")),
            "round": row.get("round"),
            "home": row.get("is_home"),
            "points": row.get("points"),
            "allowed": row.get("allowed"),
            "win": row.get("win"),
            "margin": row.get("margin"),
        })
    meetings.sort(key=lambda row: row.get("date") or "")
    return meetings


def _rivalry_component(meetings: list[dict]) -> dict:
    if not meetings:
        return {
            "key": "verified_history",
            "label": WEIGHT_LABELS["verified_history"],
            "available": False,
            "score": None,
            "value": "No verified current-season meeting",
            "explanation": "No current-season head-to-head row exists in the normalized data. The 10% weight is redistributed; no rivalry is invented.",
        }
    margins = [abs(_float(row.get("margin")) or 0) for row in meetings]
    average_margin = mean(margins) if margins else 0
    meetings_score = min(20, len(meetings) * 10)
    closeness = max(0.0, 20 - average_margin * 2)
    score = min(100, 60 + meetings_score + closeness)
    return {
        "key": "verified_history",
        "label": WEIGHT_LABELS["verified_history"],
        "available": True,
        "score": round(score, 1),
        "value": f"{len(meetings)} verified meeting{'s' if len(meetings) != 1 else ''} this season",
        "explanation": f"{len(meetings)} verified current-season meeting(s); average absolute margin {average_margin:.1f}. No external rivalry label is used.",
        "meetings": meetings,
    }


def _components(bundle: dict, fixture: dict, context: dict) -> dict:
    teams = context["teams"]
    home = teams.get(fixture.get("home_id"))
    away = teams.get(fixture.get("away_id"))
    if not home or not away:
        return {}
    win_pcts = [_float(team.get("win_pct")) for team in context["all_teams"] if _float(team.get("win_pct")) is not None]
    standings = round(
        (
            _pct_rank(win_pcts, _float(home.get("win_pct")))
            + _pct_rank(win_pcts, _float(away.get("win_pct")))
        ) / 2,
        1,
    )
    pair_distance = _standardized_distance(home, away, context["spreads"])
    style_score = _pct_rank(context["style_values"], pair_distance)
    home_form = _form_mean(_form(bundle, home["id"]))
    away_form = _form_mean(_form(bundle, away["id"]))
    form_diff = abs(home_form - away_form) if home_form is not None and away_form is not None else None
    form_score = _pct_rank(context["form_values"], form_diff) if form_diff is not None else 0.0
    positional_value = _positional_contrast(home, away)
    positional_score = _pct_rank(context["positional_values"], positional_value) if positional_value is not None else 0.0
    meetings = _h2h(bundle, home["id"], away["id"])
    rivalry = _rivalry_component(meetings)
    components = {
        "standings_strength": {
            "key": "standings_strength",
            "label": WEIGHT_LABELS["standings_strength"],
            "available": True,
            "score": standings,
            "value": f"{_record(home)} vs {_record(away)}",
            "explanation": f"Average win-percentage percentile: {_record(home)} vs {_record(away)}.",
        },
        "style_contrast": {
            "key": "style_contrast",
            "label": WEIGHT_LABELS["style_contrast"],
            "available": True,
            "score": style_score,
            "value": f"Pair distance {pair_distance:.2f}σ",
            "explanation": "Percentile of the pair's standardized distance across pace, points per possession, points allowed, effective shooting, turnovers, offensive rebounding and three-point rate.",
        },
        "form": {
            "key": "form",
            "label": WEIGHT_LABELS["form"],
            "available": form_score > 0 or form_diff is not None,
            "score": form_score,
            "value": f"{home_form:+.3f} vs {away_form:+.3f}" if home_form is not None and away_form is not None else "Recent form unavailable",
            "explanation": "Absolute difference in last-five points-per-possession differential, percentile-ranked across the league.",
        },
        "positional_differences": {
            "key": "positional_differences",
            "label": WEIGHT_LABELS["positional_differences"],
            "available": positional_value is not None,
            "score": positional_score,
            "value": f"{positional_value:.3f}" if positional_value is not None else "Positional splits unavailable",
            "explanation": "Combined guard/forward/center offense-vs-opponent-allowance mismatch, percentile-ranked across the league.",
        },
        "verified_history": rivalry,
    }
    available = {key: row for key, row in components.items() if row.get("available") and row.get("score") is not None}
    total_weight = sum(RANK_WEIGHTS[key] for key in available) or 1.0
    effective = {key: RANK_WEIGHTS[key] / total_weight for key in RANK_WEIGHTS}
    for key, row in components.items():
        if key not in available:
            effective[key] = 0.0
    total = round(sum(available[key]["score"] * effective[key] for key in available), 1)
    return {
        "score": total,
        "components": components,
        "weights": RANK_WEIGHTS,
        "effective_weights": {key: round(value, 4) for key, value in effective.items()},
        "available_weight": round(total_weight, 4),
    }


def _context(bundle: dict) -> dict:
    teams, spreads, style_values, form_values, positional_values = _pair_vectors(bundle)
    return {
        "all_teams": teams,
        "teams": _team_map(bundle),
        "spreads": spreads,
        "style_values": style_values,
        "form_values": form_values,
        "positional_values": positional_values,
    }


def rank_week(bundle: dict, week_start: str) -> dict:
    context = _context(bundle)
    fixtures = fixtures_for_week(bundle, week_start)
    ranked = []
    for fixture in fixtures:
        components = _components(bundle, fixture, context)
        brief = fixture_brief(fixture, bundle)
        brief["ranking"] = components
        ranked.append(brief)
    ranked.sort(key=lambda row: (-(row.get("ranking") or {}).get("score", 0), row.get("date") or "", row.get("id") or 0))
    for index, row in enumerate(ranked, start=1):
        row["suggested_rank"] = index
    suggestions = ranked[:3]
    weeks = available_weeks(bundle)
    selected = next((week for week in weeks if week["start"] == week_start), None)
    if selected is None:
        try:
            start_date = date.fromisoformat(week_start)
        except (TypeError, ValueError):
            start_date = next_week_range()[0]
        selected = {
            "start": start_date.isoformat(),
            "end": (start_date + timedelta(days=6)).isoformat(),
            "label": _week_label(start_date, start_date + timedelta(days=6)),
            "rounds": [],
            "is_double_round": False,
            "game_count": len(ranked),
            "deduplicated": 0,
            "empty": len(ranked) == 0,
            "default": False,
        }
    return {
        "week": selected,
        "weeks": weeks,
        "fixtures": ranked,
        "suggestions": suggestions,
        "unplaced": unplaced_fixtures(bundle),
        "weights": RANK_WEIGHTS,
        "weight_labels": WEIGHT_LABELS,
        "weight_help": WEIGHT_HELP,
        "notes": [
            "Fixtures are deduplicated by date, round, home and away.",
            "Double rounds are shown as one week with both rounds.",
            "Tip times are not in the normalized source; Time TBC is shown without guessing.",
            "Undated fixtures are listed separately; no postponement status is invented.",
        ],
    }


def _key_players(bundle: dict, team_id: int) -> list[dict]:
    rows = []
    for player in bundle.get("players") or []:
        if player.get("team_id") != team_id or not player.get("qualified"):
            continue
        stats = player.get("stats") or {}
        score = _float(stats.get("score"))
        if score is None:
            continue
        rows.append({
            "name": player.get("name"),
            "last": player.get("last"),
            "position": player.get("position"),
            "score": score,
            "usage": _float(stats.get("usage_pct")),
            "ts": _float(stats.get("ts_pct")),
            "minutes": _float(stats.get("time_played")),
            "assists": _float(stats.get("assistances")),
            "rebounds": _float(stats.get("total_rebounds")),
        })
    rows.sort(key=lambda row: row["score"], reverse=True)
    return rows[:4]


def _splits(bundle: dict, team_id: int) -> dict:
    logs = list(((bundle.get("team_game_logs") or {}).get(str(team_id)) or []))
    out = {}
    for key, home in (("home", True), ("away", False)):
        subset = [row for row in logs if bool(row.get("is_home")) is home]
        points = [_float(row.get("points")) for row in subset if _float(row.get("points")) is not None]
        allowed = [_float(row.get("allowed")) for row in subset if _float(row.get("allowed")) is not None]
        ppps = []
        allowed_ppps = []
        for row in subset:
            stats = row.get("stats") or {}
            possessions = _float(stats.get("possessions"))
            if possessions:
                ppps.append((_float(row.get("points")) or 0) / possessions)
                allowed_ppps.append((_float(row.get("allowed")) or 0) / possessions)
        wins = sum(1 for row in subset if row.get("win"))
        out[key] = {
            "games": len(subset),
            "record": f"{wins}–{len(subset) - wins}",
            "ppg": round(mean(points), 1) if points else None,
            "opp_ppg": round(mean(allowed), 1) if allowed else None,
            "ppp": round(mean(ppps), 3) if ppps else None,
            "allowed_ppp": round(mean(allowed_ppps), 3) if allowed_ppps else None,
        }
    return out


def _quarters(bundle: dict, team_id: int) -> list[dict]:
    logs = list(((bundle.get("team_game_logs") or {}).get(str(team_id)) or []))
    rows = []
    for period in range(QUARTERS):
        team_values = []
        opp_values = []
        for log in logs:
            team_q = log.get("quarters_team") or []
            opp_q = log.get("quarters_opponent") or []
            if len(team_q) > period and len(opp_q) > period:
                team_value = _float(team_q[period])
                opp_value = _float(opp_q[period])
                if team_value is not None and opp_value is not None:
                    team_values.append(team_value)
                    opp_values.append(opp_value)
        if not team_values:
            continue
        rows.append({
            "period": period + 1,
            "team": round(mean(team_values), 1),
            "opponent": round(mean(opp_values), 1),
            "margin": round(mean([a - b for a, b in zip(team_values, opp_values)]), 1),
            "games": len(team_values),
        })
    return rows


def analysis(bundle: dict, game_id: int) -> dict:
    fixture = next((row for row in bundle.get("fixtures") or [] if row.get("id") == game_id), None)
    if not fixture:
        # Accept an api_id too, but only when it maps to a normalized fixture.
        fixture = next((row for row in bundle.get("fixtures") or [] if row.get("api_id") == game_id), None)
    if not fixture:
        return {"ok": False, "error": "Fixture not found in the frozen bundle."}
    teams = _team_map(bundle)
    home = teams.get(fixture.get("home_id"))
    away = teams.get(fixture.get("away_id"))
    if not home or not away:
        return {"ok": False, "error": "A team row is missing for this fixture."}
    meetings = _h2h(bundle, home["id"], away["id"])
    ranking = rank_week(bundle, m3._fixture_week(bundle, fixture["id"])["start"] if m3._fixture_week(bundle, fixture["id"]) else "") if m3._fixture_week(bundle, fixture["id"]) else None
    ranked_fixture = next((row for row in (ranking or {}).get("fixtures", []) if row["id"] == fixture["id"]), None)
    return {
        "ok": True,
        "fixture": fixture_brief(fixture, bundle),
        "ranking": ranked_fixture.get("ranking") if ranked_fixture else None,
        "teams": {
            "home": {
                "id": home["id"],
                "name": home["name"],
                "short": home["short"],
                "mark": home["mark"],
                "record": _record(home),
                "pace": home.get("pace"),
                "ppp": home.get("ppp"),
                "allowed_ppp": home.get("allowed_ppp"),
                "ppp_diff_per100": round((home.get("ppp_diff") or 0) * 100, 1),
                "efg": (home.get("aggregate") or {}).get("efg"),
                "ts_pct": (home.get("aggregate") or {}).get("ts_pct"),
                "tov_pct": (home.get("aggregate") or {}).get("tov_pct"),
                "orb_pct": (home.get("aggregate") or {}).get("orb_pct"),
                "three_rate": (home.get("aggregate") or {}).get("three_rate"),
                "ppg": (home.get("aggregate") or {}).get("ppg"),
                "opp_ppg": (home.get("aggregate") or {}).get("opp_ppg"),
                "apg": (home.get("aggregate") or {}).get("apg"),
                "topg": (home.get("aggregate") or {}).get("topg"),
                "positional": home.get("positional") or {},
                "shares": home.get("shares") or {},
                "form": _form(bundle, home["id"])[-FORM_WINDOW:],
                "splits": _splits(bundle, home["id"]),
                "quarters": _quarters(bundle, home["id"]),
                "key_players": _key_players(bundle, home["id"]),
            },
            "away": {
                "id": away["id"],
                "name": away["name"],
                "short": away["short"],
                "mark": away["mark"],
                "record": _record(away),
                "pace": away.get("pace"),
                "ppp": away.get("ppp"),
                "allowed_ppp": away.get("allowed_ppp"),
                "ppp_diff_per100": round((away.get("ppp_diff") or 0) * 100, 1),
                "efg": (away.get("aggregate") or {}).get("efg"),
                "ts_pct": (away.get("aggregate") or {}).get("ts_pct"),
                "tov_pct": (away.get("aggregate") or {}).get("tov_pct"),
                "orb_pct": (away.get("aggregate") or {}).get("orb_pct"),
                "three_rate": (away.get("aggregate") or {}).get("three_rate"),
                "ppg": (away.get("aggregate") or {}).get("ppg"),
                "opp_ppg": (away.get("aggregate") or {}).get("opp_ppg"),
                "apg": (away.get("aggregate") or {}).get("apg"),
                "topg": (away.get("aggregate") or {}).get("topg"),
                "positional": away.get("positional") or {},
                "shares": away.get("shares") or {},
                "form": _form(bundle, away["id"])[-FORM_WINDOW:],
                "splits": _splits(bundle, away["id"]),
                "quarters": _quarters(bundle, away["id"]),
                "key_players": _key_players(bundle, away["id"]),
            },
        },
        "positional_matchups": [
            {
                "position": position,
                "home_offense": (home.get("positional") or {}).get(f"{position}_points_per_possession"),
                "away_allowance": (away.get("positional") or {}).get(f"allowed_{position}_points_per_possession"),
                "away_offense": (away.get("positional") or {}).get(f"{position}_points_per_possession"),
                "home_allowance": (home.get("positional") or {}).get(f"allowed_{position}_points_per_possession"),
            }
            for position in ("guard", "forward", "center")
        ],
        "head_to_head": {
            "verified": bool(meetings),
            "meetings": meetings,
            "note": "Verified current-season meetings only." if meetings else "No verified current-season meeting in the normalized data.",
        },
        "notes": [
            "All performance values use completed games in the frozen snapshot.",
            "Tip time is not in the normalized source.",
            "No rivalry metadata is inferred.",
        ],
    }
