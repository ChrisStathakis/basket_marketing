"""Bounded, cached player game-log and active-season analytics ingestion.

M8 closes the M4.1 ingestion gaps using the public read-only Catch & Stats API:

- one request for the active-season ``analytics/player-team-season-analytics/``
  rows (real current-season ``ast_pct``/``usage_pct``);
- one request per completed active-season game for
  ``players/player-game-stats/?game=<api_id>`` (exact participation, scoring,
  assists, shooting and minutes).

Every response is cached under the gitignored ``data/history/game_logs/``
folder. Repeat runs make zero external requests. The active DataSnapshot rows
and all frozen project bundles are never rewritten. Quantities are bounded by
``max_requests`` and ``limit`` so the command cannot become a mass loop.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from django.conf import settings
from django.db import transaction

from analytics.models import (
    Game, Player, PlayerGameLog, PlayerTeamSeason, Team, TeamGame,
)
from analytics.services import catchstats
from analytics.services.schedule import active_season

MAX_REQUESTS_DEFAULT = 220
DELAY_DEFAULT = 0.1
ACTIVE_ANALYTICS_KEYS = (
    "ast_pct", "ast_ratio", "ast_to_ratio", "usage_pct", "usage_rate",
    "ts_pct", "efg_pct", "pps", "tov_pct", "three_p_rate", "free_throw_rate",
    "offensive_rating", "defensive_rating", "net_rating", "per", "cv", "std",
    "std_home", "std_road", "consistency_score", "fantasy_consistency_score",
    "fantasy_points_floor", "fantasy_points_ceiling", "games", "total_games",
    "custom_efficiency_rating",
)
NUMERIC_ROW_KEYS = (
    "score", "time_played", "valuation", "field_goals_made_two",
    "field_goals_attempted_two", "field_goals_made_three",
    "field_goals_attempted_three", "free_throws_made",
    "free_throws_attempted", "field_goals_made_total",
    "field_goals_attempted_total", "accuracy_made", "accuracy_attempted",
    "total_rebounds", "offensiverebounds", "defensiverebounds", "assistances",
    "steal", "turnovers", "blocks_against", "blocks_favour",
    "field_goals_two_percent", "field_goals_three_percent",
    "free_throws_percent", "fouls_committed", "fouls_received", "plusMinus",
    "grade_fantasy_points", "usage_rate", "ts_pct", "efg_pct",
)


class PlayerLogError(RuntimeError):
    pass


def _cache_root() -> Path:
    return Path(settings.DATA_ROOT) / "history" / "game_logs"


def _season_dir(season) -> Path:
    safe = str(season.title).replace("/", "-").replace("\\", "-")
    return _cache_root() / f"{season.api_id}_{safe}"


def _read_cache(path: Path) -> dict | None:
    if not path.exists():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
        return None
    return payload


def _normalize_row(row: dict) -> dict:
    out = dict(row)
    for key in NUMERIC_ROW_KEYS:
        if key in out and out.get(key) is not None:
            out[key] = catchstats._float(out.get(key), out.get(key))
    for key in ("id", "game", "team", "player", "game_team"):
        if out.get(key) is not None:
            value = catchstats._int(out.get(key))
            if value is not None:
                out[key] = value
    return out


def _fetch_active_analytics(session, season, path: Path, refresh: bool, delay: float) -> tuple[list[dict], bool, int]:
    cached = None if refresh else _read_cache(path)
    if cached is not None:
        rows = cached.get("results") or []
        if all(str(row.get("season_title") or season.title) == season.title for row in rows):
            return rows, True, 0
    results, pages = catchstats._get_all(
        session,
        "analytics/player-team-season-analytics/",
        {"player_team_season__season": season.api_id, "page_size": 1000},
    )
    rows = [_normalize_row(row) for row in results]
    payload = {
        "season": season.title,
        "season_api_id": season.api_id,
        "count": pages[0].get("count") if pages else len(rows),
        "pages": len(pages),
        "results": rows,
        "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    catchstats._write_json(path, payload)
    if delay:
        time.sleep(delay)
    return rows, False, 1


def _merge_active_analytics(season, rows: list[dict]) -> dict:
    by_season_id = {
        row.api_id: row for row in PlayerTeamSeason.objects.filter(season=season)
    }
    matched = 0
    updated = 0
    unmatched = []
    with transaction.atomic():
        for analytics in rows:
            pts_api = catchstats._int(analytics.get("player_team_season"))
            target = by_season_id.get(pts_api)
            if target is None:
                unmatched.append(pts_api)
                continue
            matched += 1
            stats = dict(target.stats or {})
            changed = False
            for key in ACTIVE_ANALYTICS_KEYS:
                value = analytics.get(key)
                if value is not None:
                    stats[key] = value
                    changed = True
            if analytics.get("id") is not None:
                stats["active_analytics_id"] = analytics.get("id")
                changed = True
            if changed:
                stats["active_analytics_source"] = "analytics/player-team-season-analytics"
                target.stats = stats
                target.save(update_fields=["stats", "updated_at"])
                updated += 1
    return {
        "analytics_rows": len(rows),
        "analytics_matched": matched,
        "analytics_updated": updated,
        "analytics_unmatched": unmatched[:20],
    }


def _game_quality(game: Game, rows: list[dict], team_games: list[TeamGame]) -> list[str]:
    issues: list[str] = []
    if not rows:
        issues.append("no player rows")
        return issues
    bad_game = {row.get("game") for row in rows if catchstats._int(row.get("game")) != game.api_id}
    if bad_game:
        issues.append(f"rows reference another game: {sorted(x for x in bad_game if x is not None)[:5]}")
    by_team: dict[int, dict] = {}
    for row in rows:
        tg_api = catchstats._int(row.get("game_team"))
        bucket = by_team.setdefault(tg_api, {"points": 0.0, "assists": 0.0, "count": 0})
        bucket["points"] += catchstats._float(row.get("score"), 0) or 0
        bucket["assists"] += catchstats._float(row.get("assistances"), 0) or 0
        bucket["count"] += 1
    for tg in team_games:
        bucket = by_team.get(tg.api_id)
        if not bucket:
            issues.append(f"missing player rows for team game {tg.api_id}")
            continue
        if tg.points is not None and abs(bucket["points"] - float(tg.points)) > 0.01:
            issues.append(f"points sum {bucket['points']:.0f} vs team game {tg.points} ({tg.api_id})")
        team_assists = catchstats._float((tg.stats or {}).get("assistances"))
        if team_assists is not None and abs(bucket["assists"] - team_assists) > 0.01:
            issues.append(f"assists sum {bucket['assists']:.0f} vs team game {team_assists:.0f} ({tg.api_id})")
    return issues


def sync_game_logs(
    season=None,
    *,
    refresh: bool = False,
    delay: float = DELAY_DEFAULT,
    max_requests: int = MAX_REQUESTS_DEFAULT,
    limit: int = 0,
    write_db: bool = True,
    cached_only: bool = False,
    progress=None,
) -> dict:
    """Fetch/cache active analytics + one bounded request per completed game.

    With ``cached_only=True`` no network session is opened; only locally
    cached active analytics and game-log files are imported into the database.
    Games missing from the local cache are listed in ``missing_cached_games``
    and left without logs (never inferred from unrelated fields).
    """
    season = season or active_season()
    if season is None:
        raise PlayerLogError("No active season is available. Sync the active season first.")
    session = None if cached_only else catchstats._session()
    folder = _season_dir(season)
    folder.mkdir(parents=True, exist_ok=True)
    requests_made = 0
    games = list(
        Game.objects.filter(season=season, is_played=True)
        .order_by("date_played", "api_id")
    )
    games_total = len(games)
    if limit and limit > 0:
        games = games[:limit]

    analytics_path = folder / "active_player_analytics.json"
    if cached_only:
        cached_analytics = _read_cache(analytics_path)
        if cached_analytics is not None:
            analytics_rows, analytics_cached, analytics_error = cached_analytics.get("results") or [], True, ""
        else:
            analytics_rows, analytics_cached, analytics_error = [], False, "no local cached active analytics file"
    else:
        try:
            analytics_rows, analytics_cached, used = _fetch_active_analytics(
                session, season, analytics_path, refresh, max(0.0, delay),
            )
            requests_made += used
        except Exception as exc:  # noqa: BLE001
            analytics_rows, analytics_cached = [], False
            analytics_error = f"{type(exc).__name__}: {exc}"
        else:
            analytics_error = ""
    analytics_summary = {
        "analytics_rows": len(analytics_rows),
        "analytics_cached": analytics_cached,
        "analytics_error": analytics_error,
    }
    if write_db and analytics_rows:
        analytics_summary.update(_merge_active_analytics(season, analytics_rows))

    pts_by_api = {
        row.api_id: row for row in PlayerTeamSeason.objects.filter(season=season)
    }
    players_by_api = {row.api_id: row for row in Player.objects.all()}
    team_games_by_api = {
        row.api_id: row for row in TeamGame.objects.filter(game__season=season, game__is_played=True)
    }
    team_games_by_game: dict[int, list[TeamGame]] = {}
    for tg in team_games_by_api.values():
        team_games_by_game.setdefault(tg.game_id, []).append(tg)

    fetched_games = 0
    cached_games = 0
    rows_total = 0
    games_with_logs = 0
    unmatched_rows = 0
    quality_issues: list[dict] = []
    missing_cached_games: list[int] = []
    truncated = False
    processed = 0
    for game in games:
        cache_path = folder / f"game_{game.api_id}.json"
        cached = None if (refresh and not cached_only) else _read_cache(cache_path)
        if cached is not None:
            raw_rows = cached.get("results") or []
            cached_games += 1
        elif cached_only:
            missing_cached_games.append(game.api_id)
            continue
        else:
            if requests_made >= max_requests:
                truncated = True
                break
            try:
                results, pages = catchstats._get_all(
                    session,
                    "players/player-game-stats/",
                    {"game": game.api_id, "page_size": 1000},
                )
            except Exception as exc:  # noqa: BLE001
                quality_issues.append({"game": game.api_id, "error": f"{type(exc).__name__}: {exc}"})
                if delay:
                    time.sleep(delay)
                continue
            requests_made += 1
            fetched_games += 1
            raw_rows = [_normalize_row(row) for row in results]
            catchstats._write_json(cache_path, {
                "game_api_id": game.api_id,
                "season": season.title,
                "count": pages[0].get("count") if pages else len(raw_rows),
                "pages": len(pages),
                "results": raw_rows,
                "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            })
            if delay:
                time.sleep(delay)
        processed += 1
        if progress and processed % 20 == 0:
            progress(f"{processed}/{len(games)} games processed ({requests_made} requests)")
        rows_total += len(raw_rows)
        if raw_rows:
            games_with_logs += 1
        issues = _game_quality(game, raw_rows, team_games_by_game.get(game.id, []))
        if issues:
            quality_issues.append({"game": game.api_id, "issues": issues})
        if not write_db:
            continue
        with transaction.atomic():
            for row in raw_rows:
                api_id = catchstats._int(row.get("id"))
                pts_api = catchstats._int(row.get("team"))
                player_season = pts_by_api.get(pts_api)
                if api_id is None or player_season is None:
                    unmatched_rows += 1
                    continue
                player = player_season.player
                if row.get("player") is not None and catchstats._int(row.get("player")) != player.api_id:
                    other = players_by_api.get(catchstats._int(row.get("player")))
                    if other is None:
                        unmatched_rows += 1
                        continue
                    player = other
                team_game = team_games_by_api.get(catchstats._int(row.get("game_team")))
                PlayerGameLog.objects.update_or_create(
                    api_id=api_id,
                    defaults={
                        "game": game,
                        "game_team": team_game,
                        "player": player,
                        "player_season": player_season,
                        "team": player_season.team,
                        "season": season,
                        "date_played": game.date_played,
                        "stats": row,
                    },
                )

    # Remove stale rows for games that are no longer completed in this season
    # only when processing the full active season (never on --limit slices).
    removed = 0
    if write_db and not limit and not truncated:
        game_ids = {g.id for g in games}
        removed, _ = PlayerGameLog.objects.filter(season=season).exclude(game_id__in=game_ids).delete()

    cached_on_disk = len(list(folder.glob("game_*.json")))
    db_rows = PlayerGameLog.objects.filter(season=season).count() if write_db else 0
    return {
        "ok": not truncated and not any(item.get("error") for item in quality_issues) and (not missing_cached_games or cached_only),
        "season": season.title,
        "cached_only": cached_only,
        "missing_cached_games": missing_cached_games,
        "missing_cached_game_count": len(missing_cached_games),
        "season_api_id": season.api_id,
        "games_total": games_total,
        "games_processed": processed,
        "games_with_logs": games_with_logs,
        "games_cached": cached_games,
        "games_fetched": fetched_games,
        "requests_made": requests_made,
        "max_requests": max_requests,
        "truncated": truncated,
        "player_rows": rows_total,
        "db_rows": db_rows,
        "cached_game_files": cached_on_disk,
        "unmatched_rows": unmatched_rows,
        "removed_stale_rows": removed,
        "quality_issues": quality_issues[:30],
        "quality_issue_count": len(quality_issues),
        "analytics": analytics_summary,
        "cache_dir": str(folder),
        "policy": "Read-only bounded cached ingestion; snapshots and frozen project bundles are not modified.",
    }
