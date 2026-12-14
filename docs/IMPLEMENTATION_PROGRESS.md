# Catch & Stats Studio — Implementation Progress

Last updated: 2026-12-14 (Europe/Athens)
Current milestone: **M2.2 complete — awaiting explicit visual approval**
Current phase: **M2.2 final visual polish and statistical accuracy**
Next action: **User review of the six M2.2 PNGs and M2.1↔M2.2 gallery. Do not begin M3.**

## Completion summary

| Scope | Status | Acceptance criteria |
|---|---|---:|
| M1 — Phases 0–2 | Complete | 14 / 14 |
| M2 — v6 visual gate | Superseded; not approved | 10 / 10 |
| M2.1 — redesign/corrections | Superseded; not approved | 12 / 12 |
| M2.2 — final polish/accuracy | Complete, awaiting approval | 12 / 12 |
| Full roadmap M1–M8 | 2 / 8 milestones | 25% milestone count |

M3+ is not implemented: no 90-idea registry, full editor, carousel builder, caption AI, export package/history, calendar or automatic workflow.

## M1 — completed

- [x] SQLite backup verified; integrity `ok`; 23 teams, 302 assets, 63 documents, 0 credentials preserved.
- [x] Reversible archive verified: 10 entries, 6,746 files, 1,973,535,691 bytes.
- [x] Archive manifest/restore: `archive/2026-12-13/`.
- [x] Branding extracted; legacy sociald/Puppeteer relocated and load-tested.
- [x] 15 preserved legacy scripts repointed to archive bundle; 18 JS syntax checks pass.
- [x] Isolated `.venv`, pinned dependencies, Django/React foundation.
- [x] `/legacy/` and `/assets/` preserved; new `/asset-library/`.
- [x] Validated read-only snapshot sync, Data Manager, offline fallback.
- [x] API/metric documentation; legacy regression tests.

## M2.2 — completed corrections

- [x] Recent Form chart labels now show **actual G5 values**: Dubai **+28.1**, ASVEL **−37.8**.
- [x] Five-game averages displayed separately and clearly labeled: Dubai **+10.0**, ASVEL **−28.1** per 100.
- [x] Independent opponent schedules preserved for both teams, dates/opponents visible and in metadata.
- [x] Regression test validates rendered endpoint labels against underlying G5 values when they differ from averages.
- [x] Headlines shortened and made fan-facing:
  - “The Best Differentials Come at a Slower Pace”
  - “Nunn Leads High-Usage Scorers in True Shooting”
  - “Bonga Leads in Accuracy. Grigonis Brings the Volume.”
  - “Olympiacos vs Partizan: The Efficiency Gap”
  - “Baskonia's Forwards Take Center Stage”
  - “Dubai and ASVEL: A 38.1-Point Gap per 100”
- [x] Headline support/qualification checks recorded in metadata.
- [x] Sunday team names prominent: Olympiacos, Partizan, Baskonia, Paris, ASVEL, Dubai.
- [x] Fixture dates displayed in prominent bands: 18 Dec 2026 (R18), 18 Dec 2026 (R18), 17 Dec 2026 (R18).
- [x] Improved opponent separation with two-sided panels; retained blue/turquoise identity.
- [x] Removed public snapshot IDs, PPP/ORTG/DRTG-language, validation/technical explanations.
- [x] Source/date, period, qualifications, units and sample size retained.
- [x] Positional table uses comparable scale and disclosed team-possession denominator; no edge/predictive claim.
- [x] All six renders inspected at 1080×1350 and 390px; final v7 valid.

## Pinned data

- Pinned v6 snapshot id 1; current normalized snapshot id 3 is byte-equivalent across team-season, player-season, game and team-game payloads.
- Same fixtures:
  - MATCHUP 01: Olympiacos Piraeus vs Partizan Mozzart Bet Belgrade — 18 Dec 2026, R18.
  - MATCHUP 02: Kosner Baskonia Vitoria-Gasteiz vs Paris Basketball — 18 Dec 2026, R18.
  - MATCHUP 03: LDLC ASVEL Villeurbanne vs Dubai Basketball — 17 Dec 2026, R18.
- No game/date hardcoding; resolved from pinned metadata by date and teams.

## Final M2.2 files

1. `D:\projects\potential_projects\videos\data\exports\prototypes\M2.2_2026-12-14_v7\wednesday_01_pace_vs_ppp_differential.png`
2. `D:\projects\potential_projects\videos\data\exports\prototypes\M2.2_2026-12-14_v7\wednesday_02_usage_vs_true_shooting.png`
3. `D:\projects\potential_projects\videos\data\exports\prototypes\M2.2_2026-12-14_v7\wednesday_03_three_point_snipers.png`
4. `D:\projects\potential_projects\videos\data\exports\prototypes\M2.2_2026-12-14_v7\sunday_01_team_matchup.png`
5. `D:\projects\potential_projects\videos\data\exports\prototypes\M2.2_2026-12-14_v7\sunday_02_positional_matchup.png`
6. `D:\projects\potential_projects\videos\data\exports\prototypes\M2.2_2026-12-14_v7\sunday_03_recent_form.png`

Comparison gallery: `D:\projects\potential_projects\videos\data\exports\prototypes\M2.2_2026-12-14_v7\comparison_m21_vs_m22.png`
M2.2 contact sheet: `...M2.2_2026-12-14_v7\contact_sheet_m22.png`
M2.1 contact sheet: `...M2.2_2026-12-14_v7\contact_sheet_m21.png`
Metadata: `...M2.2_2026-12-14_v7\metadata.json`

Mobile previews and HTML sources are in the same directory (`mobile/`, `html/`).

## Test results

| Check | Result |
|---|---|
| `pytest -q` | **22 passed** |
| `manage.py check` | 0 issues |
| `manage.py export_prototypes_m22` | 6/6 valid, 1080×1350 |
| G5 label regression | pass (G5 ≠ averages case) |
| Public-copy forbidden terms | pass on visible text |
| `manage.py verify_workspace` | **`ok: true`**; six M2.2 prototypes at 1080?1350 |
| `npm run typecheck` / build | pass |
| Native + 390px review | all six inspected; final v7 clean |
| Footer/canvas overlap | none in final v7 |

## Known limitations

1. **Pre-existing R14 gap.** 42 legacy asset rows and 3 document rows point to missing `data/R14/...` files present before M1; no recoverable copies found. All non-R14 legacy paths resolve.
2. **No authentic team logos/photos/team colors.** Current system exposes none. M2.2 uses team abbreviation slots, prominent short names, full names and the series palettes; upload space is reserved.
3. **Pinned snapshot lineage.** M2.2 uses the v6/M2.1 snapshot and fixtures for direct comparison. Current data is byte-equivalent at last check.
4. **No M3+ functionality.** No idea library, full editor, carousel builder, captions, calendar, discovery engine or publishing.
5. **No publication, push, deployment or external backend change.**
6. Public graphics intentionally omit internal snapshot/validation terminology; those details remain in metadata.

## Resume protocol

Read this file, `docs/M2_VISUAL_REVIEW.md`, `docs/METRIC_DICTIONARY.md`, then run tests and `verify_workspace`. Do not start M3 until the user explicitly approves M2.2.
