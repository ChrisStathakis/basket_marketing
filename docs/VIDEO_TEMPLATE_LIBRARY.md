# Video Template Library (M9.6)

Status: **M9.6 implemented, validated and awaiting review; M9.7+ not started.**  
Date: 2026-12-21 (Europe/Athens); generated 2026-12-21 16:18 EET  
Baseline: reviewed M9.5 at local commit `a92798e`; approved M9.3 v2 at `04c8382`; reviewed M9.4 at `d748d4c`; M8 audit at `c3cbdc4`.  
Snapshot: **#5** (20 Dec 2026, 2026-2027) frozen validated bundle + locally cached completed-game player logs and historical seasons. Local only: zero external calls during M9.6 matrix/render/QA; no publishing, deployment, pushes, credential access, paid services, external backend edits, audio, automatic generation or render queue.

## 1. What this library is

The integrated Video Templates library (`/video/templates`, nav **Video Templates**) is connected to the canonical 90-idea Ideas Library (`/ideas`, `/ideas/<id>`). It exposes **20 reusable, evidence-driven, native-motion video templates** (T01-T20). Each template compiles frozen idea evidence into native animated SVG/DOM stages (no screenshot pans, no static images/video embeds, no filler or fabricated history), then creates an ordinary stage-driven `VideoComposition` (`template_key=T01..T20`) that is editable in the existing M9.4 timeline editor (copy, timing, transitions, style, locks, undo/redo, revisions, duplicate, preview) and exportable through the existing bounded M9.4 silent MP4 renderer.

- **Compatibility is compiler-confirmed:** candidate rules only nominate templates; the matrix runs the real template compiler at every listed duration. Chart-type/registry presence alone is never treated as tested video support.
- **Pinned compositions:** template videos are pinned to their creation snapshot/frozen evidence (`template_pinned`, HTTP 409 on refresh). Data refresh is disabled in the editor; copy, timing, style, locks, revisions, duplicate and export remain editable. A new video from the library uses newer validated data.
- **Quiz secrecy:** T12/T13/T14 compile hook + question/clue stage (no `answer_text`, guarded against answer leakage) + separate reveal stage + closing question.
- **Confirmed fixtures only:** T06/T07/T18 accept only fixtures whose frozen status is `confirmed upcoming`; T08 chooses three distinct confirmed upcoming fixtures for the next Athens week.
- **Observed history only:** T17 Animated Ranking Race reorders the same top-eight common team pool between the two most recent completed seasons using observed regular-season wins only (local history cache); no projected rankings.
- **Weekly discoveries:** T20 compiles three distinct available non-quiz ideas (compact native stages) of the same series with per-scene evidence and source lines.
- **#55 native histogram:** see section 4.

## 2. The 20 templates

| ID | Title | Series scope | Default | Selectable durations | Adaptation | Components | Scene order | Default idea |
|---|---|---|---|---|---|---|---|---|
| T01 | One Stat That Matters | both | 15s | 15s, 30s | idea_driven | count-up, text-reveal, stat-hero | hook -> stat_hero -> close | #3 |
| T02 | Top 5 Players | wednesday | 20s | 20s, 30s | idea_driven | bar-h, count-up, ranked-bars | hook -> top5_ranked_bars -> close | #13 |
| T03 | Top 10 Rankings | wednesday | 30s | 30s, 45s, 60s | idea_driven | bar-h, count-up, ranked-bars | hook -> ranks_1_5 -> ranks_6_10 -> close | #36 |
| T04 | Animated Scatter Analysis | both | 25s | 25s, 30s | idea_driven | dot-in, spotlight, tracker, ref-line, callout-cards | hook -> scatter -> close | #1 |
| T05 | Player vs Player | both | 25s | 25s, 30s | idea_driven | dot-in, spotlight, tracker, callout-cards | hook -> player_scatter_callouts -> close | #20 |
| T06 | Team vs Team | sunday | 30s | 30s, 45s, 60s | idea_driven_fixture | native-stage, fixture-context, callouts | hook -> data_stage(s) -> close | #48 |
| T07 | Game of the Week | sunday | 30s | 30s, 45s, 60s | idea_driven_fixture | fixture-header, native-stage, callouts | hook -> data_stage(s) -> close | #1 |
| T08 | Three Games to Watch | sunday | 60s | 60s | bundle_show | head-to-head, bar-h, count-up, positional-pairs, ref-line | hook -> game1_matchup -> game1_positions -> game2_matchup -> game2_positions -> game3_matchup -> game3_positions -> close | #1 |
| T09 | Recent Form | both | 25s | 25s, 30s | idea_driven | line-draw, dot-in, ref-line, last-five | hook -> form_stage(s) -> close | #53 |
| T10 | The Biggest Improvers | wednesday | 25s | 25s, 30s | idea_driven | line-draw, slope-dots, highlight-labels | hook -> slope_stage -> close | #57 |
| T11 | Team DNA | both | 30s | 30s, 45s, 60s | idea_driven | radar-poly, width-grow, profile-bars, small-multiple | hook -> dna_stage(s) -> close | #81 |
| T12 | Guess the Player | sunday | 20s | 20s, 30s | quiz_pair | quiz-cards, fade-up, answer-reveal | hook -> quiz_question -> separate_reveal -> close | #84 |
| T13 | Guess the Team | wednesday | 20s | 20s, 30s | quiz_pair | clue-list, fade-up, answer-reveal | hook -> quiz_clues -> separate_reveal -> close | #85 |
| T14 | Blind Comparison | sunday | 30s | 30s, 45s | quiz_pair | quiz-cards, fade-up, answer-reveal | hook -> blind_comparison -> separate_reveal -> close | #84 |
| T15 | Career Evolution | wednesday | 30s | 30s, 45s | idea_driven | line-draw, dot-in, ref-line, count-up | hook -> career_line -> career_markers -> close | #40 |
| T16 | EuroLeague Evolution | wednesday | 45s | 45s, 60s | idea_driven | line-draw, band-header, dot-in, ref-line | hook -> history_stage(s) -> history_findings -> close | #10 |
| T17 | Animated Ranking Race | wednesday | 30s | 30s, 45s | bundle_show_observed_history | ranked-reorder, bar-h, count-up, reorder | hook -> observed_ranking_race -> who_moved -> close | #80 |
| T18 | Positional Matchup | sunday | 30s | 30s, 45s, 60s | idea_driven_fixture | width-grow, paired-bars, count-up, callouts | hook -> positional_stage(s) -> close | #48 |
| T19 | Statistical Outliers | both | 20s | 20s, 30s | idea_driven | dot-in, spotlight, tracker, callout-cards | hook -> scatter_outliers -> close | #1 |
| T20 | Weekly Statistical Discoveries | both | 45s | 45s, 60s | bundle_show_idea_pool | native-stages, count-up, line-draw, dot-in | hook -> discovery_1 -> discovery_2 -> discovery_3 -> close | #1 |

### 2.1 Hooks, closing questions, evidence requirements and descriptions

- **T01 One Stat That Matters** (15s default; 15s, 30s). A single evidence stat hero with context and supporting real findings. Works as the universal one-number format for any available idea.  
  Hook: Idea headline and deck as a fast opening hook.  
  Closing question: Which number changes how you see the next game?  
  Evidence requirements: Any available canonical idea with a numeric finding/headline derived from the frozen bundle.
- **T02 Top 5 Players** (20s default; 20s, 30s). Five-player leaderboard with animated horizontal bars, exact values and a compact reading hold.  
  Hook: Leaderboard headline and sample context.  
  Closing question: Who is your most trusted pick from this top five?  
  Evidence requirements: Available player ranked_bar idea with at least five qualifying rows.
- **T03 Top 10 Rankings** (30s default; 30s, 45s, 60s). Ten-row ranking split across two readable five-row scenes so values stay legible on mobile.  
  Hook: Ranking headline and filter/sample context.  
  Closing question: Which rank surprises you most?  
  Evidence requirements: Available ranked_bar idea with at least ten qualifying rows.
- **T04 Animated Scatter Analysis** (25s default; 25s, 30s). Observed points reveal at their real coordinates with highlight tracker and up to three evidence callouts.  
  Hook: Scatter question and frozen sample.  
  Closing question: Which side of the chart matters most for the next game?  
  Evidence requirements: Available scatter/quadrant idea with observed points and axis labels.
- **T05 Player vs Player** (25s default; 25s, 30s). Two highlighted player profiles compared inside the real player scatter, with their actual measured values.  
  Hook: Player comparison headline and fixture/sample context.  
  Closing question: Which player profile would you trust in a close game?  
  Evidence requirements: Available player scatter idea with at least two highlighted/labelled observations.
- **T06 Team vs Team** (30s default; 30s, 45s, 60s). A confirmed-fixture team comparison using the idea's native chart and the top verified upcoming matchup.  
  Hook: Matchup headline with confirmed fixture context.  
  Closing question: Which team edge holds up when the game slows down?  
  Evidence requirements: Available Sunday team idea and at least one confirmed upcoming fixture.
- **T07 Game of the Week** (30s default; 30s, 45s, 60s). The top-ranked confirmed upcoming fixture framed as Game of the Week with real team/player evidence.  
  Hook: Game of the Week headline with verified date, round and Time TBC.  
  Closing question: What decides the Game of the Week?  
  Evidence requirements: Available Sunday team idea and a confirmed upcoming fixture ranked for the next Athens week.
- **T08 Three Games to Watch** (60s default; 60s). Weekly preview of the three highest-ranked confirmed upcoming fixtures, each with native head-to-head and positional matchup scenes.  
  Hook: Three confirmed matchups with week range.  
  Closing question: Which of the three games decides your Sunday?  
  Evidence requirements: At least three confirmed upcoming fixtures in the next Athens week and available team/positional data.
- **T09 Recent Form** (25s default; 25s, 30s). Rolling game-order line chart, recent-vs-baseline comparison or game scoring form with observed game points only.  
  Hook: Recent-form question with sample window.  
  Closing question: Which recent trend is more sustainable?  
  Evidence requirements: Available rolling_lines idea, last-five player idea, or game-scoring line idea built from exact observed logs.
- **T10 The Biggest Improvers** (25s default; 25s, 30s). Before/after slope chart of observed season-over-season changes with highlighted movers.  
  Hook: Improvement question with compared seasons.  
  Closing question: Which jump is most sustainable?  
  Evidence requirements: Available slope idea comparing observed player or team seasons.
- **T11 Team DNA** (30s default; 30s, 45s, 60s). Radar, positional share, similarity, profile or small-multiple identity view of a team's statistical fingerprint.  
  Hook: Team DNA question with real team/season context.  
  Closing question: Which trait defines this team's identity most?  
  Evidence requirements: Available team radar/similarity/profile/stacked-share/category/small-multiple idea.
- **T12 Guess the Player** (20s default; 20s, 30s). Short blind player quiz: stat cards reveal without identities; answer appears only on the separate reveal scene.  
  Hook: Quiz framing with no player identities.  
  Closing question: Which stat gave the player away?  
  Evidence requirements: Available quiz_reveal player idea with separate left/right stat cards and answer.
- **T13 Guess the Team** (20s default; 20s, 30s). Clue-based team quiz; clues animate in, the team identity stays hidden until the separate reveal scene.  
  Hook: Three-clue quiz framing with no team identity.  
  Closing question: Which clue gave the team away?  
  Evidence requirements: Available clue_reveal team idea with clues and a hidden answer.
- **T14 Blind Comparison** (30s default; 30s, 45s). Longer blind player comparison: two stat cards without names, then a separate reveal and closing question.  
  Hook: Blind comparison framing with no identities.  
  Closing question: Which line of the stat sheet separates the two players?  
  Evidence requirements: Available quiz_reveal player idea with left/right stat cards and a hidden answer.
- **T15 Career Evolution** (30s default; 30s, 45s). Player career arc across observed completed seasons with labelled final value, reference line and markers.  
  Hook: Career question and season span.  
  Closing question: What does this arc tell us about what comes next?  
  Evidence requirements: Available player line_series idea across completed career seasons (assist %, minutes, TS% or scoring).
- **T16 EuroLeague Evolution** (45s default; 45s, 60s). League-level historical timeline or completed-season line chart with era band, references and real milestone findings.  
  Hook: League evolution question with historical range.  
  Closing question: What does the long-run trend tell us about today?  
  Evidence requirements: Available league timeline or completed-season line_series idea.
- **T17 Animated Ranking Race** (30s default; 30s, 45s). Observed time-series ranking race: the same top-eight team pool reorders between two completed seasons' actual regular-season wins.  
  Hook: Ranking-race question citing both completed seasons.  
  Closing question: Which mover is best placed to repeat it?  
  Evidence requirements: Two recent completed seasons with team wins for at least eight common teams in the local history cache.
- **T18 Positional Matchup** (30s default; 30s, 45s, 60s). Guard/forward/center or positional scoring-vs-allowance comparison for a confirmed upcoming fixture.  
  Hook: Positional matchup question with confirmed fixture.  
  Closing question: Which position group decides the matchup?  
  Evidence requirements: Available Sunday positional share/edge idea (guards, forwards, centers) and a confirmed upcoming fixture.
- **T19 Statistical Outliers** (20s default; 20s, 30s). Fast scatter/outlier spotlight with observed dots, highlight rings, tracker and callout cards.  
  Hook: Outlier question with frozen sample.  
  Closing question: Which outlier is signal rather than noise?  
  Evidence requirements: Available scatter or quadrant idea with observed points and highlighted observations.
- **T20 Weekly Statistical Discoveries** (45s default; 45s, 60s). Three distinct real evidence discoveries in one episode, each with its native animated stage and frozen source line.  
  Hook: Three findings framing from the frozen snapshot.  
  Closing question: Which discovery changes your read of the week?  
  Evidence requirements: At least three available non-quiz ideas in the template's series whose native stages are compact enough to fit 45s; quiz ideas are excluded to keep secrecy.

### 2.2 Duration readability and exact frame allocation

Each scene has a computed minimum readable duration (headline length, tiles, card/list rows, animation pacing) and a weight. The existing M9.5 frame allocator distributes exactly `duration_seconds * 30` frames across scenes within the 2-20s per-scene limits. If the minimum readable total exceeds the chosen duration, compilation fails with HTTP 422 `duration_conflict` naming the required seconds, scene count and fitting options; no scene is silently omitted or truncated. Durations are template-specific (15/20/25/30/45/60s options) and do not change the M9.5 15/30/45/60 presets or styles. Example: T06 idea #46 needs 9 scenes / at least 48.9s, so 30s returns an explicit conflict and 60s succeeds (verified in browser QA).

### 2.3 Copy, themes and editor rules

- English copy only; M9.4/M9.5 copy limits (kicker 48, headline 92, subhead 190, takeaway 210, question 170, footer source 140, footer meta 170) are validated without silent truncation; long headlines wrap into the subtitle only when both fit; sample/unit metadata that cannot fit is left out with a note while footer attribution stays.
- Wednesday orange theme / Sunday blue theme follow the idea's canonical series (or Sunday for Sunday-only templates); theme tokens resolve to `var(--m9-*)` in all animated SVG.
- No betting, odds, stakes or ORTG-vs-DRTG scatter is ever produced (asserted in tests and post-QA).
- All charts derive from frozen validated evidence (scatter points/x/y domains/ticks, ranked values, slope rows, line series, radar profiles, tables, quiz clues/answer, positional shares, fixture context, observed wins).
- Template compositions store `editor_settings.controls={}` and template controls as read-only provenance; the Data tab shows pinned evidence and creation controls; adding/duplicating/removing scenes uses the M9.4 editor defaults.

## 3. Integrated UI and API

### 3.1 React UI

- **Route:** `/video/templates` (nav **Video Templates**, also linked from `/video`, Ideas Library cards and idea detail). Accepts `?idea=<id>` to connect the library to an Ideas Library idea.
- **Filters/search:** text search over template id/title/description/tags/components/adaptation; series theme; selectable duration; adaptation mode (idea-driven / quiz / bundle / fixture); tag; connected idea id. The UI requests the same filtered list from the API and shows only compatible templates when a connected idea is active, highlighting recommended templates.
- **Template cards:** real rendered poster (from the full production MP4) + ID/theme badge, title, default/selectable durations, description, tags, supported/recommended idea counts, Open template.
- **Detail panel:** compatible ideas dropdown (recommended starred, durations, blocked state), duration select, animation style select (Editorial Classic / Punchy Social / Cinematic Calm), optional confirmed-upcoming fixture select for T06/T07/T18, active idea info, links to Ideas Library and the rendered template sample MP4.
- **Live native preview:** auto-compiled through `POST /studio-api/v1/m9/templates/preview/` and rendered in a sandboxed iframe using the exact deterministic composition document and `m9-frame` runtime messages; play/pause, clock/frame counter, clickable scene list with settled-frame jumps, pinned evidence panel, warnings, copy limits and fit summary.
- **Blocked states:** duration/readability conflicts, incompatible ideas, insufficient fixtures/evidence, quiz leaks, blocked evidence and invalid durations show the exact structured error/code and disable Create until resolved.
- **Create editable video:** `POST /studio-api/v1/m9/templates/create/` creates an independent template composition and navigates to `/video/<id>`, with existing M9.4 editing/saving/revisions/locks/preview/export. A notice confirms template, idea, duration, scenes and exact frames.
- **Editor integration (`video.tsx`):** template provenance banner, pinned Refresh disabled, source box in the right panel, Data tab showing template/idea/snapshot/creation controls and pinned-refresh policy; existing M9.4/M9.5 editor behavior remains unchanged.

### 3.2 API endpoints (CSRF-protected POSTs; structured errors `{ok:false,error,code,details}`)

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/studio-api/v1/m9/templates/` | List/filter 20 templates (`q`, `series`, `duration`, `adaptation`, `tag`, `idea_id`); returns summary counts, idea context, matrix URLs |
| GET | `/studio-api/v1/m9/templates/<Txx>/` | Template detail + compatible ideas with durations/recommended/sample paths |
| GET | `/studio-api/v1/m9/templates/for-idea/<idea_id>/` | Supported/recommended templates for one canonical idea (precomputed matrix when present, live compile check fallback) |
| POST | `/studio-api/v1/m9/templates/preview/` | Compile a deterministic native preview document (no side effects); body `template_id`, `idea_id`, `duration_seconds`, `style`, optional `fixture_id` |
| POST | `/studio-api/v1/m9/templates/create/` | Create an editable pinned `VideoComposition` (template_key Txx, initial revision, provenance) and return `/video/<id>` |

Error codes: `invalid_template` (404), `unknown_idea` (404), `invalid_duration` / `invalid_style` / `invalid_fixture` / `unconfirmed_fixture` / `incompatible_idea` / `insufficient_evidence` / `insufficient_fixture_data` / `insufficient_history` / `duration_conflict` / `copy_too_long` / `blocked_evidence` / `quiz_leak` / `too_many_scenes` / `quiz_template_required` / `invalid_json` / `invalid_config` (400/422), `template_pinned` (409), `internal_error` (500).

## 4. #55 Night After Night: histogram reconciliation (M8 90/90 vs M9.5 exclusion)

- **M8 audit:** listed #55 as available from exact player game logs using scoring coefficient of variation.
- **M9.5 gap:** M9.5 did not implement a native histogram stage, and the M9.5 bundle snapshot had no imported `player_game_logs` rows (67 `PlayerGameLog` rows absent), so histogram was reported unsupported/upstream-blocked.
- **M9.6 local cache ingestion (zero network):** new `--cached-only` modes on `manage.py sync_game_logs` and `manage.py sync_history` import only existing local cache files without opening a network session. `sync_game_logs --cached-only` imported 160 of 170 cached completed games (3,829 `PlayerGameLog` rows, 361 analytics matched, 0 quality issues, 0 requests); 10 uncached API game ids (3333,3337,3338,3339,3340,3341,3342,3334,3335,3336) remain listed and are never invented. `sync_history --cached-only` re-imported the 10 locally cached completed seasons with 0 requests. Frozen bundles, snapshots, projects and prior exports were untouched.
- **Verified definition (`m4_ideas.calc_player_scoring_cv`):** population standard deviation of exact observed player game scores divided by the player's scoring average across completed games where the player participated (minutes > 0); requires >=5 completed game logs; min-minutes filter (default 12 MPG). The source `cv` field is **never** used and scoring CV is never inferred from season totals/averages or any unrelated field.
- **Current real evidence:** available=True, status=available; **238 qualified players across 8 bins**; headline: "Scoring Consistency: Nwora Leads at 0.23 CV". Findings: Median scoring CV: 0.59 across 238 players. | Most consistent: Nwora (14.2 Points per Game, SD 3.2, CV 0.23). | Most variable: Morgan (2.2 Points per Game, SD 3.1, CV 1.37).. Sample: 238 players · min 12 MPG · 2026–27 · completed games only; units: scoring coefficient of variation (game-score SD / mean).
- **Native animated histogram stage:** `m9_convert_charts.build_histogram` renders an animated SVG (`bar-v` height animation per bin, count-up labels, highlighted median bin, axis ticks/labels) using real bin counts/labels; it is registered in `m9_convert.SUPPORTED_CHART_TYPES` and `_chart_parts` converts histogram evidence into this stage. It is used by T20 for idea #55 (anchor discovery) and is now the default conversion path for single/carousel histogram posts; T01 for #55 uses the real median CV 0.59 stat hero.
- **Legacy snapshots missing logs:** with `player_game_logs={}` the frozen evidence returns `available=false`, status `blocked_missing_ingestion`, message containing the exact `sync_game_logs` remediation, no bins; conversion `_chart_parts` raises `insufficient_evidence` ("legacy bundles without logs"); template compile raises `blocked_evidence`. Verified by unit tests (`test_m9_convert.py`, `test_m9_video_templates.py`) and post-QA reconciliation (`ok=True`).
- **M9.5 coverage honesty:** `unsupported_chart_types` is now `[]`; 20 supported chart types; 90/90 registry ideas have a supported chart type, while true availability/compile compatibility is separately established by the M9.6 matrix (still never a blanket "all pairs rendered" claim).

## 5. 90-idea compatibility matrix and actual coverage

Files: `data/exports/m9/templates/M9_2026-12-21_library_v1/matrix/m9_6_idea_template_matrix.json` and `.csv` (generated 2026-12-21T14:53:14.241562+02:00; validated 2026-12-21T16:09:58.004201+02:00).

Per-row fields: `id`, `stable_id` (`idea:NN`), `title`, `series`, `metric`, `chart_type`, `chart_name`, `entity_type`, `calculation`, `actual_availability` (available/status/reason/snapshot/data date/season/player_game_logs flag), `blocker_reason`, `source_requirements` (registry required data, filters, actual evidence chart fields, histogram log requirement), `supported_templates`, `recommended_templates`, `templates` detail (per template: allowed durations, default, recommended flag, components, scene order, hook, closing question, adaptation), `template_errors` (failed candidate reasons/codes), `recommended_template_id`, `components`, `scene_order` (actual compiled scene list of the recommended preview), `hook` (actual compiled opening copy), `closing_question` (actual compiled closing copy), `evidence` (headline, subtitle, findings, sample, units, qualifications, warnings, source, chart type, chart data keys, signature, availability/status), `validation` (calculated/evidence available, compile dry-run templates, recommended preview compiled + duration, video_tested/tested template/durations/profile/status, media checks, layout, parity, evidence parity), `sample_paths` (video/poster/report/gallery URL/template/duration/profile), `alternate_samples`, `residual_limitations`; #55 also carries `histogram_reconciliation`.

| Count (kept separate) | Value | Definition |
|---|---|---|
| Registered canonical ideas | **90** | Rows in the canonical 90-idea registry. |
| Wednesday ideas | **60** | Wednesday (orange) canonical ideas. |
| Sunday ideas | **30** | Sunday (blue) canonical ideas. |
| Actually available in frozen bundle | **90** | Ideas available from the frozen validated bundle. |
| Compatible (available + compiler-confirmed template) | **90** | Available idea evidence plus at least one template compiler dry-run accepted the idea at a listed duration. |
| Compatible with a recommended template | **90** | Available ideas with at least one recommended template. |
| Actually rendered primary idea draft samples | **90** | Primary supported ideas with a playable draft QA MP4. |
| Actually rendered idea samples total (incl. alternate T12) | **91** | All draft QA MP4s including the alternate T12 sample for idea #84. |
| Validated primary ideas | **90** | Primary ideas whose sample passed all independent checks. |
| Validated idea samples total | **91** | All draft samples passing independent checks. |
| Full production template renders validated (of 20) | **20** | Templates with a validated 1080x1920 CFR30 full production render. |
| Blocked current ideas | **0** | Available ideas with no compiler-confirmed playable template. |
| Legacy missing-log histogram control | **1** | Synthetic legacy snapshot without logs explicitly blocks #55 (not a current-idea block). |
| Supported idea-template pairs | **373** | Idea-template pairs accepted by the real compiler at a listed duration. |
| Recommended idea-template pairs | **127** | Recommended idea-template pairs. |
| Templates with >=1 supported idea | **20** | Templates with at least one compiler-confirmed idea. |

### 5.1 Per-template coverage (compiler-confirmed, not every pair rendered as video)

| Template | Title | Supported ideas | Recommended ideas | Supported durations (ideas) | Idea draft samples | Full render |
|---|---|---|---|---|---|---|
| T01 | One Stat That Matters | 90 | 9 | 15s:90, 30s:90 | 8 (8 primary, 0 alt) | PASS |
| T02 | Top 5 Players | 11 | 11 | 20s:11, 30s:11 | 11 (11 primary, 0 alt) | PASS |
| T03 | Top 10 Rankings | 17 | 17 | 30s:17, 45s:17, 60s:17 | 5 (5 primary, 0 alt) | PASS |
| T04 | Animated Scatter Analysis | 26 | 26 | 25s:26, 30s:26 | 11 (11 primary, 0 alt) | PASS |
| T05 | Player vs Player | 14 | 14 | 25s:14, 30s:14 | 14 (14 primary, 0 alt) | PASS |
| T06 | Team vs Team | 27 | 10 | 30s:26, 45s:26, 60s:27 | 8 (8 primary, 0 alt) | PASS |
| T07 | Game of the Week | 27 | 10 | 30s:26, 45s:26, 60s:27 | 1 (1 primary, 0 alt) | PASS |
| T08 | Three Games to Watch | 30 | 0 | 60s:30 | 1 (1 primary, 0 alt) | PASS |
| T09 | Recent Form | 5 | 5 | 25s:5, 30s:5 | 5 (5 primary, 0 alt) | PASS |
| T10 | The Biggest Improvers | 2 | 2 | 25s:2, 30s:2 | 2 (2 primary, 0 alt) | PASS |
| T11 | Team DNA | 8 | 5 | 30s:7, 45s:7, 60s:8 | 5 (5 primary, 0 alt) | PASS |
| T12 | Guess the Player | 1 | 1 | 20s:1, 30s:1 | 1 (0 primary, 1 alt) | PASS |
| T13 | Guess the Team | 1 | 1 | 20s:1, 30s:1 | 1 (1 primary, 0 alt) | PASS |
| T14 | Blind Comparison | 1 | 1 | 30s:1, 45s:1 | 1 (1 primary, 0 alt) | PASS |
| T15 | Career Evolution | 4 | 4 | 30s:4, 45s:4 | 4 (4 primary, 0 alt) | PASS |
| T16 | EuroLeague Evolution | 5 | 5 | 45s:5, 60s:5 | 5 (5 primary, 0 alt) | PASS |
| T17 | Animated Ranking Race | 6 | 1 | 30s:6, 45s:6 | 1 (1 primary, 0 alt) | PASS |
| T18 | Positional Matchup | 5 | 5 | 30s:4, 45s:4, 60s:5 | 5 (5 primary, 0 alt) | PASS |
| T19 | Statistical Outliers | 26 | 0 | 20s:26, 30s:26 | 1 (1 primary, 0 alt) | PASS |
| T20 | Weekly Statistical Discoveries | 67 | 0 | 45s:67, 60s:67 | 1 (1 primary, 0 alt) | PASS |

Notes: T01 supports all 90 ideas as the universal one-stat format. T08 (Three Games to Watch, Sunday show-level 60s), T17 (Animated Ranking Race, observed-history show-level) and T20 (Weekly Statistical Discoveries, multi-idea show-level) are supported adaptations; per-idea recommended templates remain idea-driven. T12/T13/T14 need quiz/clue ideas (currently #84 and #85). Some templates/ideas only fit longer listed durations (e.g., 9-scene positional/team comparisons at 60s) as recorded per row.

### 5.2 Sample renders: two clearly separated profiles

| Profile | Spec | Quantity | Purpose |
|---|---|---|---|
| **Full production exports** | 1080x1920, CFR 30fps, H.264 High yuv420p, CRF 19, silent, faststart; M9.4 bounded renderer + export validation | **20 / 20** (one per template, default idea/duration) | Real production-quality sample per template, playable in the gallery, backed by editable sample compositions |
| **Bulk QA draft profile** | 540x960, CFR 24fps, H.264 High yuv420p, CRF 24, JPEG q84, silent, faststart; deterministic scaled 1080 layout (0.5x) with scaled preflight | **91** (90 primary ideas + 1 alternate T12 for #84) | Verify a real playable video for every supported idea and every template; **not production exports**; clearly labelled everywhere |

Draft totals: 59040 frames / 2460.0 s across 91 samples (draft render elapsed 2580.48s, render 2566.33s). Full production totals: 17550 frames / 585.0 s across 20 templates (render 1064.66s, elapsed 1138.28s).

## 6. Validation methodology and results

- **Independent media validation (post-QA):** every MP4 checked with ffprobe + full decoded frame count + ffmpeg full decode + faststart box order + sampled start/mid/end frames for nonblank/luma spread + visible frame distinctness + no black segments. Full: 1080x1920, CFR 30/1, H.264 High, yuv420p, 0 audio, exact frames = duration*30, duration within 1/30s. Draft: 540x960, CFR 24/1, same codec, exact frames = duration*24, duration within 1/24s.
- **Frame/evidence parity:** a deterministic still rendered in Chromium from the exact compiled composition doc is compared with the same frame index decoded from the encoded MP4 (RGB mean absolute difference + luma correlation); recompiled evidence is checked against the frozen bundle for headline/findings, scatter points, ranked values, slope rows, quiz secrecy/reveal, confirmed-upcoming fixtures, observed-history wins, weekly discovery pool and #55 histogram bins.
- **Layout / clipping / legibility:** the shared composition safe-zone check runs at settled frames of every scene (72/180/940/1600 safe box, zero essential nodes outside, zero scroll overflow, zero guides); renderer preflight and post-QA layout both require 0 issues; visible core font sizes are measured at full and draft scale.
- **Results:** full production templates 20/20 validated; draft samples 91/91 validated (primary ideas 90/90). Frame parity draft MAD 1.4730-2.4044, luma corr 0.99896-0.99970; full MAD 1.4251-1.8509, corr 0.99901-0.99970. Minimum measured visible font includes the 13px @1080 brand wordmark micro-label ('EuroLeague Basketball'); core copy headline/subhead minimums are much larger (full headline >= 82px; draft measured visual minimums 6.5-6.5px @540 including the micro-label) and core legibility checks pass with 0 failures.
- **Other checks:** all 91 drafts had 0 preflight layout issues before bulk rendering (precheck report); browser QA `ok={b_ok}`; installed Google Chrome playback `ok={c_ok}` ({ccounts.get('ok')}/{ccounts.get('total')} files + served gallery page); preservation audit `ok={pres['ok']}` (baseline {pres['baseline_files_checked']} files, {pres['baseline_compositions_checked']} compositions, {pres['baseline_renders_checked']} renders unchanged).
- Full machine-readable details: `reports/m9_6_validation_report.json` + `.md`, `reports/frame_parity_layout_report.json`, `reports/m9_6_browser_qa.json`, `reports/chrome_playback_report.json`, per-sample `reports/idea_samples/*.json`.

## 7. Commands

```powershell
cd studio
..\.venv\Scripts\python.exe manage.py sync_game_logs --cached-only
..\.venv\Scripts\python.exe manage.py sync_history --cached-only
..\.venv\Scripts\python.exe manage.py export_m9_6_templates --phase matrix
..\.venv\Scripts\python.exe manage.py export_m9_6_templates --phase plan
..\.venv\Scripts\python.exe manage.py export_m9_6_templates --phase create
..\.venv\Scripts\python.exe manage.py export_m9_6_templates --phase render-templates
..\.venv\Scripts\python.exe manage.py export_m9_6_templates --phase render-ideas
cd ..
.venv\Scripts\python.exe -m pytest -q
npm.cmd --prefix studio\frontend run typecheck
npm.cmd --prefix studio\frontend run build
```

The render command is bounded and sequential with JSON checkpoints under `reports/render_templates_checkpoint.json` and `reports/render_ideas_checkpoint.json`; re-running skips completed items whose files still exist and never overwrites prior outputs.

## 8. Limitations

- Compatibility is dry-run compiler acceptance at listed durations, not a video render of every idea x template pair (373 supported pairs; 20 full template videos + 91 draft idea videos).
- The 91 per-idea videos are deterministic 540x960 24fps **draft QA samples**, not production exports; only the 20 template defaults were full-rendered at 1080x1920 30fps. Other durations/styles/fixtures are live-previewable, editable and exportable on demand through the existing M9.4 renderer.
- Local single-user Studio only; no audio, automatic generation, queue, publishing, deployment, external calls, credential access or external backend edits. M9.7+ is intentionally not started.
- 160 of 170 current completed games have cached player logs; the 10 uncached game API ids are listed and never inferred. Legacy snapshots without logs explicitly block #55 histogram with remediation.
- Deterministic copy only; some metadata/units lines are omitted with a warning when they cannot fit the M9.4 copy/footer limits; readability minimums mean certain idea/template pairs require a longer listed duration (explicit `duration_conflict` otherwise).
- The gallery's gallery-page video seeking over the simple local static server depends on browser progressive download (files are small faststart MP4s); file:// wrappers were used for exhaustive seek-to-end playback checks, as in M9.5.

