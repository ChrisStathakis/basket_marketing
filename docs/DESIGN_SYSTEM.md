# Design System — M2 Prototypes

## Canvas

- 1080 × 1350 px primary portrait.
- 64 px safe margin.
- Dark editorial surface; no website chrome.
- Brand logo top-left; series label; issue/date; footer source and sample.

## Wednesday — STAT DROP

| Token | Value |
|---|---|
| Background | `#0B1120` |
| Surface | `#111C30` |
| Primary | `#F97316` |
| Highlight | `#FBBF24` |
| Secondary | `#FB923C` |
| Text | `#F8FAFC` |
| Muted | `#94A3B8` |
| Grid | `#263449` |

Visual direction: orange-led, large numerical highlights, analytical scatter/ranking, minimal decoration.

## Sunday — MATCHUP WATCH

| Token | Value |
|---|---|
| Background | `#081426` |
| Surface | `#10233D` |
| Primary | `#38BDF8` |
| Highlight | `#2DD4BF` |
| Secondary | `#60A5FA` |
| Text | `#F8FAFC` |
| Muted | `#94A3B8` |
| Grid | `#203B55` |

Visual direction: blue/turquoise, side-by-side comparisons, confirmed fixture date and round, positional and form context.

## Typography

M2 uses the existing production-compatible local stack: **Bahnschrift** for condensed headlines and **Segoe UI** for supporting text. Numbers are tabular. The React editor can adopt Inter/Barlow through bundled @fontsource packages in M3 without changing the visual hierarchy.

## Marks and imagery

- Official Catch & Stats logo is preserved.
- Team marks are branded abbreviations from API `code`/`tv_code`.
- Player marks use initials where no licensed photograph exists.
- No team colors are invented; series palettes carry the identity.
- No external scraping, no unlicensed logo/photo downloads.
- Licensed upload paths: `data/assets/teams/<team_id>/`, `data/assets/players/<player_id>/`.

## M2 prototype set

1. Wednesday — Pace vs PPP Differential (scatter, 20 teams).
2. Wednesday — Usage vs True Shooting (scatter, qualified players).
3. Wednesday — Three-Point Snipers (scatter + ranked top four, 25 3PA floor).
4. Sunday — Team Matchup (dynamic fixture, six-stat comparison).
5. Sunday — Positional Matchup (guards/forwards/centers, team-possession denominator).
6. Sunday — Recent Form (last five completed games, PPP differential per 100).

No ORTG vs DRTG scatter exists in the set.
