# Statistical validation — Team Advanced, 2026-27

**Snapshot:** 2026-12-03T12:13:15Z
**Source page:** https://www.catchandstats.com/team-advanced-stats
**Raw snapshots:** `data/research/source_data/`
**Derived table:** `data/research/statistical_validation/derived_team_metrics_2026-27_2026-12-03.csv`

## 1. What was pulled

| Object | Endpoint | Rows |
|---|---|---:|
| Seasons | `/api/teams/seasons/list/` | 11 |
| Teams | `/api/teams/team/list/?page_size=200` | 32 |
| 2026-27 team-season | `/api/teams/team-season/list/?season=6&page_size=200` | 20 |
| 2025-26 team-season | `/api/teams/team-season/list/?season=5&page_size=200` | 20 |
| Records / games | `/api/teams/team/{id}/season-history/` | 20 |

All 20 current teams have exactly **14 completed games** in the 2026-27 season as of the snapshot. The full raw JSON is preserved so every number can be re-checked without re-scraping.

## 2. Derived definitions

- **Net rating** = `offensive_rating − defensive_rating`. The site's NET column currently renders `+0.0` for every team; the computed value is used everywhere in this project and the definition is printed on every asset.
- **Position share** = `position points per possession ÷ (guard + forward + center points per possession)`. The three shares sum to 1.
- **Position defense** = `allowed_*_points_per_possession` as returned by Catch & Stats. Lower is better.
- **Rank** = 1–20 among the 20 teams in the current season. Offense ranks are descending; defense ranks are ascending.
- **PPG translation** = `(team center def − league-best center def) × 75 possessions`. The 75-possession figure is the league average `avg_possessions` (76.6) rounded down to a clean, conservative game pace. The range is reported as 3.3–3.6, not a single false-precision number.

## 3. Integrity checks

| Check | Result |
|---|---|
| Team count | 20 / 20 |
| Games played | 14 for all 20 teams |
| Position shares sum | 1.0000 for all 20 (max deviation ≤ 0.0001 after rounding) |
| Position defense sums | Match `points_per_possession` allowed for 18 of 20; two source anomalies disclosed below |
| Net recomputation | `ORtg − DRtg` reproduced for all 20 |
| Rank uniqueness | Each of the 6 position ranks is a unique 1–20 permutation |
| Missing values | None in the fields used |
| Duplicate teams | None |
| Records | 280 team-games = 140 games × 2 teams; 20 × 14 = 280 team-games |

### Source anomaly (disclosed)

The three position values do not add up to the season total for two teams:

- **Anadolu Efes defense:** 0.5404 + 0.3578 + 0.2123 = **1.1105**, while `allowed_points_per_possession` = **1.1207** (difference **−0.0102**).
- **Baskonia offense:** 0.2430 + 0.5990 + 0.1938 = **1.0358**, while `points_per_possession` = **1.0460** (difference **−0.0102**).

Position shares in this project use the **three-position sum** as the denominator so the three shares add to 100% — the same logic the site's position table uses. The effect is small: Baskonia's guard share is **23.5%** on the three-position sum vs **23.2%** on total points per possession. No rank used in the content changes. The anomaly is flagged here rather than hidden.

## 4. Cross-check against the rendered page

The page was loaded in headless Chrome and its visible values compared with the API. Examples:

| Team | Page ORtg | API ORtg | Page DRtg | API DRtg |
|---|---:|---:|---:|---:|
| Olympiacos | 117.9 | 117.93 | 105.8 | 105.83 |
| Valencia | 116.5 | 116.45 | 111.0 | 111.00 |
| Panathinaikos | 114.2 | 114.17 | 103.7 | 103.74 |
| Fenerbahce | 112.1 | 112.13 | 103.6 | 103.64 |

The page's `AVG PTF` / `ALLOWED PTF` columns are league-relative letter grades of **fantasy-point averages**, not point differential. They were not used as scoring margin. The page's `NET` column was also not used; it displayed `+0.0` for all 20 teams during the snapshot.

## 5. Claim checks

| Claim | Value | Verified against |
|---|---|---|
| League guard share | 46.0% | mean of `guard_points_per_possession / sum` |
| League forward share | 35.4% | mean of `forward_points_per_possession / sum` |
| League center share | 18.6% | mean of `center_points_per_possession / sum` |
| Center share range | 8.2% (Valencia) – 36.7% (Besiktas) | team rows |
| Guard share range | 23.5% (Baskonia) – 62.3% (Paris) | team rows |
| Center share vs net correlation | r = −0.139 | Pearson over 20 teams |
| Olympiacos net | +12.10, 11-3 | ORtg 117.93 − DRtg 105.83; record API |
| Baskonia net | −14.36, 2-12 | ORtg 104.60 − DRtg 118.96; record API |
| Valencia center share / defense | 8.2% / 0.1745 (#2) | API fields + computed rank |
| Crvena center share / defense | 8.8% / 0.1728 (#1) | API fields + computed rank |
| Besiktas center share / defense | 36.7% / 0.1882 (#6) | API fields + computed rank |
| PAO defensive ranks | G #1, F #3, C #13 | computed rank per position |
| Fener defensive ranks | G #2, F #1, C #14 | computed rank per position |
| PAO center gap vs Crvena | 0.0437 pts/poss → 3.28 pts / 75 | 0.2165 − 0.1728 |
| Fener center gap vs Crvena | 0.0475 pts/poss → 3.56 pts / 75 | 0.2203 − 0.1728 |
| Paris guard share / offense | 62.3% / 0.7065 (#1) | API fields + computed rank |
| Paris guard defense | 0.5667 (#18) | API field + computed rank |
| Hapoel guard share / offense | 59.1% / 0.6859 (#2) | API fields + computed rank |
| Hapoel forward offense | 0.2166 (#18) | API field + computed rank |
| Baskonia guard share / offense | 23.5% / 0.2430 (#20) | API fields + computed rank |
| Baskonia center defense | 0.2851 (#20) | API field + computed rank |

A machine-readable version is in `fact_check_claims.csv`.

## 6. Known limitations

1. **Small sample.** 14 games per team. Rankings and splits are volatile. Every asset carries the 14-game caveat.
2. **Unversioned API.** Catch & Stats is a live application. The snapshot is fixed in `source_data/`, but the live values will change after future rounds.
3. **No opponent adjustment.** These are raw season splits, not schedule-adjusted or lineup-adjusted metrics.
4. **Position groups, not players.** A "guard" split is the team's guard group, not a specific player. No player-level claim is made.
5. **Compositional shares.** Position shares sum to 100%, so a high guard share mechanically reduces the other two. The analysis treats shares as descriptive identity, not independent causes.
6. **Page UI defects.** The NET column (`+0.0`) and the empty default state of the team selector were not used as data. All totals are computed from the API fields.
7. **Two source anomalies.** Anadolu Efes defense and Baskonia offense have a 0.0102 pts/poss gap between the three position values and the season total (see §3). Position shares use the three-position denominator; ranks use the raw position values. The effect on Baskonia's guard share is 0.2 percentage points.

## 7. Verdict

All claims used in the final assets are reproducible from the raw JSON in `source_data/` and the derived table. The two known site display issues (NET = +0.0 and PTF = fantasy points) were explicitly avoided.
