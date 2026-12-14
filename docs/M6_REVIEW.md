# M6 Review — Copy Studio, Export Center and Content Calendar

Status: **M6 complete; awaiting review.**
Date: 2026-12-14 (Europe/Athens)
Baseline: M5.1 frozen at commit `2c6dd69`. M6 is a local commit on top; nothing pushed.
Scope: Phases 10–12 — evidence-backed copy studio and validation, export center with responsive formats and validated ZIP packages, and a local Athens content calendar with reversible workflow.
Hard stop: **M7/M8 have not started. No publishing, external scheduling, deployment, push, credentials/keys, paid services, external backend edits or real AI provider calls were performed.**

## Result in one line

M6 adds deterministic public copy with hand-edit protection and claim validation, validated native/square/story export packages and ZIP history, and a manual Athens week/month content calendar with conflict warnings — **77 backend tests pass** (68 prior + 9 M6), **12 validation export versions / 45 slides** across three formats and **15 phone-width previews** were inspected, and all desktop/mobile browser checks pass with **0 console errors**.

## Exact state

| Check | Count / result |
|---|---:|
| Registered M4.1/M5 ideas preserved | **90** |
| Availability preserved | **80 available · 2 partial · 8 blocked · 0 absent calculators** |
| Backend tests | **77 passed** (68 prior + 9 M6) |
| M6 test file | `studio/tests/test_m6.py` — **9 passed** |
| New Django migrations | `content.0006_project_archived_at_project_copy_data_and_more`, `exports.0003_exportversion` (applied) |
| M6 isolated validation projects | **5** (IDs **94–98**) |
| M6 validation export versions | **12** (projects 94–97 × native/square/story) |
| Exported validation slides | **45** (native 15 ×1080×1350 · square 15 ×1080×1080 · story 15 ×1080×1920) |
| ZIP integrity / contents / order / dimensions | **12 / 12** verified; **0** failures |
| Phone-width review previews | **15** native slides at 390 px wide |
| Copy validation issues in generated validation copy | **0** |
| Quiz pre-reveal leaks in public copy / ZIP public files | **0** |
| Gallery PNG | `1860×8374` |
| Browser desktop workflows | passed; **0 console errors** |
| Browser 390 px routes | **6 / 6** `scrollWidth` 390; **0 console errors** |
| Django checks / pending migrations | 0 issues / none |
| Frontend typecheck / build | pass / pass |

## 1. Phase 10 — public copy studio and validation

Implementation: `studio/analytics/services/m6_copy.py`, `m6_ai.py`, `m6_api.py` (copy routes), UI `CopyStudioPanel` in `studio/frontend/src/m6.tsx`, integrated into single and carousel editors through `m5.tsx`.

| Requirement | Result | Evidence |
|---|---|---|
| 3 evidence-backed headline alternatives | Done. Deterministic headline alternatives use the cover/evidence headline, subject/fact angles, fixture pairs/edges or quiz-safe angles; exactly three distinct alternatives are stored. | `m6_copy._headline_alternatives`, projects 94–97 copy sections in gallery; `test_m6.py::test_copy_generation_alternatives_captions_hashtags_alt_text_and_clean_copy` |
| Distinct short Instagram / longer Facebook captions | Done. Instagram is a short hook + one fact + question + source + hashtags; Facebook adds subtitle, bullet facts, angles and expanded explanation; `facebook` is always distinct and longer. | `m6_copy.generate_deterministic`, validation manifest copy blocks; test above asserts `ig != fb` and `len(fb) > len(ig)` |
| Specific engagement question | Done. Question names the subject/fixture(s)/quiz clues and ends with `?`; stored in `copy_data.engagement_question` and exported as `engagement_question.txt`. | Projects 94–97 manifest copy; test above |
| Relevant hashtags | Done. Series/editorial tags plus subject teams/players or quiz tags; unrelated names from chart findings are not added. Sunday includes both selected fixtures' teams; Wednesday uses subject team/player; quiz never includes the answer. | Project 95 hashtags include `#RealMadrid #Bayern #Paris #Olympiacos`; project 94 includes `#Olympiacos`; test above |
| Per-slide alt text | Done. Carousel generates one alt key per slide ID; single uses `single`. Reveal alt explains the answer; pre-reveal alt is answer-free. | Project 96 has 3 alts with answer only in slide 03; browser check verified pre-reveal clean and reveal alt contains `LDLC ASVEL` |
| Source attribution | Done. Built from project/evidence source label, data date, season and completed-games/confirmed-fixtures policy; exported as `source_attribution.txt`. | Manifest copy blocks; test asserts `Source: Catch & Stats` |
| Deterministic offline templates | Done. Default provider is offline deterministic generation with no network client or keys; regenerated copy is stable from frozen evidence. | `m6_ai.OfflineWritingProvider`, `m6_copy.generate_deterministic` |
| Preserve hand edits and locks across saves, reopens and regeneration | Done. Manual flags are tracked per field (`instagram`, `facebook`, `engagement_question`, `hashtags`, `source_attribution`, per-slide `alt_texts`); regeneration skips manual fields unless overwrite is explicitly requested; locked slides survive regeneration; copy fields survive M5 save/autosave/revision restore/snapshot update. | `test_m6.py::test_copy_edit_persistence_locks_regeneration_and_quiz_leak_validation`, `test_stale_evidence_review_and_manual_copy_preserved`; browser Temp A edit persisted after reload with `Hand-edited` badge; project 94 manual Instagram caption preserved |
| Warn stale claims and review changes | Done. Copy signature tracks headline/subtitle/evidence/slide order; changed data/headline flags stale manual copy and blocks neither edits nor review; Copy studio shows stale review and field-level suggested changes via `review.changed_fields`. | `test_stale_evidence_review_and_manual_copy_preserved`; `m6_api._copy_payload`; UI stale box “Review stale changes / Apply suggested changes” |
| Numeric and qualification validation | Done. Public fields are checked against normalized numbers from frozen evidence (unsupported numbers flagged), qualification context (e.g. unqualified player sample) flags “leads all qualified players” claims, and internal/editor phrases are flagged. Public validation issues block M6 export; editable copy stays saved with warnings. | `test_copy_edit_persistence_locks_regeneration_and_quiz_leak_validation`, `test_copy_fields_restore_with_revisions_and_export_blocks_invalid_claims`; browser Temp A showed `99.9` unsupported-number warning; 94–97 validation OK |
| Clean public copy | Done. Generated copy is clean of filters/snapshot/editor phrases; banned internal phrase list is checked in validation; legacy projects with old captions are preserved as manual and flagged rather than silently rewritten. | `m6_copy.BANNED_PUBLIC_PHRASES`, tests; legacy projects 23–26 remain untouched |
| Quiz answer only on reveal slide/alt | Done. Pre-reveal captions, engagement question, hashtags, source and slide alt are stripped/validated against answer tokens; the reveal slide canvas/alt may name the answer; single-image quiz content remains question-only and answer-stripped. | Project 96; browser quiz copy check; `test_m6.py` copy/leak assertions |
| Optional opt-in provider interface with deterministic fallback; mock-only tests | Done. `WritingProvider` boundary supports `offline` deterministic and `mock`; mock requires explicit `opt_in` and local `M6_ALLOW_MOCK_PROVIDER=True`; unknown/disabled providers fall back to offline with `external_calls: 0`; no real provider or network client exists. | `test_m6.py::test_ai_provider_interface_is_opt_in_mock_only_and_offline_fallback` |

## 2. Phase 11 — Export Center and packages

Implementation: `studio/analytics/services/m6_exports.py`, `m6_render.py`, `m6_api.py` (export routes), UI `M6ExportPanel`/`M6ExportHistoryPanel` in `studio/frontend/src/m6.tsx`, Export Center route `/exports`.

| Requirement | Result | Evidence |
|---|---|---|
| Export Center with preview and history | Done. Editor Exports tab previews native/square/story and exports packages; `/exports` lists M6 history with filtering by project/series/format/status, first-slide preview, PNG links, ZIP re-download, single PNG link, project link and safe retry for failed versions. M3/M2.2 history panels remain below. | `M6ExportPanel`, `M6ExportHistoryPanel`; browser checks: editor preview 5 cards, history 3 versions; Export Center 13 cards including one temp browser export (12 validation versions remain) and story filter 4 cards; `M6ExportHistoryPanel` test assertions |
| Single PNG export | Done. Single projects export a one-slide package and expose direct PNG URL plus ZIP. | Project 97 native/square/story; `test_export_failure_safe_retry_and_single_project_export` |
| Ordered carousel PNGs | Done. Slides are rendered and written `slides/01.png…NN.png` in project order, verified contiguous and ordered in the ZIP; slide preview URLs list in order. | 12 ZIPs check; projects 94 (5), 95 (6), 96 (3), 97 (1); test package test |
| ZIP contents | Done. Every ZIP contains numbered `slides/NN.png`, `instagram_caption.txt`, `facebook_caption.txt`, `alt_texts.txt`, `hashtags.txt`, `engagement_question.txt`, `source_attribution.txt`, `source_data.json`, `metadata.json`; optional `evidence.csv` is included when requested (enabled for the three native validation exports). | 12 ZIPs verified; extracted sample has 12 files; tests check required set and optional CSV toggle |
| Public/internal separation | Done. Public text files contain only public copy/alt/hashtags/attribution; `source_data.json` contains frozen public evidence and source; `metadata.json` contains package/file hashes, snapshot/revision IDs, validation/manual flags and provider metadata; no data bundle, HTML render or local filesystem paths are included. | `m6_exports._package_files`, `_source_data`, `_build_metadata`; tests assert no `LDLC` in quiz public files/pre-reveal source data and no local paths/bundle |
| Native 1080×1350, square 1080×1080, story 1080×1920 genuine responsive reflow | Done. Native uses approved M5/M5.1 rendering unchanged. Square and story inject later layout CSS (`m6_render.SQUARE_CSS`/`STORY_CSS`) that resizes canvas and reflows padding, type scale, cover cards, stat cards, clue cards, chart tables, reveal blocks and footer; preview and export share the same renderer. | 45 validation slides all at exact dimensions; extracted sample and selected native/square/story PNGs inspected; tests check preview injection (`m6-format-square/story`) and dimensions |
| Font/asset wait; clipping/overlap/empty checks | Done. Playwright waits for `document.fonts.ready`, image completion and render settle, then evaluates font status `loaded`, image completion, canvas scroll bounds, footer overlap, text overflow/clipping and non-empty text before screenshot. Any failure marks the version failed and removes partial artifacts. | `m6_exports.M6_OVERFLOW_JS`, `_render_pngs`, `_package_files`; 45 slides passed checks; export failure test |
| Dimension, order and archive verification | Done. PNG dimensions and non-blank pixels are checked after screenshot and again at packaging; ZIP CRC (`testzip`), exact file list, safe paths, contiguous `slides/01..NN` order, metadata slide/format match and slide dimensions are verified before completion. | `_verify_zip`, `_package_files`; 12/12 ZIPs passed external verification |
| Unique versions, progress, errors, retry, history, re-download | Done. Each export creates a unique sequence ID (`m6_<project>_<kind>_<format>_<timestamp>` with `_vN` collision suffix), records progress/status/error, never overwrites earlier files; failed versions expose error and `Safe retry` creates a new version with `retry_of`; completed ZIPs are re-downloadable via API and static URL. | `test_export_failure_safe_retry_and_single_project_export`, package test; browser UI export + ZIP HTTP 200; 12 validation versions unique |
| Snapshot/revision binding | Done. Each export stores snapshot ID, latest source revision ID, project updated timestamp, format, CSV flag and retry-of in version metadata, copied into ZIP `metadata.json`; history serialization exposes snapshot/revision IDs. | Package test asserts snapshot ID and revision ID in metadata; Export Center UI shows snapshot/revision; project 94–97 bound to snapshot #3 |
| Preserve M5 outputs | Done. M5 quick export endpoints/panels remain available under “Legacy M5 quick PNG” and existing M5/M5.1 exports directories were not modified. | M3 project 2 and M5.1 project 72 browser smoke passed; validation projects 23–26 and 72–77 untouched |

### Exact validation projects and sample packages

All validation exports live under `data/exports/m6/2026-12-14/`; exact slide/phone/gallery paths are in `data/exports/m6/M6_2026-12-14_gallery/manifest.json`.

| Project | Editor URL | Status · planned (Athens) | Format | Sequence ID / ZIP under `data/exports/m6/2026-12-14/` |
|---:|---|---|---|---|
| 94 M6 Validation · Wednesday Story | `http://127.0.0.1:8000/projects/94` | ready · 2026-12-16 | native | `m6_094_carousel_native_20261214_205226.zip` (5 slides) |
| 94 | | | square | `m6_094_carousel_square_20261214_205230.zip` (5) |
| 94 | | | story | `m6_094_carousel_story_20261214_205233.zip` (5) |
| 95 M6 Validation · Sunday Multi-Game | `http://127.0.0.1:8000/projects/95` | in_review · 2026-12-20 | native | `m6_095_carousel_native_20261214_205237.zip` (6) |
| 95 | | | square | `m6_095_carousel_square_20261214_205241.zip` (6) |
| 95 | | | story | `m6_095_carousel_story_20261214_205246.zip` (6) |
| 96 M6 Validation · Quiz Reveal | `http://127.0.0.1:8000/projects/96` | draft · 2026-12-16 | native | `m6_096_carousel_native_20261214_205250.zip` (3, with `evidence.csv`) |
| 96 | | | square | `m6_096_carousel_square_20261214_205253.zip` (3) |
| 96 | | | story | `m6_096_carousel_story_20261214_205255.zip` (3) |
| 97 M6 Validation · Single Post | `http://127.0.0.1:8000/projects/97` | exported · 2026-12-18 | native | `m6_097_single_native_20261214_205258.zip` (1, with `evidence.csv`) |
| 97 | | | square | `m6_097_single_square_20261214_205300.zip` (1) |
| 97 | | | story | `m6_097_single_story_20261214_205302.zip` (1) |
| 98 M6 Validation · Wednesday Repeat | `http://127.0.0.1:8000/projects/98` | draft · 2027-01-06 | — | Conflict-calendar example (same idea 21 days after project 94; no export) |

Example exact local URLs (available while the local server runs):

- Gallery HTML: `http://127.0.0.1:8000/studio-exports/m6/M6_2026-12-14_gallery/gallery.html`
- Gallery PNG: `http://127.0.0.1:8000/studio-exports/m6/M6_2026-12-14_gallery/gallery.png`
- Sample native ZIP URL: `http://127.0.0.1:8000/studio-exports/m6/2026-12-14/m6_094_carousel_native_20261214_205226.zip`
- Sample slide URL: `http://127.0.0.1:8000/studio-exports/m6/2026-12-14/m6_096_carousel_story_20261214_205255/slides/03.png`
- Extracted sample directory: `data/exports/m6/M6_2026-12-14_gallery/extracted_zip_sample/quiz_native/`

### Visual review artifacts

- Gallery HTML: `data/exports/m6/M6_2026-12-14_gallery/gallery.html`
- Gallery PNG: `data/exports/m6/M6_2026-12-14_gallery/gallery.png` — inspected at 1860×8374; shows copy blocks, ZIP/slide links, all native/square/story thumbnails, phone previews and the calendar/conflict table.
- Manifest: `data/exports/m6/M6_2026-12-14_gallery/manifest.json`
- Phone previews: `data/exports/m6/M6_2026-12-14_gallery/phone_previews/{wednesday,sunday,quiz,single}/` — 15 PNGs at 390 px wide; all inspected.
- Browser screenshots and JSON: `data/exports/m6/M6_2026-12-14_gallery/screens/` — `dashboard_m6.png`, `projects_history.png`, `editor_copy_studio.png`, `editor_export_center.png`, `editor_export_result.png`, `exports_center.png`, `calendar_week.png`, `calendar_month.png`, `calendar_conflicts.png`, `mobile_projects.png`, `mobile_calendar.png`, `mobile_exports.png`, `mobile_wednesday_editor.png`, `browser_validation.json`.
- Archive-extraction sample: `extracted_zip_sample/quiz_native/` with 12 extracted files (including `evidence.csv`).
- Inspection: 45 exported PNGs checked programmatically for dimensions/fonts/assets/clipping/overlap; selected native/square/story PNGs and all 15 phone previews visually inspected. No rendering failures, clipping or empty slides.

## 3. Phase 12 — project workflow, calendar and history

Implementation: `studio/analytics/services/m6_calendar.py`, `m6_api.py` (`/studio-api/v1/m6/`), UI `M6ProjectsPage`/`M6CalendarPage`/`M6PlanBar` in `studio/frontend/src/m6.tsx`, routes `/projects`, `/calendar`, `/exports`, dashboard panel in `m5.tsx`.

| Requirement | Result | Evidence |
|---|---|---|
| Search/filter projects | Done. `/projects` searches names, headlines, subtitles, templates, idea titles, players, teams, matchups and stored findings; filters series, kind, status, archive state, scheduled/unscheduled, stale, date range; sorts updated/name/planned. Deferred bundle loading plus in-memory profile cache keeps the endpoint interactive. | `m6_calendar.list_projects`; browser: 24 active cards, search “Quiz” → 3 cards, status Ready → 1 card; tests search/team search/filters |
| Duplicate project | Done. Duplicate copies frozen bundle/design/copy, remaps slide IDs/pair IDs/alt keys, resets status draft and clears planned date/archive, leaves original untouched, records revision. | `m5_projects.duplicate_project`; browser duplicate Temp B; `test_project_search_filters_duplicate_status_archive_restore_and_calendar_assignment` |
| Reversible archive | Done. Archive stores previous status/timestamp, hides from active/search/conflicts/calendar, blocks scheduling until restored; restore returns prior status and planned date. | Browser archive → archived filter → restore; test asserts archived project absent from calendar and scheduling returns 422 |
| Project + export history | Done. Project History button/`/studio-api/v1/m6/projects/<id>/history/` returns revisions + export versions + latest-first timeline with export labels/ZIP URLs; editor revisions retain copy/status/schedule/archive events. Export Center has full version history. | Browser history panel 5 rows with export + ZIP + schedule date; tests project history events status/schedule/archive/export; project 96 timeline shows native/square/story exports |
| Planned date and manual statuses | Done. Manual statuses: Draft, In Review, Ready, Exported, Published, Archived; planned date is a manual Athens-local date (never auto-published; statuses never auto-advance); `M6PlanBar` in editor allows status/date changes, unschedule, archive/restore. | Projects 94 ready/2026-12-16, 95 in_review/2026-12-20, 96 draft/2026-12-16, 97 exported/2026-12-18, 98 draft/2027-01-06; browser editor plan bar; tests |
| Athens week/month calendar with Wednesday/Sunday highlights | Done. Europe/Athens timezone; Monday–Sunday week and month grids; Wednesday slot orange `Wednesday Stat Drop`, Sunday blue/turquoise `Sunday Matchup Watch`; Monday-start weeks; prev/next/today; series filter. DST boundaries tested (2026-10-25 fall-back, 2027-03-28 spring-forward). | `test_calendar_week_month_boundaries_dst_and_conflict_warnings_dismissible`; browser week 7 days (1 Wednesday slot, 1 Sunday slot) and month 35 cells (“December 2026”), `month_days` 35, 31 in-month; screenshots |
| Assign / move / unschedule | Done. Unscheduled cards accept a date and Assign; scheduled cards have Unschedule; drag/drop moves projects onto calendar days; move updates conflicts and records schedule revision; archived projects cannot be scheduled. | Browser assigned Temp A/B to 2027-02-10 via UI and unscheduled Temp A; tests assign → move → unschedule |
| Upcoming slots and recent topics | Done. Calendar payload includes next four weeks of Wednesday/Sunday slots with assigned projects, upcoming scheduled projects, unscheduled projects and recent topics; dashboard surfaces upcoming projects/slots/status counts/conflicts. | Manifest `calendar_week.upcoming_slots`/`recent_topics`; browser upcoming rows 8; dashboard workflow statuses 6, upcoming rows 4; tests assert truthy |
| Duplicate assignments | Done. More than one active project on the same planned date flags each day `Duplicate` and emits a `duplicate_assignment` conflict row; test covers same-date project 94/96 and browser checked duplicate 2027-02-10 warning. | Manifest conflicts include duplicate 2026-12-16 (94,96); browser duplicate warning text “2 projects are assigned to 2027-02-10 (Europe/Athens)”; tests |
| Dismissible conflict warnings (same idea ≤4 weeks, repeated players, repeated matchups, repeated findings) | Done. Pairwise warning engine looks at active scheduled projects within 28 days; types: same_idea, repeated_player, repeated_matchup, repeated_findings, duplicate_assignment. Warnings are dismissible and dismissals persist per project; warnings older than four weeks are not generated. | Manifest conflicts 8 rows at generation; test asserts all five types, far-future idea pair excluded, move removes same-idea pair, dismiss persists; browser duplicate warning dismissed and stayed gone |
| Local manual only | Done. No external publishing/scheduling APIs, no background jobs, no credentials/keys; calendar/date/status changes are local manual records only. | Code/API surface; no network clients in M6 services |

Validation calendar/conflict state: project 94 (Wednesday 16 Dec), 96 (quiz Wednesday 16 Dec → duplicate assignment), 97 (single Friday 18 Dec), 95 (Sunday 20 Dec), 98 (Wednesday 6 Jan 2027 → same-idea/repeated-player/repeated-finding conflicts with 94/97). All validation copy validations pass; project 94 has one hand-edited manual Instagram caption.

## 4. Automated tests

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q` | **77 passed** |
| `pytest studio/tests/test_m6.py -q` | **9 passed** |
| `studio/manage.py check` | System check: 0 issues |
| `studio/manage.py makemigrations --check --dry-run` | No changes detected |
| `npm.cmd run typecheck` (in `studio/frontend`) | Pass |
| `npm.cmd run build` (in `studio/frontend`) | Pass |
| `manage.py export_m6_gallery` | 5 validation projects, 12 export versions, 45 slides, gallery + manifest |

`studio/tests/test_m6.py` covers:

1. Copy generation: 3 alternatives, distinct IG/FB captions, question, hashtags, per-slide/single alt, attribution, clean copy, quiz leak separation, Sunday fixture hashtags/angles, player subject.
2. Copy edits, manual flags, locked slide preservation, reopen/save persistence, regeneration preservation and explicit overwrite, quiz answer-leak rejection, unsupported numeric warning, qualification warning.
3. Stale copy after data update: manual caption preserved, stale flag/reason, review diff fields, save retains edit and locked slide.
4. Copy revision restore and export blocking on invalid public claims, then clean regeneration and successful square export.
5. Opt-in mock-only provider fallback semantics and zero external calls.
6. Native/square/story previews and exports, ZIP file set/order/dimensions/metadata/source data/public quiz separation, re-download bytes, unique versions, history.
7. Simulated render failure → failed version/no download, safe retry, single PNG direct download and single-slide ZIP.
8. Search/filter/duplicate/status/archive/restore/schedule/unschedule/project history.
9. Athens week/month boundaries/DST, Wednesday/Sunday slots, all five conflict types, >28-day exclusion, move/unschedule updates and warning dismissal persistence.

Test export artifacts are isolated/cleaned by an autouse fixture so repeated test runs do not pollute `data/exports/m6`.

## 5. Browser and visual acceptance

Browser run saved in `data/exports/m6/M6_2026-12-14_gallery/screens/browser_validation.json` (desktop 1440×1000 and mobile 390×844, Chromium headless; temporary projects 129/130 and their copy/export were deleted after validation, leaving validation projects 94–98).

| Workflow | Observed result |
|---|---|
| Dashboard M6 panel | 4 status cards, 6 workflow status links, 4 upcoming slots, Calendar + Export Center links |
| Projects search/filter/history | 24 active cards; search Quiz → 3 cards; ready filter → 1 card (Wednesday Story); History panel 5 rows with export/ZIP and schedule date; duplicate Temp B message; archive Temp A visible under Archived and restored to active |
| Wednesday editor 94 | Plan bar Ready / 2026-12-16; Copy studio 3 alternative headlines, manual Instagram caption note preserved, 5 per-slide alt fields; Exports tab 3 versions, native preview 5 cards |
| Temp A copy edit | Hand-edited caption persisted after reload, manual badge shown, unsupported `99.9` numeric validation warning shown without losing edit |
| Temp B square export via UI | Square preview 5 cards; exported `m6_130_carousel_square_20261214_220015` with 5 slides at 1080×1080 and **13 archive files verified**; ZIP download HTTP 200 (`PK`, 394,874 bytes) |
| Single editor 97 | Status Exported / 2026-12-18; single alt text present |
| Quiz editor 96 | Pre-reveal captions and first two slide alts contain no `LDLC`/`ASVEL`; reveal alt contains `LDLC ASVEL`; 3 alt fields |
| Export Center `/exports` | 13 cards at that moment (12 validation + 1 temporary browser export, since cleaned); story filter → 4 cards all 1080×1920; re-download links present |
| Calendar week → month | Week 7 days, 1 Wednesday slot, 1 Sunday slot, validation projects visible, 8 conflict rows, 8 upcoming rows; Month loaded 35 cells / “December 2026” |
| Calendar assign / conflict / dismiss / unschedule | Temp A + Temp B assigned to 2027-02-10 through UI; duplicate-assignment warning appeared with both projects; dismissed; Temp A unscheduled via calendar card |
| Regression smoke | M3 project 2 editor opens; M5.1 project 72 carousel editor opens with Olympiacos content |
| Mobile 390 px routes | `/`, `/projects`, `/calendar?date=2026-12-16`, `/exports`, `/projects/94`, `/projects/97` all `scrollWidth` 390 and `bodyScrollWidth` 390 |
| Console errors | **0** desktop + mobile |

Performance fix during browser validation: project search/calendar were initially slow (list 13.4 s, calendar 5.1–5.5 s) because each request materialized multi-megabyte frozen bundles repeatedly. M6 now defers `data_bundle` for list/calendar, caches a compact snapshot catalog and project profiles, and computes lightweight list copy metadata; measured warm list ~0.07 s and week/month calendar ~0.06–0.40 s. Mobile `/exports` overflow from legacy `.m3-export-links` rows was fixed with a 760 px wrap rule; all six mobile routes now measure 390.

## 6. Preserved work and compatibility

- M5.1 baseline `2c6dd69` is the reference commit; M6 is local uncommitted work in this workspace until the local commit.
- Existing M3 projects 2–7, M4 project 9, M5 gallery projects 23–26, M5.1 gallery projects 72–77, their exports and galleries under `data/exports/m3`, `data/exports/m5`, `data/exports/m4` remain untouched.
- Existing M5 APIs/exports and editor workflows remain available; M6 adds new `/studio-api/v1/m6/` routes, new export root `data/exports/m6/` and serializer/metadata fields.
- Migrations applied: `content.0006_project_archived_at_project_copy_data_and_more`, `exports.0003_exportversion`. No pending migrations.
- Generated data under `data/exports/m6/` is local and gitignored; code, tests, migrations, frontend build and docs are committed locally. No data bundle or generated media was added to Git.
- No external publishing, deployment, push, credential key, paid service, external backend edit, or real AI provider call. Server used for validation was stopped after checks.

## 7. Limitations

1. **Phone previews are review artifacts.** The 15 `phone_previews/*_390.png` files are 390 px resizes of native exports kept in the gallery for inspection; they are not inside publishing ZIPs. ZIP slide PNGs are full native/square/story dimensions.
2. **Responsive reflow covers the three PNG formats only.** Native keeps the approved 1080×1350 layout; square (1080×1080) and story (1080×1920) use injected CSS reflow of the approved slide components. No PDF, video, animated or additional social sizes are implemented.
3. **Deterministic copy is template-based.** Offline templates are evidence-bound and validated but are not a language model; optional provider interface is mock-only/opt-in and real providers are not wired. Generated copy should still be reviewed before publishing.
4. **M6 validation blocks legacy internal-language captions.** Older M3/M5/M5.1 projects with legacy captions containing phrases like `Filters:` or `frozen snapshot` remain preserved as manual copy and show validation warnings; exporting them through M6 requires explicit copy refresh/overwrite or hand edits, while their legacy M5 export paths still work.
5. **Calendar conflict checks are heuristic and stored-content based.** They compare scheduled active projects within 28 days using idea keys, matched player/team names, fixture/matchup labels/ids and normalized findings stored on those projects; they are warnings, not automatic blocks. Dismissals are stored on the involved projects and apply to that warning key until the underlying data/schedule changes.
6. **Manual statuses only.** `Published` is a manual workflow label; nothing is posted or scheduled externally. `Exported` is not automatically set by creating an export.
7. **Single-user local Studio.** No auth, multi-user locking or background job queue; M6 export runs synchronously in the local request with Playwright. Very large batches would benefit from a queue in a later milestone.
8. **Local-only artifacts.** `data/exports/m6/` and the review gallery/screens are gitignored and exist on disk for review; the sample ZIPs and URLs are available while the local server/files remain. Documentation records exact paths and manifest references.
9. **M7/M8 not started.** No deployment, automation, publishing or later-milestone scope is claimed.

## 8. Verdict

Phases 10–12 are implemented and verified against the M6 acceptance list: copy studio and validation, export center with three responsive formats and validated ZIP/history/retry, and local Athens project/calendar workflow with conflict warnings. The 12 sample packages / 45 slides, gallery, screenshots and browser runs pass, the suite is **77 passed**, and prior milestones remain intact. **M6 is ready for review; M7/M8 must not start until review.**
