# Known Limitations

1. **Pre-existing R14 gap.** 42 legacy asset rows and 3 document rows point to missing `data/R14/...` files that were already absent before M1; no recoverable copies were found. All non-R14 legacy paths resolve.
2. **No authentic team logos/photos/team colors.** The current Catch & Stats code/public API exposes no such fields. M2.2, M3 and M4 use reserved abbreviation marks, recognizable short/full names and the approved series palettes. Licensed upload paths remain reserved.
3. **Player min-games is source-qualified.** The player-season layer exposes the min-5-GP `qualified_min_games` flag, not an arbitrary player games count. M4 derives games played from season total attempts divided by per-game attempts and labels that derivation; the min-5 flag is never used as a game count.
4. **Fourteen M4 ideas are blocked by missing datasets, not missing code.** Historical league pace/3PA, player career seasons, player game logs, historical player ages/peak seasons, historical center splits, and a usable assist-percentage field are not normalized. The Studio shows an explicit blocked state with required data instead of inventing a chart.
5. **Eight M4 ideas are partial.** They disclose source-CV scoring variation, derived games played, team-level improvers, or two-season-only history. They are not presented as full coverage.
6. **Recent Form live-data insufficiency is not reachable.** All 20 current teams have 16 completed games, so the editor cannot force a short recent-form window to fail with live data. The 3–10-game windows work; the insufficient-window state is covered by an automated synthetic M3 test.
7. **Local export dependency.** PNG export requires local Playwright/Chromium. Missing browser, filename conflicts or layout overflow produce an explicit error; no fake export is recorded. Idea export filenames are sanitized for Windows.
8. **Local single-user Studio.** No authentication, collaboration, remote deployment or background job queue is added in M3/M4.
9. **Pinned snapshot lineage.** M2.2 deliberately uses snapshot #1 and its fixtures. M3 and M4 projects freeze snapshot #3 (13 Dec 2026). The current global refresh only affects new projects.
10. **No season filter on deployed `player-game-stats`.** M3/M4 do not depend on it; the additive proposal is documentation only, with no backend change.
11. **Discovery is a transparent weighted heuristic.** It ranks real evidence by distinctiveness 30, reliability 20, novelty 20, timeliness 15 and visual clarity 15. It is not a trained recommender and its explanations are component scores, not causal claims.
12. **Custom M4 ideas inherit a canonical calculation.** Duplication changes the title/lineage and workspace history; it does not invent a new metric or create new data.
13. **No M5+ scope.** No carousel builder, content calendar automation, automatic publishing, AI caption service or external scheduling.
14. **No publishing, push, deployment, credential access, paid services or external backend changes.**
15. Public graphics omit internal snapshot/validation terminology by design; project and export metadata retain source, filters, sample, units and evidence signatures.
