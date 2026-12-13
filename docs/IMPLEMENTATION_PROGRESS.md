# Catch & Stats Studio — Implementation Progress

Last updated: 2026-12-13 21:55 EET
Current milestone: **M2.1 complete — awaiting explicit visual approval**
Current phase: **M2.1 visual redesign and statistical corrections**
Base commits: `4a13b63`, `91f508d` plus the M2.1 commit
Next action: **User review of the six M2.1 PNGs and before/after gallery. Do not begin M3.**

## Completion summary

| Scope | Status | Acceptance criteria |
|---|---|---:|
| M1 — Phases 0–2 | Complete | 14 / 14 |
| M2 — v6 prototype gate | Superseded by M2.1, not approved | 10 / 10 |
| M2.1 — redesign/corrections | Complete, awaiting approval | 12 / 12 |
| Current approved scope | M2.1 review pending | 26 / 26 current criteria |
| Full roadmap (M1–M8) | 2 / 8 milestones | 25% milestone count |

The 90-idea library, full editor, carousel builder, captions, export ZIP/history, calendar, discovery engine and automatic workflows remain M3+ and are not implemented.

## M1 — completed

- [x] SQLite backup verified; integrity `ok`; 23 teams, 302 assets, 63 documents, 0 credentials preserved.
- [x] Reversible archive verified: 10 entries, 6,746 files, 1,973,535,691 bytes.
- [x] Archive manifest/restore: `archive/2026-12-13/`.
- [x] Brand logo extracted; legacy sociald/Puppeteer relocated and load-tested.
- [x] 15 preserved legacy scripts repointed to the archive bundle; 18 JS syntax checks pass.
- [x] Isolated `.venv`, pinned dependencies, Django/React foundation.
- [x] `/legacy/` routes and `/assets/` preserved; new `/asset-library/` route.
- [x] Validated read-only snapshot sync, Data Manager, offline fallback.
- [x] Metric dictionary, API reference, legacy regression tests.

## M2.1 — completed corrections

- [x] Six prototypes redesigned for the phone feed; one verified finding per graphic.
- [x] Official C&S logo and Wednesday orange / Sunday blue-turquoise palettes preserved.
- [x] Pinned to the v6 snapshot/fixtures; snapshot 1 vs current snapshot 3 raw payloads are byte-identical.
- [x] Recent form aligned on a shared G1–G5 relative axis; each team keeps its own dates/opponents in visible detail and metadata.
- [x] Both recent-form teams verified with five completed games and averages: DUB +10.0, ASV −28.1 per 100.
- [x] Positional Matchup removed the “Matchup Edge” claim; direct values use a common scale and team-possession denominator.
- [x] Sunday graphics numbered dynamically MATCHUP 01/02/03.
- [x] Headlines/annotations checked against the pinned data; 3P claims scoped to the 25-attempt sample.
- [x] Six new 1080×1350 PNGs and 390×488 mobile previews; no overlap/clipping in the final renders.
- [x] Before/after comparison sheet and contact sheets generated from v6 and M2.1.
- [x] 21 pytest tests pass, including new M2.1 logic tests.
- [x] v6 and every earlier export preserved.

## Pinned data

- v6 snapshot: id 1, created 2026-12-13 20:25 EET.
- Current normalized snapshot: id 3, byte-equivalent raw team-season/player-season/game/team-game payloads.
- Fixtures resolved from v6 metadata by date/home/away (not by database PK):
  - Team Matchup: Olympiacos Piraeus vs Partizan Mozzart Bet Belgrade — 18 Dec 2026, Round 18.
  - Positional Matchup: Kosner Baskonia Vitoria-Gasteiz vs Paris Basketball — 18 Dec 2026, Round 18.
  - Recent Form: LDLC ASVEL Villeurbanne vs Dubai Basketball — 17 Dec 2026, Round 18.

## Final M2.1 files

1. `D:\projects\potential_projects\videos\data\exports\prototypes\M2.1_2026-12-13_v2\wednesday_01_pace_vs_ppp_differential.png`
2. `D:\projects\potential_projects\videos\data\exports\prototypes\M2.1_2026-12-13_v2\wednesday_02_usage_vs_true_shooting.png`
3. `D:\projects\potential_projects\videos\data\exports\prototypes\M2.1_2026-12-13_v2\wednesday_03_three_point_snipers.png`
4. `D:\projects\potential_projects\videos\data\exports\prototypes\M2.1_2026-12-13_v2\sunday_01_team_matchup.png`
5. `D:\projects\potential_projects\videos\data\exports\prototypes\M2.1_2026-12-13_v2\sunday_02_positional_matchup.png`
6. `D:\projects\potential_projects\videos\data\exports\prototypes\M2.1_2026-12-13_v2\sunday_03_recent_form.png`

Comparison sheet: `D:\projects\potential_projects\videos\data\exports\prototypes\M2.1_2026-12-13_v2\comparison_v6_vs_m21.png`
M2.1 contact sheet: `D:\projects\potential_projects\videos\data\exports\prototypes\M2.1_2026-12-13_v2\contact_sheet_m21.png`
v6 contact sheet: `D:\projects\potential_projects\videos\data\exports\prototypes\M2.1_2026-12-13_v2\contact_sheet_v6.png`

## Test results

| Check | Result |
|---|---|
| `pytest -q` | **21 passed** |
| `manage.py check` | 0 issues |
| `manage.py verify_workspace` | `ok: true`; six M2.1 prototypes at 1080?1350 |
| M2.1 export validation | 6/6 valid, 1080×1350, no DOM overflow/footer overlap |
| `npm run typecheck` | pass |
| `npm run build` | pass |
| Native + 390px visual review | all six inspected; final v2 defects fixed |
| Pinned snapshot equivalence | all four raw payload hashes match |
| CSRF sync / legacy routes | previously verified; unchanged |

## Known issues and limitations

1. **Pre-existing R14 gap.** 42 legacy asset rows and 3 document rows point to missing `data/R14/...` files that were absent before M1; no recoverable copies found. All non-R14 paths resolve.
2. **No authentic team logos/photos/team colors.** Current system has no such fields/endpoints. M2.1 uses large team marks, player names, and the series palettes. Licensed upload paths are documented.
3. **M2.1 uses the pinned v6 snapshot lineage.** Current normalized snapshot 3 is byte-equivalent, but the export intentionally pins v6 fixtures for direct comparison.
4. **`player-game-stats` season filter is not deployed.** M2.1 does not use it. Proposal documented; no backend changes.
5. **M3+ not built.** No mass templates, full editor, carousel builder, caption engine, calendar, automatic workflow or publication.
6. **No automatic publishing or production deployment.**

## Resume protocol

1. Read this file, `docs/M2_VISUAL_REVIEW.md`, `docs/METRIC_DICTIONARY.md`, `docs/API_REFERENCE.md`.
2. Run `.\.venv\Scripts\python.exe -m pytest -q` and `verify_workspace`.
3. Do not begin M3 until the user explicitly approves the M2.1 images.
