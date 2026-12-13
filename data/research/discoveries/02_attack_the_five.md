# Discovery 02 — The two best defenses share a hole at the 5

**Season:** 2026-27 EuroLeague regular season
**Snapshot:** 2026-12-03
**Sample:** 20 teams, 14 completed games each
**Source:** Catch & Stats → Team Advanced (`/team-advanced-stats`)

## Thesis

Panathinaikos and Fenerbahce are the two best defensive teams in the league by DRtg. They are built to erase guards and forwards. At center, they fall to **13th and 14th** in points allowed per possession. The gap against the league's best center defense is small per possession, but it is worth roughly **3.3–3.6 points per game** at a 75-possession pace — a real matchup edge.

## Evidence

| Team | Guard def. rank | Forward def. rank | Center def. rank | Center pts allowed | DRtg | Net | Record |
|---|---:|---:|---:|---:|---:|---:|---:|
| Panathinaikos | #1 | #3 | #13 | 0.2165 | 103.74 | +10.43 | 10-4 |
| Fenerbahce | #2 | #1 | #14 | 0.2203 | 103.64 | +8.49 | 9-5 |

League-best center defenses:

| Team | Center pts allowed | Rank |
|---|---:|---:|
| Crvena Zvezda | 0.1728 | #1 |
| Valencia | 0.1745 | #2 |
| Partizan | 0.1746 | #3 |
| Barcelona | 0.1816 | #4 |
| Olympiacos | 0.1841 | #5 |

The matchup math:
- Panathinaikos gap vs Crvena: 0.2165 − 0.1728 = **0.0437 pts/poss**
- Fenerbahce gap vs Crvena: 0.2203 − 0.1728 = **0.0475 pts/poss**
- At ~75 possessions: **3.28** and **3.56 points per game**

## Why it matters

The scouting read is not "these are bad defenses." It is "these are elite defenses with a specific place to attack." A team with a scoring big can generate a handful of points by forcing Panathinaikos or Fenerbahce to defend the rim, while avoiding the guard and wing coverage that makes both teams special.

Olympiacos, the best net rating in the sample, is the counter-example: they rank **#6 vs guards, #6 vs forwards and #5 vs centers**. There is no positional soft spot to target.

## Caveats

- 14 games; rankings are volatile and opponent-dependent.
- The 3.3–3.6 point estimate uses the league average ~75 possessions per team per game and assumes the matchup is exploited at the same rate as the season average. It is an illustrative edge, not a projection.
- 13th and 14th is lower-middle of the league: 0.2165 and 0.2203 are close to the league mean (0.2089), not catastrophic.
- Playoff matchups and lineup changes can alter these splits.

## Visual treatment

- `data/images/statistical_insights/defensive_allowance_heatmap.png` — all 20 teams × 3 positions.
- `data/images/comparisons/elite_defense_center_hole.png` — PAO/FEN matrix + benchmark.
- Carousel: `data/carousels/matchups/attack_the_five/`.
- Reel: `data/videos/reels/reel_02_attack_the_five_9x16.mp4`.

## Source fields

`allowed_guard_points_per_possession`, `allowed_forward_points_per_possession`, `allowed_center_points_per_possession`, `defensive_rating`, `offensive_rating`, `avg_possessions`, `team-season/list`.
