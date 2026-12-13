# Catch & Stats API Reference — Studio Use

The Studio uses the public Catch & Stats API read-only. No production backend or database was modified.

Base: `https://www.catchandstats.com/api`
User agent: `CatchStatsStudio/0.1 (local editorial tool)`
Timeout: 45s, 3 bounded retries, pagination max 30 pages.

## Endpoints used by M1/M2

| Endpoint | Filters / notes | Use |
|---|---|---|
| `GET /teams/seasons/list/` | Returns 11 seasons; `active` and `default_season` flags | Resolve active season dynamically |
| `GET /teams/team/list/` | `page_size=1000` | Canonical team identity, code and tv_code |
| `GET /teams/team-season/list/` | `season=<numeric id>` required for historical; current season defaults if omitted | Team pace, PPP, allowed PPP, positional PPP |
| `GET /players/player-team-season/` | `season=<numeric>`, `min_games`, `min_minutes`, `min_usage`, `page_size=1000` | Player usage/TS and three-point screens |
| `GET /games/game-list/` | `season=<numeric>`, `is_played=true/false`, `page_size=500` | Authoritative completion flag and fixtures |
| `GET /games/game-team-list/` | `season=<numeric>`, `page_size=1000` | Scores, quarters, team-game stats, records, form |
| `GET /players/player-game-stats/` | Supports `player`, `team`, `game_team`; **not** `season` on production; max page_size 1000 | Not used by M2; future game logs |

## Current snapshot (2026-12-13)

| Object | Count |
|---|---:|
| Seasons | 11 |
| Teams (historical list) | 32 |
| Current team-season rows | 20 |
| Current player-season rows | 361 |
| Current player-season rows with min 5 GP | 277 |
| Fixtures | 380 |
| Completed games | 160 |
| Upcoming games | 220 |
| Team-game rows | 760 |

Active season: id 6, `E2026`, `2026-2027`.

## Critical rules

- Resolve the active season dynamically from `active`/`default_season`; never hardcode id 6.
- `is_played` is the authoritative completion flag. Do not infer completion from `win_status` or zero scores alone.
- Upcoming games are excluded from every performance calculation.
- Join `game-team-list` to `game-list` by game id; `game-team-list` includes upcoming zero rows.
- Team-game rows use the base `Team` id; team-season rows use a separate `TeamSeason` id. Do not mix namespaces.
- `player-game-stats.team` is a **PlayerTeamSeason** FK, not a base Team FK.
- Percentages are mixed scale in the API. `ts_pct`, `efg_pct`, `tov_pct`, `orb_pct`, `ft_rate` are fractions; `usage_pct`, `ast_pct`, `oreb_pct`, `drb_pct`, `trb_pct`, and shooting percentages are on a 0–100 scale.
- Positional PPP values sum to team PPP in most rows; use total PPP for efficiency and the three-position sum for positional shares. The prior production validation documented small source anomalies; the sync quality gate flags differences.

## Proposed season filter for `player-game-stats` (not deployed)

Current local backend view (`players/api/views.py`) has:

```python
filterset_fields = ['player', 'team', 'game', 'game_team']
```

Production returned HTTP 500 for `?game=6542`, so local and deployed code are not identical. Proposed additive filter (no schema migration):

```python
class PlayerGameStatsFilter(d_filters.FilterSet):
    season = d_filters.NumberFilter(field_name='game__season')
    season_id = d_filters.CharFilter(field_name='game__season__season_id')
    is_played = d_filters.BooleanFilter(field_name='game__is_played')
    min_minutes = d_filters.NumberFilter(field_name='time_played', lookup_expr='gte')
    date_from = d_filters.DateFilter(field_name='game__date_played', lookup_expr='gte')
    date_to = d_filters.DateFilter(field_name='game__date_played', lookup_expr='lte')
    player__in = d_filters.BaseInFilter(field_name='player')
    team__in = d_filters.BaseInFilter(field_name='team')

    class Meta:
        model = PlayerGameStats
        fields = ['player', 'team', 'game', 'game_team']
```

Add `OrderingFilter` with a deterministic `id` tie-breaker, `select_related('player__position', ...)`, serializer audit fields (`season_id`, `game_date`) and tests. Expected result: current-season player-game rows in a single-digit number of 1,000-row pages instead of ~320 per-`game_team` requests. Roll out to staging first, then gate the Studio with a config flag and retain the per-game-team fallback. No backend change was made in M1/M2.
