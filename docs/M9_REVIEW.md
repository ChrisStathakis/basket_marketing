# M9 Review - Video & Reels Studio (M9.0-M9.3)

Status: **M9.0-M9.3 complete; awaiting explicit user visual approval of the six MP4 prototypes.**
Baseline: M8 local commit `c3cbdc4` on top of M7 `e6f9c95`. M9 is a local commit on top; nothing pushed.
Scope guard: **M9.0 through M9.3 ONLY.** No M9.4+, timeline editor, mass template UI, publishing, deployment, credentials, paid services, real AI/music calls or external backend changes.
Hard stop: **Do not begin M9.4 or later work until the user explicitly approves the M9.3 visuals.**

## Final M9.3 media paths

Canonical final deliverable directory:
`D:\projects\potential_projects\videos\data\exports\m9\prototypes\M9_2026-12-21_prototypes_v2\`

Six playable MP4s (silent, 1080x1920, CFR 30 fps, H.264 High/yuv420p, CRF 19, faststart, no audio):

1. **V01 Wednesday - Who Makes Every Possession Count?** (25.0 s)
   `D:\projects\potential_projects\videos\data\exports\m9\prototypes\M9_2026-12-21_prototypes_v2\wednesday\V01_who_makes_every_possession_count.mp4`
2. **V02 Wednesday - Usage vs True Shooting** (26.0 s)
   `D:\projects\potential_projects\videos\data\exports\m9\prototypes\M9_2026-12-21_prototypes_v2\wednesday\V02_usage_vs_true_shooting.mp4`
3. **V03 Wednesday - EuroLeague's Best Shooters** (26.0 s)
   `D:\projects\potential_projects\videos\data\exports\m9\prototypes\M9_2026-12-21_prototypes_v2\wednesday\V03_euroleagues_best_shooters.mp4`
4. **V04 Sunday - Game of the Week** (24.0 s)
   `D:\projects\potential_projects\videos\data\exports\m9\prototypes\M9_2026-12-21_prototypes_v2\sunday\V04_game_of_the_week.mp4`
5. **V05 Sunday - Where the Matchup Changes** (24.0 s)
   `D:\projects\potential_projects\videos\data\exports\m9\prototypes\M9_2026-12-21_prototypes_v2\sunday\V05_where_the_matchup_changes.mp4`
6. **V06 Sunday - The Last Five Games** (24.0 s)
   `D:\projects\potential_projects\videos\data\exports\m9\prototypes\M9_2026-12-21_prototypes_v2\sunday\V06_the_last_five_games.mp4`

Playable local gallery:
`D:\projects\potential_projects\videos\data\exports\m9\prototypes\M9_2026-12-21_prototypes_v2\gallery.html`

Supporting artifacts in the same directory:
- `validation_report.json` (independent validation, `ok: true`, 6/6 passed, 0 errors, 0 warnings)
- `metadata.json` (tech specs, render timings, source data references)
- `thumbnails/V01_thumbnail.png ... V06_thumbnail.png`
- `storyboards/V01_storyboard.png ... V06_storyboard.png`
- `source_data/V01_source_data.json ... V06_source_data.json`, `source_data/index.json`
- `validation_frames/` including `overview_final_mobile.png` and per-video 390px mobile sample sheets

M9.1 design-system storyboards:
- `D:\projects\potential_projects\videos\data\exports\m9\design_system\M9_2026-12-21_storyboards\wednesday_storyboard.png`
- `D:\projects\potential_projects\videos\data\exports\m9\design_system\M9_2026-12-21_storyboards\sunday_storyboard.png`
- `...\wednesday_mobile_review.png`, `...\sunday_mobile_review.png`, `...\design_tokens.json`, `...\layout_audit.json`

Preservation note: the earlier M9.3 render iteration directory `data/exports/m9/prototypes/M9_2026-12-21_prototypes` is preserved on disk; `M9_2026-12-21_prototypes_v2` is the final canonical deliverable with refined Sunday pacing, corrected V02/V05/V06 layouts and updated storyboards. No prior M1-M8 project/export was overwritten.

---

## M9.0 - Technical audit review

### Files changed
- Added `docs/M9_ARCHITECTURE.md` (audit, dependencies, architecture, commands, performance).
- Added `docs/M9_REVIEW.md` (this document).

### Tests and results
- Toolchain probes: Python 3.12.10; Django 5.2.18; Playwright 1.55.0; Chromium 140.0.7339.16 headless launch; system Chrome installed; FFmpeg/ffprobe 9.0.2-full_build with `libx264`; Bahnschrift/Segoe UI fonts present; official C&S logo files present. CPU Ryzen 7 5700X 8c/16t; 32 GB RAM; ~61.8 GB free on D:.
- Validated bundle read without external calls: snapshot #5 (20 Dec 2026), 20 teams, 363 current players, 380 games (170 completed / 210 unplayed), 760 team-game rows, 16 weeks. Next Athens week from snapshot anchor: 21-27 Dec 2026.
- Existing projects 2-7, 9, 23-26, 72-77, 94-98, 149-150, 165 and 18 export versions preserved.

### Statistical/visual evidence
- M5/M6/M7/M8 code and legacy reels/QA scripts inspected; reusable vs rejected techniques documented in `docs/M9_ARCHITECTURE.md`.

### Performance
- Baseline probes only; no render cost yet. Expectations: 6 x ~720-780 frames at 1080x1920, stream to FFmpeg, low temp disk, ~1-3 GB browser/encoder memory.

### Limitations / next steps
- Renderer, design system, engine, six scene builders and validation pending M9.1-M9.3.

---

## M9.1 - Design system review

### Files changed
- Added `studio/analytics/services/m9_design.py`: Wednesday/Sunday theme tokens, 1080x1920 shell, safe-box layout, local official logo URI, typography, no guide overlay in scene output.
- Added initial reusable SVG builders in `studio/analytics/services/m9_components.py`.
- Added `studio/analytics/services/m9_engine.py` explicit frame runtime and still rendering.
- Added `studio/analytics/services/m9_storyboards.py` and `manage.py export_m9_storyboards`.

### Tests and results
- Static design storyboards rendered cleanly for Wednesday Stat Drop and Sunday Matchup Watch with real snapshot #5 data.
- `layout_audit.json`: 0 layout issues for both series; `guides_in_scene_document: 0`.
- Safe margins verified at exact pixels: top 180, bottom 320, left 72, right 140 (safe box x 72..940, y 180..1600).
- `test_m9.py` design tokens/logo/guide checks pass.

### Statistical/visual evidence
- Palettes verified: Wednesday `#0B1120` navy, `#F97316` orange, `#FBBF24` amber; Sunday `#081426` navy, `#38BDF8` sky, `#2DD4BF` turquoise; white text `#F8FAFC`.
- Clean review sheets inspected visually: official C&S logo retained, Bahnschrift/Segoe UI typography, high-contrast white headlines, concise English copy, source/date/sample/units visible in footer, hook complete within 1.6 s, closing question hold ~4.5 s.
- Mobile review strips at 390px-class scale inspected for readability and brand consistency.
- Design updates: hidden pre-start count-up zeros so hook frames show no fake `0.000` values; design Sunday storyboard samples final reveal after animation complete; removed stale draft storyboard directories and regenerated the canonical clean M9.1 directory.

### Performance
- Design storyboard export ~10.9 s wall time (Playwright stills + sheet PNGs).

### Limitations / next steps
- Static storyboards cover representative Wednesday/Sunday layouts; full six-video engine and evidence builders pending M9.2/M9.3.
- Contrast/typography verified visually against tokens; no separate automated WCAG contrast scanner was added.

---

## M9.2 - Reusable deterministic animation engine review

### Files changed
- Completed `studio/analytics/services/m9_components.py`: dumbbell, scatter/callouts/tracker/spotlight, ranked reorder, head-to-head, positional paired bars, last-five split line panels, plus reusable vertical bars, reference lines, text reveal, radar, heatmap, stacked bars, percentile fill, quiz reveal, outlier spotlight, highlight tracker, timeline progression and split-screen helper.
- Completed `studio/analytics/services/m9_engine.py`: `window.M9.renderFrame(frame)` runtime, layout checks, still renderer, Playwright->FFmpeg frame streaming (JPEG q96 default, PNG option), deterministic clock.
- Completed `studio/analytics/services/m9_evidence.py`: six data-driven scene/source_data builders from validated bundle; no hardcoded subjects/fixtures/dates/conclusions.
- Added `studio/tests/test_m9.py` (9 tests).

### Component coverage (19/19 supported and tested; gaps: none)
count-up; horizontal bar growth; vertical bar growth; scatter & bubble reveal; line draw; dumbbell expansion; radar; heatmap; ranking reorder with observed data; stacked bars; percentile fill; head-to-head; quiz reveal (answer absent from DOM before reveal); outlier spotlight; text reveal; highlight tracking; historical timeline progression; split-screen; reference-line reveal.

Unused in the six M9.3 videos but implemented/tested: vertical bars, radar, heatmap, stacked bars, percentile fill, quiz reveal, timeline progression, standalone split-screen helper. This is not an implementation gap; the six prototypes focus on the requested V01-V06 chart treatments.

### Tests and results
- `pytest studio/tests/test_m9.py -q`: **9 passed** after final M9.3 artifacts existed (earlier 8 passed + 1 artifact test skipped before first render).
- Determinism test: same timestamp at 30 fps and 60 fps yields identical PNG SHA-256 hash; repeated 30 fps render identical.
- Quiz reveal test: answer absent from DOM at 2 s, present at 5 s.
- Tiny video pipeline test: 6-frame JPEG-stream clip encoded via FFmpeg to H.264 1080x1920 yuv420p 30/1, one video stream, no audio.
- Negative baseline / endpoint tests: zero baseline mapping, decimal ROUND_HALF_UP formatting, exact final values, all required animation types in runtime.
- Data-driven mutation tests: forcing values/subjects/dates changes V01-V06 copy/data from the bundle; all six parity checks pass against the fixture bundle.
- Final full regression: **111 passed** (102 prior M1-M8 + 9 M9) after test-only date-hardening fixes (see M9.3 defects).

### Statistical/visual evidence
- Metrics/denominators reused from validated evidence: points per possession, allowed per possession, net per 100, usage %, true shooting %, 3PA/3P%, positional points per team possession, last-five per-game offensive_rating - defensive_rating differential.
- No ORTG-vs-DRTG scatter; V05 carries "Descriptive, not predictive"; V06 keeps both team histories and averages separate.
- Visual checks against rendered stills caught and fixed overlap/overflow/rounding defects before final render.

### Performance
- Native component screenshots at 1080x1920 benchmarked at ~5 fps PNG vs ~19 fps JPEG q96. JPEG q96 streaming selected; final H.264 CRF19 outputs visually verified.

### Limitations / next steps
- 60 fps determinism verified on sampled stills, not full 60 fps video renders (delivery is 30 fps).
- Per-process Chromium/FFmpeg peak RSS not instrumented.
- M9.3 full render pending.

---

## M9.3 - Six MP4 prototypes, validation and final review

### Files changed
- Added `m9_prototypes.py`, `m9_prototypes_gallery.py`, `m9_validate.py`, and management commands `export_m9_prototypes`, `validate_m9_prototypes`.
- Updated `m9_evidence.py`, `m9_components.py`, `m9_storyboards.py`, `m9_validate.py` with final pacing/layout/rounding/gallery validation fixes.
- Added `studio/tests/test_m9.py`; updated date-dependent tests in `studio/tests/test_m4.py` (discovery limit 90) and `studio/tests/test_m7.py` (freeze `_today` in test helper) only; no production behavior changes to M1-M8.
- Updated `docs/M9_ARCHITECTURE.md`, `docs/M9_REVIEW.md`, `docs/IMPLEMENTATION_PROGRESS.md`, `docs/TEST_REPORT.md`, `README.md`.

### Final rendered videos - exact specifications

| ID | Title | Series | Duration | Frames | Size (bytes) | Specs |
|---|---|---|---:|---:|---:|---|
| V01 | Who Makes Every Possession Count? | Wednesday | 25.0 s | 750 | 2,704,924 | 1080x1920, 30/1 CFR, H.264 High, yuv420p, CRF 19, faststart, no audio |
| V02 | Usage vs True Shooting | Wednesday | 26.0 s | 780 | 2,771,522 | same |
| V03 | EuroLeague's Best Shooters | Wednesday | 26.0 s | 780 | 2,855,706 | same |
| V04 | Game of the Week | Sunday | 24.0 s | 720 | 2,171,688 | same |
| V05 | Where the Matchup Changes | Sunday | 24.0 s | 720 | 2,323,823 | same |
| V06 | The Last Five Games | Sunday | 24.0 s | 720 | 2,241,333 | same |

All six: `faststart` box order `ftyp,moov,free,mdat`; exact decoded frame count matches expected; full decode error-free; blackdetect 0 segments; no audio stream; actual muted playback in system Chrome to `ended` succeeded at 4x for all six; 0 gallery page errors; hook fully visible at 2.0 s; takeaway/question fully visible at final; closing question hold 4.1-4.7 s; layout issues 0; guides in DOM 0; HTTP requests 0; banned public terms 0.

### Statistical evidence and parity

Snapshot #5 (20 Dec 2026) derived evidence; all six `source_data` files deep-equal fresh current-bundle evidence and passed independent parity recomputation:

- **V01:** 20 teams, 17 games each. Top 8 by net per 100: Olympiacos 1.168 scored / 1.049 allowed (+12.0), Fenerbahce 1.119/1.032 (+8.7), Panathinaikos 1.133/1.050 (+8.3), Real Madrid 1.172/1.119 (+5.3), Crvena Zvezda 1.139/1.086 (+5.3), Valencia 1.159/1.116 (+4.3), Hapoel 1.158/1.125 (+3.3), Partizan 1.082/1.055 (+2.6). 1.00 reference line; values count up to exact 3-decimal final values.
- **V02:** 189 source-qualified players with 15+ MPG (min 5 GP). Pool medians: usage 20.4%, TS 58.6%. Highlights: Hifi 37.5% usage / 54.0% TS (14 GP); Faye 75.7% TS / 12.7% usage (17 GP); Nunn 65.4% TS / 31.5% usage (11 GP). 189 points at exact (usage, TS) positions; two median reference lines; three rings/tracker visits and three callout cards.
- **V03:** 75 qualified players with 50+ three-point attempts. Top 8 by 3P%: Marius Grigonis 51.6% (64 3PA), Alberto Abalde 49.0% (51), Ish Wainright 48.1% (52), Patty Mills 46.1% (65), Sterling Brown 45.8% (59), Lonnie Walker 45.5% (55), Hugo Besson 43.9% (57), Tyson Carter 43.6% (78). Bars grow in observed 3PA order then reorder to observed 3P% order; all values exact 1-decimal accuracy.
- **V04:** Game of the Week = top M5-ranked fixture of 21-27 Dec 2026 week: **Bayern vs Olympiacos, Tue 22 Dec 2026, Round 19, Time TBC** (ranking score 81.7). Records 5-12 vs 13-4; pace 77.9 vs 74.6 possessions/40; points per possession 1.124 vs 1.168; allowed per possession 1.193 vs 1.049; net per 100 -6.9 vs +12.0 (zero baseline negative bars).
- **V05:** Same fixture; both panels share 0..0.7 points-per-team-possession scale; 6 positions x 2 bars:
  - Bayern offense vs Olympiacos allowance: Guard 0.579 vs 0.497; Forward 0.287 vs 0.376; Center 0.258 vs 0.175.
  - Olympiacos offense vs Bayern allowance: Guard 0.314 vs 0.580; Forward 0.655 vs 0.373; Center 0.200 vs 0.240.
  - Highlighted largest positive gap: Olympiacos forwards 0.655 vs Bayern allowance 0.373 (gap +0.2815). Footer states "Descriptive, not predictive".
- **V06:** Same fixture; each team's own last 5 completed games (distinct schedules/opponents):
  - Bayern: vs Baskonia +24.8, vs Maccabi -10.4, vs Paris -11.8, vs Olimpia Milano -21.0, vs Real Madrid +1.2; 5-game avg -3.5; latest +1.2.
  - Olympiacos: vs Real Madrid +20.3, vs Hapoel +32.0, vs ASVEL +21.0, vs Panathinaikos -9.6, vs Paris +9.4; 5-game avg +14.6; latest +9.4.
  - Separate average cards vs final G5 labels; shared y-scale; zero reference line; no merged or invented games.

### QA validation summary (`validation_report.json`)
- `summary`: `ok: true`, `videos_passed: 6`, `videos_failed: 0`, `errors: 0`, `warnings: 0`, `playback_ok: true`, `gallery_ok: true`.
- Gallery: 6 video elements, 6 video cards, all 6 MP4 relative sources referenced, 0 external URLs; metadata/gallery/source_data scan found 0 machine paths.
- Mobile sampled frames extracted from actual MP4s at 390x693: hook, early, mid, takeaway, final for every video; all nonblank; frame diffs confirm reveal progression; final-hold mean abs diff 0.0016-0.1876 (stable; threshold <2.0).
- Storyboards and thumbnails generated from actual delivered MP4 frames; all thumbnails 1080x1920 nonblank; storyboards 1320px review sheets.
- Actual playback verified in system Chrome (`channel: chrome`) for all six sources to `ended`, no media errors, no page errors.

### Defects found and fixed during M9
1. Count-up values visible as `0.000` before row animation start -> count elements now hidden (opacity 0) until their start time.
2. Design Sunday storyboard referenced undefined `leader_team` and sampled partial count-up numbers mid-animation -> fixed helper data and sampled completed reveal times.
3. V02 dense in-plot highlight labels overlapped reference-line labels and each other -> replaced with three dedicated callout cards below the chart while keeping exact point positions, rings, spotlight and tracker; plot height adjusted.
4. V02 y-axis label collided with tick labels and extended 1 px outside safe-left -> moved plot left edge and y-label; layout checks pass.
5. V05 axis unit label overlapped x tick labels -> removed duplicate in-SVG unit label; unit stays in footer meta and takeaway copy; tick labels clear.
6. V06 rightmost opponent label extended outside safe-right -> tightened x range for 5 game points; all labels inside safe box.
7. V06 average/subhead/takeaway rounding inconsistency (`-3.4` vs `-3.5`) -> shared Decimal ROUND_HALF_UP formatter used by components and copy; consistent `-3.5`; fixture half-case copy fixed too.
8. Sunday prototypes had long static chart dwell before takeaway -> tightened Sunday runtime to 24.0 s, takeaway 15.4 s, question 18.6 s (4.7 s final hold) and staggered reveals (V04 rows 1.8 s apart, V05 panel delay 2.2 s/stagger 1.05 s, V06 line draw 2.8 s/panel delay 2.8 s).
9. V03 storyboard reveal sampled mid-reorder -> adjusted storyboard sample times to early volume order and later accuracy order.
10. Validation gallery card-count check matched CSS class mentions as well as cards -> switched to article-tag regex; report now `has_six_cards: true`.
11. M9 artifact tests initially failed due date-dependent M4/M7 test fixtures after system date moved to 21 Dec 2026 -> test-only hardening: discovery test uses `limit=90` for include-saved/preview assertions; M7 test helper freezes `_today` to 2026-12-14. No production M1-M8 behavior changed.
12. V01 fixture half-rounding mismatch between copy `.3f` and Decimal display formatter -> all evidence copy uses shared formatter; V05/V06 source_data include fixture `status` for parity.

### Performance and resource measurements (canonical v2)
- Host: AMD Ryzen 7 5700X 8c/16t; 32 GB RAM (~13.8 GB free); D: ~61.8 GB free at audit.
- Export (six videos + thumbnails/storyboards/gallery/metadata/source_data, excluding final validation pass): **310.762 s** wall, Python CPU **27.234 s**, **4,470 frames**.
- Per-video render: V01 50.428 s (14.87 fps), V02 52.187 s (14.95 fps), V03 52.359 s (14.90 fps), V04 47.633 s (15.12 fps), V05 48.208 s (14.94 fps), V06 47.032 s (15.31 fps).
- Validation: **74.937 s** wall (including ffprobe, full decode, blackdetect, 390px frame extraction, Chrome 4x playback, contact sheets). Total export+validation ~386 s (~6.4 min).
- Disk: final directory **38,128,216 bytes (~36.4 MiB)**; six MP4s **15,068,996 bytes (~14.4 MiB)**; per-video MP4 ~2.1-2.7 MiB.
- Frame path: native 1080x1920 Playwright JPEG q96 frames streamed over pipe to FFmpeg stdin (no PNG sequence on disk); FFmpeg libx264 preset medium CRF19, yuv420p, faststart.
- Unmeasured: per-process peak RSS of Chromium and FFmpeg not separately instrumented (only Python CPU, wall-clock, output bytes, and host RAM context are reported).

### Unavailable checks / honest limitations
- No physical phone/real-device playback test; actual playback was automated in headless system Chrome at 4x muted, plus 390px sampled mobile frames and contact sheets.
- Determinism at 30 vs 60 fps verified on pixel-identical still frames; full 60 fps MP4 encodes were not produced (delivery is 30 fps).
- Audio is intentionally absent (silent prototypes); validation checks zero audio streams only. No music/AI/voice calls.
- Per-process Chromium/FFmpeg peak RSS unavailable without extra instrumentation/dependency.
- Snapshot #5 is static; 10 source-unplayed Round 18 fixtures dated 17-18 Dec remain source-unplayed and were not treated as upcoming. Sunday videos use the derived next Athens week 21-27 Dec 2026 and verified fixture 22 Dec 2026.
- All 19 animation capabilities are implemented/tested, but eight generic capabilities (vertical bars, radar, heatmap, stacked bars, percentile fill, quiz reveal, timeline progression, standalone split-screen helper) are not used in the six requested V01-V06 videos.
- Only local implementation, QA and documentation were performed; no publishing, deployment, push, credential access, paid service, real AI/music provider or external backend change.
- No explicit human visual approval yet; M9.3 is a hard stop.

### Next steps
1. User opens `gallery.html` and/or the six MP4 paths above for explicit visual approval.
2. Await user feedback/approval. Any requested edits should create a new versioned prototype directory rather than overwriting prior exports.
3. Do not start M9.4 or later scope until explicitly authorized.
