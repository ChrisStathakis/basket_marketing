# M2 Visual Review

Status: **complete; awaiting explicit user approval. Do not begin M3.**

## Data gate

- Active season resolved dynamically: 2026-2027 (API id 6).
- Snapshot: 2026-12-13 20:25 EET, 20 teams, 361 player-season rows, 380 fixtures, 160 completed / 220 upcoming, 760 team-game rows.
- Quality: zero recorded issues (counts, duplicate ids, completion separation, two team rows per game, positional sums, percentage ranges).
- Next Europe/Athens Monday–Sunday window: 2026-12-14 → 2026-12-20.
- Confirmed fixtures in window: 20 (double rounds 17–18).
- Dynamic selections: three distinct fixtures, no hardcoded opponents or dates.

## Selected fixtures

| Role | Fixture | Date | Round |
|---|---|---|---|
| Team Matchup | Olympiacos Piraeus vs Partizan Mozzart Bet Belgrade | 18 Dec 2026 | 18 |
| Positional Matchup | Kosner Baskonia Vitoria-Gasteiz vs Paris Basketball | 18 Dec 2026 | 18 |
| Recent Form | LDLC ASVEL Villeurbanne vs Dubai Basketball | 17 Dec 2026 | 18 |

## Review results

Each image was inspected at full 1080×1350 and in a 390×488 mobile preview. Defects found and corrected across iterations:

- Partizan advanced splits showed `N/A` because the aggregate helper filtered by API id rather than the database team id. Corrected.
- Positional Matchup cards displayed the wrong fixture’s teams while the footer showed Baskonia vs Paris. Corrected.
- Player scatter labels overlapped and clipped. Replaced with numbered highlights and a readable top-three/four strip.
- Recent-form final labels clipped at the right edge. Corrected with edge-aware anchors; opponent names replaced with team marks.
- Positional footer overlapped the position cards. Removed the redundant footnote and compacted the cards.
- Mobile type scale was too small. Increased headline/subtitle/chart/footer sizes and reduced secondary density.
- Dashboard initially listed every rerun of every prototype. Changed the API to return only the latest registered export per slug.

Final automated checks:

- 6/6 PNG dimensions exactly 1080×1350.
- No DOM elements outside the 1080×1350 canvas.
- No file under 10 KB; all contain non-uniform color data.
- Full and mobile previews manually inspected.
- 17 pytest tests pass; `verify_workspace` returns `ok: true`.

## Final paths

1. `D:\projects\potential_projects\videos\data\exports\prototypes\M2_2026-12-13_v6\wednesday_01_pace_vs_ppp_differential.png`
2. `D:\projects\potential_projects\videos\data\exports\prototypes\M2_2026-12-13_v6\wednesday_02_usage_vs_true_shooting.png`
3. `D:\projects\potential_projects\videos\data\exports\prototypes\M2_2026-12-13_v6\wednesday_03_three_point_snipers.png`
4. `D:\projects\potential_projects\videos\data\exports\prototypes\M2_2026-12-13_v6\sunday_01_team_matchup.png`
5. `D:\projects\potential_projects\videos\data\exports\prototypes\M2_2026-12-13_v6\sunday_02_positional_matchup.png`
6. `D:\projects\potential_projects\videos\data\exports\prototypes\M2_2026-12-13_v6\sunday_03_recent_form.png`

HTML sources and mobile previews are in the same directory. `metadata.json` stores the snapshot, games, filters and validation results.

## Limitations carried forward

- No authentic team logos, player photographs or team colors exist in the current system. Branded fallbacks are used; licensed uploads are supported at documented paths.
- 42 R14 legacy asset records and 3 R14 documents point to files that were already missing before M1; no recoverable copies were found. All non-R14 legacy paths resolve.
- M2 uses snapshot id 1; the later snapshot id 2 has identical counts/quality.
- The full 90-idea library and workflows remain M3+ and are not represented by these six prototypes.
