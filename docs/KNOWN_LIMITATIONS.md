# Known Limitations

1. **Pre-existing R14 gap.** 42 legacy asset rows and 3 document rows point to missing `data/R14/...` files that were already absent before M1; no recoverable copies were found. All non-R14 legacy paths resolve.
2. **No authentic team logos/photos/team colors.** The current Catch & Stats code/public API exposes no such fields. M2.2 and M3 use reserved abbreviation marks, recognizable short/full names and the approved series palettes. Licensed upload paths remain reserved.
3. **Player min-games is source-qualified.** The player-season layer exposes the min-5-GP `qualified_min_games` flag, not an arbitrary player games count. Player templates offer that qualification, minutes and attempts; team templates offer arbitrary minimum completed games.
4. **Recent Form live-data insufficiency is not reachable.** All 20 current teams have 16 completed games, so the editor cannot force a short recent-form window to fail with live data. The 3–10-game windows work; the insufficient-window state is covered by an automated synthetic M3 test.
5. **Local export dependency.** PNG export requires local Playwright/Chromium. Missing browser or layout overflow produces an explicit error; no fake export is recorded.
6. **Local single-user Studio.** No authentication, collaboration, remote deployment or background job queue is added in M3.
7. **Pinned snapshot lineage.** M2.2 deliberately uses snapshot #1 and its fixtures. M3 projects freeze snapshot #3 (13 Dec 2026). The current global refresh only affects new projects.
8. **No season filter on deployed `player-game-stats`.** M3 does not depend on it; the additive proposal is documentation only, with no backend change.
9. **No M4+ scope.** No 90-idea registry, discovery engine, carousel builder, content calendar, automatic workflows or AI caption service.
10. **No publishing, push, deployment or external backend changes.**
11. Public graphics omit internal snapshot/validation terminology by design; project and export metadata retain source, filters, sample, units and evidence signatures.
