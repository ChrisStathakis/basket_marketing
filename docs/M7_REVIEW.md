# M7 Review — On-Demand Wednesday & Sunday Generation (Phase 13)

Status: **M7 complete; awaiting review.**
Date: 2026-12-14 (Europe/Athens)
Baseline: M6 frozen at commit `2ebdb66`. M7 is a local commit on top; nothing pushed.
Scope: Phase 13 only — on-demand `Generate Wednesday Content` and `Generate Sunday Preview`, integrated with M5.1 editorial output, M6 deterministic copy/validation and Export Center.
Hard stop: **M8 has not started. No publishing, external scheduling, deployment, push, credential access, paid services, real AI provider calls or external backend changes were performed. Automatic means on-demand Draft generation initiated by the user; nothing is posted or scheduled on the user's behalf.**

## Result in one line

M7 adds two local generation workflows: Wednesday evaluates all **60** ideas, suppresses recent repeats, ranks up to five distinct explainable candidates and builds an editable Draft (carousel or single); Sunday maps a selected publication Sunday to the following Monday–Sunday Athens window, verifies fixtures, reuses M5 ranking and evaluates all **30** concepts per matchup so the editor can choose angles for a fixture-ordered editable Draft. **91 backend tests pass** (77 prior + 14 M7), **6 M7 validation export packages / 30 slides** were verified across native/square/story, and both full browser workflows pass with **0 console errors** and **6/6 mobile routes at 390 px**.

## Exact state

| Check | Count / result |
|---|---:|
| Backend tests | **91 passed** (77 prior + 14 M7) |
| New M7 test file | `studio/tests/test_m7.py` — **14 passed** |
| New migration | `content.0007_generationjob` (applied) |
| M7 validation projects | **2**: **149** M7 Validation · Wednesday Generated, **150** M7 Validation · Sunday Generated (both Draft, unplanned) |
| M7 validation export versions | **6** (2 projects × native/square/story) |
| M7 exported validation slides | **30** (Wednesday 4×3 = 12; Sunday 6×3 = 18) |
| M7 ZIP verification | **6 / 6** CRC, order, dimensions, metadata, public-copy validation verified |
| M7 phone-width review previews | **10** (4 Wednesday + 6 Sunday at 390 px wide) |
| Gallery PNG | `1860×4957` |
| Browser desktop workflows | passed (fresh sessions for Wednesday and Sunday); **0 console errors** |
| Browser 390 px routes | **6 / 6** `scrollWidth` 390; **0 console errors** |
| Django checks / pending migrations | 0 issues / none |
| Frontend typecheck / build | pass / pass |
| Blockers | **none** |

## 1. Wednesday Stat Drop workflow

Implementation: `studio/analytics/services/m7_generate.py`, `studio/analytics/m7_api.py`, private-generation API `/studio-api/v1/m7/`, UI `M7WednesdayPage` in `studio/frontend/src/m7.tsx`. Entry points: dashboard hero/action card, `/create`, sidebar and `/generate/wednesday`.

| Requirement | Result | Evidence |
|---|---|---|
| Visible `Generate Wednesday Content` action on dashboard and creation flow | Done. Visible on dashboard hero + Wednesday action card, `/create` M7 panel, sidebar and wizard header; manual M3/M4/M5 creation buttons remain. | Browser: dashboard visible true, create-flow links count 1+1, manual M5 panel present; `screens/dashboard_m7.png`, `screens/create_m7.png` |
| Refresh or reuse validated data; visible status, offline fallback, source date, warnings | Done. Default reuses the local validated snapshot (`reused_validated`); explicit `Refresh validated data` re-validates the local frozen snapshot (`refreshed_local`), transparently falls back to the previous validated snapshot on failure (`offline_fallback`), and never mutates existing data/snapshot. Status includes snapshot ID, source date, season, age, quality issues, last sync warning and `external_calls: 0`. | Browser refresh changed mode to `refreshed_local`, snapshot still #3, external calls 0, candidates still 5, snapshot age warning shown; `test_data_status_offline_fallback_stale_warning_and_no_snapshot_mutation` |
| Evaluate all 60 Wednesday ideas against the selected snapshot | Done. `wednesday_candidates` evaluates all 60 canonical Wednesday concepts; counts report `registered=60`, `evaluated=60`, strict available/partial/blocked separately. Open API returns all counts and details. | API/browser stats: 60/60 evaluated; test asserts 60 evaluated, 50 available-only, 2 partial, 8 blocked; `studio/analytics/services/m7_generate.py::wednesday_candidates` |
| Exclude blocked/insufficient evidence with accurate reasons | Done. Blocked ideas are excluded from candidates and returned in a `blocked` list with status and reason; previews of blocked ideas report unavailable honestly. | Browser `Inactive ideas kept blocked with reasons (8)` has >=8 rows; test asserts IDs 15,16,35,51,52,55,56,78 and reasons; idea #78 preview unavailable |
| Label partial data clearly | Done. Partial ideas are returned with `status: partial`, `partial_warning`, visible `Partial data` pill and warning in candidate card; counts show 2 partial total. | `Partial data ideas clearly labeled (2)` detail list; test asserts 2 partial rows with warnings; partial candidate UI warning |
| Suppress recent repeats using discovery and calendar history | Done. Suppression combines existing `IdeaActivity` history (dismiss ≤14d, create ≤7d, saved/favorite) with active projects/calendar history: same idea or primary headline subject planned within ±28 days of the target Wednesday, or recent unscheduled project updated within 14 days. Suppressed ideas are listed with project/date/activity reasons and cannot be generated from stale selections. | Browser: `Suppressed recent repeats (20)` detail list; test creates scheduled project within 4 weeks, far-future project (>4 weeks no suppression), discovery dismissal and verifies suppression + far-future inclusion; backend rejects suppressed selection |
| Rank using existing evidence-based scoring | Done. Reuses M4 discovery weights: distinctiveness 30%, reliability 20%, novelty 20%, timeliness 15%, visual clarity 15%; totals recompute exactly from components. | Tests recompute weighted total; browser candidate scores 96.7/95.5/93.1/92.2/91.6; gallery manifest has scores/weights/explanations |
| Up to five distinct, relevant, explainable candidates | Done. Returns at most 5; distinct primary subjects enforced; at most two per chart type in the first pass, then relaxed while keeping distinct subjects; honest fewer-than-five when fewer qualify. | Browser: 5 candidates with 5 distinct subjects (Kai Jones, Besiktas, Baskonia, Scottie Wilbekin, Jonas Valanciunas); synthetic test with 3 available rows returns exactly 3 (<5); 8 blocked excluded |
| Previews, key figures, sample, filters, source and reason for selection | Done. Each candidate has rendered evidence preview HTML (iframe), top key figures, sample text, public filter items, source attribution, component scores and a human-readable reason (rank, score, top driver, subject, partial note). | Browser candidate rows verified preview iframe, key figures, sample, filters, source, reason; test asserts all fields non-empty; gallery candidate shortlist includes them |
| Let user select/change candidate | Done. Candidate cards have `Choose this candidate`; selected candidate is highlighted and drives the Draft request; changing candidate updates the generated subject/story. | Browser changed from top candidate (`The Efficiency Gap`, Kai Jones) to alternate (`Center Stage`, Besiktas); generated Draft used the alternate; project #155 (temp, cleaned) subject different; test generates two different candidates |
| Choose single image or coherent carousel | Done. Wizard format toggle: coherent carousel or single image. Carousel uses M5.1 editorial story structure (cover question, main evidence, relevant supporting slides, quiz reveal only when quiz); single uses M5 single path. | Browser generated carousel; tests generate carousel + single for different subjects; single quiz test question-only |
| Generate editable saved Draft with clear question, main evidence, relevant slides; no unrelated/invented gaps | Done. Creates saved Project `status: draft`, unplanned, snapshot-bound; M5.1 editorial generator ensures one clear subject question, main chart, relevant context/takeaway or quiz/reveal; blocked/insufficient ideas never padded. Validation scans slides, source, units, sample, internal language, stale copy and numeric/qualification claims. | Browser job #21: Draft, 5 slides, validation passed, planned date empty; tests assert cover `?`, main evidence, source/units/sample, `effective_copy` validation; negative signed-claim bug fixed and covered |
| Keep quiz answers hidden until separate reveal | Done. Wednesday quiz #85 carousel produces cover/question/reveal only; pre-reveal slides/copy/alt contain no answer tokens; reveal alt may name answer; single quiz is question-only and stores no public answer. | `test_wednesday_quiz_hidden_until_reveal_and_single_quiz_safe`, `test_wednesday_single_quiz_is_question_only_and_safe`; M7 quiz validation `quiz_hidden: true` |

## 2. Sunday Matchup Watch workflow

Implementation: same M7 service/API module; UI `M7SundayPage`, route `/generate/sunday`; links from dashboard, `/create`, Matchup Center and sidebar.

| Requirement | Result | Evidence |
|---|---|---|
| Visible `Generate Sunday Preview` action | Done. Dashboard hero + Sunday action card, `/create` M7 panel, Matchup Center header (carries selected publication week) and sidebar. | Browser dashboard/create visibility true; Matchup Center `Generate Sunday Preview` link present; `screens/dashboard_m7.png`, `screens/create_m7.png` |
| Publication Sunday → following Monday–Sunday Athens window, explicit dates | Done. `publication_sunday` must be a Sunday in Europe/Athens; preview window is the next Monday–Sunday (`week_start = publication_sunday + 1 day`, `week_end = +7 days`), with explicit dates and weekday labels. Default publication Sunday for the current snapshot is Sunday 13 Dec 2026 → Mon 14 Dec–Sun 20 Dec 2026. | Browser workbench default 2026-12-13 → 2026-12-14/2026-12-20; test maps 2026-12-20 → 2026-12-21/27; non-Sunday rejected 400/422 |
| Selectable weeks and double rounds | Done. Publication options cover all Monday–Sunday windows including gaps as empty weeks and multi-round weeks marked `double round`; previous/next buttons and select control. | 18 publication options; default week rounds `17 + 18`, `DOUBLE ROUND`; browser `screens/sunday_workbench.png`; test checks empty and double-round options |
| Retrieve and verify upcoming fixtures; exclude played and ambiguous games | Done. Fixtures for the window are deduplicated and verified against team map, date, round, status `confirmed upcoming`, home/away ids/names and today's Athens date. Excluded fixtures are returned with explicit reasons (`played`, missing status, missing team/date/round, duplicate). | Synthetic test marks fixture 975 played, 976 missing home id, 977 ambiguous status, 978 missing round: all excluded with reasons and excluded from suggestions; real default week 20 verified/0 excluded |
| Missing times handled honestly | Done. All fixture briefs carry `Time TBC`; warnings/notes and slide cover/closing items show Time TBC. | Browser workbench/suggestions show Time TBC; generated slide data contains Time TBC; tests assert `time_label == "Time TBC"` |
| Reuse M5 ranking; suggest up to three with explanations | Done. Calls `m5_matchups.rank_week` for the selected week, filters to verified fixtures, re-ranks and returns top 3 suggestions with M5 score, component values/explanations and a `ranking_reason`; missing components are shown as excluded/renormalized, no rivalry invented. | Default suggestions Paris vs Olympiacos 82.0, Olympiacos vs Partizan 77.2, ASVEL vs Dubai 70.0; browser suggestions show reasons and ScoringBars; tests compare descending scores and verified-history behavior |
| Manual selection/removal/reordering and confirmation | Done. Suggested cards + all verified fixture list + ordered selection panel; up/down/remove and selection limit of 3; `Confirm selection & evaluate angles` uses confirmed order. | Browser initial order [Paris vs Olympiacos, Olympiacos vs Partizan, ASVEL vs Dubai] → remove second → move down → move up restore; confirmed order [Paris vs Olympiacos, ASVEL vs Dubai] |
| Evaluate all 30 Sunday concepts per selected matchup | Done. For every selected fixture, all 30 canonical Sunday concepts are evaluated with `game_id`/`week_start` forced to that fixture/week using M4 evidence and M4 discovery weights; response carries evaluated/supported/unavailable/suppressed counts and all 30 compact concept rows. Player scatter concepts #20/#31 on Sunday are scoped to the two fixture teams so the player story actually belongs to the selected game. | Browser 2 fixtures × `30 evaluated · 30 supported · 0 unavailable`, 30 rows each; API/test assert `evaluated_count == 30`, all rows present; synthetic unavailable evidence reasons tested; list/quiz rows included |
| Strongest supported angle + complementary player or situational analysis when available | Done. Recommended primary is highest-scoring supported non-suppressed non-quiz angle; complementary prefers a non-quiz player analysis when primary is team, or a situational/team analysis when primary is player, with a role label; quiz #84 remains evaluated and selectable but not chosen by default when a non-quiz option exists. If no complementary concept is supported, UI explicitly shows no unrelated slide will be filled. | Gallery: fixture 976 primary #48 guard matchup + complementary #31 player (Miller-McIntyre, Olympiacos); fixture 968 primary #68 Fortress or Illusion (ASVEL) + #20 player (Bacon, ASVEL); tests verify primary/complement type/role and non-equality |
| Allow changing angles | Done. Per-fixture primary and complementary selects expose all supported concepts; optional `None` complementary; changing angles refreshes previews and is saved into Draft config; invalid/unsupported/same primary+complementary rejected by backend. | Browser changed fixture 976 primary 48 → 41 (`Built Differently`) while keeping complementary 31; generated temp Draft config `{976:{41,31},968:{68,20}}`; tests reject unknown/same/unavailable angles |
| Preserve fixture order; label actual teams, dates, rounds | Done. Confirmed order preserved through angles and generation; cover/closing fixture cards and each slide headline/subtitle include actual teams, formatted date and Round; subtitle adds date/round where evidence lacks it; fixture marks are short codes to prevent overlap. | Consumer order on gallery #150 [976 Paris vs Olympiacos, 968 ASVEL vs Dubai] matches slides 1→6; browser `fixture_order_in_slides`, `labels_date_round` true; validation checks order/date/round labels; cover marks bug found in visual review and fixed (`PBB/OLY`, `ASV/DUB`) |
| Generate editable saved carousel Draft: specific cover, distinct stories, closing discussion question | Done. Builds one specific cover question naming fixtures/rounds, 1–2 distinct evidence slides per fixture (quiz pair when quiz concept chosen), and closing discussion question with fixture/angle recap; saved as `status: draft`, unplanned, snapshot-bound, M5.1 blue theme and M6 copy/validation. | Gallery #150: `Paris vs Olympiacos and ASVEL vs Dubai: Which Matchup Decides Sunday?`, 6 slides, closing `Paris vs Olympiacos or ASVEL vs Dubai: which matchup angle decides Sunday?`; test one-game draft cover/question/closing; browser 6 slides with 4 story slides |
| Handle empty schedules, one-game weeks, rescheduling, missing times, insufficient evidence honestly | Done. Empty week shows no-fixture state and disables generation; one-game week returns 1 fixture/suggestion and produces cover + primary + optional complementary + closing; expected fixture signature detects reschedule/date/round/team changes; played/ambiguous selections rejected; unavailable angles rejected with reason; insufficient/no supported concept fails honestly. | Browser empty week 2027-02-14 shows empty state/0 rows/no confirm; tests cover one-game week, reschedule mismatch failure, played fixture failure, synthetic one-game draft, angle unavailable/unknown rejection; default missing time TBC everywhere |

## 3. Integration, workflow safety and validation

Implementation: `GenerationJob` in `studio/content/models.py` + migration `content/0007_generationjob`; job endpoints `/studio-api/v1/m7/jobs/`, `/<id>/`, `/run/`, `/cancel/`, `/retry/`; M6 copy/validation changes in `m6_copy.py`, M5.1 player disambiguation in `m5_editorial.py`, M4 Sunday player scope in `m4_ideas.py`.

| Requirement | Result | Evidence |
|---|---|---|
| Use existing M5.1 editor, orange/blue themes | Done. Generated projects open in unchanged M5.1 carousel/single editor with Draft status; Wednesday orange, Sunday blue/turquoise palettes; existing manual creation flows preserved. | Browser opened generated drafts, saw M5 editor; regression smoke M6 project 94 and Matchup Center passed; `m7.tsx` only adds routes/links, doesn't replace editor |
| Use M6 deterministic English IG/FB captions, headline alternatives, hashtags, per-slide alt text, validation | Done. Every M7 draft runs M6 `generate_copy_for_project(overwrite_manual=True)` and validation; 3 distinct headline alternatives, short IG / longer FB captions, specific question, hashtags, alt per slide, source attribution. Player quiz variant added for Sunday concept #84. Negative signed claims now preserve minus sign instead of stripping it (bug fixed). | Browser copy checks: 3 alternatives, IG/FB distinct and longer FB, alt count == slide count, copy validation clean; gallery manifest copy blocks; tests assert all fields; `test_negative_signed_claims_preserve_minus_and_validate` |
| Validate claims, source, units, sample, stale data, quiz leakage before ready | Done. `validate_generated_project` checks Draft status/series/snapshot, M6 copy validation issues, fresh signature (no stale), source attribution, 3 headline alternatives, captions, alt per slide, cover question, closing question for Sunday, evidence availability, units, sample text, source label/date/snapshot, internal language on slides, fixture order/labels, and quiz answer leakage before reveal / single quiz public safety. Failed validation deletes the created project and marks the job failed. | All 14 M7 tests + 6 validation projects pass; browser jobs show “Validation passed”; test negative-signed bug was caught by validation and fixed; quiz tests check no hidden identity before reveal |
| Keep Draft status; review/publication decisions manual | Done. Created projects are always `status: draft` with `planned_date` null; no automatic In Review/Ready/Exported/Published/scheduled transitions; user manages status/date in M6 PlanBar. | Browser editor status `draft`, planned date empty; tests assert draft/unplanned; validation projects 149/150 are Draft and unscheduled |
| Show progress, failures, retries and cancellation | Done. Job model tracks status/stage/progress/error/result; UI job panel shows progress bar/stage, Cancel while running, failed error + `Retry safely (same idempotency key)`, cancelled state + retry, completed result. Backend retry resets failed/cancelled job; run claims only queued/failed and checks cancellation checkpoints. | Browser observed running 5% progress panel with Cancel for both workflows then completed; tests simulate builder failure → failed/progress/error → retry succeeds; queued cancellation and in-flight validation-checkpoint cancellation delete draft and create no project; API cancellation endpoint tested |
| Avoid duplicate projects from double-clicks or retries | Done. Unique `idempotency_key` on `GenerationJob`; same key+request returns existing job (including completed project); conflicting request on same key returns 409; UI disables generation while running; repeated run of completed job returns same project. | Test same key returns same job, different request 409, failed retry creates exactly one project, re-run/reuse returns same project and project count stays 1; browser job panel disables button while running |
| Preserve edits and locked slides on regeneration | Done. M5.1 regeneration retains locked slides and M6 copy manual flags/fields; tests save manual caption + lock slide, regenerate and reopen, verify lock/caption/manual flag preserved and unlocked slides refresh. | `test_generation_preserves_manual_edits_and_locked_slides_on_regeneration`; browser temp Wednesday draft caption edit + Save + reload persisted with Hand-edited badge (temp cleaned) |
| No regressions in manual workflows | Done. Existing `/create` M5/M3 panels, Matchup Center, M6 editor/project/calendar/export flows remain; M7 additive routes/modules; M4/M5.1/M6 tests all pass. | Full suite 91 passed; browser create-flow manual panel present, Matchup Center 3 suggestions + generate link, M6 project 94 editor loads |
| Keep inactive ideas blocked with accurate reasons | Done. Blocked ideas are never candidates/generatable; response lists all 8 blocked Wednesday IDs with reasons; preview of blocked idea returns unavailable with reason; M7 doesn't revive blocked M4.1 share/CV gaps. | Browser blocked detail list; candidate tests; preview #78 blocked; blocked selection rejects 422 |
| Do not silently change existing data on refresh | Done. Refresh only clears local bundle cache/re-validates local snapshot; never calls external API or updates snapshot/current data; fallback keeps previous snapshot with warning; existing project snapshots untouched. | Test verifies snapshot ID unchanged, offline fallback uses same bundle, stale warning shown; browser refresh mode `refreshed_local`, snapshot #3, external calls 0 |

## 4. Acceptance, edge tests and verification

### Automated

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q` | **91 passed** |
| `pytest studio/tests/test_m7.py -q` | **14 passed** |
| `studio/manage.py check` | System check: 0 issues |
| `studio/manage.py makemigrations --check --dry-run` | No changes detected |
| `npm.cmd run typecheck` (in `studio/frontend`) | Pass |
| `npm.cmd run build` (in `studio/frontend`) | Pass |
| `manage.py export_m7_gallery` | 2 validation projects, 6 export versions, 30 slides, gallery + manifest |

`test_m7.py` covers (synthetic edge fixtures use deep copies inside tests and never mutate public validation projects):

1. All 60 Wednesday ideas evaluated/counted; 8 blocked excluded with reasons; 2 partial labeled; 5 distinct candidates with previews/figures/sample/filters/source/reason; weighted score recomputation; blocked preview.
2. Calendar/discovery repeat suppression (planned within 4 weeks vs far future, dismissed activity, subject suppression), excluded candidates, and synthetic fewer-than-five (3 available rows → 3 returned).
3. Wednesday alternate selections with different subjects, carousel + single Drafts, API save/reopen, M6 copy/alt/validation/captions, IdeaActivity create, repeat rejection.
4. Wednesday quiz carousel hidden until reveal (pre-reveal slides/captions/JSON answer-free, reveal alt answer allowed).
5. Wednesday single quiz question-only/public safety.
6. Negative signed claims (-5.8) preserve sign and pass validation.
7. Edit/locked-slide preservation across save/reopen/regeneration.
8. Job progress/idempotency/conflict/double-run, simulated failure + retry same key, queued cancellation, in-flight cancellation cleanup.
9. Sunday publication Sunday mapping, explicit dates, double rounds, empty week, selectable weeks, played/ambiguous exclusion reasons, one-game week.
10. Sunday all 30 concepts per selected fixture, primary + complementary player/situational choice, invalid selection rejection, alternate angle generation preserving fixture order and config.
11. Sunday one-game carousel Draft, date/round/labels/Time TBC, M6 native ZIP export with evidence.csv, rescheduling mismatch failure, played fixture rejection.
12. Sunday blind player quiz angle #84 (30-concept evaluation, hidden identities before reveal, reveal answer, M6 player-quiz copy variant).
13. Offline refresh fallback, stale snapshot warning, external calls 0, no snapshot mutation.
14. M7 API endpoints (data-status, candidates, preview, workbench, angles, job lifecycle/idempotency, cancel) and CSRF protection on mutating POSTs.

### Browser validation (fresh sessions)

Saved in `data/exports/m7/M7_2026-12-14_gallery/screens/browser_validation.json`; 13 screenshots in the same `screens/` folder. Chromium headless: 1440×1000 desktop (fresh context per workflow) and 390×844 mobile. Temporary browser projects **155** and **156** and their exports/jobs were deleted after validation; public validation projects **149/150** and prior projects 94–98 remain.

| Workflow | Final observed result |
|---|---|
| Dashboard / Create / Sidebar | Dashboard visible `Generate Wednesday Content` + `Generate Sunday Preview`; create flow both M7 links + manual M5 panel; Matchup Center `Generate Sunday Preview` link; sidebar M7 entries |
| Wednesday wizard | 5 distinct candidates with preview iframes and all fields: #19 Kai Jones 96.7, #43 Besiktas 95.5, #44 Baskonia 93.1, #21 Scottie Wilbekin 92.2, #89 Jonas Valanciunas 91.6; stats 60/60 evaluated, 31 eligible, 8 blocked / 21 suppressed, details lists partial 2, blocked 8, suppressed 20; ~1.55 s load |
| Wednesday data refresh | Clicked `Refresh validated data` → mode `refreshed_local`, snapshot still #3, external calls 0, warning includes snapshot age 26.3h, 5 candidates still present |
| Wednesday alternate selection + generate | Changed from top candidate (`The Efficiency Gap`, Kai Jones) to `Center Stage` (Besiktas); generated temp Draft job #21: progress observed (running 5% + Cancel), completed Draft, 5 slides, validation passed, unplanned; ~0.58 s backend job |
| Wednesday editor/copy/save/reopen | Draft status, 3 headline alternatives, IG/FB 265/419 chars distinct, 5 alt texts non-empty, validation clean; caption edit saved and persisted after reload with Hand-edited badge |
| Wednesday M6 export UI | Native preview 5 cards; exported `m6_155_carousel_native_20261214_230841`: 5 slides, 1080×1350, 13 archive files; ZIP HTTP 200, 486,532 bytes, CRC OK, slide order 01..05, metadata snapshot #3, public copy validation OK, 5 alt lines |
| Sunday workbench | Default publication Sun 13 Dec 2026 → window Mon 2026-12-14 → Sun 2026-12-20, rounds 17+18 DOUBLE ROUND, 20 verified / 0 excluded, Time TBC shown; 18 week options including empty; 3 ranked suggestions with reasons; ~0.55 s load |
| Sunday empty week | Selected publication Sunday 2027-02-14 → empty state text, 0 fixture rows, confirmation/generation absent/disabled; no placeholder invented |
| Sunday selection | Initial 3 suggestions → removed second → [Paris vs Olympiacos, ASVEL vs Dubai] → moved first down → [ASVEL vs Dubai, Paris vs Olympiacos] → moved back to [Paris vs Olympiacos, ASVEL vs Dubai]; confirmation used this order |
| Sunday angles + alternate angle | 2 fixtures each `30 evaluated · 30 supported · 0 unavailable`, 30 concept rows + 2 concept cards + 2 preview iframes; changed fixture 976 primary 48 (`Can They Slow the Guards?`) → 41 (`Built Differently`) keeping complementary 31; previews refreshed; order preserved |
| Sunday generate/editor/export | Temp Draft job #22: progress observed, completed Draft 6 slides, validation passed + Time TBC warning, unplanned; slides order Paris vs Olympiacos stories → ASVEL vs Dubai stories; date/round labels present; chosen angles persisted {976:{41,31},968:{68,20}}; 3 headline alternatives, IG/FB 348/560 distinct, 6 alt texts, validation clean; native preview 6 cards; exported ZIP HTTP 200, 613,286 bytes, 14 archive files, order 01..06, metadata snapshot #3, public copy validation OK |
| Regression smoke | Matchup Center loads 3 suggestions + Generate Sunday Preview link; M6 project 94 editor still loads Olympiacos content |
| Mobile 390 px | `/`, `/create`, `/generate/wednesday`, `/generate/sunday`, `/projects/149`, `/projects/150` all `scrollWidth` 390 / `bodyScrollWidth` 390; 0 console errors; screenshots `mobile_create.png`, `mobile_generate_wednesday.png`, `mobile_generate_sunday.png` |
| Console errors | **0** desktop + mobile |

### Visual inspection and fixes

- Inspected `gallery.png` (`1860×4957`), all 10 M7 phone-width previews, selected native/square/story slides for both validation projects, and editor/candidate/angle/mobile screenshots.
- **Defects found and fixed during acceptance:**
  1. Sunday cover fixture marks used long team names and overlapped title text → switched to short `home_mark/away_mark` codes (e.g. `PBB/OLY`, `ASV/DUB`), shortened cover ANGLE summary, re-rendered/inspected.
  2. M6 alt-text cleaning stripped a leading minus sign (`-5.8` → `5.8`), causing unsupported numeric claim on idea #43 → `_clean_fact` no longer strips `-`; added regression test; validation now passes and signed values are preserved.
  3. Shared-surname player resolution (`Jones`) selected the wrong player (Tyrique Jones vs evidence Kai Jones/Carlik Jones) → M5.1 `main_subject` and M7 subject resolution now disambiguate by full name/evidence team abbreviation; generated cover/profile player matches the chart; added coverage via idea #28 inspection and negative/signed validation.
  4. Sunday player concepts #20/#31 were league-wide and could highlight players outside the selected fixture → scoped to the two fixture teams when evaluated on Sunday; gallery complements now feature Miller-McIntyre (Paris/Olympiacos) and Bacon (ASVEL/Dubai).
  5. Sunday default complementary picked blind quiz #84 (turning multi-game copy into quiz-only wording) → default recommendations prefer non-quiz concepts; quiz #84 remains fully evaluated/selectable and leak-safe (explicit Sunday quiz angle tested).
  6. Mobile `/create` panel heading caused 492 px horizontal overflow at 390 px → wrapped heading and normalized wrapping; all routes measure 390 px.

## 5. Exact artifacts, sample packages and URLs

### Validation projects (public examples)

| Project | Editor URL | Status · planned | Slides | Format | Sequence / ZIP under `data/exports/m6/2026-12-14/` |
|---:|---|---|---:|---|---|
| **149** M7 Validation · Wednesday Generated | `http://127.0.0.1:8000/projects/149` | Draft · unscheduled | 4 | native | `m6_149_carousel_native_20261214_230317.zip` (with `evidence.csv`) |
| 149 | | | 4 | square | `m6_149_carousel_square_20261214_230320.zip` |
| 149 | | | 4 | story | `m6_149_carousel_story_20261214_230323.zip` |
| **150** M7 Validation · Sunday Generated | `http://127.0.0.1:8000/projects/150` | Draft · unscheduled | 6 | native | `m6_150_carousel_native_20261214_230326.zip` (with `evidence.csv`) |
| 150 | | | 6 | square | `m6_150_carousel_square_20261214_230329.zip` |
| 150 | | | 6 | story | `m6_150_carousel_story_20261214_230332.zip` |

- Wednesday #149: selected idea **#34 Double Threats / Carlik Jones** (`Can Carlik Jones Keep Creating?`), 4 slides; validation clean; 3 alternatives, IG/FB 297/537 chars; generated job #18 in **0.582 s** (candidate evaluation 1.556 s).
- Sunday #150: publication Sunday **2026-12-13**, window **2026-12-14 → 2026-12-20** (rounds 17+18 double round), confirmed order **[976 Paris vs Olympiacos, 968 ASVEL vs Dubai]**; fixture 976 primary #48 `Can They Slow the Guards?` + complementary #31 `Floor Generals` (player); fixture 968 primary #68 `Fortress or Illusion?` + complementary #20 `High Usage, Few Mistakes` (player); 30/30 supported for both; 6 slides; validation clean; IG/FB 358/567 chars; workbench 0.025 s, angles 0.601 s, generation 1.827 s.

### Gallery, ZIPs and review paths

- Gallery HTML: `data/exports/m7/M7_2026-12-14_gallery/gallery.html`
- Gallery PNG: `data/exports/m7/M7_2026-12-14_gallery/gallery.png` (1860×4957)
- Manifest (timings, candidates, angles, validation, exports, phone previews): `data/exports/m7/M7_2026-12-14_gallery/manifest.json`
- Local gallery URL: `http://127.0.0.1:8000/studio-exports/m7/M7_2026-12-14_gallery/gallery.html`
- Local gallery PNG URL: `http://127.0.0.1:8000/studio-exports/m7/M7_2026-12-14_gallery/gallery.png`
- Example sample ZIP URL: `http://127.0.0.1:8000/studio-exports/m6/2026-12-14/m6_150_carousel_native_20261214_230326.zip`
- Example sample slide URL: `http://127.0.0.1:8000/studio-exports/m6/2026-12-14/m6_150_carousel_square_20261214_230329/slides/03.png`
- Phone previews: `data/exports/m7/M7_2026-12-14_gallery/phone_previews/` — 10 PNGs (4 Wednesday + 6 Sunday at 390 px wide), all inspected
- Extracted sample ZIP: `data/exports/m7/M7_2026-12-14_gallery/extracted_zip_sample/sunday_native/` — 15 files (6 slides + 6 public text files + source_data.json + evidence.csv + metadata.json)
- Browser screenshots + JSON: `data/exports/m7/M7_2026-12-14_gallery/screens/` — `dashboard_m7.png`, `create_m7.png`, `wednesday_candidates.png`, `wednesday_generated.png`, `wednesday_editor_export.png`, `sunday_workbench.png`, `sunday_empty_week.png`, `sunday_angles.png`, `sunday_generated.png`, `sunday_editor_export.png`, `mobile_create.png`, `mobile_generate_wednesday.png`, `mobile_generate_sunday.png`, `browser_validation.json`
- Validation export versions and formats: 6 M7 ZIPs verified (`native` 1080×1350, `square` 1080×1080, `story` 1080×1920; 30 slides total). M6 validation's 12 ZIPs / projects 94–98 remain intact.
- Gallery command timings (from manifest): `wednesday_candidates_seconds` 1.556, `wednesday_generation_seconds` 0.582, `sunday_workbench_seconds` 0.025, `sunday_angles_seconds` 0.601, `sunday_generation_seconds` 1.827, `exports_seconds` 19.314, `sample_extraction_seconds` 0.015, `gallery_render_seconds` 2.573, `total_seconds` 27.316.

## 6. Preserved work and compatibility

- M6 baseline `2ebdb66` remains the reference commit; M7 changes are committed locally on top and nothing was pushed.
- Existing M3 projects 2–7, M4 project 9, M5 projects 23–26, M5.1 projects 72–77, M6 validation projects 94–98, their frozen snapshots, manual copy edits, statuses and archived/calendar entries remain untouched; existing exports under `data/exports/m3`, `data/exports/m4`, `data/exports/m5`, `data/exports/m6` are preserved.
- M6 validation projects 94–98 still have statuses ready / in_review / draft / exported / draft, planned dates 2026-12-16 / 20 / 16 / 18 / 2027-01-06, 3/3/3/3/0 export versions; M7 did not modify them.
- M7 adds migration `content.0007_generationjob`; no pending migrations.
- Generated media, exports and gallery artifacts live under gitignored `data/exports/` on disk; source, tests, migration, frontend build and docs are committed locally.
- Temp browser projects 155/156 and their jobs/exports were cleaned; only public validation projects 149/150 remain. Synthetic edge cases run only inside isolated backend tests.
- No external publishing, external scheduling, deployment, push, credential/key access, paid service, real AI call or external backend edit. The local Studio server remains running at `http://127.0.0.1:8000` for review.

## 7. Limitations and honest coverage notes

1. **Local on-demand only.** Generation is user-initiated; no publishing, external scheduling, auto-posting or background queue. M7 jobs run synchronously behind a progress/polling UI; cancellation is checked at stages and best-effort before project creation — if a job has already completed, the saved Draft remains and the unique idempotency key prevents duplicate drafts.
2. **Data refresh is local re-validation.** `Refresh validated data` re-validates/re-reads the local frozen snapshot and shows stale-snapshot/offline warnings; it does not call an external stats API. Live public-data sync remains the explicit Data Manager action from earlier milestones; the M7 default offline-safe path always reuses the validated snapshot with `external_calls: 0`.
3. **Deterministic copy only.** M6 English captions/headlines/hashtags remain deterministic templates, not a language model; the optional provider boundary is offline/mock-only with no real AI provider wired. Public copy should still be reviewed before publishing.
4. **Repeat suppression is heuristic.** It combines discovery activity windows with project/calendar history (same idea or primary headline subject planned ±28 days; recent unscheduled within 14 days). It can hide an idea that was updated recently even if not scheduled; the suppressed list explains why, and date/subject keys come from frozen metadata. It is intentionally conservative for repeats, not an automatic truth claim.
5. **Sunday player concepts are fixture-scoped.** For Sunday evaluation, M4 player scatter concepts #20/#31 restrict the player pool to the two fixture teams, so reliability scores reflect the smaller fixture sample (and markings like "26 players") instead of the league pool; this makes the player story genuinely about the selected game.
6. **Quiz angles.** Blind Player Comparison #84 is evaluated per fixture and selectable as primary/complementary; default recommendations prefer non-quiz concepts. When selected, it renders a question + separate reveal and M6 copy switches to the player-quiz variant; pre-reveal identities are hidden and validated. Single-image quiz remains question-only.
7. **Phone previews are review artifacts.** The 10 phone PNGs are 390 px resizes of native M7 validation exports outside the publishing ZIPs; ZIP slides are full native/square/story dimensions. Gallery thumbnails/iframes are review UI, not export contents.
8. **Synthetic edge coverage is isolated.** Fewer-than-five candidates, played/ambiguous fixture exclusion, one-game week, rescheduling, offline/stale fallback, failure/retry/cancel and blocked/partial reasons are verified with synthetic copies in `test_m7.py`, separate from the public validation projects 149/150. All 30 Sunday concepts are currently supported for both gallery fixtures (30 supported / 0 unavailable); unavailable-concept handling is tested with rejected/invalid selections and the code path returns reasons honestly.
9. **M8 not started.** No later-milestone scope, deployment or external automation is claimed.

## 8. Verdict

All Phase 13 requirements are implemented and verified with no unresolved blockers: visible on-demand generation in dashboard/creation flows, validated-data status/refresh/fallback, full 60/30 concept evaluation, explainable ranking/previews/selection, repeat suppression, manual Sunday fixture ordering and angle changes, editable Draft generation with one clear context, hidden quiz reveal handling, validation, progress/failure/retry/cancellation/idempotency, edit/lock preservation, and M6 ZIP integration. **91 tests pass**, both browser workflows pass with 0 console errors and 6/6 390 px routes, and the 6 sample exports / 30 slides plus gallery/screenshots are on disk. **M7 is ready for review; M8 must not start until review.**
