# Metric Dictionary and M8 Verification Notes

Definitions used across the Studio. Display precision is not storage precision; calculations retain source precision until formatting. **No ORTG vs DRTG scatter is permitted anywhere.** Missing values are never coerced to zero; blocked/partial ideas disclose reasons. M8 independently verified definitions, units, filters and denominators; source audit is in `docs/M8_REVIEW.md` and `data/exports/m8/M8_2026-12-15_audit/matrix.json`.

## Team metrics

| Metric | Source | Definition | Notes / M8 audit |
|---|---|---|---|
| Pace | `avg_pace` | Possessions per 40 minutes per Catch & Stats | Never label as possessions per game without conversion |
| Possessions | `avg_possessions` | Average team possessions used per game | Also `avg_opponent_possessions` for defence |
| PPP | `points_per_possession` | Points scored / team possessions | Verified: aggregate points / possessions matches source PPP within 1e-3 across 20 teams |
| Allowed PPP | `allowed_points_per_possession` | Points allowed / opponent possessions | Lower is better; `ppp_diff = ppp - allowed_ppp` verified |
| PPP differential | derived | `PPP - allowed PPP` | Display per 100 possessions where specified |
| Effective FG% | completed game totals | `(FGM + 0.5 * 3PM) / FGA` | Verified exact from team-game totals |
| True shooting % (team) | completed game totals | `PTS / (2 * (FGA + 0.44 * FTA))` | Verified exact from team-game totals; includes overtime final points |
| Turnover rate | completed game totals | `TOV / (FGA + 0.44 * FTA + TOV)` | Verified exact |
| Offensive rebound % | completed game totals | `ORB / (ORB + opponent DRB)` | Completed games only |
| Free-throw rate | completed game totals | `FTA / FGA` | Completed games only |
| Three-point rate | completed game totals | `3PA / FGA` | Verified exact |
| Positional PPP | `guard/forward/center_points_per_possession` | Points per **team possession** by scorer position | Values sum to team PPP within 0.001; shares use sum of three positional PPP values (denominator = team-possession split, not individual efficiency) |
| Positional allowance | `allowed_*_points_per_possession` | Opponent points per team possession by position | Lower is better; not individual defensive efficiency |
| Home/away splits | completed `TeamGame` ranks/PPP | Offensive/defensive rating per 100 by venue | Completed games only; see #66-#68 |
| Quarter/half margins | `quarters_team`, opponent partials | Q1-Q4/half point differentials | Regulation only; overtime points excluded and disclosed (#61-#65) |
| Final win/loss/margin | final `points`, `allowed_points` | Final score comparison/margin | Includes overtime when present |

## Player metrics

| Metric | Source | Definition | Notes |
|---|---|---|---|
| Points per game | `score` | Season average scoring | Qualified/source filter applies |
| True shooting % | `ts_pct` | `PTS / (2 * (FGA + 0.44 * FTA))` | Source fraction 0-1; player eFG reconciled independently for 306 players (max diff 0.0001); TS within rounded-source tolerance (max ~0.0033 using derived games) |
| Effective FG% | `efg_pct` | `(FGM + 0.5 * 3PM) / FGA` | Fraction 0-1 |
| Usage % | `usage_pct` | Player possession usage share | 0-100 scale |
| Assist % (`ast_pct`) | Active analytics / historical analytics | Source assist rate 0-100 scale | Active season real values from M8 active analytics; 0 is a real zero, not missing. Historical fallback for #32 is partial/labeled only when active cache absent |
| 3PA / 3P% | `field_goals_three_attempted`, `field_goals_three_percent` | Season attempts / `3PM / 3PA` | Source 0-100 scale |
| Minutes | `time_played` | Season average minutes | Usage screens apply |
| Games-played qualification | source min-5-GP flag | Source-qualified flag, not arbitrary count | Derived games from season totals / per-game averages is labeled derived; never used as exact share denominator |
| Game-log scoring SD (#15) | ingested `player_game_logs.score` | Population standard deviation of points across completed games | Requires >=2 games; min-5/min-minutes filters; source `cv` never used |
| Team point share in games played (#16) | ingested logs + matching `TeamGame.points` | `sum(player points) / sum(team points in games played) * 100` | Exact games with player minutes > 0; zero-minute DNP excluded; derived GP never used |
| Team assist share in games played (#35) | ingested logs + matching `TeamGame.assists` | `sum(player assists) / sum(team assists in games played) * 100` | Same exact participation rules |
| Last-N scoring vs season (#51) | ingested logs | Mean score in most recent N games (3-20, default 5) vs mean score across all completed games | Requires >=N games; filters exclude DNP rows |
| Last-N true shooting vs earlier (#52) | ingested logs | `PTS / (2*(FGA+0.44*FTA))` from summed totals for last N games vs all earlier games | Requires earlier games + N recent games; real small-sample swings not smoothed |
| Game-by-game scoring (#56) | ingested logs | Point total per completed game for selected/default player | Most recent N games shown (default 10); default focus is highest scoring range among filtered players >=5 games |
| Scoring coefficient of variation (#55) | ingested logs | Population SD of game scores / mean game score per player | Histogram across filtered players with >=5 logs; source `cv` never used |
| Points per 30/40; assists/rebounds/stocks per 40 | `score`/minutes etc. | Rate per 30/40 minutes | Min-minutes filter applies |
| Player 2P/3P/FT and shot profile | Source season totals/percentages | Shooting splits; FG% derived from weighted makes/attempts | Attempt floors apply |
| Free-throw rate (player) | `FTA per game / (2PA per game + 3PA per game)` | Attempt-based | Derived |
| Share of points from three | `3 * 3PM per game / score` | Derived | Min score/attempt context |
| Source CV / consistency | source `cv`, `std`, `consistency_score` | Undocumented consistency coefficient | **Not verified as scoring variation**; never used as scoring SD/CV |

## M8 game-log participation and quality

- `sync_game_logs` ingests one analytics request + one request per completed active-season game (`players/player-game-stats/?game=<api_id>`), cached under `data/history/game_logs/`. Snapshot #3: 160/160 completed games, 3,829 raw rows, 3,599 participating rows after excluding 230 zero-minute DNP rows, 311 players with logs; all points/assist sums reconciled to matching TeamGame rows (0 issues).
- Participation = player recorded `time_played > 0` in the exact game log; DNP rows are not counted as games played.
- For #16/#35 denominator is the sum of the actual TeamGame points/assists for the games in which the player recorded minutes.

## Historical metrics (completed seasons only)

| Metric | Definition | Disclosure |
|---|---|---|
| Completed-season window | 2016-17 through 2025-26 (10 seasons; 176 team-seasons; 3,195 player-seasons) | Active 2026-27 excluded from historical aggregates |
| Historical league pace/PPP | Mean of imported completed team-season values | Completed seasons only |
| Historical 3PA rate/per team game | Team-game totals from completed seasons | Verified #30/#75 |
| Historical team-season PPP differential | `(PPP - allowed PPP) * 100` | Completed team seasons only; #80 ranks 12 complete team seasons |
| Historical positional shares | Position PPP / sum of three positions | Completed team seasons only |
| Career assist %/minutes/scoring/TS | Historical player-season rows by completed season | Multiple team rows in one season combined weighted by games played (M8) |
| Peak season | Highest completed-season PPG with >=5 games | Season-relative percentiles |
| Same-age similarity | Standardized Euclidean distance among same-age player-seasons | Descriptive, not probability |
| Historical shooting rank | TS% with configurable attempts/games floor | Completed seasons only |
| Player improvers (#57) | Points-per-game change between latest two completed seasons (2024-25 -> 2025-26); player matched by source `player_id` across teams | Multiple team rows in unspecified seasons combined weighted by games played; defined scoring-change view, not a proprietary award vote |
| Center history (#78) | Per season: center players' per-game 3PA and assists summed within each team, then mean across teams | Center identified by source `position_title`; completed seasons only; yields per-team-game center 3PA and assists |

## Quarter and overtime handling (M8 audit finding)

- Completed team-game logs contain four regulation quarter scores; final `points` include overtime when present.
- Snapshot #3: 320 team-game rows (160 games). 18 team rows = 9 games are overtime games where the source `extra_periods` field is 0; Studio detects them because final points exceed the regulation quarter sum (regulation tied; overtime points = final - regulation for each team; final margin equals OT margin).
- `team_game_logs` records `regulation_points`, `overtime_points` and `overtime_detected` without inventing quarter scores.
- Quarter-range/half-split ideas #61-#65 use regulation periods only and disclose that overtime points are excluded; final win/loss/margin ideas use final points including overtime.
- Independent M8 verification and synthetic tests cover these rules; see `docs/KNOWN_LIMITATIONS.md` for the residual source flag limitation.

## Ranks, percentiles and ranges

- Percentile rank: share of pool a value is better than; lower-is-better handled for allowed PPP and turnover rate.
- Reliability score reflects sample size against calculator target, reduced for partial coverage; distinctiveness/visual clarity are explainable heuristics, not causal claims.
- Range bar: mean/min/max of completed game values with sample count.
- Rolling form: last 5 completed games, season reference dashed; no upcoming games.

## Availability tiers

- `available` - real calculation and supported visualization.
- `partial` - real calculation with disclosed fallback/limited scope (M8 current cache: 0 canonical rows; #32 fallback only when active analytics cache absent).
- `blocked_missing_source` - requested source field/split does not exist (M8 current: 0).
- `blocked_missing_ingestion` - upstream data exists but is not safely ingested/cached (M8 current: 0; returned honestly if caches absent).
- `blocked_implementation_gap` - no calculator for available data (**0**).
