# M9 Video & Reels Studio - Architecture and Technical Audit

Status: **M9.0-M9.3 complete; awaiting explicit visual approval of the six silent MP4 prototypes.**
Baseline: M8 local commit `c3cbdc4` on top of M7 `e6f9c95`. M9 is local only; no publishing, deployment, pushes, credential access, paid services, real AI/music calls or external backend edits. Hard stop after M9.3: no timeline editor, mass template UI, render farm or M9.4+ work.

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
