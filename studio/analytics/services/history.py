"""Bounded read-only historical ingestion for M4.1.

Only completed seasons are imported. Each season is fetched from the public
Catch & Stats API with pagination/retry control, cached locally as raw JSON and
then normalized into the existing TeamSeason/PlayerTeamSeason tables. The
current season is never overwritten, and no external backend is modified.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Iterable

from django.conf import settings
from django.core.cache import cache
from django.db import transaction

from analytics.models import Player, PlayerTeamSeason, Season, Team, TeamSeason
from analytics.services.catchstats import (
    _float, _get_all, _int, _session, _slug, _write_json, display_player_name,
)

DATASETS = ("team_seasons", "team_games", "player_seasons", "player_analytics")
MIN_TEAM_GAMES = 20
MIN_TEAM_SEASONS = 10
MIN_PLAYER_ROWS = 100


class HistoryError(RuntimeError):
    pass


def history_seasons(season_ids: Iterable[int] | None = None) -> list[Season]:
    query = Season.objects.order_by("title")
    if season_ids:
        query = query.filter(api_id__in=list(season_ids))
    else:
        query = query.filter(is_active=False)
    return list(query)


def cache_root() -> Path:
    return Path(settings.DATA_ROOT) / "history" / "raw"


def _cache_path(season: Season) -> Path:
    safe = season.title.replace("/", "-").replace("\\", "-")
    return cache_root() / f"{season.api_id}_{safe}.json"


def _read_cache(path: Path) -> dict | None:
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict) or any(key not in payload for key in DATASETS):
        return None
    return payload


def _fetch_dataset(session, path: str, params: dict) -> dict:
    results, pages = _get_all(session, path, params)
    return {
        "count": pages[0].get("count") if pages else len(results),
        "pages": len(pages),
        "results": results,
    }


def _fetch_season(session, season: Season, refresh: bool, delay: float) -> dict:
    cached = None if refresh else _read_cache(_cache_path(season))
    if cached:
        return {**cached, "cached": True}
    payload = {
        "season": {
            "api_id": season.api_id,
            "title": season.title,
            "code": season.code,
        },
        "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "cached": False,
    }
    payload["team_seasons"] = _fetch_dataset(
        session, "teams/team-season/list/", {"season": season.api_id, "page_size": 1000}
    )
    time.sleep(delay)
    payload["team_games"] = _fetch_dataset(
        session, "games/game-team-list/", {"season": season.api_id, "page_size": 1000}
    )
    time.sleep(delay)
    payload["player_seasons"] = _fetch_dataset(
        session, "players/player-team-season/", {"season": season.api_id, "page_size": 1000}
    )
    time.sleep(delay)
    payload["player_analytics"] = _fetch_dataset(
        session,
        "analytics/player-team-season-analytics/",
        {"player_team_season__season": season.api_id, "page_size": 1000},
    )
    _write_json(_cache_path(season), payload)
    return payload


def _validate_season(payload: dict, season: Season) -> list[str]:
    issues: list[str] = []
    team_rows = payload["team_seasons"]["results"]
    game_rows = payload["team_games"]["results"]
    players = payload["player_seasons"]["results"]
    analytics = payload["player_analytics"]["results"]
    if len(team_rows) < MIN_TEAM_SEASONS:
        issues.append(f"only {len(team_rows)} team-season rows")
    if not game_rows:
        issues.append("no team-game rows")
    if len(players) < MIN_PLAYER_ROWS:
        issues.append(f"only {len(players)} player-season rows")
    for row in team_rows:
        if row.get("season") not in (None, season.api_id):
            issues.append(f"team-season row has season {row.get('season')}")
            break
    for row in game_rows:
        if row.get("season") not in (None, season.api_id):
            issues.append(f"team-game row has season {row.get('season')}")
            break
    for row in players:
        if row.get("season") not in (None, season.api_id):
            issues.append(f"player-season row has season {row.get('season')}")
            break
    for row in analytics:
        if row.get("season_title") not in (None, season.title):
            issues.append(f"analytics row has season {row.get('season_title')}")
            break
    return issues


def _team_game_aggregates(rows: list[dict]) -> dict[int, dict]:
    out: dict[int, dict] = {}
    for row in rows:
        team_id = _int(row.get("team"))
        if team_id is None:
            continue
        bucket = out.setdefault(team_id, {
            "games": 0, "wins": 0, "losses": 0, "points": 0.0, "allowed": 0.0,
            "fga": 0.0, "fga3": 0.0, "fta": 0.0, "tov": 0.0,
        })
        bucket["games"] += 1
        bucket["wins"] += 1 if row.get("win_status") else 0
        bucket["losses"] += 0 if row.get("win_status") else 1
        bucket["points"] += _float(row.get("standingScore"), 0) or 0
        bucket["allowed"] += _float(row.get("allowed_points"), 0) or 0
        bucket["fga"] += _float(row.get("field_goals_attempted_total"), 0) or 0
        bucket["fga3"] += _float(row.get("field_goals_attempted_three"), 0) or 0
        bucket["fta"] += _float(row.get("free_throws_attempted"), 0) or 0
        bucket["tov"] += _float(row.get("turnovers"), 0) or 0
    for bucket in out.values():
        games = bucket["games"] or 0
        bucket["three_attempts_per_game"] = bucket["fga3"] / games if games else None
        bucket["three_rate"] = bucket["fga3"] / bucket["fga"] if bucket["fga"] else None
        bucket["points_per_game"] = bucket["points"] / games if games else None
        bucket["allowed_per_game"] = bucket["allowed"] / games if games else None
    return out


def _team_payload(team_row: dict) -> dict:
    return {
        "pace": _float(team_row.get("avg_pace")),
        "ppp": _float(team_row.get("points_per_possession")),
        "allowed_ppp": _float(team_row.get("allowed_points_per_possession")),
        "ppp_diff": (
            (_float(team_row.get("points_per_possession"), 0) or 0)
            - (_float(team_row.get("allowed_points_per_possession"), 0) or 0)
        ) if team_row.get("points_per_possession") is not None and team_row.get("allowed_points_per_possession") is not None else None,
        "ortg": _float(team_row.get("offensive_rating")),
        "drtg": _float(team_row.get("defensive_rating")),
        "positional": {
            "guard_points_per_possession": _float(team_row.get("guard_points_per_possession")),
            "forward_points_per_possession": _float(team_row.get("forward_points_per_possession")),
            "center_points_per_possession": _float(team_row.get("center_points_per_possession")),
            "allowed_guard_points_per_possession": _float(team_row.get("allowed_guard_points_per_possession")),
            "allowed_forward_points_per_possession": _float(team_row.get("allowed_forward_points_per_possession")),
            "allowed_center_points_per_possession": _float(team_row.get("allowed_center_points_per_possession")),
        },
    }


def _positional_shares(positional: dict) -> dict:
    keys = (
        "guard_points_per_possession",
        "forward_points_per_possession",
        "center_points_per_possession",
    )
    allowed = (
        "allowed_guard_points_per_possession",
        "allowed_forward_points_per_possession",
        "allowed_center_points_per_possession",
    )
    total = sum((positional.get(key) or 0) for key in keys)
    total_allowed = sum((positional.get(key) or 0) for key in allowed)
    return {
        "guard_share": (positional.get(keys[0]) or 0) / total if total else None,
        "forward_share": (positional.get(keys[1]) or 0) / total if total else None,
        "center_share": (positional.get(keys[2]) or 0) / total if total else None,
        "allowed_guard_share": (positional.get(allowed[0]) or 0) / total_allowed if total_allowed else None,
        "allowed_forward_share": (positional.get(allowed[1]) or 0) / total_allowed if total_allowed else None,
        "allowed_center_share": (positional.get(allowed[2]) or 0) / total_allowed if total_allowed else None,
    }


def _player_stats(row: dict, analytics: dict | None) -> dict:
    stats = dict(row)
    if analytics:
        for key in (
            "std", "std_home", "std_road", "games", "total_games",
            "consistency_score", "fantasy_consistency_score",
            "ast_pct", "ast_ratio", "ast_to_ratio", "per",
            "fantasy_points_floor", "fantasy_points_ceiling",
        ):
            if key in analytics and analytics.get(key) is not None:
                stats[key] = analytics[key]
        stats["analytics_id"] = analytics.get("id")
        stats["games_source"] = "source player-team-season analytics"
    games = _int(stats.get("games"))
    if games is None:
        games = _int(stats.get("total_games"))
    if games is not None:
        stats["games_played"] = games
    return stats


def _upsert_season(season: Season, payload: dict) -> dict:
    team_rows = payload["team_seasons"]["results"]
    game_rows = payload["team_games"]["results"]
    player_rows = payload["player_seasons"]["results"]
    analytics_rows = payload["player_analytics"]["results"]
    analytics_by_pts = {
        _int(row.get("player_team_season")): row
        for row in analytics_rows
        if _int(row.get("player_team_season")) is not None
    }
    game_aggs = _team_game_aggregates(game_rows)

    teams: dict[int, Team] = {}
    team_seasons = 0
    for row in team_rows:
        team_api = _int(row.get("team"))
        if team_api is None:
            continue
        title = row.get("team_title") or f"Team {team_api}"
        team, _ = Team.objects.get_or_create(
            api_id=team_api,
            defaults={"name": title, "alias": title, "slug": _slug(title)},
        )
        teams[team_api] = team
        aggregate = game_aggs.get(team_api, {})
        stats = dict(row)
        stats.update({
            "games_observed": aggregate.get("games"),
            "wins_observed": aggregate.get("wins"),
            "losses_observed": aggregate.get("losses"),
            "points": aggregate.get("points"),
            "allowed_points": aggregate.get("allowed"),
            "fga": aggregate.get("fga"),
            "fga3": aggregate.get("fga3"),
            "fta": aggregate.get("fta"),
            "turnovers": aggregate.get("tov"),
            "three_attempts": aggregate.get("fga3"),
            "three_attempts_per_game": aggregate.get("three_attempts_per_game"),
            "three_rate": aggregate.get("three_rate"),
            "points_per_game": aggregate.get("points_per_game"),
            "allowed_per_game": aggregate.get("allowed_per_game"),
            "history_complete": (aggregate.get("games") or 0) >= MIN_TEAM_GAMES,
        })
        payload_fields = _team_payload(row)
        stats.update(payload_fields)
        TeamSeason.objects.update_or_create(
            api_id=_int(row.get("id")),
            defaults={
                "team": team,
                "season": season,
                "title": f"{title} {season.title}",
                "stats": stats,
                "games_played": aggregate.get("games"),
                "wins": aggregate.get("wins"),
                "losses": aggregate.get("losses"),
                "pace": payload_fields["pace"],
                "ppp": payload_fields["ppp"],
                "allowed_ppp": payload_fields["allowed_ppp"],
                "ppp_diff": payload_fields["ppp_diff"],
            },
        )
        team_seasons += 1

    player_count = 0
    player_objects = 0
    analytics_matched = 0
    for row in player_rows:
        team_api = _int(row.get("team"))
        if team_api is None:
            continue
        team = teams.get(team_api)
        if team is None:
            title = row.get("team_name") or f"Team {team_api}"
            team, _ = Team.objects.get_or_create(
                api_id=team_api,
                defaults={"name": title, "alias": title, "slug": _slug(title)},
            )
            teams[team_api] = team
        player_api = _int(row.get("player"))
        if player_api is None:
            continue
        raw_name = row.get("player_name") or f"Player {player_api}"
        display = display_player_name(raw_name)
        player, _ = Player.objects.get_or_create(
            api_id=player_api,
            defaults={"name": raw_name, "display_name": display, "position": row.get("position_title") or ""},
        )
        player_objects += 1
        analytics = analytics_by_pts.get(_int(row.get("id")))
        if analytics is None:
            # Some source rows use a different player_team_season id; match by player + season if unambiguous.
            candidates = [
                item for item in analytics_rows
                if _int(item.get("player")) == player_api
            ]
            if len(candidates) == 1:
                analytics = candidates[0]
        if analytics:
            analytics_matched += 1
        stats = _player_stats(row, analytics)
        stats["history_season"] = season.title
        stats["history_season_label"] = season.title.replace("-20", "-")
        PlayerTeamSeason.objects.update_or_create(
            api_id=_int(row.get("id")),
            defaults={
                "player": player,
                "team": team,
                "season": season,
                "title": f"{display} · {team.name} · {season.title}",
                "position": row.get("position_title") or "",
                "stats": stats,
                "qualified_min_games": (_int(stats.get("games_played"), 0) or 0) >= 5,
            },
        )
        player_count += 1

    return {
        "season": season.title,
        "season_api_id": season.api_id,
        "team_seasons": team_seasons,
        "team_games": len(game_rows),
        "player_seasons": player_count,
        "player_objects": player_objects,
        "analytics_rows": len(analytics_rows),
        "analytics_matched": analytics_matched,
        "cache": str(_cache_path(season)),
    }


def sync_history(
    season_ids: Iterable[int] | None = None,
    *,
    refresh: bool = False,
    write_db: bool = True,
    delay: float = 0.25,
    cached_only: bool = False,
) -> dict:
    seasons = history_seasons(season_ids)
    if not seasons:
        raise HistoryError("No completed seasons are configured.")
    session = None if cached_only else _session()
    results = []
    issues = []
    for season in seasons:
        if cached_only:
            payload = None if refresh else _read_cache(_cache_path(season))
            if payload is None:
                issues.append({"season": season.title, "issues": ["no local cached season file"]})
                results.append({"season": season.title, "season_api_id": season.api_id, "status": "missing_cache", "issues": ["no local cached season file"], "cache": str(_cache_path(season))})
                continue
            payload = {**payload, "cached": True}
        else:
            payload = _fetch_season(session, season, refresh, delay)
        season_issues = _validate_season(payload, season)
        if season_issues:
            issues.append({"season": season.title, "issues": season_issues})
            results.append({
                "season": season.title,
                "season_api_id": season.api_id,
                "status": "skipped",
                "issues": season_issues,
                "cache": str(_cache_path(season)),
            })
            continue
        if write_db:
            with transaction.atomic():
                summary = _upsert_season(season, payload)
            summary["status"] = "imported"
        else:
            summary = {
                "season": season.title,
                "season_api_id": season.api_id,
                "status": "cached",
                "counts": {
                    "team_seasons": len(payload["team_seasons"]["results"]),
                    "team_games": len(payload["team_games"]["results"]),
                    "player_seasons": len(payload["player_seasons"]["results"]),
                    "analytics_rows": len(payload["player_analytics"]["results"]),
                },
                "cache": str(_cache_path(season)),
            }
        summary["cached"] = payload.get("cached", False)
        results.append(summary)
        time.sleep(delay)
    if write_db:
        cache.clear()
    return {
        "ok": not issues,
        "cached_only": cached_only,
        "seasons": results,
        "issues": issues,
        "cache_root": str(cache_root()),
    }
