"""Dynamic fixture-week and matchup selection for the M2 prototypes."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from statistics import mean
from zoneinfo import ZoneInfo

from analytics.models import Game, PlayerTeamSeason, Season, TeamGame, TeamSeason
from analytics.services.metrics import recent_form, safe_float


def today_athens() -> date:
    return datetime.now(ZoneInfo("Europe/Athens")).date()


def next_week_range(now_date: date | None = None) -> tuple[date, date]:
    today = now_date or today_athens()
    if today.weekday() == 0:
        start = today
    else:
        start = today + timedelta(days=7 - today.weekday())
    return start, start + timedelta(days=6)


def upcoming_fixtures(start: date, end: date):
    return list(
        Game.objects.filter(date_played__gte=start, date_played__lte=end, is_played=False)
        .exclude(home_team__isnull=True)
        .exclude(away_team__isnull=True)
        .select_related("home_team", "away_team", "season")
        .order_by("date_played", "api_id")
    )


def active_season() -> Season | None:
    season = Season.objects.filter(is_active=True).first()
    if season:
        return season
    season = Season.objects.filter(is_default=True).first()
    if season:
        return season
    return Season.objects.order_by("-title").first()


def current_team_season(team_id: int, season: Season | None = None) -> TeamSeason | None:
    season = season or active_season()
    if season is None:
        return None
    return TeamSeason.objects.filter(team_id=team_id, season=season).select_related("team", "season").first()


def completed_team_games(team_id: int, season: Season | None = None):
    season = season or active_season()
    return list(
        TeamGame.objects.filter(team_id=team_id, game__season=season, game__is_played=True)
        .select_related("game", "game__home_team", "game__away_team", "team")
        .order_by("game__date_played", "game__api_id")
    )


def team_form(team_id: int, season: Season | None = None, limit: int = 5):
    return recent_form(completed_team_games(team_id, season), limit=limit)


def team_strength(team_season: TeamSeason | None) -> float:
    if not team_season or not team_season.games_played:
        return 0.0
    return (team_season.wins or 0) / team_season.games_played


def form_mean(form) -> float:
    vals = [row["ppp_diff"] for row in form if row.get("ppp_diff") is not None]
    return mean(vals) if vals else 0.0


def positional_contrast(home: TeamSeason | None, away: TeamSeason | None) -> float:
    if not home or not away:
        return 0.0
    hs, aws = home.stats or {}, away.stats or {}
    keys = ("guard", "forward", "center")
    score = 0.0
    for key in keys:
        h_off = safe_float(hs.get(f"{key}_points_per_possession"), 0.0)
        a_def = safe_float(aws.get(f"allowed_{key}_points_per_possession"), 0.0)
        a_off = safe_float(aws.get(f"{key}_points_per_possession"), 0.0)
        h_def = safe_float(hs.get(f"allowed_{key}_points_per_possession"), 0.0)
        score += abs(h_off - a_def) + abs(a_off - h_def)
    return score


def game_context(game: Game) -> dict:
    season = game.season
    home_ts = current_team_season(game.home_team_id, season)
    away_ts = current_team_season(game.away_team_id, season)
    home_form = team_form(game.home_team_id, season)
    away_form = team_form(game.away_team_id, season)
    return {
        "game": game,
        "home_ts": home_ts,
        "away_ts": away_ts,
        "home_form": home_form,
        "away_form": away_form,
        "home_strength": team_strength(home_ts),
        "away_strength": team_strength(away_ts),
        "positional_contrast": positional_contrast(home_ts, away_ts),
        "form_contrast": abs(form_mean(home_form) - form_mean(away_form)),
    }


def select_three_games(start: date, end: date) -> list[dict]:
    fixtures = upcoming_fixtures(start, end)
    contexts = [game_context(game) for game in fixtures]
    contexts = [
        ctx for ctx in contexts
        if ctx["home_ts"] and ctx["away_ts"]
        and (ctx["home_ts"].games_played or 0) >= 3
        and (ctx["away_ts"].games_played or 0) >= 3
    ]
    if not contexts:
        return []
    chosen: list[dict] = []
    chosen_ids: set[int] = set()

    def choose(score_key, label):
        candidates = [ctx for ctx in contexts if ctx["game"].id not in chosen_ids]
        if not candidates:
            candidates = contexts
        best = max(candidates, key=lambda ctx: score_key(ctx))
        chosen.append({"role": label, **best})
        chosen_ids.add(best["game"].id)

    choose(
        lambda ctx: ctx["home_strength"] + ctx["away_strength"]
        + (ctx["home_ts"].ppp_diff or 0.0) + (ctx["away_ts"].ppp_diff or 0.0),
        "team",
    )
    choose(lambda ctx: ctx["positional_contrast"], "positional")
    choose(lambda ctx: ctx["form_contrast"], "form")
    return chosen


def player_usage_ts(min_minutes: float = 15.0, limit: int = 60):
    season = active_season()
    rows = PlayerTeamSeason.objects.filter(
        season=season, qualified_min_games=True
    ).select_related("player", "team")
    out = []
    for row in rows:
        stats = row.stats or {}
        minutes = safe_float(stats.get("time_played"))
        usage = safe_float(stats.get("usage_pct"))
        ts = safe_float(stats.get("ts_pct"))
        points = safe_float(stats.get("score"))
        if minutes is None or minutes < min_minutes or usage is None or ts is None or points is None:
            continue
        out.append({
            "id": row.id, "player": row.player.display_name or row.player.name,
            "team": row.team.name, "team_mark": row.team.mark,
            "usage": usage, "ts": ts, "points": points, "minutes": minutes,
        })
    out.sort(key=lambda row: (row["usage"] + row["ts"] * 100) / 2, reverse=True)
    return out[:limit]


def player_three_point(min_attempts: int = 25, limit: int = 60):
    season = active_season()
    rows = PlayerTeamSeason.objects.filter(
        season=season, qualified_min_games=True
    ).select_related("player", "team")
    out = []
    for row in rows:
        stats = row.stats or {}
        attempts = safe_float(stats.get("field_goals_three_attempted"))
        pct = safe_float(stats.get("field_goals_three_percent"))
        points = safe_float(stats.get("score"))
        minutes = safe_float(stats.get("time_played"))
        if attempts is None or attempts < min_attempts or pct is None or pct <= 0:
            continue
        out.append({
            "id": row.id, "player": row.player.display_name or row.player.name,
            "team": row.team.name, "team_mark": row.team.mark,
            "attempts": attempts, "pct": pct, "points": points or 0, "minutes": minutes or 0,
        })
    out.sort(key=lambda row: (row["pct"], row["attempts"]), reverse=True)
    return out[:limit]
