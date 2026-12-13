"""Read-only Catch & Stats API synchronisation.

The public API is treated as an external, unversioned data source. Every run
writes raw payloads to data/snapshots/ before normalising them into SQLite.
No production endpoint or database is modified.
"""
from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import requests
from django.conf import settings
from django.db import transaction

from analytics.models import (
    DataSnapshot, Game, Player, PlayerTeamSeason, Season, SyncRun,
    Team, TeamGame, TeamSeason,
)

BASE_URL = "https://www.catchandstats.com/api"
USER_AGENT = "CatchStatsStudio/0.1 (local editorial tool)"
TIMEOUT = 45
RETRIES = 3
MAX_PAGES = 30


class ApiError(RuntimeError):
    pass


def _session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json"})
    return s


def _get_json(session: requests.Session, path: str, params: dict | None = None) -> dict:
    last_error = None
    url = path if str(path).startswith("http") else f"{BASE_URL}/{str(path).lstrip('/')}"
    for attempt in range(1, RETRIES + 1):
        try:
            response = session.get(url, params=params, timeout=TIMEOUT)
            response.raise_for_status()
            return response.json()
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            if attempt < RETRIES:
                time.sleep(0.8 * attempt)
    raise ApiError(f"{path}: {last_error}") from last_error


def _get_all(session: requests.Session, path: str, params: dict | None = None) -> tuple[list[dict], list[dict]]:
    """Return (all results, raw page payloads). Follows API `next` links."""
    results: list[dict] = []
    pages: list[dict] = []
    url = path
    query = dict(params or {})
    for _ in range(MAX_PAGES):
        payload = _get_json(session, url, query)
        pages.append(payload)
        results.extend(payload.get("results") or [])
        nxt = payload.get("next")
        if not nxt:
            break
        # The next URL already contains the query string.
        url = nxt
        query = None
    else:
        raise ApiError(f"pagination exceeded {MAX_PAGES} pages for {path}")
    return results, pages


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def _float(value: Any, default: float | None = None) -> float | None:
    if value is None or value == "":
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _int(value: Any, default: int | None = None) -> int | None:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _slug(value: str) -> str:
    value = (value or "").lower()
    value = re.sub(r"[^a-z0-9]+", "-", value).strip("-")
    return value[:190]


def display_player_name(value: str) -> str:
    """Convert "LARKIN, SHANE" to "Shane Larkin" without inventing a name."""
    raw = (value or "").strip()
    if "," in raw:
        last, first = [part.strip() for part in raw.split(",", 1)]
        if first and last:
            return f"{first.title()} {last.title()}"
    return raw.title() if raw.isupper() else raw


def active_season_from(rows: Iterable[dict]) -> dict:
    rows = list(rows)
    for row in rows:
        if row.get("active"):
            return row
    for row in rows:
        if row.get("default_season"):
            return row
    if not rows:
        raise ApiError("The seasons endpoint returned no seasons")
    return sorted(rows, key=lambda row: row.get("title", ""), reverse=True)[0]


def previous_season_from(rows: Iterable[dict], active_id: int) -> dict | None:
    candidates = [row for row in rows if _int(row.get("id"), -1) < active_id]
    if not candidates:
        return None
    return max(candidates, key=lambda row: _int(row.get("id"), -1))


def _quality_checks(
    seasons: list[dict], teams: list[dict], team_seasons: list[dict],
    player_seasons: list[dict], games: list[dict], team_games: list[dict],
) -> dict:
    issues: list[str] = []
    counts = {
        "seasons": len(seasons),
        "teams": len(teams),
        "team_seasons": len(team_seasons),
        "player_seasons": len(player_seasons),
        "games": len(games),
        "completed_games": sum(1 for g in games if g.get("is_played")),
        "upcoming_games": sum(1 for g in games if not g.get("is_played")),
        "team_games": len(team_games),
    }
    game_ids = [g.get("id") for g in games]
    if len(game_ids) != len(set(game_ids)):
        issues.append("Duplicate game ids in game-list")
    tg_ids = [g.get("id") for g in team_games]
    if len(tg_ids) != len(set(tg_ids)):
        issues.append("Duplicate team-game ids")
    by_game: dict[int, list[dict]] = {}
    for row in team_games:
        by_game.setdefault(_int(row.get("game"), -1), []).append(row)
    bad_games = [gid for gid, rows in by_game.items() if len(rows) != 2]
    if bad_games:
        issues.append(f"{len(bad_games)} games do not have exactly two team rows")
    completed_conflicts = 0
    upcoming_with_score = 0
    for game in games:
        gid = _int(game.get("id"), -1)
        rows = by_game.get(gid, [])
        scores = [_int(r.get("standingScore"), 0) or 0 for r in rows]
        if game.get("is_played") and (len(scores) < 2 or min(scores) <= 0):
            completed_conflicts += 1
        if not game.get("is_played") and any(scores):
            upcoming_with_score += 1
    if completed_conflicts:
        issues.append(f"{completed_conflicts} completed games have zero/missing scores")
    if upcoming_with_score:
        issues.append(f"{upcoming_with_score} upcoming games have non-zero scores")

    positional = []
    for row in team_seasons:
        total = _float(row.get("points_per_possession"), 0) or 0
        pos = sum(_float(row.get(k), 0) or 0 for k in (
            "guard_points_per_possession", "forward_points_per_possession", "center_points_per_possession"
        ))
        if total and abs(total - pos) > 0.001:
            positional.append((row.get("team_title"), round(total, 4), round(pos, 4)))
    if positional:
        issues.append(f"{len(positional)} team seasons have positional PPP sum differences")

    percentage_issues = []
    for row in player_seasons:
        ts = _float(row.get("ts_pct"))
        usage = _float(row.get("usage_pct"))
        if ts is not None and not (0 <= ts <= 1.5):
            percentage_issues.append((row.get("player_name"), "ts_pct", ts))
        if usage is not None and not (0 <= usage <= 100):
            percentage_issues.append((row.get("player_name"), "usage_pct", usage))
    if percentage_issues:
        issues.append(f"{len(percentage_issues)} player percentage values outside expected ranges")

    return {"counts": counts, "issues": issues, "positional_ppp_differences": positional[:20]}


def sync_catchstats(raw_root: Path | None = None) -> DataSnapshot:
    """Fetch, snapshot and normalize the active season."""
    data_root = Path(raw_root or (Path(settings.DATA_ROOT) / "snapshots"))
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run = SyncRun.objects.create(status="running")
    session = _session()
    try:
        seasons_all, seasons_pages = _get_all(session, "teams/seasons/list/")
        active = active_season_from(seasons_all)
        active_id = _int(active.get("id"))
        if active_id is None:
            raise ApiError("Active season has no numeric id")
        active_title = active.get("title", "")
        previous = previous_season_from(seasons_all, active_id)
        previous_id = _int(previous.get("id")) if previous else None

        teams_all, teams_pages = _get_all(session, "teams/team/list/", {"page_size": 1000})
        team_seasons, team_season_pages = _get_all(
            session, "teams/team-season/list/", {"season": active_id, "page_size": 1000}
        )
        previous_team_seasons = []
        previous_team_pages = []
        if previous_id is not None:
            previous_team_seasons, previous_team_pages = _get_all(
                session, "teams/team-season/list/", {"season": previous_id, "page_size": 1000}
            )
        player_seasons, player_pages = _get_all(
            session, "players/player-team-season/", {"season": active_id, "page_size": 1000}
        )
        qualified_players, qualified_pages = _get_all(
            session, "players/player-team-season/",
            {"season": active_id, "min_games": 5, "page_size": 1000},
        )
        games, game_pages = _get_all(
            session, "games/game-list/", {"season": active_id, "page_size": 500}
        )
        team_games, team_game_pages = _get_all(
            session, "games/game-team-list/", {"season": active_id, "page_size": 1000}
        )

        raw_dir = data_root / f"{stamp}_{active.get('season_id') or active_id}"
        _write_json(raw_dir / "seasons.json", {"results": seasons_all, "pages": seasons_pages})
        _write_json(raw_dir / "teams.json", {"results": teams_all, "pages": teams_pages})
        _write_json(raw_dir / "team_seasons_active.json", {"results": team_seasons, "pages": team_season_pages})
        if previous_id is not None:
            _write_json(raw_dir / "team_seasons_previous.json", {"results": previous_team_seasons, "pages": previous_team_pages})
        _write_json(raw_dir / "player_seasons_active.json", {"results": player_seasons, "pages": player_pages})
        _write_json(raw_dir / "player_seasons_min5.json", {"results": qualified_players, "pages": qualified_pages})
        _write_json(raw_dir / "games_active.json", {"results": games, "pages": game_pages})
        _write_json(raw_dir / "team_games_active.json", {"results": team_games, "pages": team_game_pages})

        quality = _quality_checks(seasons_all, teams_all, team_seasons, player_seasons, games, team_games)
        qualified_ids = {_int(row.get("id"), -1) for row in qualified_players}
        team_games_by_game: dict[int, list[dict]] = {}
        for row in team_games:
            team_games_by_game.setdefault(_int(row.get("game"), -1), []).append(row)

        with transaction.atomic():
            snapshot = DataSnapshot.objects.create(
                season_api_id=active_id,
                season_title=active_title,
                status="success" if not quality["issues"] else "success_with_warnings",
                raw_dir=str(raw_dir),
                counts=quality["counts"],
                quality=quality,
                is_current=False,
                notes="Read-only Catch & Stats public API snapshot",
            )

            season_obj, _ = Season.objects.update_or_create(
                api_id=active_id,
                defaults={
                    "title": active_title,
                    "code": active.get("season_id", ""),
                    "is_active": bool(active.get("active")),
                    "is_default": bool(active.get("default_season")),
                },
            )
            for row in seasons_all:
                sid = _int(row.get("id"))
                if sid is None:
                    continue
                Season.objects.update_or_create(
                    api_id=sid,
                    defaults={
                        "title": row.get("title", ""),
                        "code": row.get("season_id", ""),
                        "is_active": bool(row.get("active")),
                        "is_default": bool(row.get("default_season")),
                    },
                )
            previous_obj = None
            if previous_id is not None:
                previous_obj, _ = Season.objects.update_or_create(
                    api_id=previous_id,
                    defaults={
                        "title": previous.get("title", ""),
                        "code": previous.get("season_id", ""),
                        "is_active": bool(previous.get("active")),
                        "is_default": bool(previous.get("default_season")),
                    },
                )

            team_objs: dict[int, Team] = {}
            for row in teams_all:
                tid = _int(row.get("id"))
                if tid is None:
                    continue
                team_objs[tid], _ = Team.objects.update_or_create(
                    api_id=tid,
                    defaults={
                        "code": row.get("code", "") or "",
                        "tv_code": row.get("tv_code", "") or "",
                        "name": row.get("name", "") or row.get("alias", ""),
                        "alias": row.get("alias", "") or "",
                        "slug": _slug(row.get("alias") or row.get("name") or str(tid)),
                    },
                )

            # Replace normalized current-season rows, preserving prior snapshots.
            TeamSeason.objects.filter(season=season_obj).delete()
            PlayerTeamSeason.objects.filter(season=season_obj).delete()
            Game.objects.filter(season=season_obj).delete()

            team_season_objs: dict[int, TeamSeason] = {}
            for row in team_seasons:
                tsid = _int(row.get("id"))
                tid = _int(row.get("team"))
                if tsid is None or tid is None or tid not in team_objs:
                    continue
                ppp = _float(row.get("points_per_possession"))
                allowed = _float(row.get("allowed_points_per_possession"))
                ts, _ = TeamSeason.objects.update_or_create(
                    api_id=tsid,
                    defaults={
                        "team": team_objs[tid],
                        "season": season_obj,
                        "title": row.get("team_title", ""),
                        "stats": row,
                        "pace": _float(row.get("avg_pace")),
                        "ppp": ppp,
                        "allowed_ppp": allowed,
                        "ppp_diff": (ppp - allowed) if ppp is not None and allowed is not None else None,
                    },
                )
                team_season_objs[tid] = ts

            for row in previous_team_seasons:
                tsid = _int(row.get("id"))
                tid = _int(row.get("team"))
                if tsid is None or tid is None or tid not in team_objs or previous_obj is None:
                    continue
                ppp = _float(row.get("points_per_possession"))
                allowed = _float(row.get("allowed_points_per_possession"))
                TeamSeason.objects.update_or_create(
                    api_id=tsid,
                    defaults={
                        "team": team_objs[tid],
                        "season": previous_obj,
                        "title": row.get("team_title", ""),
                        "stats": row,
                        "pace": _float(row.get("avg_pace")),
                        "ppp": ppp,
                        "allowed_ppp": allowed,
                        "ppp_diff": (ppp - allowed) if ppp is not None and allowed is not None else None,
                    },
                )

            player_objs: dict[int, Player] = {}
            for row in player_seasons:
                pid = _int(row.get("player"))
                tid = _int(row.get("team"))
                ptsid = _int(row.get("id"))
                if pid is None or tid is None or ptsid is None or tid not in team_objs:
                    continue
                player_objs[pid], _ = Player.objects.update_or_create(
                    api_id=pid,
                    defaults={
                        "name": row.get("player_name", "") or "",
                        "display_name": display_player_name(row.get("player_name", "")),
                        "position": row.get("position_title", "") or "",
                    },
                )
                PlayerTeamSeason.objects.update_or_create(
                    api_id=ptsid,
                    defaults={
                        "player": player_objs[pid],
                        "team": team_objs[tid],
                        "season": season_obj,
                        "title": f"{row.get('player_name', '')} | {row.get('team_name', '')} | {row.get('season_name', '')}",
                        "position": row.get("position_title", "") or "",
                        "stats": row,
                        "qualified_min_games": ptsid in qualified_ids,
                    },
                )

            game_objs: dict[int, Game] = {}
            for row in games:
                gid = _int(row.get("id"))
                if gid is None:
                    continue
                rows = team_games_by_game.get(gid, [])
                home = next((r for r in rows if r.get("team_type") == "H"), None)
                away = next((r for r in rows if r.get("team_type") == "R"), None)
                home_team = team_objs.get(_int((home or {}).get("team")))
                away_team = team_objs.get(_int((away or {}).get("team")))
                extra = max([_int(r.get("extra_periods"), 0) or 0 for r in rows] or [0])
                game, _ = Game.objects.update_or_create(
                    api_id=gid,
                    defaults={
                        "season": season_obj,
                        "round_title": row.get("round_title", "") or "",
                        "game_code": row.get("game_code", "") or "",
                        "identifier": row.get("identifier", "") or "",
                        "date_played": row.get("date_played"),
                        "is_played": bool(row.get("is_played")),
                        "title": row.get("title_string", "") or "",
                        "home_team": home_team,
                        "away_team": away_team,
                        "home_score": _int((home or {}).get("standingScore")),
                        "away_score": _int((away or {}).get("standingScore")),
                        "extra_periods": extra,
                    },
                )
                game_objs[gid] = game

            for row in team_games:
                tgid = _int(row.get("id"))
                gid = _int(row.get("game"))
                tid = _int(row.get("team"))
                if tgid is None or gid is None or tid is None or gid not in game_objs or tid not in team_objs:
                    continue
                TeamGame.objects.update_or_create(
                    api_id=tgid,
                    defaults={
                        "game": game_objs[gid],
                        "team": team_objs[tid],
                        "is_home": row.get("team_type") == "H",
                        "points": _int(row.get("standingScore")),
                        "allowed_points": _int(row.get("allowed_points")),
                        "partials": [row.get(k) for k in ("partials1", "partials2", "partials3", "partials4")],
                        "extra_periods": _int(row.get("extra_periods"), 0) or 0,
                        "stats": row,
                    },
                )

            # Win/loss records from completed TeamGame rows.
            completed = TeamGame.objects.filter(
                game__season=season_obj, game__is_played=True,
                points__isnull=False, allowed_points__isnull=False,
            ).select_related("team")
            records: dict[int, dict] = {}
            for tg in completed:
                rec = records.setdefault(tg.team_id, {"games": 0, "wins": 0, "losses": 0})
                rec["games"] += 1
                if tg.points > tg.allowed_points:
                    rec["wins"] += 1
                else:
                    rec["losses"] += 1
            for tid, rec in records.items():
                TeamSeason.objects.filter(team_id=tid, season=season_obj).update(
                    games_played=rec["games"], wins=rec["wins"], losses=rec["losses"]
                )

            DataSnapshot.objects.exclude(pk=snapshot.pk).update(is_current=False)
            snapshot.is_current = True
            snapshot.save(update_fields=["is_current"])
            run.finished_at = datetime.now(timezone.utc)
            run.status = "success"
            run.snapshot = snapshot
            run.counts = quality["counts"]
            run.message = "Synchronised active season"
            run.save()
            return snapshot
    except Exception as exc:
        run.finished_at = datetime.now(timezone.utc)
        run.status = "failed"
        run.message = str(exc)[:2000]
        run.save(update_fields=["finished_at", "status", "message"])
        raise
