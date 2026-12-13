# Discovery 03 — The Paris guard trap

**Season:** 2026-27 EuroLeague regular season
**Snapshot:** 2026-12-03
**Sample:** 20 teams, 14 completed games each
**Source:** Catch & Stats → Team Advanced (`/team-advanced-stats`)

## Thesis

Paris has the most guard-dependent offense in the league — and one of the leakiest guard defenses. The same position that makes them dangerous is the one that costs them points. Hapoel is the same profile with a better result; Baskonia is the mirror image with the worst record in the sample.

## Evidence

| Team | Guard share | Guard offense (pts/poss) | Guard offense rank | Guard defense (pts/poss) | Guard defense rank | Net | Record |
|---|---:|---:|---:|---:|---:|---:|---:|
| Paris | 62.3% | 0.7065 | #1 | 0.5667 | #18 | −1.21 | 8-6 |
| Hapoel Tel Aviv | 59.1% | 0.6859 | #2 | 0.4939 | #5 | +2.06 | 7-7 |
| Baskonia | 23.5% | 0.2430 | #20 | 0.5310 | #12 | −14.36 | 2-12 |

For context, the league average guard share is **46.0%** and the league average guard defense is **0.5193** points per possession.

## The Paris case

Paris generates **62.3%** of its offense from guards, the highest share in the league. That group also produces **0.7065 points per possession**, the best guard scoring rate in the league. The problem is on the other end: Paris allows **0.5667** points per possession to guards, 18th of 20. The result is a **−1.21** net rating and an 8-6 record despite an elite offensive skill.

## The comparison

**Hapoel Tel Aviv** runs a similar 59.1% guard share and the #2 guard offense (0.6859), but defends guards at 0.4939 (5th). Their net is **+2.06** at 7-7. Same identity, different defensive outcome.

**Baskonia** is the inverted extreme: 23.5% guard share (lowest), 0.2430 guard offense (last), 57.8% forward share (highest), and a 2-12 record. They have the league's worst center defense (0.2851) as well, so the imbalance compounds.

## Why it matters

"Guard-heavy" is not a verdict. Paris and Hapoel show that a guard-led attack can be elite. The difference in this sample is whether the team can defend the position it leans on. Paris creates at the top and gives it back at the top; Hapoel creates at the top and holds up.

## Caveats

- 14 games; guard shooting and opponent guard quality can swing these splits.
- Guard share is compositional and does not capture who initiates the offense or who takes the shots.
- The guard defense number is points allowed per possession by the guard position group, not isolation defense or individual matchup data.
- No causal claim: the record is the product of the whole team, not one positional split.

## Visual treatment

- `data/images/statistical_insights/guard_share_vs_guard_defense.png` — quadrant chart.
- `data/carousels/team_analysis/no_winning_position_mix/` is the companion identity story.
- Reel: `data/videos/reels/reel_03_paris_guard_trap_9x16.mp4`.

## Source fields

`guard_points_per_possession`, `allowed_guard_points_per_possession`, `forward_points_per_possession`, `center_points_per_possession`, `offensive_rating`, `defensive_rating`, plus `season-history` for records.
