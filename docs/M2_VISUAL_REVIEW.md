# M2.1 Visual Review

Status: **complete; awaiting explicit user approval. Do not begin M3.**

## Pin and data gate

- Same v6 snapshot lineage: pinned snapshot id 1; current snapshot id 3 is byte-equivalent for team-season, player-season, game and team-game payloads.
- Same v6 fixtures, resolved by date/home/away from v6 metadata:
  - Team Matchup: Olympiacos Piraeus vs Partizan Mozzart Bet Belgrade — 18 Dec 2026, Round 18.
  - Positional Matchup: Kosner Baskonia Vitoria-Gasteiz vs Paris Basketball — 18 Dec 2026, Round 18.
  - Recent Form: LDLC ASVEL Villeurbanne vs Dubai Basketball — 17 Dec 2026, Round 18.
- No hardcoded game IDs; no new game/date selection for M2.1.

## Design direction

Phone-feed first: one verified finding per graphic, large condensed headline, one large chart/table, direct labels, minimal copy, concise footer, methods in metadata. No dashboard panels/chips, no generic slogans, no unsupported superlatives.

## Per-design review

| # | Design | Headline finding | Review |
|---|---|---|---|
| 1 | Pace vs PPP Differential | Top three PPP differentials all play below the median pace | Large scatter; OLY/PAO/FBT directly labeled; median pace line at 76.9; footer sample 20 teams/16 GP |
| 2 | Usage vs True Shooting | Nunn: 66.0% TS at 32.3% usage | Nunn and Hifi directly labeled; 30% usage and median-TS references; 190 qualified players |
| 3 | Three-Point Snipers | Bonga 53.9% on 26 3PA; Grigonis 50.8% on 61 | Labels clear after removing floor-label collision; 25-attempt sample stated in subhead |
| 4 | Team Matchup — MATCHUP 01 | OLY +11.4, PAR +3.9 | Large team marks/names/records; PPF diff, PPP, allowed PPP, eFG%; no redundant PPP-diff row |
| 5 | Positional Matchup — MATCHUP 02 | KBA forwards 0.604 PPP; PBB allows 0.378 | Direct 3×4 table; same scale; team-possession denominator; no edge/predictive claim |
| 6 | Recent Form — MATCHUP 03 | DUB +10.0, ASV −28.1 per 100 | Shared G1–G5 axis; separate date/opponent lines for both teams; 38.1 gap; no clipping |

## Corrections made in M2.1

- Recent form no longer reuses one team’s dates/opponents for both lines. It uses a shared relative game order and keeps each team’s own dates/opponents in the visible detail and metadata.
- Recent-form averages verified: DUB +10.0, ASV −28.1 per 100; five completed games each.
- Positional Matchup removed “Matchup Edge”; each team’s positional scoring is shown against the opponent’s corresponding allowance with direct values and a common scale.
- Sunday issue numbers are assigned dynamically from the three Sunday payloads: MATCHUP 01, 02, 03.
- Headline support is checked at generation: top three PPP differentials below median; Nunn highest TS among 30%+ usage group; Bonga top 3P% in the 25-attempt sample; Grigonis most attempts among 50%+; fixture and positional values from pinned data.
- Fixed 3P floor-label collision, recent-form endpoint clipping, footer overlap, and small mobile type.

## Before/after

- Comparison: `D:\projects\potential_projects\videos\data\exports\prototypes\M2.1_2026-12-13_v2\comparison_v6_vs_m21.png`
- M2.1 contact sheet: `D:\projects\potential_projects\videos\data\exports\prototypes\M2.1_2026-12-13_v2\contact_sheet_m21.png`
- v6 contact sheet: `D:\projects\potential_projects\videos\data\exports\prototypes\M2.1_2026-12-13_v2\contact_sheet_v6.png`

## Final paths

1. `D:\projects\potential_projects\videos\data\exports\prototypes\M2.1_2026-12-13_v2\wednesday_01_pace_vs_ppp_differential.png`
2. `D:\projects\potential_projects\videos\data\exports\prototypes\M2.1_2026-12-13_v2\wednesday_02_usage_vs_true_shooting.png`
3. `D:\projects\potential_projects\videos\data\exports\prototypes\M2.1_2026-12-13_v2\wednesday_03_three_point_snipers.png`
4. `D:\projects\potential_projects\videos\data\exports\prototypes\M2.1_2026-12-13_v2\sunday_01_team_matchup.png`
5. `D:\projects\potential_projects\videos\data\exports\prototypes\M2.1_2026-12-13_v2\sunday_02_positional_matchup.png`
6. `D:\projects\potential_projects\videos\data\exports\prototypes\M2.1_2026-12-13_v2\sunday_03_recent_form.png`

HTML sources, mobile previews and detailed metadata are in the same directory.

## Tests and limitations

- 21 pytest tests pass, including recent-form independent schedules, positional pairing/no-edge, and dynamic Sunday numbering.
- Six exports are 1080×1350; mobile previews are 390×488; native and phone-width inspections completed.
- No authentic team logos/photos/team colors exist; large team marks and names are used.
- Pre-existing R14 missing legacy files remain documented.
- No M3 work, no publish, no push, no backend change.
