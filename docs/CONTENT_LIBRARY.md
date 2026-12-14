# Content Library - Canonical 90 Ideas

Last audited: 2026-12-15 (Europe/Athens) for M8 Phase 14. Machine-readable source of truth: `data/exports/m8/M8_2026-12-15_audit/matrix.json` and `matrix.csv` (local, gitignored). Canonical mapping: `studio/content/idea_registry.json`, generated from `data/social-series.html` by `manage.py sync_idea_registry`.

## Current coverage

- Registered canonical ideas: **90** (60 Wednesday / 30 Sunday).
- Availability: **90 available full**, **0 partial**, **0 blocked** (0 missing source, 0 missing ingestion, **0 implementation gaps**).
- Rendered at 1080x1350: **90 / 90**; overflow failures **0**; clipped SVG text failures **0**; public-copy banned-term failures **0**.
- Chart families: **20 / 20** accessible (19 distinct renderer functions, 17 base primitives, 3 alternate treatments: rolling_lines -> line_series, quadrant -> scatter, timeline -> line_series).
- No ORTG-vs-DRTG scatter exists (checked in registry axes and M8 audit).

## Data dependencies and honest fallbacks

- **Snapshot-bound current-season data**: teams, player seasons, completed games, upcoming fixtures and weeks come from validated local snapshot #3 (13 Dec 2026). Frozen projects keep their own bundle and are never rewritten by refresh or sync.
- **Exact player game logs (#15, #16, #35, #51, #52, #55, #56)**: require the bounded cached `manage.py sync_game_logs` layer (160 completed current-season games, 3,829 raw player-game rows, 3,599 participating rows after excluding 230 zero-minute DNP rows, 311 players with logs). If the cache/rows are absent, these ideas return `blocked_missing_ingestion` with a `sync_game_logs` instruction instead of estimating.
- **Active-season player analytics (#32)**: real current-season `ast_pct`/`usage_pct` from `analytics/player-team-season-analytics` (361 rows, 361 matched). Zero values are preserved as real zeroes. If active analytics are absent, #32 falls back to the latest completed season and labels the fallback as partial.
- **Completed-season history (#10, #30, #40, #50, #57, #58, #59, #71, #72, #73, #74, #75, #76, #77, #78, #79, #80 and others)**: require bounded cached `manage.py sync_history` (10 completed seasons 2016-17 through 2025-26; 176 team-seasons; 3,195 player-seasons). The active 2026-27 partial season is excluded. Without the cache/history rows, affected ideas block honestly.
- **Source CV is never scoring variation**: source `cv`/`std` are kept as an unverified consistency coefficient; #15 and #55 use exact game-score dispersion/CV from player game logs only.
- **Overtime**: final points include overtime; quarter and half splits use regulation Q1-Q4 only and disclose that overtime is excluded. Source `extra_periods` is 0 on 9 overtime games; Studio detects overtime from points minus regulation quarter sum for audit/disclosure (no period scores invented).

## Filters and qualification defaults

- Player ideas: `Min 5 GP qualification` (source min-5-GP flag) and `Min minutes per game` (default 12) where applicable; focus player optional.
- Game-log ideas #51/#52: `Games in window` 3-20 (default 5). #56: `Recent games shown` 3-20 (default 10). #55 requires at least 5 completed game logs for a player.
- Team ideas: `Min completed games` default 5; focus team optional.
- Sunday ideas: `Fixture week` (Europe/Athens Monday-Sunday) and `Confirmed fixture`; `min_games` / player filters / attempt floors vary by idea.
- History ideas: `Seasons in view` 2-20 (default 10) or the latest two completed seasons for year-over-year comparisons; completed seasons only.

## M4.1 rechecked IDs (8 blocked + 2 partial)

| ID | Idea | M4.1 status | M8 status | Resolution |
|---:|---|---|---|---|
| 15 | Who Delivers Every Night? | blocked_missing_ingestion | available | Available from exact completed-game player scoring logs; scoring SD uses game scores (population SD), never source cv. |
| 16 | One-Man Army | blocked_missing_ingestion | available | Available from exact player participation and matching TeamGame points; zero-minute DNP rows excluded; derived GP not used. |
| 32 | Creators or Scorers? | partial | available | Available from active-season player-team-season analytics (real ast_pct/usage_pct); falls back to latest completed season only when analytics cache is absent. |
| 35 | Who Runs the Offense? | blocked_missing_ingestion | available | Available from exact player participation and matching TeamGame assists; zero-minute DNP rows excluded; derived GP not used. |
| 51 | Who’s Heating Up? | blocked_missing_ingestion | available | Available from exact recent-window scoring vs season average; window configurable 3-20 (default 5). |
| 52 | Who’s Cooling Down? | blocked_missing_ingestion | available | Available from exact recent-window vs earlier true shooting derived from game-log PTS/FGA/FTA totals. |
| 55 | Night After Night | blocked_missing_ingestion | available | Available histogram of scoring CV (game-score population SD / mean) across filtered players with >=5 completed logs; source cv never used. |
| 56 | The Roller Coaster | blocked_missing_ingestion | available | Available game-by-game scoring line for the selected/focus player from exact completed-game logs. |
| 57 | Biggest Improvers | partial | available | Resolved to player-level season-over-season points-per-game change across the two latest completed seasons; completed seasons only. |
| 78 | The Modern Center | blocked_missing_source | available | Available from completed-season historical player rows with Center position: per-team-game 3PA and assists aggregated by season. |

No blocked or partial canonical ID remains in the validated M8 workspace. Residual limitations per ID are data-dependency and definition notes (see below), not missing calculators.

## Wednesday - Stat Drop (60 ideas)

| ID | Title | Metric | Entity | Chart | Status | Caveat / resolution |
|---:|---|---|---|---|---|---|
| 3 | Every Possession Counts | Scored and allowed PPP by team | team | Paired comparison bar | available |  |
| 4 | Is Slower Better? | Pace vs PPP differential | team | Scatter comparison | available |  |
| 6 | Speed and Accuracy | Pace vs effective FG% | team | Scatter comparison | available |  |
| 9 | Different Speeds, Same Record | Pace vs win percentage | team | Scatter comparison | available |  |
| 10 | A Decade of Pace | League pace by season | league | Historical timeline | available | Completed seasons only; league average pace from imported historical team-season rows. |
| 11 | The Price of Being a Superstar | Usage vs true shooting | player | Scatter comparison | available |  |
| 12 | Volume and Efficiency | Points per game vs true shooting | player | Scatter comparison | available |  |
| 13 | The Most Efficient Scorers | True shooting with an attempt minimum | player | Ranked bar | available |  |
| 14 | Doing More With Less | Points per 40 vs minutes played | player | Scatter comparison | available |  |
| 15 | Who Delivers Every Night? | Scoring average vs standard deviation | player | Scatter comparison | available | Available from exact completed-game player scoring logs; scoring SD uses game scores (population SD), never source cv. |
| 16 | One-Man Army | Share of team scoring in games played | player | Ranked bar | available | Available from exact player participation and matching TeamGame points; zero-minute DNP rows excluded; derived GP not used. |
| 17 | Who Carries the Load? | Usage vs minutes | player | Scatter comparison | available |  |
| 18 | Take Away the Free Throws | Points per game excluding free throws | player | Ranked bar | available |  |
| 19 | The Efficiency Gap | Player vs team true shooting | player | Scatter comparison | available |  |
| 21 | The EuroLeague Snipers | Three-point attempts vs accuracy | player | Scatter comparison | available |  |
| 23 | Beyond the Arc | Share of points from threes | player | Ranked bar | available |  |
| 24 | Inside the Arc | Two-point volume vs accuracy | player | Scatter comparison | available |  |
| 25 | Getting to the Line | Free throw attempts per field goal attempt | player | Ranked bar | available |  |
| 26 | Complete Scorers | Two-point, three-point and free throw accuracy | player | Record table | available |  |
| 27 | The 50/40/90 Club | Shooting splits with attempt minimums | player | Record table | available |  |
| 28 | Shot Mix and Accuracy | Shot distribution vs effective FG% | player | Scatter comparison | available |  |
| 29 | Points per Shot | Ranked scoring efficiency per shot | player | Ranked bar | available |  |
| 30 | The Three-Point Revolution | Three-point attempts by season | league | Historical timeline | available | Completed seasons only; league three-point attempts per team game from historical team-game totals. |
| 32 | Creators or Scorers? | Assist rate vs usage | player | Scatter comparison | available | Available from active-season player-team-season analytics (real ast_pct/usage_pct); falls back to latest completed season only when analytics cache is absent. |
| 33 | The Safest Hands | Assist-to-turnover ratio | player | Ranked bar | available |  |
| 34 | Double Threats | Points vs assists | player | Scatter comparison | available |  |
| 35 | Who Runs the Offense? | Share of team assists in games played | player | Ranked bar | available | Available from exact player participation and matching TeamGame assists; zero-minute DNP rows excluded; derived GP not used. |
| 36 | Team Basketball | Assists per made field goal | team | Ranked bar | available |  |
| 38 | Productive Guards | Points and assists per 40 | player | Scatter comparison | available |  |
| 39 | Playmaking Bigs | Center assists per 40 | player | Ranked bar | available |  |
| 40 | Becoming a Playmaker | Assist rate over a career | player | Line series | available | Completed seasons only; historical assist percentage from the public player-season analytics. |
| 42 | Guard-Driven Teams | Guard share of scoring | team | Ranked bar | available |  |
| 43 | Center Stage | Center share of scoring | team | Ranked bar | available |  |
| 44 | The Forgotten Forwards | Forward share of scoring | team | Ranked bar | available |  |
| 45 | Finding Balance | Spread of scoring across positions | team | Ranked bar | available |  |
| 50 | A New Identity | Scoring mix vs last season | team | Stacked share | available |  |
| 51 | Who’s Heating Up? | Last five scoring average vs season | player | Line series | available | Available from exact recent-window scoring vs season average; window configurable 3-20 (default 5). |
| 52 | Who’s Cooling Down? | Last five true shooting vs earlier games | player | Line series | available | Available from exact recent-window vs earlier true shooting derived from game-log PTS/FGA/FTA totals. |
| 55 | Night After Night | Scoring coefficient of variation | player | Distribution histogram | available | Available histogram of scoring CV (game-score population SD / mean) across filtered players with >=5 completed logs; source cv never used. |
| 56 | The Roller Coaster | Game-by-game scoring | player | Line series | available | Available game-by-game scoring line for the selected/focus player from exact completed-game logs. |
| 57 | Biggest Improvers | Season-over-season changes | player | Slope comparison | available | Resolved to player-level season-over-season points-per-game change across the two latest completed seasons; completed seasons only. |
| 58 | From Bench to Star | Minutes and scoring over time | player | Line series | available | Completed seasons only; per-game minutes with the source game count. |
| 59 | The Breakout Season | Career progression | player | Line series | available | Completed seasons only; true-shooting progression. |
| 71 | A Year Apart | Team metrics vs last season | team | Record table | available |  |
| 72 | Prime vs Prime | Two peak seasons side by side | player | Profile card | available | Peak completed season by points per game; the current season is compared in findings, not used to rank the peak. |
| 73 | Same Age, Different Eras | Players at the same age | player | Similarity twin | available | Compares a selected current player with historical player-seasons at the same age; completed seasons only. |
| 74 | The Making of a Superstar | Career milestones and trends | player | Line series | available | Completed seasons only; per-game scoring arc. |
| 75 | How the Game Changed | League pace, PPP and threes by season | league | Historical timeline | available | Completed seasons only; pace, points per possession and three-point attempt rate from historical team statistics. |
| 76 | Great Shooting Seasons | Historical true shooting with minimum attempts | player | Ranked bar | available | Completed seasons only; minimum 150 shot attempts and 5 games. |
| 77 | Is Scoring Getting Easier? | League points per possession over time | league | Line series | available | Completed seasons only; league points-per-possession trend. |
| 78 | The Modern Center | Center threes and assists by season | league | Historical timeline | available | Available from completed-season historical player rows with Center position: per-team-game 3PA and assists aggregated by season. |
| 79 | Then and Now | Team identity across seasons | team | Slope comparison | available |  |
| 80 | Dominant Seasons | Historical PPP differential | team | Ranked bar | available | Ranks completed team seasons only; the active partial season is excluded. |
| 82 | Find Your Team’s Twin | Similarity across standardized team stats | team | Similarity twin | available |  |
| 83 | Find Your Player’s Twin | Similarity across standardized player stats | player | Similarity twin | available |  |
| 85 | Guess the Team | Reveal the team after three clues | team | Clue reveal | available |  |
| 86 | Thirty Minutes Each | Scoring rates scaled to 30 minutes | player | Ranked bar | available |  |
| 87 | The League’s Biggest Outlier | Distance from league averages | team | Profile card | available |  |
| 89 | Build the Perfect Player | Category leaders combined into one fictional profile | player | Category composite | available |  |
| 90 | One Stat per Team | One distinctive finding for each team | team | Small multiples | available |  |

## Sunday - Matchup Watch (30 ideas)

| ID | Title | Metric | Entity | Chart | Status | Fixture filters | Caveat |
|---:|---|---|---|---|---|---|---|
| 1 | Does Faster Mean More Efficient? | Pace vs points per possession | team | Scatter comparison | available | week_start, game_id, min_games |  |
| 2 | Can You Run and Defend? | Pace vs points allowed per possession | team | Scatter comparison | available | week_start, game_id, min_games |  |
| 5 | The Cost of Speed | Pace vs turnover rate | team | Scatter comparison | available | week_start, game_id, min_games |  |
| 7 | Run and Gun | Pace vs share of shots from three | team | Scatter comparison | available | week_start, game_id, min_games |  |
| 8 | Second Chances | Pace vs offensive rebound rate | team | Scatter comparison | available | week_start, game_id, min_games |  |
| 20 | High Usage, Few Mistakes | Usage vs turnover rate | player | Scatter comparison | available | week_start, game_id, qualified_only, min_minutes |  |
| 22 | Living by the Three | Team three-point frequency vs accuracy | team | Scatter comparison | available | week_start, game_id, min_games |  |
| 31 | Floor Generals | Assists vs turnovers | player | Scatter comparison | available | week_start, game_id, qualified_only, min_minutes |  |
| 37 | The Turnover Problem | Turnover rate vs points per possession | team | Scatter comparison | available | week_start, game_id, min_games |  |
| 41 | Built Differently | Scoring shares by position | team | Stacked share | available | week_start, game_id, min_games |  |
| 46 | Where the Points Come From | Scoring by position across the league | team | Stacked share | available | week_start, game_id, min_games |  |
| 47 | Where Can They Be Hurt? | Opponent scoring by position per team possession | team | Stacked share | available | week_start, game_id, min_games |  |
| 48 | Can They Slow the Guards? | Guard scoring vs opponent guard points allowed per possession | team | Paired comparison bar | available | week_start, game_id, min_games |  |
| 49 | Attack the Five | Center scoring vs opponent center points allowed per possession | team | Paired comparison bar | available | week_start, game_id, min_games |  |
| 53 | Two Offenses in Form? | Last five PPP vs season for both teams | team | Rolling form lines | available | week_start, game_id, min_games |  |
| 54 | A Defense on the Rise? | Rolling points allowed per possession | team | Rolling form lines | available | week_start, game_id, min_games |  |
| 60 | Momentum Shift | Rolling five-game PPP differential | team | Line series | available | week_start, game_id, min_games |  |
| 61 | Who Wins the Fourth? | Fourth-quarter scoring margins | team | Range bar | available | week_start, game_id, min_games |  |
| 62 | Fast Starters | First-quarter scoring margins | team | Range bar | available | week_start, game_id, min_games |  |
| 63 | After the Break | First-half vs second-half margins | team | Split bars | available | week_start, game_id, min_games |  |
| 64 | Comeback Kings | Wins when trailing at halftime | team | Record table | available | week_start, game_id, min_games |  |
| 65 | Can They Hold a Lead? | Losses when ahead after three quarters | team | Record table | available | week_start, game_id, min_games |  |
| 66 | Home Advantage | Host home record vs visitor road record | team | Record table | available | week_start, game_id, min_games |  |
| 67 | Can Their Offense Travel? | Visitor home vs away PPP | team | Split bars | available | week_start, game_id, min_games |  |
| 68 | Fortress or Illusion? | Host home vs away PPP allowed | team | Split bars | available | week_start, game_id, min_games |  |
| 69 | Down to the Wire | Records in games decided by five or fewer | team | Record table | available | week_start, game_id, min_games |  |
| 70 | Dominance or Survival? | Average winning margin vs win percentage | team | Scatter comparison | available | week_start, game_id, min_games |  |
| 81 | The EuroLeague DNA Test | Team percentile profiles | team | Radar / percentile profile | available | week_start, game_id, min_games |  |
| 84 | Blind Player Comparison | Reveal two players after comparing their numbers | player | Blind quiz / reveal | available | week_start, game_id, qualified_only, min_minutes, reveal_answer |  |
| 88 | Beyond the Standings | PPP differential rank vs league position | team | Quadrant map | available | week_start, game_id, min_games |  |

## Residual limitations by ID / group

- **#15 / #55**: scoring SD/CV is population SD of game-by-game scoring from completed logs; players need >=2 games (#15) / >=5 games (#55); zero-minute DNP rows excluded; source cv never used.
- **#16 / #35**: share denominator is the sum of matching TeamGame points/assists across games in which the player recorded minutes; zero-minute DNP rows excluded; derived games played is never a denominator. Team totals/assists reconciled to player-log sums for all 160 completed games.
- **#32**: current-season active analytics; fallback to latest completed season is partial and labeled only when active analytics cache is absent.
- **#51 / #52**: recent window is configurable (default 5); players need at least window games (#51) or earlier games plus window (#52); small windows can produce real extreme totals-derived TS% swings; no smoothing.
- **#56**: game-by-game scoring for selected/default focus player; default is the highest scoring range among filtered players with >=5 games; shows most recent N games (default 10).
- **#57**: player-level points-per-game change between the two latest completed seasons (2024-25 -> 2025-26); players matched by source player id across teams; multiple team rows in one season combined weighted by games played. This is a defined scoring-change view, not a proprietary Most Improved vote.
- **#78**: league center 3PA and assists per team game; seasons aggregate source Center rows by team (sum center per-game averages) then mean across teams; completed seasons only; source position_title defines Center.
- **Histogram family**: now accessible via #55; renderer existed in M4.1 and is exercised by M8 with real game logs.
- **Chart family alternates**: rolling form lines use line-series rendering, quadrant uses scatter with medians, historical timeline uses line-series; these are 3 alternate treatments, not 3 additional independent primitives.
- **No ORTG vs DRTG scatter**; positional PPP uses team possessions and is never individual defensive efficiency.

