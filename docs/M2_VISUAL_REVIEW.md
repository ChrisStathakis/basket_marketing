# M2.2 Visual Review

Status: **complete; awaiting explicit user approval. Do not begin M3.**

## Pinned data

- Same M2.1/v6 snapshot lineage: pinned snapshot id 1; current snapshot id 3 byte-equivalent.
- Same fixtures, resolved by date/teams:
  - MATCHUP 01 — Olympiacos vs Partizan — 18 Dec 2026, R18.
  - MATCHUP 02 — Baskonia vs Paris — 18 Dec 2026, R18.
  - MATCHUP 03 — ASVEL vs Dubai — 17 Dec 2026, R18.

## Design review

| # | Graphic | Headline | Review |
|---|---|---|---|
| 1 | Pace and Efficiency | The Best Differentials Come at a Slower Pace | Large scatter, top three directly labeled, median pace line; sample/units in footer |
| 2 | High-Usage Scoring | Nunn Leads High-Usage Scorers in True Shooting | Nunn/Hifi directly labeled; 30% usage and median true-shooting references; group size in subhead |
| 3 | Three-Point Shooting | Bonga Leads in Accuracy. Grigonis Brings the Volume. | Two featured players; 25-attempt sample and 50%+ volume scope explicit; no label collision |
| 4 | Team Matchup | Olympiacos vs Partizan: The Efficiency Gap | Short names prominent, fixture date band, opponent cards, three meaningful comparisons |
| 5 | Positional Matchup | Baskonia's Forwards Take Center Stage | Short names, date band, direct 3×4 positional table on one scale, no edge claim, meaningful observation |
| 6 | Recent Form | Dubai and ASVEL: A 38.1-Point Gap per 100 | Actual G5 labels at endpoints; five-game averages in separate cards; independent schedules visible |

## Recent Form correction

- The chart uses the actual final-game values:
  - **G5 DUB +28.1**
  - **G5 ASV −37.8**
- Five-game averages are shown separately:
  - **Dubai +10.0 per 100**
  - **ASVEL −28.1 per 100**
- Shared relative game order is G1–G5, oldest to newest.
- Each team retains its own dates/opponents:
  - ASVEL: 17 Nov FBT · 20 Nov EFS · 24 Nov MIL · 04 Dec OLY · 10 Dec HTA
  - Dubai: 17 Nov EFS · 19 Nov MTA · 25 Nov PAR · 04 Dec ZAL · 11 Dec BJK
- A regression test asserts the rendered G5 labels use individual G5 values, not averages, when the two differ.

## Public-copy cleanup

Removed from visible graphics:

- snapshot IDs
- PPP/ORTG/DRTG abbreviations
- “Matchup Edge”
- technical validation/descriptive-comparison language

Retained:

- source attribution
- 13 Dec 2026 data date
- fixture dates/rounds
- sample sizes, qualification thresholds and units
- orange Wednesday / blue-turquoise Sunday identity
- official Catch & Stats logo
- reserved team-logo slots

## Comparison

`D:\projects\potential_projects\videos\data\exports\prototypes\M2.2_2026-12-14_v7\comparison_m21_vs_m22.png`

Contact sheets:

- `...M2.2_2026-12-14_v7\contact_sheet_m22.png`
- `...M2.2_2026-12-14_v7\contact_sheet_m21.png`

## Final paths

1. `D:\projects\potential_projects\videos\data\exports\prototypes\M2.2_2026-12-14_v7\wednesday_01_pace_vs_ppp_differential.png`
2. `D:\projects\potential_projects\videos\data\exports\prototypes\M2.2_2026-12-14_v7\wednesday_02_usage_vs_true_shooting.png`
3. `D:\projects\potential_projects\videos\data\exports\prototypes\M2.2_2026-12-14_v7\wednesday_03_three_point_snipers.png`
4. `D:\projects\potential_projects\videos\data\exports\prototypes\M2.2_2026-12-14_v7\sunday_01_team_matchup.png`
5. `D:\projects\potential_projects\videos\data\exports\prototypes\M2.2_2026-12-14_v7\sunday_02_positional_matchup.png`
6. `D:\projects\potential_projects\videos\data\exports\prototypes\M2.2_2026-12-14_v7\sunday_03_recent_form.png`

Mobile previews and HTML sources are in `mobile/` and `html/`; metadata is `metadata.json`.

## Tests and limitations

- 22 pytest tests pass.
- 6/6 exports validated at 1080×1350; footer/canvas overlap checks pass.
- Native and 390px previews inspected.
- Pre-existing R14 missing legacy files remain documented; no authentic team logos/photos/team colors exist.
- No publishing, push, deployment or external backend change.
- No M3 work.
