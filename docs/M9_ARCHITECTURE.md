# M9 Video & Reels Studio - Architecture and Technical Audit

Status: **M9.0-M9.3 approved at `04c8382`; M9.4 Video Studio reviewed at `d748d4c`; M9.5 Convert Post or Carousel to Reel complete and awaiting review.**  
Baseline: M9.4 reviewed commit `d748d4c`. Local only: no publishing, deployment, pushes, credential access, paid services, real AI/music calls or external backend edits. Scope guard: **M9.5 only; hard stop before M9.6** (no mass template expansion, audio, automatic generation, render queue, publishing or deployment). Sections 1-2 remain the M9.0-M9.3 audit/architecture record; section 3 documents M9.4; section 4 documents M9.5.

## 1. Technical audit (M9.0)

### 1.1 Validated workspace state used by M9

- Active snapshot: **#5**, season 2026-2027, data date **20 Dec 2026**, created 2026-12-20 14:16 UTC (Europe/Athens date 20 Dec 2026). Raw snapshot: `data/snapshots/20261220T141621Z_E2026/`.
- Current bundle: 20 teams, 363 current player-seasons, 380 games (**170 completed / 210 unplayed**), 760 team-game rows, 16 Monday-Sunday weeks.
- M9.3 Sunday prototypes use the next Europe/Athens Monday-Sunday week derived from the snapshot anchor date: **2026-12-21 to 2026-12-27**. Existing M5 ranking selects the top verified upcoming fixture: **Bayern vs Olympiacos, Tue 22 Dec 2026, Round 19, Time TBC** (M5 ranking score 81.7; 10 verified fixtures in the week).
- Existing user/validation projects and exports are untouched: projects 2-7, 9, 23-26, 72-77, 94-98, 149-150, 165; 18 prior export versions; jobs 18/19/31; archive and legacy assets preserved. M9 creates no Studio project, no database migration and no external API calls.
- Note: the current workspace snapshot #5 has 170 completed team games; M9 evidence uses team/player season and team game-log data present in the validated bundle. M9 does not depend on player game-log rows or archived projects.

### 1.2 Existing components inspected

| Existing component | Finding | M9 relationship |
|---|---|---|
| M5 renderer (`m5_render.py`) | Server-rendered HTML/SVG/CSS 1080x1350, approved Wednesday/Sunday palettes, official C&S logo via `prototypes_m21.logo_uri()` | Logo URI and visual language reused; M9 has its own portrait shell and does not modify M5 |
| M6 responsive exports (`m6_render.py`, `m6_exports.py`) | Native/square/story CSS reflow, Playwright screenshots, validation, ZIP packaging | Playwright lifecycle/validation mindset reused; M6 image-only flows untouched |
| M7 generation (`m7_generate.py`, `m7_api.py`) | On-demand Draft creation, fixture verification, ranking, snapshot freezing | M9 reads the validated bundle and M5 ranking; no M7 job/project created |
| M8 registry/audit (`m4_catalog.py`, `m4_ideas.py`, `export_m8_audit.py`) | 90/90 ideas available, 20/20 families, exact evidence discipline, qualification filters, ORTG/DRTG scatter guard | Evidence discipline and public-copy rules reused; M8 artifacts untouched |
| Branding | Official C&S logo PNG/SVG in `data/assets/branding/` and `studio/static/studio/branding/` | Embedded via local data URI (`logo_uri()`) in every frame; no invented logos/team colors |
| Fonts | Local `Bahnschrift` (`C:\Windows\Fonts\bahnschrift.ttf`) and `Segoe UI` installed | Local system fonts only; no Google Fonts/CDN/network dependency |
| Playwright/Chromium | Python Playwright 1.55.0; bundled Chromium 140.0.7339.16; system Google Chrome available | Chromium deterministically rasterizes frames; system Chrome performs H.264 playback QA |
| FFmpeg/ffprobe | 9.0.2-full_build on PATH; `libx264` encoder confirmed; libavutil 61.1.102 | H.264 High/yuv420p/CRF19/CFR/faststart encoding; ffprobe + decode + box checks |

### 1.3 Legacy video scripts reviewed for reusable techniques only

Reviewed: `usage_efficiency_reel.js`, `make_anim.js`, `make_video_smooth.js`, `derby_reels.py`, `qa.py`, `qa_r15_reels.py`, plus related `render.js` context.

Adopted as concepts only:
- HTML/CSS/SVG cards rendered by headless browser, subpixel typography and vector charts (rebuilt natively in M9 modules, not imported).
- Explicit time/frame-setter (`setFrame`) for deterministic frame state before screenshots.
- FFmpeg delivery flags: `-framerate 30`, libx264, CRF 18-21, yuv420p, `+faststart`, no audio, ffprobe QA.
- QA ideas: ffprobe spec assertions, contact sheets, sampled frame review, independent fact-check/source-data parity.

Explicitly not reused:
- Hardcoded players, subjects, fixtures, dates, conclusions, team colors or sample thresholds.
- Machine paths, archived `puppeteer-core` dependencies or runtime dependence on archived projects.
- Remote font CSS/CDN or network fetches during rendering.
- Real-time browser recording, moving-screenshot motion (`make_video_smooth.js`) or static-only PIL cards (`derby_reels.py`).
- Legacy QA target lists tied to old snapshots.

### 1.4 Environment and measured resource expectations

Measured on this Windows workspace (2026-12-21):
- CPU: AMD Ryzen 7 5700X 8 cores / 16 logical processors.
- RAM: 32 GB total (~13.8 GB free at audit).
- Disk: D: ~61.8 GB free; final M9.3 prototype directory is ~38.1 MB (~36.4 MiB), six MP4s total ~15.1 MB (~14.4 MiB).
- Python 3.12.10 `.venv`; Django 5.2.18; Playwright 1.55.0; FFmpeg/ffprobe 9.0.2-full_build with libx264. No new packages or migrations for M9.
- Rasterization frame format: Playwright JPEG quality 96 streamed into FFmpeg stdin (`image2pipe`/`mjpeg`) rather than storing a full PNG sequence. Benchmark on this host: native 1080x1920 PNG screenshot ~5 fps vs JPEG q96 ~19 fps; final H.264 CRF19 output visually verified. All SVG/DOM geometry, text and native component animations are rasterized afresh per frame; no screenshot of an animated element is moved as an image.
- Measured final v2 render: **4,470 frames** across six videos in **310.76 s (5m 11s)** export wall time, per-video 47.0-52.4 s (~14.9-15.3 effective frames/s), plus **74.94 s** validation (ffprobe/decode/blackdetect/frame extraction/Chrome playback/contact sheets) = ~386 s total. Python CPU during export 27.2 s. Per-process Chromium/FFmpeg peak RSS was not separately instrumented.

## 2. Implemented architecture

### 2.1 Isolated M9 modules

- `studio/analytics/services/m9_design.py` - theme tokens, 1080x1920 safe-area shell, official logo embedding, shell CSS, no guide overlay in scene documents.
- `studio/analytics/services/m9_components.py` - native SVG/HTML component builders for chart animations, value formatting, scales, reference lines, callouts.
- `studio/analytics/services/m9_engine.py` - deterministic `window.M9.renderFrame(frame)` runtime, scene HTML assembly, Playwright layout checks/stills, streaming FFmpeg video renderer.
- `studio/analytics/services/m9_evidence.py` - data-driven scene/source_data builders for V01-V06 from the validated bundle; no hardcoded subjects/fixtures/dates/conclusions.
- `studio/analytics/services/m9_storyboards.py` - M9.1 design storyboard sheets and reusable base64 frame-sheet renderer.
- `studio/analytics/services/m9_prototypes.py` / `m9_prototypes_gallery.py` - pre-render gate, six-video export, thumbnails/storyboards, source_data, gallery.html, metadata, call into validation.
- `studio/analytics/services/m9_validate.py` - independent validation (ffprobe spec/frame counts, MP4 faststart box order, full decode, blackdetect, Chrome playback, mobile sampled frames/contact sheets, DOM/layout/copy checks, independent parity recomputation).
- Management commands: `export_m9_storyboards`, `export_m9_prototypes`, `validate_m9_prototypes`.
- Tests: `studio/tests/test_m9.py` (9 tests).

Existing M1-M8 application services, routes, projects and exports were not modified by the render path.

### 2.2 Deterministic frame model

```text
frame index + fps -> t = frame / fps
  + frozen evidence/source_data + scene config + canvas dimensions
  -> pure time windows + deterministic easing in JS runtime
  -> native SVG/DOM attribute updates (positions, bar extents, opacity, paths, text)
  -> Playwright screenshot bytes (JPEG q96) -> FFmpeg stdin
  -> H.264/libx264 High, yuv420p, CRF19, 1080x1920, CFR 30 fps, faststart, no audio
```

- CSS transitions and animations are disabled; no `setTimeout`/`requestAnimationFrame`/`Date`/random values drive visuals. `renderFrame(frame)` computes all states from explicit time.
- Count-ups interpolate display numbers from 0 to exact final values; final text uses Decimal ROUND_HALF_UP for consistent copy/visual values. Intermediate count frames are animation displays, not new observations.
- Scatter points reveal at exact observed positions; line drawing follows segments between actual observed points; bar growth uses exact observed values with shared scales and zero/negative baselines; ranking reorder moves the same fixed player pool between two observed orderings (3PA order -> 3P% order).
- No ORTG-vs-DRTG scatter exists. Positional values use team-possession denominators; V05 states descriptive/not predictive.
- All team game histories in V06 stay distinct: each team panel uses its own five completed game logs, its own actual opponents, G5 values separate from separate five-game average cards.
- Determined via tests and runtime: same timestamp rendered at 30 fps and 60 fps produces identical PNG hashes; repeated same frame renders identical.

### 2.3 Design system and safe margins

- Canvas 1080x1920; configurable essential-content safe margins: **top 180 px, bottom 320 px, left 72 px, right 140 px** (safe box x 72..940, y 180..1600). Background/ambient gradients may fill canvas; all header/logo, hook, charts, takeaway/question, footer/source/units live inside the safe box.
- Palettes: Wednesday navy `#0B1120`, orange `#F97316`, amber `#FBBF24`, white `#F8FAFC`; Sunday navy `#081426`, sky `#38BDF8`, turquoise `#2DD4BF`, white `#F8FAFC`.
- Official C&S logo retained in header; local Bahnschrift/Segoe UI; clean white/light text; concise English copy; footer source (`Catch & Stats`), data date, season, sample and units; public copy avoids internal/technical terms (ppp/ortg/drtg/snapshot/matchup edge/validation).
- Guides are never part of exported scene documents, PNGs or videos; layout validation reports `guides_in_dom: 0`.
- Hook reveal completes by 1.6 s (before 2.0 s requirement); final closing question hold 4.1-4.7 s depending on video.

### 2.4 Component library coverage (M9.2)

All 19 required animation capabilities are implemented and covered by `test_m9.py` (component builders + runtime behaviors):

| Component | Runtime / builder | In six prototypes |
|---|---|---|
| count-up | `count` / `build_count_up` | V01, V03, V04, V05, V06 |
| horizontal bar growth | `bar-h` | V01, V03, V04, V05 |
| vertical bar growth | `bar-v` / `build_vertical_bars` | Implemented/tested only |
| scatter & bubble reveal | `dot-in` / `build_scatter` | V02 |
| line draw | `line-draw` / `build_last_five_lines` | V06 |
| dumbbell expansion | `dumbbell-bar` / `build_dumbbell` | V01 |
| radar | `radar-poly` / `build_radar` | Implemented/tested only |
| heatmap | `scale-in` / `build_heatmap` | Implemented/tested only |
| ranking reorder with observed data | `reorder` / `build_ranked_reorder` | V03 |
| stacked bars | `width-grow` / `build_stacked_bars` | Implemented/tested only |
| percentile fill | `percentile-arc` / `build_percentile_fill` | Implemented/tested only |
| head-to-head | `build_head_to_head` (`bar-h`, `count`, refs) | V04 |
| quiz reveal | `quiz-answer` / `build_quiz_reveal` | Implemented/tested only (answer absent from DOM pre-reveal) |
| outlier spotlight | `spotlight` / `build_outlier_spotlight` | V02 |
| text reveal | `fade-up` / `build_text_reveal` + shell | All six |
| highlight tracking | `tracker` / `build_highlight_tracker` | V02 |
| historical timeline progression | `build_timeline_progression` | Implemented/tested only |
| split-screen | `fade-left/fade-right` / `build_split_screen` | Helper implemented/tested; V05/V06 use two-panel layouts |
| reference-line reveal | `ref-line` / `build_reference_line` | V01, V02, V04, V06 |

Gaps in component coverage: **none** for the required supported/tested list. Not every supported component is used in the six M9.3 videos (the unused ones are documented above and tested directly).

### 2.5 Data-driven prototype selection (M9.3)

- Anchor date derived from snapshot created_at in Europe/Athens (20 Dec 2026); next Monday-Sunday week = 21-27 Dec 2026.
- V01: teams with points-per-possession/allowed values; top 8 by net differential per 100; reference at 1.00.
- V02: source-qualified players (min 5 GP) with time_played >= 15.0 MPG; medians computed from filtered pool; highlights = max usage, max TS, highest TS among 30%+ usage excluding first two.
- V03: source-qualified players with >= 50 three-point attempts; top 8 by 3P%; fixed pool reordered from observed 3PA order to observed 3P% order.
- V04/V05/V06: top-ranked verified upcoming fixture in the next Athens week by M5 `rank_week` (Bayern vs Olympiacos, Tue 22 Dec 2026, Round 19, Time TBC).
- Synthetic mutation tests in `test_m9.py` alter bundle values/subjects/dates and verify generated scenes follow the bundle (no hardcoded subjects/conclusions).

### 2.6 Validation design

For every MP4: ffprobe (`-count_frames`) exact frame count and stream specs; MP4 top-level box order (`ftyp,moov,free,mdat`) for faststart; full `ffmpeg -v error -map 0:v:0 -f null -` decode; blackdetect; actual muted playback in system Chrome to `ended` at 4x; 390x693 mobile sample frame extraction at hook/early/mid/takeaway/final plus two final-hold frames (pixel stability); per-video mobile contact sheets and six-video overview; DOM/layout/copy checks at sampled frames via fresh bundle evidence (safe margins, no guides, no HTTP requests, hook complete at 2.0 s, takeaway/question visible at final, closing hold >= 4.0 s, no banned public terms); independent parity recomputation from bundle; saved source_data deep equality; gallery structure/references/no external URLs; machine-path scan of gallery/metadata/source_data.

### 2.7 Final output layout

Canonical final deliverable (latest; earlier v1 render preserved):
`data/exports/m9/prototypes/M9_2026-12-21_prototypes_v2/`
- `wednesday/V01_who_makes_every_possession_count.mp4`, `V02_usage_vs_true_shooting.mp4`, `V03_euroleagues_best_shooters.mp4`
- `sunday/V04_game_of_the_week.mp4`, `V05_where_the_matchup_changes.mp4`, `V06_the_last_five_games.mp4`
- `thumbnails/V01_thumbnail.png ... V06_thumbnail.png`
- `storyboards/V01_storyboard.png ... V06_storyboard.png`
- `source_data/V01_source_data.json ... V06_source_data.json`, `source_data/index.json`
- `gallery.html`, `metadata.json`, `validation_report.json`
- `validation_frames/` (sample PNGs and mobile contact sheets/overview)

M9.1 design-system storyboards:
`data/exports/m9/design_system/M9_2026-12-21_storyboards/`
- `wednesday_storyboard.png/html`, `sunday_storyboard.png/html`
- `wednesday_mobile_review.png/html`, `sunday_mobile_review.png/html`
- `design_tokens.json`, `layout_audit.json`, `summary.json`, `frames/`

### 2.8 Reproducible local commands

```powershell
# from D:\projects\potential_projects\videos
.\.venv\Scripts\python.exe studio\manage.py export_m9_storyboards
.\.venv\Scripts\python.exe studio\manage.py export_m9_prototypes
.\.venv\Scripts\python.exe studio\manage.py validate_m9_prototypes --dir data\exports\m9\prototypes\M9_2026-12-21_prototypes_v2
.\.venv\Scripts\python.exe -m pytest studio\tests\test_m9.py -q
.\.venv\Scripts\python.exe -m pytest -q
```

`export_m9_prototypes` creates a new versioned directory (never overwrites prior runs), loads the validated bundle with zero external calls, builds evidence/scenes/source_data, runs a pre-render layout/hook gate, renders/streams six MP4s, extracts thumbnails/storyboards, writes gallery/metadata, runs validation and writes `validation_report.json`. `validate_m9_prototypes` re-runs validation independently on an existing output directory.

## 3. M9.4 Video Studio and Timeline Editor architecture

Status: **implemented, browser-validated and reviewed in `docs/M9.4_REVIEW.md`; uncommitted on top of `04c8382`.**

### 3.1 New modules and models

- `studio/content/models.py` (+ migration `content/0008_videocomposition_videocompositionrevision_and_more.py`):
  - `VideoComposition` — name, template V01–V06, series, pinned `DataSnapshot` FK, `snapshot_meta`, compact frozen `dataset`, editable `scenes`, `editor_settings` (validated controls + UI preferences), stale flags/warnings, timestamps.
  - `VideoCompositionRevision` — kind + full editable payload (`dataset`, snapshot metadata, controls/scenes/editor settings, stale flags) for create/save/autosave/rename/duplicate/restore/pre-refresh/data-refresh/lock.
  - `VideoRenderVersion` — unique `sequence_id`, status rendering/completed/failed, progress, stage, actionable error, revision id, unique output dir, absolute MP4 path, URL, spec/render/validation metadata, timestamps.
- `studio/analytics/services/m9_studio_data.py` — compact template datasets built only from the validated bundle (V01 team rows; V02/V03 qualified player pools; V04/V05 fixture metrics + positional data; V06 verified fixtures + each team's recent game logs), strict controls normalization, exact insufficient-data errors, canonical dataset hashing, refresh diff flattening.
- `studio/analytics/services/m9_studio_scenes.py` — derived copy and hero tiles; default scene records and scene defaults for adding compatible scenes; validation of scene ids/kinds/durations/timing/easing/transitions/copy limits/styles; `reconcile_copy_fields` (auto-derived copy follows controls/fixtures; manual fields tracked; locked scenes untouched); refresh sync + stale-claim warnings; V01 paired-bars and V05 gap-bars alternate stage builders; composition metadata, CSS, document builder and deterministic composition runtime (`window.M9.COMPOSITION`, `window.M9.renderFrame(frame)`, active-scene `[start_frame,end_frame)` windows, per-scene easing/transition/exit, postMessage bridge); `COMPOSITION_LAYOUT_JS`.
- `studio/analytics/services/m9_engine.py` — M9.4 additions: `composition_sample_frames`, preflight layout/safe-box/guide/network checks at settled frames per scene, `render_composition` (same Playwright JPEG q96 → FFmpeg libx264 stream, unique output, actionable FFmpeg startup/pipe errors), `inspect_composition_with_browser`, `render_composition_stills`. Existing M9.3 `render_video` API/tests preserved.
- `studio/analytics/services/m9_components.py` — small optional extensions for V04 optional focused-row styling and V06 3–5 game windows / `show_lines` / highlighted observed game / dynamic average label; default M9.3 output unchanged.
- `studio/analytics/services/m9_studio.py` — service layer: CRUD/rename/duplicate; save/autosave with lock enforcement and revision dedupe; revision restore; preview document + scene/default/options; refresh diff/apply with fingerprint check, atomic pre-refresh/data-refresh revisions and stale warnings; bounded render creation/worker; post-encode independent validation (`validate_rendered_video`).
- `studio/analytics/m9_studio_api.py` + `studio/studio/urls.py` — JSON endpoints under `/studio-api/v1/m9/studio/` and `/studio-exports/m9/` static route.
- `studio/frontend/src/video.tsx` (+ `main.tsx` NAV/routes and `styles.css`) — dashboard `/video` and editor `/video/<id>` with scene list, live preview iframe, safe-zone overlay wrapper, transport, zoomable frame timeline, properties tabs, refresh/export modals, autosave/local recovery, revision restore, undo/redo.
- `studio/tests/test_m9_studio.py` — 12 tests covering datasets/controls/missing data, diff/refresh/stale/manual reconciliation, defaults/determinism/layout, CRUD/locks/revisions/restore, tracked preview merges, API lifecycle/CSRF/error guards, renderer failure/no-overwrite/concurrency guard, tiny composition MP4 validation.

### 3.2 Shared deterministic document and frame windows

- Composition metadata quantizes each scene to `frames = round(duration * 30)` and cumulative `[start_frame, end_frame)` windows; `total_frames = sum(scene frames)`; export duration = `total_frames / 30`.
- Scene layers are absolute 1080×1920 `.m9-root.m9c-scene` elements with scene-local CSS token values (`--m9-*` colors/rgb, title/subtitle/body sizes, logo enabled, background variant). Only the active scene is displayed.
- `window.M9.renderFrame(frame)` selects the active scene via frame ranges, computes local time = `(frame - start_frame)/30`, applies deterministic animations to `[data-anim]` nodes under per-scene easing (`ease-out-cubic`, `ease-in-out-cubic`, `ease-out-quint`, `ease-in-out-quad`, `linear`), and applies entry/exit transition transform/opacity (`cut`, `fade`, `slide-left/right/up`, `zoom`) to the scene wrapper. No CSS transitions, timers, randomness or real-time playback affect frames.
- Text and visual timing are independent: shell copy nodes start from `text_delay`; hero tiles/chart stages start from `visual_delay`; stage builders scale animation durations by `speed`, and “staggered” vs “together” animation style changes stagger/timing only — never data endpoints. Hook text delay is capped at 0.55s; transition/exit durations are capped at half the scene duration; total runtime 5–60s.
- The preview iframe receives `srcDoc` of the exact saved/draft document; parent sends `{type:'m9-frame', frame}` via postMessage and the runtime updates. Safe-zone overlay is DOM in the parent preview wrapper only, never in the scene document. Export calls `render_composition(doc, meta, out)` with the same document.

### 3.3 Data refresh, manual edits and revisions

- Derived copy vs manual edit reconciliation: the UI marks a copy field as manually edited the moment the user changes it; preview/save requests include `track_manual_fields: true`. Server `reconcile_copy_fields` updates non-manual fields to the newest derived copy for the active controls/dataset (even if previous previews merged intermediate derived copy), preserves manual fields, and removes the manual flag if the text matches the new derived copy. Non-UI/API callers without the flag use the previous-DB-derived-copy comparison heuristic. Locked scenes unchanged in the same save.
- Refresh `diff` is read-only: compares pinned dataset vs current bundle dataset (`build_dataset`), builds snapshot before/after, flattened value changes (max 80 displayed), derived copy changes with manual flags, stale-claim warnings for manual fields whose refreshed derived equivalent changed, and refreshed document metadata. `apply` recomputes the plan, optionally verifies `expected_fingerprint`, saves a `pre-refresh` revision, updates dataset/snapshot/scenes/controls/stale flags, and adds a `data-refresh` revision. Invalid controls in the current data (e.g. removed selected player) raise a 422 `StudioDataError` with exact remediation.
- Autosave: frontend writes local draft immediately on change and debounces `POST /autosave/` (1.7s after preview is valid). Identical autosave states do not add duplicate revisions. Failed autosave or reload leaves the local draft in `localStorage` with a recovery banner (Restore/Discard); restored drafts autosave. Manual save adds `save`; rename/duplicate/restore add respective revisions; restore creates a new `restore` revision.

### 3.4 Bounded export worker and validation

- `POST /export/` checks for active renders and acquires a non-blocking process-level `threading.Lock`; an active `VideoRenderVersion(status=rendering)` returns 409 with the active composition/progress. Rows older than 15 minutes are marked failed as interrupted.
- Unique output directory `data/exports/m9/studio/<composition_id>_<timestamp>_<random8>/` and filename `<filename_base>_<timestamp>_<random8>.mp4` are reserved with `exist_ok=False`; no prior output is overwritten.
- Worker thread: Playwright sync API runs an event loop in the worker thread, so progress callbacks only update shared state; a plain reporter thread persists `stage`/`progress` to `VideoRenderVersion` safely every ~0.35s. Worker calls `render_composition` with preflight layout checks, then `validate_rendered_video` (ffprobe `-count_frames`, spec checks H.264 High/1080×1920/yuv420p/30 CFR/single video/no audio/exact frame count/duration within 1 frame/MP4, faststart boxes, full `ffmpeg -f null` decode, extracted start/mid/end non-blank frames saved under `validation_frames/`). Failure writes `error.txt` and sets actionable error; completed stores metadata and download URL `/studio-api/v1/m9/studio/compositions/<cid>/renders/<rid>/download/`.
- `GET /renders/<rid>/` is polled by the React export modal; completed modal plays the MP4 in-page, offers download/open, shows spec checks and start/mid/end frames. Render versions are listed in History tab.

### 3.5 Commands and local URLs

```powershell
# run Studio (local only)
.\.venv\Scripts\python.exe studio\manage.py runserver 127.0.0.1:8000 --noreload
# checks
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pytest studio\tests\test_m9_studio.py -q
cd studio\frontend; npm.cmd run typecheck; npm.cmd run build
```

Local URLs: `/video` (dashboard), `/video/<id>` (editor), `/studio-exports/m9/studio/M9_2026-12-21_studio_v1/gallery.html` (versioned M9.4 gallery), `/studio-exports/m9/prototypes/M9_2026-12-21_prototypes_v2/gallery.html` (approved M9.3 v2 reference). See `docs/M9.4_REVIEW.md` for full per-template acceptance evidence, measured performance, defect history and honest limitations.

## 4. M9.5 Convert Post or Carousel to Reel architecture

Status: **implemented, browser-validated and reviewed in `docs/M9.5_REVIEW.md`.** Baseline M9.4 `d748d4c`; all M9.4 V01-V06 behavior and approved M9.3 v2 outputs remain unchanged.

### 4.1 Persistence / provenance

- `VideoComposition` adds `source_project` (nullable FK `content.Project`), `source_revision` (nullable FK `content.ProjectRevision`), `source_meta` (JSON) and unique nullable `conversion_key` (deterministic idempotency hash); migration `content.0009_videocomposition_conversion_source`.
- Converted reels use `template_key="CV"` and the unchanged `VideoCompositionRevision` / `VideoRenderVersion` lifecycle, revision payloads, bounded export worker and M9.4 deterministic document/engine. `source_meta` records source project/revision/state fingerprint, frozen snapshot/date/season/source, snapshot stale/current ids, preset/style, included/all scene keys, headline overrides, duplicate/missing notes, source evidence signatures, coverage and pinned refresh policy.
- Source loading is read-only from a deep copy of the project's frozen `data_bundle` (M3/M4 evidence rebuilt in memory for singles; stored slide evidence for carousels). Sources are never saved, refreshed, truncated or otherwise mutated. `refresh/diff` and `refresh/apply` on CV return `ConversionError(code="converted_pinned", status=409)`; UI disables Refresh data and exposes source provenance.
- Duplicating a converted reel copies provenance with `conversion_key=None`, producing an independent video.

### 4.2 Compiler and native chart stages

- `studio/analytics/services/m9_convert.py`: presets 15/30/45/60s (30 default), styles editorial/punchy/cinematic, coverage info, source/revision loading, missing-image detection, copy validation/cleaning/de-duplication, single/carousel slide compilation, chart chunking, minimum readable durations, exact frame allocation, conflict messages + suggested presets, explicit selection validation (quiz/reveal pairs, locked scenes, non-empty), idempotency key, creation transaction, converted document builder/CSS, state validation/save/preview/restore/defaults helpers.
- `studio/analytics/services/m9_convert_charts.py`: native animated SVG/HTML stage builders for converted content. Supported chart types: paired bar, ranked bar, scatter, quadrant, record table, line series, timeline, rolling lines, stacked share, slope, range bar, split bars, profile card, similarity, radar, quiz reveal, clue reveal, category combo, small multiple; supported M3 templates: `pace_vs_ppp`, `usage_vs_ts`, `three_point_snipers`, `team_matchup`, `positional_matchup`, `recent_form`. All stages use M9.4 `data-anim` semantics/explicit frame clock; no screenshots or realtime capture. Histogram is not converted.
- `m9_studio_scenes.py` preserves optional `source_key` and accepts `template_key="CV"` with an explicit series; `m9_components.build_scatter` accepts optional `quadrant_labels`. Converted text/hook/close/list shells reuse the M9.4 composition document/runtime/layout preflight, so preview and export use one deterministic 1080x1920 CFR 30 document.

### 4.3 API and UI

- `studio/analytics/m9_convert_api.py` + `studio/studio/urls.py`: `GET /studio-api/v1/m9/convert/coverage/`, `POST /studio-api/v1/m9/convert/preview/`, `POST /studio-api/v1/m9/convert/create/`. POSTs CSRF-protected; preview read-only; create returns 201 new or 200 existing (`created:false`) via `conversion_key`; errors carry exact code/status/details.
- `studio/frontend/src/convert.tsx`: shared conversion modal (preset/style choices, provenance, fit/conflict explanation + longer-preset buttons, notes, honest coverage, editable storyboard with include checkboxes/locked enforcement/quiz-reveal auto pair/headline overrides, live real preview iframe, explicit Create, Cancel, unsaved-edit prompt with Save project & continue / Use saved revision #N / Cancel).
- `m5.tsx` mounts the modal and buttons in SingleEditor/CarouselEditor and returns save success; `m6.tsx` mounts the button/modal on My Projects cards; `video.tsx` displays converted pinned provenance/notice and disables refresh; `styles.css` adds conversion modal styles.

### 4.4 Verification and local URLs

- Tests: `studio/tests/test_m9_convert.py` (9 tests; full suite 132 passed) covers all native stage builders, conversion, conflicts/selection, quiz secrecy/pairing, locked content, copy/config errors, unsupported/blocked/missing evidence, missing imagery/stale/manual copy, idempotency, pinned refresh, revisions/restore/duplicate, HTTP API/CSRF.
- M9.5 versioned gallery: `data/exports/m9/studio/M9_2026-12-21_convert_v1/gallery.html` -> `http://127.0.0.1:8000/studio-exports/m9/studio/M9_2026-12-21_convert_v1/gallery.html` (8 MP4s, source-to-Reel comparisons, screenshots, parity/mobile sheets, JSON reports).
- Local source/editor URLs and absolute MP4 paths are listed in `docs/M9.5_REVIEW.md`. M9.4 gallery remains `data/exports/m9/studio/M9_2026-12-21_studio_v1/gallery.html`; approved M9.3 v2 gallery remains untouched.
- Scope guard: **M9.5 stops before M9.6**; no mass template expansion, audio, automatic generation, render queue, publishing, deployment, push, credentials, paid services, real AI/music calls or external backend edits.


## 5. M9.6 Video Template Library (2026-12-21)

Status: M9.6 complete and awaiting review on top of M9.5 `a92798e`. Scope guard: stop before M9.7.

### 5.1 Template registry, compiler and pinning

- `studio/analytics/services/m9_video_templates.py` defines 20 templates T01-T20 (`TEMPLATE_SPECS`: exact titles, default durations, selectable durations, series scope, adaptation, components, scene order, description/tags/hook/closing/evidence requirements/default idea). Candidate rules (`candidate_template_ids`) nominate templates per idea; actual compatibility (`idea_compatibility`) compiles every nominated template at every listed duration through the real compiler.
- Single-idea compilers: T01 stat hero, T02 top-5 ranked bars, T03 top-10 split ranked bars, T04/T19 scatter analysis/outliers, T05 player vs player scatter callouts, T06/T07/T18 confirmed-fixture team/positional views, T09 recent form, T10 slope improvers, T11 team identity charts, T15/T16 career/league history + markers, T12/T13/T14 quiz/clue templates with strict secrecy + separate reveal. Show-level: T08 Three Games to Watch (three confirmed fixtures x head-to-head + positional pairs), T17 observed-history ranking race (top-8 common team pool reordered by actual wins between the two latest complete seasons), T20 weekly discoveries (anchor + two compact same-series non-quiz native stages). T06/T07/T18 fixtures must be `confirmed upcoming`; weekly discovery excludes quizzes; quiz hook/question copy and stage are guarded against answers; quiz answer appears only in the reveal stage.
- `compile_template` validates template id, allowed duration, style, idea, availability, fixtures, copy limits, minimum readable scene duration and exact total frames (`duration_seconds * 30`), producing scenes + frozen `stage_data` + `source_meta` + deterministic document through the generalized M9.5 `m9_convert._build_document(..., template_key=Txx)`. `is_stage_template_key` accepts `CV` and `T01..T20`; `m9_studio_scenes.normalize_scenes` accepts Txx with explicit series.
- `create_template_composition` persists a normal `VideoComposition` (`template_key=Txx`, pinned snapshot/frozen evidence, `editor_settings.controls={}`, initial `create` revision, provenance `template_library/template_id/template_title/adaptation/idea_ids/inspiration idea/controls/source snapshot/stale warnings/pinned_refresh_policy/source_evidence`). `m9_studio.py` serializes template compositions (`conversion.is_template/template_id/template_title`), template dataset summary, template validation/save/preview/document/restore paths, pinned refresh (`template_pinned`, HTTP 409), and `CS_Txx` render filenames/metadata. Completed renders preserve creation metadata (template/idea provenance) alongside metrics/validation.
- Deterministic copy follows M9.5 limits/exact copy validation; Wednesday orange / Sunday blue theme tokens resolved; no screenshots/stills/animations via real-time capture (native SVG/DOM `data-anim` stages only).

### 5.2 Histogram and #55 reconciliation

- `m9_convert_charts.build_histogram` renders an animated SVG histogram (`bar-v` bars, count-up labels, highlighted median bin, ticks/axis labels) from real bin evidence; `build_stat_hero` and `ranking_race` (wrapping `m9_components.build_ranked_reorder`) added; `m9_convert.SUPPORTED_CHART_TYPES` includes `histogram`; `_chart_parts` converts histogram evidence (raising `insufficient_evidence` for legacy/missing bins).
- Offline cache-only flags (`--cached-only`) were added to `manage.py sync_game_logs` and `sync_history` and their services: no network session is opened; only local cache files are imported, missing cached games are listed. `PlayerGameLog` now holds 3,829 rows from 160/170 current completed games; 10 uncached game API IDs are listed and never inferred. #55 scoring CV is population SD of exact observed game scores / scoring average (>=5 logs, minutes>0, min-minutes filter); source `cv` is never used; legacy snapshot without logs returns `blocked_missing_ingestion` (conversion `insufficient_evidence`, template `blocked_evidence`). M9.5 coverage now reports histogram supported, 0 unsupported types, 90/90 registry ideas with supported chart type; M9.6 matrix separately proves compile compatibility.

### 5.3 API and React UI

- `studio/analytics/m9_template_api.py` + URLs: `GET /studio-api/v1/m9/templates/` (q, series, duration, adaptation, tag, idea_id filters; summary counts; idea context; matrix URLs), `GET /studio-api/v1/m9/templates/<Txx>/` (detail + compatible ideas), `GET /studio-api/v1/m9/templates/for-idea/<id>/` (matrix-backed), `POST /studio-api/v1/m9/templates/preview/` (side-effect-free deterministic preview HTML/meta/scenes/evidence/warnings), `POST /studio-api/v1/m9/templates/create/` (201 composition + `/video/<id>`); CSRF-protected; `TemplateError` mapped to structured errors in template/studio/convert APIs.
- `studio/frontend/src/video_templates.tsx`: searchable 20-card grid with rendered poster/media links, facets, connected-idea context and recommended chips, detail panel with compatible ideas/duration/style/fixture controls, auto live preview iframe with play/pause/clock/scene jumps/evidence/warnings, create button; `main.tsx` adds NAV/route `/video/templates` and links from Ideas Library cards/detail; `video.tsx` adds template provenance banner/source box, pinned disabled Refresh, Data tab template summary; `styles.css` adds `.vt-*` styles.
- `studio/analytics/services/m9_template_audit.py` + `management/commands/export_m9_6_templates.py`: 90-row matrix builder/CSV, deterministic 540x960 24fps draft profile (`draft_meta_and_doc`, scaled preflight JS, draft renderer), bounded sequential resumable phases `matrix|plan|create|render-templates|render-ideas` with JSON checkpoints.
- `m9_components.py`: scatter note inset + wide right tick label clamping and stacked-share row/segment label clamping keep text inside the 868px safe width (found by 91-draft preflight; full-template saved documents unchanged).

### 5.4 Verification, gallery and preservation

- Tests: `studio/tests/test_m9_video_templates.py` 10 tests + updated `studio/tests/test_m9_convert.py` (native histogram, legacy missing log blocks, 20 supported chart types/90 registry coverage); full suite 143 passed.
- Deliverables: `data/exports/m9/templates/M9_2026-12-21_library_v1/` (`gallery.html`, `media/` 20 full 1080x1920 CFR30 MP4s, `posters/`, `idea_samples/media` 91 draft 540x960 24fps MP4s, `idea_samples/posters/`, `matrix/m9_6_idea_template_matrix.json|.csv`, `reports/` validation/parity/browser/Chrome/checkpoints, `sheets/`, `parity/`, `screenshots/`, `gallery_manifest.json`). Local URL `http://127.0.0.1:8000/studio-exports/m9/templates/M9_2026-12-21_library_v1/gallery.html`.
- Preservation: SHA-256 baseline of 5,692 prior files + 35 compositions + 26 render rows before any M9.6 writes; final audit unchanged (`ok=true`), prior M9.3 v2 / M9.4 / M9.5 galleries byte-identical. Browser QA in installed Chrome 16/16 checks, real UI export verified, Chrome playback 111/111 + served gallery page.
- Scope guard: **M9.6 stops before M9.7**; no audio, automatic generation, queue, publishing, deployment, push, credentials, paid services, real AI/music calls or external backend edits.
