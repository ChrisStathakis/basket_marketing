# Metric Dictionary

Definitions used by the M2 prototypes. Display precision is not storage precision; calculations retain source precision until formatting.

## Team metrics

| Metric | Source | Definition | Notes |
|---|---|---|---|
| Pace | `avg_pace` | Possessions per 40 minutes per Catch & Stats | Never label as possessions per game without conversion |
| Possessions | `avg_possessions` | Average team possessions used per game | Also `avg_opponent_possessions` for defence |
| PPP | `points_per_possession` | Points scored / team possessions | Equivalent to `offensive_rating / 100` |
| Allowed PPP | `allowed_points_per_possession` | Points allowed / opponent possessions | Lower is better |
| PPP differential | derived | `PPP − allowed PPP` | Display as per 100 possessions where specified |
| Effective FG% | game totals | `(FGM + 0.5 × 3PM) / FGA` | Derived from completed team-game totals |
| Turnover rate | game totals | `TOV / (FGA + 0.44 × FTA + TOV)` | Derived from completed team-game totals |
| Offensive rebound % | game totals | `ORB / (ORB + opponent DRB)` | Derived from completed team-game totals |
| Free-throw rate | game totals | `FTA / FGA` | Derived from completed team-game totals |
| Positional PPP | `guard/forward/center_points_per_possession` | Points per **team** possession by scorer position | Three values approximate team PPP; use three-position sum for shares |
| Positional allowance | `allowed_*_points_per_possession` | Opponent points per team possession by position | Lower is better; not individual defensive efficiency |

## Player metrics

| Metric | Source | Definition | M2 filter |
|---|---|---|---|
| Points per game | `score` | Season average points | min 5 GP where qualified |
| True shooting % | `ts_pct` | `PTS / (2 × (FGA + 0.44 × FTA))` | Fraction 0–1 |
| Effective FG% | `efg_pct` | `(FGM + 0.5 × 3PM) / FGA` | Fraction 0–1 |
| Usage % | `usage_pct` | Player possession usage share | 0–100 scale |
| 3PA | `field_goals_three_attempted` | Season three-point attempts | M2 floor 25 |
| 3P% | `field_goals_three_percent` | `3PM / 3PA` | Source 0–100 scale |
| Minutes | `time_played` | Season average minutes | M2 usage screen floor 15 MPG |
| Games-played qualification | API `min_games` filter | Server-side filter applied before normalization | The row response does not include GP; the filter and sample must be disclosed |

## Derived team/record metrics

| Metric | Definition |
|---|---|
| Record | Count completed `TeamGame` rows; win if `points > allowed_points` |
| Recent form | Last five completed games, PPP differential per game = `(ORtg − DRtg) / 100` |
| Matchup pace gap | `abs(home pace − away pace)` |
| Positional edge | Team positional PPP − opponent positional allowance |
| Last-five gap | `abs(mean home last-five PPP diff − mean away last-five PPP diff) × 100` |

## Interpretation rules

- Do not call positional PPP individual efficiency; the denominator is team possessions.
- Do not compare percentages with different scales without normalization.
- Do not average percentages; derive them from totals where raw makes/attempts are available.
- Do not interpret missing values as zero.
- Do not make causal claims from correlations.
- Always show source, snapshot timestamp, sample size and applied filters.
- No ORTG vs DRTG scatter is permitted.

## M4 derived metrics and availability

| Metric | Definition | Disclosure |
|---|---|---|
| Derived games played | Median of `season total 2PA / 2PA per game`, `total 3PA / 3PA per game`, `total FTA / FTA per game` | Derived; never the min-5-GP flag. Consistency range is retained in the bundle. |
| Team true shooting % | `points / (2 * (FGA + 0.44 * FTA))` from completed team-game totals | Completed games only |
| Team turnover rate | `TOV / (FGA + 0.44 * FTA + TOV)` | Completed games only |
| Team offensive rebound % | `ORB / (ORB + opponent DRB)` | Completed games only |
| Three-point rate | `3PA / FGA` | Completed games only |
| Assists per made FG | `AST / FGM` | Completed games only |
| Scoring SD | `score * source CV` | Source CV, not reconstructed from game logs |
| Points per 30 / 40 | `score / minutes * 30` (or 40) | Minimum-minutes filter applies |
| Assists / rebounds / stocks per 40 | `stat / minutes * 40` | Minimum-minutes filter applies |
| Free-throw rate (player) | `FTA per game / (2PA per game + 3PA per game)` | Attempt-based |
| Points excluding free throws | `score - FTM per game` | Derived |
| Share of points from three | `3 * 3PM per game / score` | Derived |
| Player 2P/3P/FT | Source season totals and percentages; `FG%` derived from weighted makes/attempts | Attempt floors apply to the 50/40/90 table |
| Positional share | Position PPP / (guard + forward + center PPP) | Team-possession denominator |
| Allowed positional share | Allowed position PPP / (sum of allowed positional PPP) | Opponent perspective |
| Standardized similarity | Euclidean distance of z-scored metric vectors; display score = `max(0, 100 - distance * 35)` | Descriptive, not probability |
| Percentile rank | Share of teams a value is better than; lower-is-better handled for allowed PPP and turnover rate | Current 20-team pool |
| Range bar | Mean and min/max of completed game values | Sample count shown |
| Rolling form | Last five completed games, season reference dashed | No upcoming games |

Availability tiers used by every M4 idea:

- `available` - real calculation and supported visualization.
- `partial` - real calculation with a disclosed derived field or limited season coverage.
- `blocked_missing_data` - required dataset is not normalized; no calculation or substitute chart.
- `blocked_implementation_gap` - no calculator exists. Current count: **0**.
