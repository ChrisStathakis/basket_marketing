# Known Limitations

1. **Pre-existing R14 gap.** 42 legacy asset rows and 3 document rows point to missing `data/R14/...` files that were already absent before M1; no recoverable copies were found. All non-R14 legacy paths resolve.
2. **No authentic team logos/photos/team colors.** The current Catch & Stats code/public API exposes no such fields. The Studio uses reserved abbreviation marks, recognizable short/full names and the approved series palettes. Licensed upload paths remain reserved.
3. **Player min-games is source-qualified.** The player-season layer exposes the min-5-GP `qualified_min_games` flag, not an arbitrary player games count. M4 derives games played from season total attempts divided by per-game attempts and labels that derivation; the min-5 flag is never used as a game count. The derived value is not used as an exact in-games share.
4. **Seven M4.1 ideas are blocked by missing ingestion, not absent calculators:** #15, #16, #35, #51, #52, #55, #56. The public player game-log endpoint exists, but a bounded season-level or per-player ingestion path is not enabled in M4.1. The Studio does not estimate scoring SD, scoring CV, shares in games played, last-five form or game-by-game series from season aggregates.
5. **One M4.1 idea is blocked by a missing source field:** #78 The Modern Center. Historical team-season data contains center scoring points per possession but not center three-point or assist splits. No substitute metric is shown.
6. **Two M4.1 ideas are partial.** #32 Creators or Scorers? uses the latest completed season (2025-26) because the active season's `ast_pct` is zero in the source. #57 Biggest Improvers remains a team-level implementation, not a player-level table.
7. **The distribution histogram family has no computable idea.** The renderer exists, but #55 Night After Night is blocked because the source `cv` is not verified scoring variation. The audit reports 19/20 accessible families and does not relabel the source CV.
8. **Three of the 20 families are alternate treatments, not independent primitives.** Rolling form lines use line series, quadrant uses scatter and historical timeline uses line series. If the original list required 20 independent primitives, that requirement remains unmet and is reported.
9. **Quiz reveal is now a separate slide.** M5 carousel question slides store/render no answer; the following reveal slide is the only place it appears. A single-image quiz is question-only because one PNG cannot contain both.
10. **Historical ingestion is local and bounded.** Ten completed seasons are imported through `manage.py sync_history` (four requests per season, raw cache under `data/history/raw/`). A fresh clone must run the command; without it, historical ideas block honestly. The evidence path itself makes no external requests.
11. **The active 2026-27 partial season is excluded from historical aggregates.** This avoids look-ahead/partial bias. Historical comparisons use 2024-25 vs 2025-26, not the live partial season.
12. **Recent Form live-data insufficiency is not reachable.** All 20 current teams have 16 completed games; the insufficient-window state is covered by an automated synthetic M3 test.
13. **Local export dependency.** PNG export requires local Playwright/Chromium. Missing browser, filename conflicts or layout overflow produce an explicit error; no fake export is recorded. Idea export filenames are sanitized for Windows.
14. **Local single-user Studio.** No authentication, collaboration, remote deployment or background job queue is added in M3/M4.
15. **Pinned snapshot lineage.** M2.2 deliberately uses snapshot #1 and its fixtures. M3 and M4 projects freeze snapshot #3 (13 Dec 2026). The current global refresh only affects new projects.
16. **No season filter on deployed `player-game-stats`.** M3/M4 do not depend on it; the additive proposal is documentation only, with no backend change.
17. **Discovery is a transparent weighted heuristic.** It ranks real evidence by distinctiveness 30, reliability 20, novelty 20, timeliness 15 and visual clarity 15. It is not a trained recommender and its explanations are component scores, not causal claims.
18. **Custom M4 ideas inherit a canonical calculation.** Duplication changes the title/lineage and workspace history; it does not invent a new metric or create new data.
19. **M5 carousel is local.** No full export center, ZIP packaging, content calendar automation, automatic publishing, AI caption service or external scheduling. Those remain M6+ work.
20. **No publishing, push, deployment, credential access, paid services or external backend changes.**
21. Public graphics omit internal snapshot/validation terminology by design; project and export metadata retain source, filters, sample, units and evidence signatures.

## M5 limitations (added 2026-12-14)

22. **Tip times are absent.** The normalized source has no tip time; Matchup Center and slides show `Time TBC` rather than guessing.
23. **No explicit postponement flag.** Undated/incomplete games appear in the Matchup Center Unplaced panel and are never inserted into a week or ranked.
24. **Verified rivalry/history is conditional.** The 10% ranking component applies only when a verified current-season head-to-head row exists. Without it, the weight is redistributed and no rivalry label is created. In the default Round 17?18 window no such meeting exists; later weeks do.
25. **Chart axis labels are evidence-bound.** Editorial kicker/issue labels, headline, subtitle, annotations, footer, colors, typography and layout are editable; arbitrary axis relabelling is not exposed because it could change units or scale meaning.
26. **Carousel detail payloads are large locally.** Preview HTML for every slide is returned for real thumbnails; a large local carousel can be several MB of JSON. This is not optimized for remote delivery in M5.
27. **Gallery projects are local validation projects.** Projects 23?26 are isolated review projects; they can be removed without affecting the exported gallery.
28. **No publishing/deployment/credentials.** M5 remains a local single-user Studio.
