# Catch & Stats Studio — Implementation Progress

Last updated: 2026-12-13 21:00 EET
Base commit: `4a13b63`
Current milestone: **M2 complete — awaiting explicit visual approval**
Current phase: **Phase 3 visual prototype gate**
Next action: **User review of the six PNGs. Do not begin M3 or mass templates.**

## Completion summary

| Scope | Status | Acceptance criteria |
|---|---|---:|
| M1 — Phases 0–2 | Complete | 14 / 14 |
| M2 — Phase 3 prototype gate | Complete, awaiting approval | 10 / 10 |
| Current approved scope (M1–M2) | Complete | 24 / 24 |
| Full roadmap (M1–M8) | 2 / 8 milestones | 25% |

The full 90-idea library, full editor, carousel builder, captions, export history, calendar, discovery engine and automatic workflows are **not** implemented. They are M3+ work and must not be inferred from the M2 prototypes.

## M1 — completed

- [x] Existing SQLite database backed up and hash verified.
- [x] Backup SQLite integrity check: `ok`.
- [x] Legacy data counts preserved: 23 teams, 302 assets, 63 documents, 0 credentials.
- [x] Reversible archive created with SHA-256 manifest and restore procedure.
- [x] 10 archive entries / 6,746 files / 1,973,535,691 bytes verified.
- [x] Brand logo extracted to `data/assets/branding/`.
- [x] Legacy Puppeteer/sociald dependency relocated and load-tested.
- [x] 15 preserved rebuild scripts repointed to the archived promo bundle; 18 JS files syntax-checked; archived Puppeteer/FFmpeg resolvers load successfully.
- [x] Hardcoded active FFprobe path replaced with `shutil.which` fallback.
- [x] Isolated `.venv` created with pinned dependencies.
- [x] Django foundation created with `analytics`, `content`, `exports`.
- [x] Existing `library` app and migrations preserved.
- [x] `/legacy/` routes and old redirects implemented; `/assets/` preserved.
- [x] React/Vite/Tailwind Studio shell built and served locally.
- [x] `/asset-library/` route implemented.
- [x] Validated read-only API snapshot sync implemented.
- [x] Data Manager implemented with counts, API status, snapshot ledger, quality checks and sync.
- [x] Offline fallback: failed sync keeps the current validated snapshot.
- [x] Metric dictionary and API reference written.
- [x] Legacy regression tests and API/route tests written and passing.

## M2 — completed prototype gate

- [x] Dynamic active-season resolution; no hardcoded season id.
- [x] Validated snapshot: 20 teams, 361 player-season rows, 380 fixtures, 160 completed / 220 upcoming, 760 team-game rows.
- [x] Dynamic next Monday–Sunday Europe/Athens window: 2026-12-14 → 2026-12-20.
- [x] Double-round fixtures available (rounds 17–18).
- [x] Three distinct upcoming fixtures selected dynamically.
- [x] Six English PNGs exported at exactly 1080 × 1350.
- [x] Full-resolution and mobile-preview review completed.
- [x] Defects found and fixed: wrong team aggregate id, wrong positional fixture, overlapping labels, clipped line labels, footer overlap, mobile type scale.
- [x] QA: 17 pytest tests pass.
- [x] `manage.py check` passes.
- [x] `verify_workspace` returns `ok: true`.
- [x] Frontend `tsc --noEmit` and `vite build` pass.
- [x] HTTP smoke: `/`, `/asset-library/`, `/legacy/`, `/legacy/calendar/`, API health/dashboard, static JS/CSS, legacy asset, new branding asset all return 200.
- [x] All ten Studio navigation routes load with one page heading and zero console errors.
- [x] Data Manager sync button tested in Chromium: completes successfully and updates the dashboard.
- [x] No publishing, no production backend edits, no pushes, no credential exposure.

## Selected fixtures for M2

| Prototype role | Fixture | Date | Round |
|---|---|---|---|
| Team Matchup | Olympiacos Piraeus vs Partizan Mozzart Bet Belgrade | 18 Dec 2026 | 18 |
| Positional Matchup | Kosner Baskonia Vitoria-Gasteiz vs Paris Basketball | 18 Dec 2026 | 18 |
| Recent Form | LDLC ASVEL Villeurbanne vs Dubai Basketball | 17 Dec 2026 | 18 |

All three were selected from the dynamic next-week fixture set; nothing is hardcoded.

## M2 export files

1. `D:\projects\potential_projects\videos\data\exports\prototypes\M2_2026-12-13_v6\wednesday_01_pace_vs_ppp_differential.png`
2. `D:\projects\potential_projects\videos\data\exports\prototypes\M2_2026-12-13_v6\wednesday_02_usage_vs_true_shooting.png`
3. `D:\projects\potential_projects\videos\data\exports\prototypes\M2_2026-12-13_v6\wednesday_03_three_point_snipers.png`
4. `D:\projects\potential_projects\videos\data\exports\prototypes\M2_2026-12-13_v6\sunday_01_team_matchup.png`
5. `D:\projects\potential_projects\videos\data\exports\prototypes\M2_2026-12-13_v6\sunday_02_positional_matchup.png`
6. `D:\projects\potential_projects\videos\data\exports\prototypes\M2_2026-12-13_v6\sunday_03_recent_form.png`

Each export has a corresponding `html/` source and `mobile/` preview in the same directory. `metadata.json` records the snapshot, selected games, filters and validation results.

## Test results

| Check | Result |
|---|---|
| `python -m pytest -q` | 17 passed |
| `python manage.py check` | 0 issues |
| `python manage.py verify_workspace` | `ok: true` |
| `python manage.py export_prototypes` | 6/6 valid, 1080×1350, no DOM overflow |
| `npm run typecheck` | pass |
| `npm run build` | pass |
| Playwright dashboard/DM/Asset/Ideas/Matchup/Exports crawl | 0 console errors |
| Playwright all ten navigation routes | all load; 0 console errors |
| Data Manager sync button | success; dashboard updated |
| CSRF-protected sync POST | 200; new snapshot created |
| Legacy asset URL | 200 image/png |

## Known issues and limitations

1. **Pre-existing R14 asset gap.** 42 legacy `Asset` rows and 3 legacy `TextDoc` rows point to missing `data/R14/...` files. Those files were absent before M1 and were not in the archive; no recoverable copies were found. All non-R14 legacy paths resolve. This is documented, not hidden or fabricated.
2. **No authentic team logos, player photographs or team colors.** The current Catch & Stats codebase has no such fields or public endpoints. M2 uses branded team abbreviations and the series palette; the Asset Library documents upload paths for licensed assets.
3. **M2 outputs use snapshot id 1 (20:25 EET).** A later sync created snapshot id 2 with identical counts and zero quality issues. The PNGs remain reproducible from the stored snapshot metadata.
4. **`player-game-stats` still lacks a deployed season filter.** M2 does not depend on that endpoint. The additive backend proposal is documented in `docs/API_REFERENCE.md`; no production backend was modified.
5. **The 90-idea registry and full editor do not exist yet.** The six M2 prototypes are the approved vertical slice; M3+ must not be simulated.
6. **No one-click launcher yet.** M1/M2 run through the documented local commands; packaging is M8.

## Resume protocol

1. Read this file, `docs/API_REFERENCE.md`, `docs/METRIC_DICTIONARY.md`, `docs/M2_VISUAL_REVIEW.md`.
2. Check `git status` and the archive manifest.
3. Run `.\.venv\Scripts\python.exe studio\manage.py verify_workspace` and `pytest -q`.
4. Start the local server with `.\.venv\Scripts\python.exe studio\manage.py runserver 127.0.0.1:8000`.
5. Do not begin M3 until the user explicitly approves the six M2 PNGs.
