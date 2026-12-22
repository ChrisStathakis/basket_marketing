from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import requests
from django.conf import settings
from django.core.cache import cache
from django.db import connection
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_GET, require_POST

from analytics.models import (
    DataSnapshot, Game, PlayerTeamSeason, Season, SyncRun, Team, TeamSeason,
)
from analytics.services.catchstats import BASE_URL, sync_catchstats
from analytics.services.schedule import (
    active_season, next_week_range, select_three_games, upcoming_fixtures,
)
from analytics.services.metrics import safe_float


def _iso(value):
    return value.isoformat() if value else None


def _api_connected() -> tuple[bool, str]:
    cached = cache.get("catchstats:api:status")
    if cached:
        return cached["ok"], cached["message"]
    try:
        response = requests.get(
            f"{BASE_URL}/teams/seasons/list/",
            timeout=5,
            headers={"User-Agent": "CatchStatsStudio/0.1"},
        )
        ok = response.status_code == 200
        message = f"HTTP {response.status_code}" if ok else f"HTTP {response.status_code}"
    except Exception as exc:  # noqa: BLE001
        ok, message = False, str(exc)[:200]
    cache.set("catchstats:api:status", {"ok": ok, "message": message}, 60)
    return ok, message


def _snapshot_payload(snapshot: DataSnapshot | None):
    if not snapshot:
        return None
    return {
        "id": snapshot.id,
        "created_at": _iso(snapshot.created_at),
        "season": snapshot.season_title,
        "season_api_id": snapshot.season_api_id,
        "status": snapshot.status,
        "counts": snapshot.counts,
        "quality": snapshot.quality,
        "raw_dir": snapshot.raw_dir,
        "is_current": snapshot.is_current,
    }


def _prototype_files():
    """Return the latest registered export per prototype slug, not every rerun."""
    from exports.models import PrototypeExport
    root = (Path(settings.DATA_ROOT) / "exports" / "prototypes").resolve()
    files = []
    for row in PrototypeExport.objects.order_by("id"):
        path = Path(row.path).resolve()
        try:
            rel = path.relative_to(root).as_posix()
        except ValueError:
            rel = path.name
        if not path.exists():
            continue
        files.append({
            "name": row.slug,
            "slug": row.slug,
            "series": row.series,
            "relpath": rel,
            "url": f"/studio-exports/{rel}",
            "bytes": path.stat().st_size,
        })
    return files


@require_GET
def health(request):
    db_ok = True
    db_error = ""
    pending_migrations = None
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()
        try:
            from django.db.migrations.executor import MigrationExecutor
            executor = MigrationExecutor(connection)
            pending_migrations = len(executor.migration_plan(executor.loader.graph.leaf_nodes()))
        except Exception as exc:  # noqa: BLE001
            pending_migrations = None
            db_error = f"migration check: {exc}"
    except Exception as exc:  # noqa: BLE001
        db_ok, db_error = False, str(exc)
    snapshot = DataSnapshot.objects.filter(is_current=True).first() if db_ok else None
    return JsonResponse({
        "ok": db_ok,
        "service": "catch-stats-studio",
        "pid": os.getpid(),
        "ready": bool(db_ok and not db_error and pending_migrations == 0),
        "database": {"ok": db_ok, "error": db_error, "pending_migrations": pending_migrations},
        "snapshot": _snapshot_payload(snapshot),
        "season": active_season().title if db_ok and active_season() else None,
        "timezone": settings.TIME_ZONE,
    })


@require_GET
def dashboard(request):
    snapshot = DataSnapshot.objects.filter(is_current=True).first()
    season = active_season()
    connected, api_message = _api_connected()
    teams = TeamSeason.objects.filter(season=season) if season else TeamSeason.objects.none()
    players = PlayerTeamSeason.objects.filter(season=season) if season else PlayerTeamSeason.objects.none()
    games = Game.objects.filter(season=season) if season else Game.objects.none()
    start, end = next_week_range()
    fixtures = upcoming_fixtures(start, end)
    warnings = []
    if not snapshot:
        warnings.append("No validated snapshot. Run a data sync.")
    elif snapshot.quality.get("issues"):
        warnings.append(f"Data quality: {len(snapshot.quality['issues'])} issue(s) recorded.")
    if snapshot and snapshot.created_at:
        age = (datetime.now(timezone.utc) - snapshot.created_at).total_seconds() / 3600
        if age > 24:
            warnings.append(f"Snapshot is {age:.1f} hours old.")
    if not connected:
        warnings.append(f"API unreachable; using cached snapshot ({api_message}).")
    if not fixtures:
        warnings.append("No confirmed upcoming fixtures in the next Monday–Sunday window.")
    last_run = SyncRun.objects.first()
    return JsonResponse({
        "season": season.title if season else None,
        "api": {"connected": connected, "message": api_message, "base": BASE_URL},
        "snapshot": _snapshot_payload(snapshot),
        "counts": {
            "teams": teams.count(),
            "players": players.count(),
            "qualified_players": players.filter(qualified_min_games=True).count(),
            "completed_games": games.filter(is_played=True).count(),
            "upcoming_games": games.filter(is_played=False).count(),
            "fixtures_next_week": len(fixtures),
        },
        "last_sync": _iso(snapshot.created_at) if snapshot else None,
        "last_run": {
            "started_at": _iso(last_run.started_at) if last_run else None,
            "finished_at": _iso(last_run.finished_at) if last_run else None,
            "status": last_run.status if last_run else "never",
            "message": last_run.message if last_run else "",
        },
        "next_week": {
            "start": start.isoformat(),
            "end": end.isoformat(),
            "games": [
                {
                    "id": g.id,
                    "date": g.date_played.isoformat() if g.date_played else None,
                    "round": g.round_title,
                    "home": g.home_team.name if g.home_team else None,
                    "away": g.away_team.name if g.away_team else None,
                }
                for g in fixtures[:8]
            ],
        },
        "warnings": warnings,
        "prototypes": _prototype_files(),
    })


@csrf_protect
@require_POST
def sync_now(request):
    try:
        snapshot = sync_catchstats()
    except Exception as exc:  # noqa: BLE001
        current = DataSnapshot.objects.filter(is_current=True).first()
        return JsonResponse({
            "ok": False,
            "error": str(exc),
            "snapshot": _snapshot_payload(current),
            "message": "Sync failed. The previous validated snapshot remains available.",
        }, status=502)
    return JsonResponse({"ok": True, "snapshot": _snapshot_payload(snapshot)})


@require_GET
def sync_status(request):
    run = SyncRun.objects.first()
    return JsonResponse({
        "status": run.status if run else "never",
        "started_at": _iso(run.started_at) if run else None,
        "finished_at": _iso(run.finished_at) if run else None,
        "message": run.message if run else "",
        "counts": run.counts if run else {},
        "snapshot": _snapshot_payload(run.snapshot) if run and run.snapshot else _snapshot_payload(
            DataSnapshot.objects.filter(is_current=True).first()
        ),
    })


@require_GET
def seasons(request):
    return JsonResponse({"results": [
        {"id": row.api_id, "title": row.title, "code": row.code, "active": row.is_active, "default": row.is_default}
        for row in Season.objects.all()
    ]})


@require_GET
def teams(request):
    season = active_season()
    rows = TeamSeason.objects.filter(season=season).select_related("team") if season else []
    return JsonResponse({"results": [
        {
            "id": row.team.api_id,
            "name": row.team.name,
            "mark": row.team.mark,
            "code": row.team.code,
            "games_played": row.games_played,
            "wins": row.wins,
            "losses": row.losses,
            "pace": row.pace,
            "ppp": row.ppp,
            "allowed_ppp": row.allowed_ppp,
            "ppp_diff": row.ppp_diff,
            "stats": row.stats,
        }
        for row in rows
    ]})


@require_GET
def players(request):
    season = active_season()
    qs = PlayerTeamSeason.objects.filter(season=season).select_related("player", "team") if season else PlayerTeamSeason.objects.none()
    if request.GET.get("qualified") in ("1", "true", "yes"):
        qs = qs.filter(qualified_min_games=True)
    min_3pa = safe_float(request.GET.get("min_3pa"))
    rows = []
    for row in qs:
        stats = row.stats or {}
        if min_3pa is not None and (safe_float(stats.get("field_goals_three_attempted"), 0) or 0) < min_3pa:
            continue
        rows.append({
            "id": row.api_id,
            "player": row.player.display_name or row.player.name,
            "team": row.team.name,
            "team_mark": row.team.mark,
            "position": row.position,
            "qualified_min_games": row.qualified_min_games,
            "stats": stats,
        })
    return JsonResponse({"count": len(rows), "results": rows})


@require_GET
def games(request):
    season = active_season()
    if request.GET.get("week") == "upcoming":
        start, end = next_week_range()
        fixtures = upcoming_fixtures(start, end)
        return JsonResponse({
            "week": {"start": start.isoformat(), "end": end.isoformat()},
            "count": len(fixtures),
            "results": [
                {
                    "id": g.id,
                    "date": g.date_played.isoformat() if g.date_played else None,
                    "round": g.round_title,
                    "home": g.home_team.name if g.home_team else None,
                    "away": g.away_team.name if g.away_team else None,
                    "home_mark": g.home_team.mark if g.home_team else None,
                    "away_mark": g.away_team.mark if g.away_team else None,
                    "is_played": g.is_played,
                }
                for g in fixtures
            ],
        })
    qs = Game.objects.filter(season=season).select_related("home_team", "away_team") if season else Game.objects.none()
    if request.GET.get("played") in ("1", "true", "yes"):
        qs = qs.filter(is_played=True)
    if request.GET.get("played") in ("0", "false", "no"):
        qs = qs.filter(is_played=False)
    return JsonResponse({"results": [
        {
            "id": g.id,
            "date": g.date_played.isoformat() if g.date_played else None,
            "round": g.round_title,
            "home": g.home_team.name if g.home_team else None,
            "away": g.away_team.name if g.away_team else None,
            "home_score": g.home_score,
            "away_score": g.away_score,
            "is_played": g.is_played,
        }
        for g in qs.order_by("date_played", "api_id")[:500]
    ]})


@require_GET
def assets(request):
    asset_root = Path(settings.STUDIO_ASSETS_ROOT)
    rows = []
    if asset_root.exists():
        for path in sorted(asset_root.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(asset_root).as_posix()
            rows.append({
                "name": path.name,
                "kind": rel.split("/")[0] if "/" in rel else "branding",
                "relpath": rel,
                "url": f"{settings.STUDIO_ASSETS_URL}{rel}",
                "bytes": path.stat().st_size,
            })
    return JsonResponse({"results": rows, "count": len(rows)})


@require_GET
def app_settings(request):
    snapshot = DataSnapshot.objects.filter(is_current=True).first()
    season = active_season()
    return JsonResponse({
        "season": {"id": season.api_id, "title": season.title} if season else None,
        "timezone": settings.TIME_ZONE,
        "api_base": BASE_URL,
        "snapshot": _snapshot_payload(snapshot),
        "paths": {
            "data_root": str(settings.DATA_ROOT),
            "assets_root": str(settings.STUDIO_ASSETS_ROOT),
        },
        "features": {
            "prototype_export": True,
            "m3_projects": True,
            "m3_captions": True,
            "m3_exports": True,
            "idea_library": False,
            "publishing": "separate legacy workflow",
        },
    })


@require_GET
def prototypes(request):
    return JsonResponse({"results": _prototype_files()})


@require_GET
def fixture_selection(request):
    start, end = next_week_range()
    selected = select_three_games(start, end)
    return JsonResponse({
        "week": {"start": start.isoformat(), "end": end.isoformat()},
        "selected": [
            {
                "role": item["role"],
                "game_id": item["game"].id,
                "date": item["game"].date_played.isoformat() if item["game"].date_played else None,
                "round": item["game"].round_title,
                "home": item["game"].home_team.name if item["game"].home_team else None,
                "away": item["game"].away_team.name if item["game"].away_team else None,
            }
            for item in selected
        ],
    })
