# Catch & Stats Studio - Implementation Progress

Last updated: 2026-12-14 (Europe/Athens)
Current milestone: **M7 - On-Demand Wednesday & Sunday Generation (Phase 13) - complete, awaiting review**
Current phase: **Generate Wednesday Content / Generate Sunday Preview workflows, 60/30 concept evaluation, repeat suppression, fixture verification and angle selection, editable Drafts with validation, progress/retry/cancellation and M6 ZIP integration**
Next action: **User review of M7. M8 has not started; do not begin M8 or later scope until review.**

## Completion summary

| Scope | Status | Acceptance |
|---|---|---:|
| M1 — Phases 0–2 | Complete | 14 / 14 |
| M2.2 — final visual polish | Approved by user | 12 / 12 |
| M3 — Phase 4A functional MVP | Complete and approved | 6 / 6 workflows + cross-cutting checks |
| M4 — Phases 4B–6 | Reviewed; gaps addressed in M4.1 | 90-row registry, chart engine, discovery, project integration |
| M4.1 - data integrity/mobile | Reviewed; M5 preserves its states | 80 available, 2 partial, 8 blocked, 0 absent calculators, 82/82 renders |
| M5 - Phases 7-9 | Frozen at `8cee874`; M5.1 fixes applied on top | Dashboard, Matchup Center, Full Post Creator, Carousel Builder, ordered exports |
| M5.1 - Editorial quality/storytelling | Complete, awaiting review | Generator-driven stories, clean copy, quiz hiding/explained reveal, Sunday order/angles, 6 isolated projects, 25 slides |
| M6 - Phases 10-12 | Complete, awaiting review | Copy studio/validation, Export Center with native/square/story ZIP packages, local workflow/Athens calendar, 5 validation projects, 12 packages / 45 slides |
| M7 - Phase 13 | Complete, awaiting review | On-demand Wednesday/Sunday generation, 60/30 concept evaluation, repeat suppression, fixture/angle workflows, 2 validation drafts, 6 packages / 30 slides |
| Full roadmap M1-M8 | 7 / 8 milestones | M7 complete awaiting review; M8 not started |


## M5 exact state

| Check | Count / result |
|---|---:|
| Registered canonical ideas preserved | **90** |
| Availability preserved | **80 available ? 2 partial ? 8 blocked ? 0 absent calculators** |
| Matchup weeks selectable | **18** Monday?Sunday windows, including empty weeks |
| Wednesday default carousel | **5 slides** (flexible; quiz pair adds a reveal) |
| Sunday default carousel | **cover + 2 slides per game + closing** |
| M5 gallery projects | **4** |
| Gallery slides / native PNGs / phone PNGs | **18 / 18 / 18** |
| Automated tests | **63 passed** (58 prior + 5 M5) |
| Django checks | 0 issues |
| Pending migrations | none |
| Frontend typecheck/build | pass |
| Browser routes at 390px | 8/8 with zero horizontal overflow |

## M5 changes

### Dashboard

- Real API status, active season, last successful sync, snapshot age, stale/offline notices.
- Next Monday?Sunday fixtures with date, round, records and honest Time TBC.
- Wednesday story/single-image actions, Sunday Matchup Center action.
- Four real discovery candidates with scores, favorites, recent projects and resume editing.

### Matchup Center

- Defaults to the upcoming Athens Monday?Sunday and offers 18 selectable weeks, including empty weeks.
- Deduplicated confirmed fixtures, double rounds, multiple games per team, Time TBC and an Unplaced panel for undated/incomplete games.
- Suggested three ranked with the exact agreed weights: standings strength 30%, style contrast 25%, form 20%, positional differences 15%, verified history 10%.
- Missing components are removed and weights renormalized; no rivalry metadata is invented.
- Manual selection/removal/up-down order; one or more games can become a Sunday carousel.
- Opponent analysis includes records, pace, points per possession, shooting, rebounding, ball control, positions, key players, last-five form, home/road splits, quarters and verified head-to-head.
- Open selected fixture as Team Matchup, Positional Matchup or Recent Form in the editor.

### Full Post Creator

- M5 editor now serves M3 workflows, M4 ready ideas and M4 partial ideas.
- Data controls rebuild real evidence; M4.1 share/CV blockers remain untouched.
- Headline, subtitle, captions, kicker/issue, annotation, footer, colors, typography, layout and branding controls.
- Live feed/phone preview, save, autosave, local recovery, undo/redo, duplicate and revisions.
- Explicit Update Project Data diff with Cancel and Confirm; manual copy is preserved and unsupported changes are warned.

### Carousel Builder

- Real multi-slide project creation from ideas and selected matchups.
- Cover, main/supporting charts, comparison, highlight, matchup, takeaway, quiz, separate reveal, closing question and custom slides.
- Wednesday default five-slide story plus single-image option.
- Sunday cover + two complementary slides per selected game + closing question (1 game = 4 slides; 2 games = 6).
- Thumbnails, add, duplicate, delete, drag reorder and accessible up/down reorder.
- Per-slide template/copy/data/design edits, global theme/typography, automatic numbering, lock/approve and regeneration of selected slides while keeping locked slides.
- Full sequence preview and ordered PNG export; every run writes a new native 1080?1350 PNG, phone 390?488 PNG and HTML.
- #84/#85 question slides store and render no answer; the separate reveal slide is the only place the answer appears.

## M5.1 exact state

| Check | Count / result |
|---|---:|
| M5.1 isolated projects | **6** (IDs 72-77) |
| M5.1 exported slides | **25** (25 native 1080x1350 + 25 phone 390x488) |
| Automated tests | **68 passed** (63 prior + 5 M5.1) |
| New M5.1 tests | `studio/tests/test_m51.py` - **5 passed** |
| Banned internal public copy / quiz leak checks | 0 leaks |
| Render / overlap failures | 0 |
| Browser desktop workflows | pass, 0 console errors |
| Browser 390px routes | 8/8 scrollWidth 390, 0 console errors |
| Django checks / pending migrations | 0 issues / none |
| Frontend typecheck / build | pass / pass |

M5.1 changes are documented in `docs/M5.1_REVIEW.md`:

- `analytics/services/m5_editorial.py` generates subject/filter/season-anchored Wednesday stories, shortened player/quiz stories, ordered Sunday fixture pairs with distinct supported positional angles and game-referencing closing questions.
- Public copy, captions, renderer fallbacks and quiz reveal copy are clean; pre-reveal quiz content has no identity; reveal explains the clues; no post-reveal filler.
- Selected idea filters now flow from the idea detail Build carousel action through the API config.
- New hierarchy at 1080x1350 and 390x488: larger cover cards, stats, bullets, takeaway cards, clue cards, reveal answer/explanation and positional chart labels; Wednesday orange / Sunday blue-turquoise palette retained; no oversized blanks or overlaps.
- Isolated shortcuts preserved: M5 baseline projects 23-26 and `M5_2026-12-14_gallery_v2` untouched; single-image regression project 75 passes.

## M5.1 gallery and artifacts

- Before/after gallery HTML: `data/exports/m5/M5.1_2026-12-14_gallery/gallery.html`
- Before/after gallery PNG: `data/exports/m5/M5.1_2026-12-14_gallery/gallery.png`
- Manifest with every native/phone path: `data/exports/m5/M5.1_2026-12-14_gallery/manifest.json`
- Local gallery URL: `http://127.0.0.1:8000/studio-exports/m5/M5.1_2026-12-14_gallery/gallery.html`
- Final isolated projects: 72 Wednesday Olympiacos (5), 73 Sunday Real Madrid/Bayern + Paris/Olympiacos (6), 74 ASVEL Quiz (3), 75 Single Regression (1), 76 Mike James Playmaking (4), 77 Sunday Alternate (6)
- Sequence directory: `data/exports/m5/2026-12-14/` (`m5_072` ... `m5_077`)
- Baseline M5 projects 23-26 and their `M5_2026-12-14_gallery_v2` exports remain untouched.

## M6 exact state

| Check | Count / result |
|---|---:|
| M6 isolated validation projects | **5** (IDs 94-98) |
| M6 validation export versions | **12** (projects 94-97 x native/square/story) |
| Exported validation slides | **45** (15 native 1080x1350 + 15 square 1080x1080 + 15 story 1080x1920) |
| ZIP integrity / contents / order / dimensions | **12 / 12** verified, 0 failures |
| Phone-width review previews | **15** native slides at 390 px wide |
| Copy validations on generated validation copy | **0 issues**; quiz answer leaks **0** |
| Automated tests | **77 passed** (68 prior + 9 M6) |
| New M6 tests | `studio/tests/test_m6.py` - **9 passed** |
| Browser desktop workflows | pass; 0 console errors |
| Browser 390px routes | 6/6 scrollWidth 390; 0 console errors |
| Django checks / pending migrations | 0 issues / none |
| Frontend typecheck / build | pass / pass |

M6 changes are documented in `docs/M6_REVIEW.md`:

- Phase 10 copy studio: deterministic offline templates for three evidence-backed headline alternatives, distinct short Instagram / longer Facebook captions, specific engagement question, relevant hashtags, per-slide/single alt text and source attribution; manual flags per field preserve hand edits and locked slides across save/reopen/regeneration; stale-copy detection and review suggestions; numeric/qualification/internal-phrase validation; quiz answers stripped before reveal (only reveal slide/alt may contain them); opt-in deterministic fallback and mock-only provider interface with zero external calls.
- Phase 11 Export Center: preview/export native 1080x1350, square 1080x1080 and story 1080x1920 with genuine CSS reflow for square/story; single PNG, ordered carousel PNGs and ZIP packages with captions, alt text, hashtags, engagement question, source attribution, `source_data.json`, `metadata.json` and optional `evidence.csv`; font/asset waits, clipping/overlap/empty/dimension/order/CRC verification; unique versions, progress/errors/safe retry/history/re-download; snapshot/revision binding; M3/M5 history and legacy M5 quick export remain.
- Phase 12 workflow/calendar: `/projects` search/filters/duplicate/reversible archive/project+export history; manual statuses Draft/In Review/Ready/Exported/Published/Archived; planned dates and Europe/Athens week/month calendar with Wednesday orange Stat Drop and Sunday blue/turquoise Matchup Watch slots; assign/move/unschedule; upcoming slots/recent topics; same-date duplicate assignment and 28-day same-idea/repeated-player/repeated-matchup/repeated-findings warnings with persistent dismissal; local manual only.
- Calendar/search performance: deferred frozen bundle loading, compact snapshot catalog/profile cache and lightweight list copy metadata (warm list ~0.07 s; week/month calendar ~0.06-0.40 s). Mobile `/exports` legacy row overflow fixed (all six 390 px routes measure 390).
- M6 migrations applied: `content.0006_project_archived_at_project_copy_data_and_more`, `exports.0003_exportversion`.

## M6 gallery and artifacts

- Gallery HTML: `data/exports/m6/M6_2026-12-14_gallery/gallery.html`
- Gallery PNG: `data/exports/m6/M6_2026-12-14_gallery/gallery.png` (1860x8374)
- Manifest with every export ZIP, slide, phone preview, copy and conflict path: `data/exports/m6/M6_2026-12-14_gallery/manifest.json`
- Local gallery URL: `http://127.0.0.1:8000/studio-exports/m6/M6_2026-12-14_gallery/gallery.html`
- Extracted sample ZIP: `data/exports/m6/M6_2026-12-14_gallery/extracted_zip_sample/quiz_native/`
- Phone previews: `data/exports/m6/M6_2026-12-14_gallery/phone_previews/` (15 PNGs)
- Browser screenshots + `browser_validation.json`: `data/exports/m6/M6_2026-12-14_gallery/screens/`
- Validation projects: **94** Wednesday Story (ready, 2026-12-16, manual Instagram caption note), **95** Sunday Multi-Game (in_review, 2026-12-20), **96** Quiz Reveal (draft, 2026-12-16), **97** Single Post (exported, 2026-12-18), **98** Wednesday Repeat (draft, 2027-01-06, conflict-calendar example).
- Sequences: `data/exports/m6/2026-12-14/m6_094_*` ... `m6_097_*` (12 packages, native/square/story; exact ZIP/slide paths in manifest). Data exports are local/gitignored; M5/M5.1 exports and galleries remain untouched.

## M7 exact state

| Check | Count / result |
|---|---:|
| M7 isolated validation projects | **2** (IDs **149** Wednesday Generated, **150** Sunday Generated; both Draft, unplanned) |
| M7 validation export versions | **6** (2 projects x native/square/story) |
| Exported validation slides | **30** (Wednesday 4x3 + Sunday 6x3) |
| M7 ZIPs verified (CRC/order/dimensions/metadata/public copy) | **6 / 6** |
| M7 phone-width review previews | **10** (390 px wide; review artifacts outside ZIPs) |
| Automated tests | **91 passed** (77 prior + 14 M7) |
| New M7 tests | `studio/tests/test_m7.py` - **14 passed** |
| Browser desktop workflows (fresh sessions) | passed; 0 console errors |
| Browser 390px routes | 6/6 scrollWidth 390; 0 console errors |
| Django checks / pending migrations | 0 issues / none |
| Frontend typecheck / build | pass / pass |

M7 changes are documented in `docs/M7_REVIEW.md`:

- Phase 13 Wednesday: visible `Generate Wednesday Content` on dashboard, Create Content, sidebar and `/generate/wednesday`; local validated-data status with Refresh validated data/reuse status, offline fallback, source date and stale warnings; evaluates all 60 Wednesday ideas, excludes 8 blocked ideas with reasons, labels 2 partial ideas, suppresses recent repeats from discovery activity and projects/calendar history, ranks up to five distinct explainable candidates with rendered previews/key figures/sample/filters/source/reason, lets the editor change candidate and choose coherent carousel or single image, generates an editable saved Draft with validation and hidden-until-reveal quiz behavior.
- Phase 13 Sunday: visible `Generate Sunday Preview` on dashboard, Create Content, Matchup Center and `/generate/sunday`; selected publication Sunday maps to the following Europe/Athens Monday-Sunday window with explicit dates, 18 selectable weeks including double rounds and empty weeks; verifies/dedupes upcoming fixtures and excludes played/ambiguous games with reasons; reuses M5 ranking for up to 3 suggestions with explanations; manual selection/removal/reordering/confirmation; evaluates all 30 Sunday concepts per selected matchup; chooses strongest supported primary angle plus complementary player/situational analysis when available; allows alternate angles; preserves fixture order and labels actual teams/dates/rounds/Time TBC; generates editable Draft carousel with specific cover, distinct stories and closing discussion question; handles empty, one-game, rescheduled/played and insufficient-evidence cases.
- Integration: on-demand `GenerationJob` model/migration `content.0007_generationjob` with progress/stage/errors/idempotency/retry/cancellation; duplicate-safe same-key behavior and in-flight cancellation cleanup; M5.1 editor/approved orange-blue themes; M6 deterministic captions/headline alternatives/hashtags/per-slide alt text/validation/export; validates claims/source/units/sample/stale/quiz leakage before Draft ready; keeps Draft status and planned dates manual; preserves edits/locks on regeneration; records IdeaActivity create for Wednesday selection.
- Acceptance fixes: Sunday cover short fixture marks (no overlap), M6 negative-number cleaning preserves minus signs, shared-surname player disambiguation (Kai Jones/Carlik Jones/Tyrique Jones), Sunday fixture-team scoping for player concepts #20/#31, default recommendations prefer non-quiz concepts while quiz #84 remains selectable/leak-safe, mobile `/create` panel heading wrap fix.

## M7 gallery and artifacts

- Gallery HTML: `data/exports/m7/M7_2026-12-14_gallery/gallery.html`
- Gallery PNG: `data/exports/m7/M7_2026-12-14_gallery/gallery.png` (1860x4957)
- Manifest (timings, candidate shortlist, Sunday ranking/angles, copy/validation, ZIP/slide/phone paths): `data/exports/m7/M7_2026-12-14_gallery/manifest.json`
- Local gallery URL: `http://127.0.0.1:8000/studio-exports/m7/M7_2026-12-14_gallery/gallery.html`
- Extracted sample ZIP: `data/exports/m7/M7_2026-12-14_gallery/extracted_zip_sample/sunday_native/` (15 files)
- Phone previews: `data/exports/m7/M7_2026-12-14_gallery/phone_previews/` (10 PNGs)
- Browser screenshots + `browser_validation.json`: `data/exports/m7/M7_2026-12-14_gallery/screens/` (13 PNGs + JSON)
- Validation projects: **149** M7 Validation · Wednesday Generated (Draft, 4 slides, selected idea #34 Carlik Jones, job #18), **150** M7 Validation · Sunday Generated (Draft, 6 slides, publication Sunday 2026-12-13 -> Mon 2026-12-14–Sun 2026-12-20, order [976 Paris vs Olympiacos, 968 ASVEL vs Dubai], job #19).
- Sequences: `data/exports/m6/2026-12-14/m6_149_*` and `m6_150_*` (6 packages: native/square/story; native exports include `evidence.csv`; exact ZIP/slide paths in manifest). Data exports are local/gitignored; M6 validation projects 94-98 and earlier exports remain untouched.
- Timings from manifest: Wednesday candidates 1.556s, Wednesday generation 0.582s, Sunday workbench 0.025s, Sunday angles 0.601s, Sunday generation 1.827s, exports 19.314s, gallery render 2.573s, total 27.316s. Browser observed candidate wizard load ~1.55s and Sunday workbench ~0.55s.

## M5 gallery and artifacts

- Gallery HTML: `data/exports/m5/M5_2026-12-14_gallery_v2/gallery.html`
- Gallery PNG: `data/exports/m5/M5_2026-12-14_gallery_v2/gallery.png`
- Manifest: `data/exports/m5/M5_2026-12-14_gallery_v2/manifest.json`
- Local gallery URL: `http://127.0.0.1:8000/studio-exports/m5/M5_2026-12-14_gallery_v2/gallery.html`
- Wednesday project: `http://127.0.0.1:8000/projects/23` (5 slides)
- Sunday project: `http://127.0.0.1:8000/projects/24` (6 slides)
- Quiz/reveal project: `http://127.0.0.1:8000/projects/25` (6 slides)
- Single-image project: `http://127.0.0.1:8000/projects/26` (1 slide)
- Sequence directory: `data/exports/m5/2026-12-14/`

## M4.1 exact state

| Check | Count |
|---|---:|
| Registered canonical ideas | **90** (60 Wednesday / 30 Sunday) |
| Available | **80** |
| Partial | **2** (#32, #57) |
| Blocked: missing source | **1** (#78) |
| Blocked: missing ingestion | **7** (#15, #16, #35, #51, #52, #55, #56) |
| Blocked: absent calculator | **0** |
| Computable | **82** |
| Rendered 1080x1350 | **82 / 82** |
| Layout/footer overflow | **0** |
| Families with an accessible design | **19 / 20** |
| Base primitives / distinct renderers / alternates | **17 / 19 / 3** |
| Automated tests | **58 passed** |

## M4.1 changes

### Share and CV integrity

- #16 and #35 are now blocked: missing ingestion. They no longer multiply per-game averages by derived games played and divide by the entire team season.
- Exact player participation and team points/assists in the games played are required; the source game logs exist but are not ingested in M4.1.
- The share calculators are unreachable for the share metric and cannot rank estimates.
- A missed-game regression test confirms the rows remain blocked with no chart data.
- #15 and #55 are blocked: missing ingestion. The source `cv` is an undocumented consistency coefficient, not verified scoring variation; `scoring_sd = score * cv` was removed.
- Player bundles record `source_cv_metric = "unverified_source_consistency"`. No source CV is presented as scoring SD/CV, and no missing stat is coerced to zero.
- #55's histogram renderer remains implemented, but no substitute histogram is shown.

### Historical ingestion and calculations

- `manage.py sync_history` performs bounded read-only ingestion of completed seasons.
- Imported: 2016-17 through 2025-26 (10 seasons), 176 team-seasons, 3,195 player-seasons.
- Source datasets: team-season list, team-game list, player-team-season list, player-team-season analytics.
- First run: 40 bounded requests (4 per season), page size 1000, 3 retries, 0.2s spacing, page limit; raw cache in gitignored `data/history/raw/`; repeat runs reuse cache unless `--refresh`.
- The active 2026-27 season is excluded from all historical aggregates. Dynamic season labels come from imported `Season` rows.
- New available calculations:
  - #10 A Decade of Pace
  - #30 The Three-Point Revolution
  - #40 Becoming a Playmaker
  - #58 From Bench to Star (minutes and scoring series)
  - #59 The Breakout Season
  - #72 Prime vs Prime (two peak-season profiles)
  - #73 Same Age, Different Eras
  - #74 The Making of a Superstar
  - #75 How the Game Changed (pace, PPP and three-point rate over ten completed seasons)
  - #76 Great Shooting Seasons
  - #77 Is Scoring Getting Easier?
  - #80 Dominant Seasons
- #32 is partial: uses the latest completed season 2025-26 because current-season `ast_pct` is zero in the source.
- #50, #57, #71 and #79 compare the latest two completed seasons (2024-25 vs 2025-26) with dynamic labels; #57 remains partial as a team-level implementation.

### Status taxonomy

- `blocked_missing_source` — the requested source field/split does not exist (#78).
- `blocked_missing_ingestion` — upstream data exists but is not safely ingested/cached (#15, #16, #35, #51, #52, #55, #56).
- `blocked_implementation_gap` — no calculator for available data. Count: **0**.
- API counts, library cards, filters and status pills expose source vs ingestion blockers separately.

### Mobile and visualization

- #48/#49 now use large paired cards with team marks, home/away identity, opponent, fixture date and round, 0/max labels and a shared points-per-possession scale. The developer-style note was removed.
- 390px phone renders inspected for #48/#49; no horizontal overflow and readable values/teams/date.
- #80 ranked bar reduced to 12 rows, record detail only for the top three, wider label column.
- #75 legend replaces colliding direct endpoint labels.
- #50 stacked shares and #71 record tables gain larger layouts for few rows.
- #72 now shows two peak-season profile cards; #58 shows minutes and scoring as two labelled series.
- #84/#85 hide the answer by default in preview. A `Reveal answer in this slide` control allows explicit reveal. A single PNG cannot show both question and answer; the two-slide reveal remains M5 work.
- Public reveal notes are "Answer hidden until revealed." / "Answer revealed."

### Visualization audit

`docs/M4.1_CHART_AUDIT.md` verifies all 20 registry families:

- 20 families implemented.
- 19 distinct renderer functions.
- 17 independent base primitives.
- 3 alternate treatments: rolling form lines -> line series; quadrant -> scatter; timeline -> line series.
- 19/20 families have an accessible design.
- Distribution histogram is implemented but #55 is blocked by the CV integrity finding; no substitute.
- No family is missing from the committed 20-family list. Literal heatmap/shot chart/waterfall/bump chart are not claimed or assigned.

## Current data and snapshots

- Active season: `2026-2027` (API id 6), resolved dynamically.
- Current validated snapshot: **#3**, 13 Dec 2026, status success.
- Current data: 20 team-season rows, 361 player-season rows (277 min-5-GP qualified), 380 games (160 completed / 220 upcoming), 760 team-game rows.
- Historical data: 10 completed seasons, 176 team-seasons, 3,195 player-seasons, cached locally.
- M2.2 snapshot #1 remains preserved.
- M3 and idea projects freeze snapshot #3.

## Final artifacts

### M4.1 matrix and gallery

- Matrix: `data/exports/m4/M4_2026-12-14_v12/matrix.json`
- CSV: `data/exports/m4/M4_2026-12-14_v12/matrix.csv`
- Summary: `data/exports/m4/M4_2026-12-14_v12/summary.json`
- Renders: `data/exports/m4/M4_2026-12-14_v12/renders/` (82 PNGs, 82 phone PNGs, 82 HTML)
- Gallery PNG: `data/exports/m4/M4_2026-12-14_v12/M4_gallery_2026-12-14.png`
- Gallery HTML: `data/exports/m4/M4_2026-12-14_v12/gallery.html`

Counts: **90 registered - 80 available - 2 partial - 8 blocked - 1 missing source - 7 missing ingestion - 0 absent calculators - 82/82 rendered - 0 failures - 19/20 families accessible.**

Earlier M4 render directories v1-v11 remain preserved.

### M3 exports retained

1. `data/exports/m3/2026-12-14/m3_002_pace_vs_ppp_095541.png`
2. `data/exports/m3/2026-12-14/m3_003_usage_vs_ts_095649.png`
3. `data/exports/m3/2026-12-14/m3_004_three_point_snipers_095550.png`
4. `data/exports/m3/2026-12-14/m3_005_team_matchup_095554.png`
5. `data/exports/m3/2026-12-14/m3_006_positional_matchup_095558.png`
6. `data/exports/m3/2026-12-14/m3_007_recent_form_095602.png`

M3 gallery: `data/exports/m3/2026-12-14/M3_gallery_2026-12-14.png` plus `gallery.html` and `gallery_manifest.json`.

## Validation state

- Canonical ideas: 90. No custom validation idea remains.
- Favorites and idea activities were cleared after browser testing so discovery starts unsuppressed.
- M4 validation project 9 remains: `M4 validation · Does Faster Mean More Efficient?`, with its earlier PNG and phone export.
- M3 projects 2-7 remain unchanged and editable.
- M5 baseline gallery projects 23-26 and M5.1 isolated projects 72-77 remain for review; M5.1 temp browser/validation projects and their exports were cleaned.
- M6 isolated validation projects 94-98 and their 12 export versions remain for review; temporary browser projects/copies and their exports were cleaned afterward (test export artifacts are cleanup-isolated).
- M7 isolated validation projects 149-150 and their 6 export versions remain for review; temporary browser projects 155-156 and their jobs/exports were cleaned; synthetic edge fixtures live only inside `test_m7.py`.
- `data/history/raw/` is local, gitignored cache.

## Test results

| Check | Result |
|---|---|
| `pytest -q` | **91 passed** |
| `test_m4.py` | **20 passed** |
| `test_m5.py` | **5 passed** |
| `test_m51.py` | **5 passed** |
| `test_m6.py` | **9 passed** |
| `test_m7.py` | **14 passed** |
| `manage.py export_m7_gallery` | 2 validation projects / 6 export versions / 30 slides / gallery + manifest |
| `manage.py export_m6_gallery` | 5 validation projects / 12 export versions / 45 slides / gallery + manifest |
| `manage.py export_m51_gallery` | 6 projects / 25 ordered slides / before-after gallery + manifest |
| `manage.py export_m5_gallery` | 4 projects / 18 ordered slides / gallery + manifest (baseline preserved) |
| `manage.py check` | 0 issues |
| `manage.py makemigrations --check --dry-run` | No changes detected |
| `manage.py verify_workspace` | Pass; only pre-existing R14 gaps |
| `manage.py build_m3_gallery` | 6/6 M3 exports |
| `npm.cmd run typecheck` | Pass |
| `npm.cmd run build` | Pass |
| `manage.py export_m4_matrix` | 90 - 80 - 2 - 8 - 0 - 82/82 - 0 failures |

Browser validation: M5 baseline dashboard/Matchup Center/editor flows; M5.1 dashboard (4 status cards, 2 action cards, 4 discoveries, 6 recent rows), Matchup Center (20 fixtures, 3 suggestions, Time TBC), duplicated Wednesday editor lock/edit/reorder/save/revisions/snapshot/preview/export workflow, quiz preview 3 dots with clean cover/question and explained reveal, single editor preview, 390px dashboard, Matchup Center, carousel, quiz, single, Create, Ideas and Discovery routes all scrollWidth 390 with zero horizontal overflow and no console errors. M6 browser validation: dashboard M6 panel; `/projects` search/filter/history/duplicate/archive/restore; project 94 plan bar/copy studio/manual caption/5 alt fields/3 export versions/preview 5; temp copy hand edit persistence + manual badge + unsupported `99.9` warning; temp square UI export 13 files verified + ZIP HTTP 200; project 97 single status/alt; project 96 quiz pre-reveal clean + reveal alt answer; `/exports` filters/re-download; calendar week 7 days / month 35 cells December 2026 / UI assign A+B 2027-02-10 / duplicate warning present + dismissed / unschedule; M3 project 2 and M5.1 project 72 smoke; all six M6 390px routes scrollWidth 390; 0 console errors. All 45 M6 validation slides/ZIPs checked, 15 phone previews and selected native/square/story PNGs plus gallery inspected; all 25 M5.1 native/phone PNGs and earlier gallery inspected previously. M7 browser validation (fresh desktop session per workflow): dashboard/create/Matchup Center visible Generate actions; Wednesday 5 distinct candidates with previews/key figures/sample/filters/source/reasons, stats 60 evaluated / 8 blocked / 2 partial / repeat suppression list, Refresh validated data mode `refreshed_local` snapshot #3 external calls 0, alternate candidate selected, progress observed -> Draft job #21 (5 slides, validation passed), caption edit save/reload persisted + manual badge, M6 native export UI ZIP 486532 bytes/13 files verified; Sunday default publication Sunday 2026-12-13 -> Mon 14–Sun 20 Dec, double round rounds 17+18, 20 verified/0 excluded, 18 weeks including empty, empty week 2027-02-14 state, remove/reorder/restore selection, 30 evaluated/30 supported per fixture, alternate angle 48->41 + preview refresh, job #22 Draft 6 slides preserving fixture order/date/round/Time TBC, copy 3 alternatives + distinct IG/FB + 6 alts + clean validation, M6 native export UI ZIP 613286 bytes/14 files verified; regression Matchup Center + M6 project 94; all six 390px routes (dashboard, create, both generate pages, projects 149/150) scrollWidth 390; 0 console errors. All 6 M7 ZIPs/30 slides verified; 10 M7 phone previews and selected native/square/story PNGs plus gallery (1860x4957) and screenshots inspected. Temp browser projects 155/156 cleaned.

## Known limitations

1. **Seven ingestion blockers**: #15, #16, #35, #51, #52, #55, #56. The upstream game-log data exists, but safe M4.1 ingestion is not enabled; no estimates are ranked as exact.
2. **One source blocker**: #78 historical center three-point/assist splits do not exist in the normalized source.
3. **Two partials**: #32 uses the latest completed season because current `ast_pct` is zero; #57 is team-level.
4. **Histogram family has no computable idea** after the CV correction; 19/20 families are accessible. The renderer is not missing.
5. **Three alternate chart treatments** are not independent primitives; if the original list required 20 independent primitives, that remains unmet and is reported.
6. **Quiz single-image limitation**: a single-image quiz is question-only; the answer is stripped. The carousel builder provides the required separate reveal slide.
7. **Chart axis/series labels remain evidence-bound.** Kicker/issue labels, headline, subtitle, annotations, footer, colors, typography and layout are editable; arbitrary axis relabeling is intentionally not exposed to protect units and scales.
8. **Tip times are absent** from the normalized source and shown as Time TBC. **No explicit postponement flag exists**; undated/incomplete games are listed as Unplaced rather than guessed.
9. **Verified rivalry/history is conditional.** It is available only for a verified current-season head-to-head; otherwise the 10% weight is redistributed and no rivalry is invented.
10. **Historical cache is local**: a fresh clone must run `sync_history`; without it, historical ideas block honestly.
11. **No M8 scope**: M7 generation is local on-demand Draft creation only; no auto-publishing, external scheduling, deployment, background queue, outbound publishing or real AI provider. M6 statuses and calendar stay local manual workflow.
12. **No external publishing, deployment, pushes, credential access, paid services or backend changes.**
13. **M5.1 phone PNGs are 390x488 downscales of the fixed 1080x1350 slide.** Primary text and team names are readable; dense chart micro-labels and footnotes remain smallest, so no separate responsive slide renderer is claimed. M6 adds genuine square/story CSS reflow and review-only native 390 px previews, not phone renders inside publishing ZIPs; M7 phone previews are review artifacts outside ZIPs. See `docs/M7_REVIEW.md` and `docs/M6_REVIEW.md` for full limitations lists.
14. **M7 validation data refresh is local re-validation.** `Refresh validated data` re-validates/reuses the local frozen snapshot with visible stale/offline warnings and `external_calls: 0`; it does not fetch an external API or mutate snapshots. Live public-data sync remains the explicit Data Manager action.
15. **M7 repeat suppression and angle recommendations are heuristic/evidence-bound.** Recent repeats use discovery activity plus planned/recent projects within the documented windows; Sunday defaults prefer non-quiz primary/complementary concepts, while blind quiz #84 remains selectable and leak-safe. Sunday player concepts #20/#31 are scoped to the two fixture teams (smaller sample, honest reliability scores).
16. **M7 generation jobs are synchronous behind the progress UI.** Cancellation is checked before project creation/completion and cleans partial drafts; retries reuse the same idempotency key. Synthetic edge cases (fewer than 5 candidates, played/ambiguous fixtures, one-game/empty weeks, rescheduling, offline/stale fallback, failure/retry/cancel) are isolated in `test_m7.py`, not mixed into public validation projects 149-150.

## Resume protocol

Read `docs/M7_REVIEW.md`, `docs/M6_REVIEW.md`, `docs/M5.1_REVIEW.md`, `docs/M5_REVIEW.md`, `docs/M4.1_REVIEW.md`, `docs/M4.1_CHART_AUDIT.md`, this file and the M3/M4 reviews. Run:

```powershell
.\.venv\Scripts\python.exe studio\manage.py check
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe studio\manage.py export_m7_gallery --reuse-exports
npm.cmd --prefix studio\frontend run typecheck
npm.cmd --prefix studio\frontend run build
```

Inspect `data/exports/m7/M7_2026-12-14_gallery/gallery.html`, `manifest.json`, `screens/browser_validation.json` and `screens/`, then open the local Studio `/generate/wednesday`, `/generate/sunday`, `/create`, `/projects/149`, `/projects/150` and `/studio-exports/m7/M7_2026-12-14_gallery/gallery.html`. M3/M4/M5/M5.1/M6 examples remain projects 2-7, 9, 23-26, 72-77 and 94-98. If historical data is missing, run `manage.py sync_history` (bounded, cached). Stop for M7 review; do not start M8 until reviewed.
