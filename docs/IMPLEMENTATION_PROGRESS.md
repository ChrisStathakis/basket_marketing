# Catch & Stats Studio - Implementation Progress

Last updated: 2026-12-21 (Europe/Athens)
Current milestone: **M9.6 - Video Template Library - complete, awaiting review**
Current phase: **Integrated searchable Video Templates library (20 native templates T01-T20) connected to the Ideas Library, compiler-confirmed 90-idea compatibility matrix, #55 native animated histogram with offline cached logs and explicit legacy blocker, 20 full production 1080x1920 exports + 91 deterministic 540x960 24fps draft QA idea samples, real Chrome browser/export/regression QA, installed Google Chrome playback, new versioned gallery, 143 passing tests and written M9.6 review**
Next action: **Review `docs/M9.6_REVIEW.md`, `docs/VIDEO_TEMPLATE_LIBRARY.md` and the new gallery (`data/exports/m9/templates/M9_2026-12-21_library_v1/gallery.html`). HARD STOP: do not start M9.7 audio or any later phase until explicitly authorized.**

## Completion summary

| Scope | Status | Acceptance |
|---|---|---:|
| M1 — Phases 0–2 | Complete | 14 / 14 |
| M2.2 — final visual polish | Approved by user | 12 / 12 |
| M3 — Phase 4A functional MVP | Complete and approved | 6 / 6 workflows + cross-cutting checks |
| M4 — Phases 4B–6 | Reviewed; gaps addressed in M4.1 | 90-row registry, chart engine, discovery, project integration |
| M4.1 - data integrity/mobile | Historical; gaps closed in M8 | M4.1 baseline 80 available, 2 partial, 8 blocked; M8 resolves all 10 rechecked IDs to 90/90 available with supported cached data |
| M5 - Phases 7-9 | Frozen at `8cee874`; M5.1 fixes applied on top | Dashboard, Matchup Center, Full Post Creator, Carousel Builder, ordered exports |
| M5.1 - Editorial quality/storytelling | Complete | Generator-driven stories, clean copy, quiz hiding/explained reveal, Sunday order/angles, 6 isolated projects, 25 slides |
| M6 - Phases 10-12 | Complete | Copy studio/validation, Export Center with native/square/story ZIP packages, local workflow/Athens calendar, 5 validation projects, 12 packages / 45 slides |
| M7 - Phase 13 | Complete at `e6f9c95` | On-demand Wednesday/Sunday generation, 60/30 concept evaluation, repeat suppression, fixture/angle workflows, 2 validation drafts, 6 packages / 30 slides |
| M8 - Phases 14-15 | Complete at `c3cbdc4`; preserved | 90/90 ideas available/rendered, independent metric audit, browser/ZIP/launcher QA, Windows install/start launchers, documentation refresh |
| M9 - Video & Reels Studio (M9.0-M9.3) | Complete and approved by user at `04c8382` | 6 silent MP4 prototypes, deterministic 19-component engine, M9.1 storyboards, validation 6/6; approved v2 retained untouched | 
| M9.4 - Video Studio & Timeline Editor | Complete, reviewed at `d748d4c` | Integrated `/video` dashboard/editor, pinned datasets, revisions, explicit refresh, autosave recovery, six browser-created/edited/exported MP4s, versioned gallery, 49/49 feature checks, 12 tests; preserved |
| M9.5 - Convert Post or Carousel to Reel | Complete, reviewed at `a92798e`; preserved | Convert actions in single/carousel editors + My Projects, editable storyboard + live preview, 15/30/45/60 presets, 3 styles, unsaved prompt, native chart/text scenes, pinned provenance, 8 browser-created/edited/exported MP4s, versioned gallery, 9 new tests; preserved |
| M9.6 - Video Template Library | Complete; awaiting review | Searchable 20-template native library connected to Ideas Library; 90-idea compiler-confirmed matrix (JSON+CSV); #55 native animated histogram from offline cached real logs with legacy blocker; 20/20 full 1080x1920 production MP4s; 91/91 validated 540x960 24fps draft idea samples (90 primary + 1 alternate); browser QA 16/16 + real Chrome playback 111/111; preservation audit ok; 143 tests; new versioned gallery; committed locally on top of `a92798e`; awaiting review; nothing pushed |
| Full roadmap M1-M9.6 | 9 milestones + M9.4/M9.5/M9.6 complete | M9.4 reviewed at `d748d4c`; M9.5 reviewed at `a92798e`; M9.6 committed locally and awaiting review; M9.7+ not started |

## M9.6 exact state

| Check | Count / result |
|---|---:|
| Templates | 20 distinct reusable native-motion templates T01-T20 with exact titles/defaults: T01 15s, T02 20s, T03 30s, T04 25s, T05 25s, T06 30s, T07 30s, T08 60s, T09 25s, T10 25s, T11 30s, T12 20s, T13 20s, T14 30s, T15 30s, T16 45s, T17 30s, T18 30s, T19 20s, T20 45s; selectable durations per template (15/20/25/30/45/60); M9.5 CV presets/styles untouched |
| Library UI / API | `/video/templates` (nav **Video Templates**, linked from `/video`, `/ideas` cards and idea detail); search + series/duration/adaptation/tag/idea filters; real rendered posters; live native preview iframe (play/pause/clock/scene jumps/evidence/warnings); create editable video; APIs `GET/POST /studio-api/v1/m9/templates/...` (list/filter, detail, for-idea, preview, create); CSRF enforced; structured errors |
| Compatibility matrix | `data/exports/m9/templates/M9_2026-12-21_library_v1/matrix/m9_6_idea_template_matrix.json` + `.csv`; 90/90 available, 90/90 compiler-confirmed compatible (60 Wed/30 Sun), 0 blocked; **373 supported** / **127 recommended** idea-template pairs; per-template supported counts: T01 90, T02 11, T03 17, T04 26, T05 14, T06 27, T07 27, T08 30, T09 5, T10 2, T11 8, T12 1, T13 1, T14 1, T15 4, T16 5, T17 6, T18 5, T19 26, T20 67 |
| #55 Night After Night | Offline cache ingestion (`--cached-only`, zero network): 160/170 completed games, 3,829 PlayerGameLog rows, 361 analytics matched, 0 quality issues; 10 uncached game API ids listed only. Population SD / scoring-average definition from exact logs (>=5 GP, minutes>0); 238 qualified players, 8 bins, median CV 0.59, Nwora 0.23 / Morgan 1.37; `m9_convert_charts.build_histogram` native animated SVG `bar-v` stage added; histogram now supported in M9.5 conversion (coverage 20 chart types, 0 unsupported, 90/90 registry ideas). Legacy snapshot without logs: `blocked_missing_ingestion` -> conversion `insufficient_evidence` / template `blocked_evidence`; source `cv` never used |
| Full production renders | **20/20** template MP4s (one per template, default idea/duration): 1080x1920 CFR 30fps H.264 High yuv420p CRF19 silent faststart via real M9.4 bounded renderer + export validation; 17550 frames / 585.0s / 62138002 B total; worker render 1064.66s, elapsed 1138.28s; poster per template; sample compositions #36-#55 editable |
| Draft idea renders | **91/91** validated draft QA MP4s (90 primary ideas + 1 alternate T12 for #84) at deterministic **540x960 24fps** H.264 High yuv420p CRF24 JPEG q84 silent faststart (clearly labelled draft QA, NOT production); 59040 frames / 2460.0s / 59937851 B; render 2566.33s, elapsed 2580.48s; every template has >=1 idea draft sample |
| Independent media QA | 111/111 ffprobe specs, exact decoded frame counts/durations within 1 frame, faststart moov-before-mdat, full ffmpeg decode clean, 0 audio streams, sampled frames nonblank & visibly distinct, no black segments. Frame parity (deterministic Chromium still vs decoded MP4 frame): full MAD 1.4251-1.8509 / corr 0.99901-0.99970; draft MAD 1.4730-2.4044 / corr 0.99896-0.99970. Safe-zone layout 0 issues across all scenes; evidence parity 20/20 templates + 91/91 samples |
| Real browser QA | Installed Google Chrome (Playwright channel=chrome): **16/16 checks PASS**, 0 page errors, 0 console errors (expected blocked 422/409 HTTP messages recorded separately); search/filters; Ideas Library -> `/video/templates?idea=55`; T01 preview clock advances; T20 idea #55 native histogram preview (8 bins/bars); T04 alternate idea/duration/style; T06 idea #46 duration conflict 422 + 60s recovery 1800f; incompatible API probe 422; T01 UI create/edit/save/reopen/lock; pinned refresh 409 `template_pinned`; **real UI export completed #49** 450f 1080x1920@30 1918712B validation ok, playback ok, download matches disk; T20 histogram composition created; synthetic stale-snapshot notice; M9.4 #16, M9.5 #34, convert preview #166/coverage, prior galleries HTTP 200; 18 screenshots |
| Installed Chrome playback | **111/111** files played start -> seek -> ended in installed Google Chrome (full 20/20, draft 91/91); served gallery page in Chrome ok=True (20 cards, 112 video elements, 90 idea rows, filter #55 ['55']); elapsed 180.2s |
| New gallery | `data/exports/m9/templates/M9_2026-12-21_library_v1/gallery.html` - local URL `http://127.0.0.1:8000/studio-exports/m9/templates/M9_2026-12-21_library_v1/gallery.html`; 352 files / 140720437 B including 20 full MP4s, 91 draft MP4s, posters, contact sheets, parity comparison sheet, 18 browser screenshots, matrix JSON/CSV, validation/parity/browser/Chrome reports, manifest. Prior M9.3 v2 / M9.4 / M9.5 galleries preserved byte-identical |
| Preservation | Pre-change baseline 5692 files + 16 compositions (#1-#35) + 17 prior renders audited: missing=0, changed=0, comp issues=0, render issues=0 -> **ok=True**. New compositions: 20 template samples #36-#55 + browser QA T01 #61, T20 #62 + synthetic stale fixture #56 |
| Tests / checks | Full `pytest -q`: **143 passed in 133.17s (0:02:13)**; `test_m9_video_templates.py` 10 new tests; `test_m9_convert.py` updated histogram/coverage tests; Django check 0 issues; `makemigrations --check --dry-run` no changes; frontend typecheck/build pass; export phases matrix/plan/create/render-templates/render-ideas bounded/resumable; preflight precheck 0 issues on 91 drafts |
| Scope guard | M9.6 only; no M9.7 audio, M9.8 automatic generation, M9.9 queue, publishing, deployment, pushes, credential access, paid services, real AI/music calls, external backend edits or external calls during matrix/render/QA; nothing pushed |

### M9.6 changes

- **Templates/compiler:** new `analytics/services/m9_video_templates.py` (20 template specs, candidate/recommendation rules, fixture/quiz/observed-history/weekly-discovery compilers, native stage adapters, exact frame allocation, pinned provenance, preview/create/catalog/compatibility); generalized M9.5 `m9_convert.py` + `m9_studio_scenes.py` for `CV` and `T01..T20`; `m9_studio.py` template serialization/save/preview/document/restore/refresh-pinned/export metadata; `m9_components.py` scatter note/tick and stacked-bar label safe-width clamps; render worker preserves creation provenance metadata.
- **Histogram/#55:** `m9_convert_charts.build_histogram`, `stat_hero`, `ranking_race` stage builders; histogram added to supported chart types/conversion; `--cached-only` offline ingestion added to `player_logs.py`, `history.py`, `sync_game_logs`, `sync_history`; real logs imported locally (160/170 games, 3,829 rows, 0 network).
- **API/UI:** new `analytics/m9_template_api.py` + URLs (list/filter/detail/for-idea/preview/create); new `frontend/src/video_templates.tsx` library page wired into nav/routes and Ideas Library links; `video.tsx` template provenance banner/source box/pinned disabled Refresh/Data tab; `.vt-*` styles.
- **Audit/export/gallery:** new `analytics/services/m9_template_audit.py` (draft profile scaler/renderer, matrix builder/CSV) and management command `export_m9_6_templates.py` (matrix/plan/create/render-templates/render-ideas with checkpoints); versioned gallery + contact sheets + parity comparison + screenshots + reports + manifest.
- **Validation/docs:** `test_m9_convert.py` updated and `test_m9_video_templates.py` added; `docs/VIDEO_TEMPLATE_LIBRARY.md`, `docs/M9.6_REVIEW.md`, updated progress/architecture/test report/known limitations/API reference/README.

## M9.5 historical exact state (preserved)

| Check | Count / result |
|---|---:|
| Convert UI | Shared `ConvertToReelModal` (`convert.tsx`) wired into SingleEditor/CarouselEditor (`m5.tsx`) and My Projects cards (`m6.tsx`); live deterministic preview iframe, editable storyboard (scene inclusion, locked enforcement, quiz/reveal pair toggle, headline overrides), explicit Create/Cancel, unsaved Save-or-saved-revision prompt |
| Presets / styles | 15s Quick Stat, 30s Standard Reel (default), 45s Extended Reel, 60s Weekly Preview; Editorial Classic (default), Punchy Social, Cinematic Calm. All four presets and all three styles exercised in every browser scenario sweep; final exports 15s #31, 30s #34/#30/#32/#33/#35, 45s #29, 60s #28 |
| Validation sources | 8 isolated real validation projects kept: #166 single stat graphic (idea:3 fresh snapshot #5), #167 five-slide Wednesday carousel (project 23 clone, stale snapshot #3), #168 three-game Sunday carousel (project 165 subset with locked slide 2 and explicit fixture order, snapshot #5), #169 player comparison (idea:31 configured, snapshot #5), #170 historical analysis (idea:10 timeline, snapshot #5), #171 quiz + separate reveal (project 96 clone, snapshot #3), #172 missing imagery (idea:3 + 2 missing asset refs, snapshot #5), #173 manually edited copy (M3 pace_vs_ppp with manual headline/subtitle/annotation, snapshot #5). Disposable #174 tested Save project & continue only (+1 save revision, no video) |
| Converted compositions | 8 new CV compositions: #34 (30s/900f/editorial, source 166), #28 (60s/1800f/editorial, 167), #29 (45s/1350f/punchy, 168), #30 (30s/900f/cinematic, 169), #31 (15s/450f/editorial, 170), #32 (30s/900f/cinematic, 171), #33 (30s/900f/editorial, 172), #35 (30s/900f/editorial, 173). Each edited (closing headline), saved, reopened with persistence verified, exported via UI |
| Eight new UI-exported MP4s | 4,248,372 B / 7,341,860 B / 5,440,302 B / 3,014,826 B / 1,866,955 B / 3,125,589 B / 4,291,366 B / 3,330,364 B (total 8,100 frames / 32,659,634 B = 31.15 MiB); silent 1080x1920 CFR 30/1 H.264 High yuv420p CRF 19 faststart; original absolute paths in `docs/M9.5_REVIEW.md` |
| Render timings | Worker render 27.019 / 50.738 / 51.083 / 53.264 / 57.265 / 57.747 / 86.38 / 112.0 s (15.59-17.74 fps effective); browser export modal waits include polling; create responses 0.19-0.29 s; no overwrites |
| Independent media validation | 8/8 ffprobe spec checks, exact decoded frame counts (900/1800/1350/900/450/900/900/900), duration within 1 frame, faststart moov-before-mdat, full ffmpeg decode clean, 0 audio streams. Real installed Google Chrome decoded 1080x1920, played from start, seeked to final second and reached ended=True for 8/8 MP4s (bundled Playwright Chromium lacks H.264 decode; logged honestly) |
| Frozen-evidence numeric parity | 8/8 PASS: paired 20-row source values (cases 1/7), 20 paired + 20 ranked rows and snapshot #3 values (case 2), split-bar + 3 scatter + paired rows with locked scene preserved (case 3), 22-point player scatter + callout values (case 4), 10-season timeline series/x labels/band/final 72.8-74.9 values (case 5), 3 clue texts + answer absent from quiz scene/slice and present only in reveal (case 6), storyboard override + manual subtitle/annotation preserved (case 8) |
| Preview/export parity | Full-res deterministic preview vs decoded MP4 RGB MAD 1.3077-1.9835 across start/mid/end; luma correlation 0.99901-0.99971; 24/24 sampled frames within thresholds; parity/mobile sheets in gallery |
| Safe box / mobile text | Browser preflight layout check 0 issues on every settled frame across all 8 reels; 0 network requests in documents; smallest visible essential text 16-18 px @1080 (brand micro-labels excluded; ~5.3-6.0 CSS px at 360w); phone-scale exported frames saved under `parity/` |
| Cross-cutting browser checks | 15s conflict + suggested 30s (case 1), 45/30/15 conflicts + 60 fits (case 2), 30 conflict + 45 fits + locked disabled/checked row (case 3), 15 conflict + 30 fits (case 6), scene deselect/Include all (case 1), quiz/reveal pair auto-toggle (case 6), stale snapshot warnings (cases 2/6), missing imagery fallback tile (case 7), storyboard headline overrides (cases 1/8), unsaved prompt Cancel + Use saved revision #292 without mutation (case 8 source), Save project & continue (disposable #174), UI idempotency reopened existing #34 (HTTP 200 created:false same id), invalid-config browser probes 9/9 expected statuses/codes, source/revision/export preservation audit pass |
| New gallery | `data/exports/m9/studio/M9_2026-12-21_convert_v1/gallery.html` (108 files / 63,867,363 B = 60.91 MiB): gallery, 8 UI-downloaded MP4 copies, start/mid/end posters, source-to-Reel comparison composites, source/modal/converted/reopened/export screenshots, parity & phone-frame sheets, reports. Local URL `http://127.0.0.1:8000/studio-exports/m9/studio/M9_2026-12-21_convert_v1/gallery.html`. M9.4 gallery preserved |
| Preservation | All eight validation sources #166-#173 state hashes, revision lists, updated_at and names unchanged; original projects (25 <= id 165 incl. 23/24/25/95/96/97/165) unchanged; non-CV compositions/render rows unchanged; 18 export versions before/after; renders 9 -> 17 (+8, duplicate QA renders cleaned); CV comps 0 -> 8; snapshot #5 current; disposable #174 only gained its prompt-save revision |
| Tests / checks | `studio/tests/test_m9_convert.py`: **9 passed**; full suite **132 passed** (113.98s); Django check 0 issues; `makemigrations --check --dry-run` no changes; `migrate --check` clean (migration `content.0009` applied); frontend typecheck/build pass; real browser QA 8/8 + post-QA OVERALL True; real Chrome playback 8/8 |
| Scope guard | M9.5 only; M9.6 mass expansion, audio, automatic generation, queue, publishing, deployment, pushes, credentials, paid services, real AI/music calls and external backend edits were not started; nothing pushed |

### M9.5 changes

- **Models/provenance:** `VideoComposition.source_project/source_revision/source_meta/conversion_key` + migration `content.0009_videocomposition_conversion_source`; converted reels reuse M9.4 composition/revision/render lifecycle, pinned refresh returns 409 `converted_pinned`, duplicates clear `conversion_key`.
- **Compiler/stages:** new `m9_convert.py` (presets/styles, source/revision loading, missing imagery, copy cleaning/validation, native scene compilation, chart chunking, minimum-duration exact frame allocation, conflict/suggestion reasons, selection/locked/quiz-pair validation, idempotency, converted document builder, state helpers) and `m9_convert_charts.py` (native animated SVG/HTML stages for 19 chart types + M3 templates); `m9_components.py` optional quadrant labels; `m9_studio_scenes.py` `source_key` + CV explicit series.
- **Service/API:** CV branches in `m9_studio.py` (serialize, dataset summary, validate/save, preview/document, restore, duplicate, refresh refusal, render filename/metadata); new `m9_convert_api.py` + URLs (`coverage/`, `preview/`, `create/`), CSRF protected, structured errors.
- **UI:** new `convert.tsx` modal wired into single/carousel editors + My Projects; `video.tsx` converted provenance banner/source box, disabled Refresh, converted data summary/notice; `video.tsx` export auto-start guard prevents duplicate export requests from double clicks; `styles.css` conversion modal styling.
- **Evidence/docs:** new M9.5 gallery (`M9_2026-12-21_convert_v1`) with 8 MP4s/comparisons/parity/reports; `docs/M9.5_REVIEW.md`; updated progress/architecture/test report/README. M9.4 gallery, six M9.4 compositions/exports, approved M9.3 v2 and M1-M8 preserved.

## M9.4 historical exact state (preserved)

| Check | Count / result |
|---|---:|
| Video Studio UI | `/video` dashboard + `/video/<id>` editor integrated in existing React app/nav; approved examples retained for comparison |
| Persistence | `VideoComposition`, `VideoCompositionRevision`, `VideoRenderVersion`; migration `content.0008` applied; compact pinned datasets; 8 validation compositions kept (final six + refresh/renderer-error + editor features) |
| Six browser workflows | V01 comp #16, V02 #17, V03 #19, V04 #15, V05 #20, V06 #21 — each created from template card, renamed, data controls + timing + close transition edited, previewed, manually saved, reloaded/reopened, exported via Export modal, downloaded and played in-modal |
| Six new UI-exported MP4s | 23.80s/714f/2,903,177 B; 25.00s/750f/3,079,806 B; 25.00s/750f/3,002,199 B; 23.20s/696f/2,621,570 B; 23.40s/702f/2,725,570 B; 23.40s/702f/2,628,914 B — total 4,314 frames / 16,961,236 B (~16.18 MiB); 1080×1920, CFR 30 fps, H.264 High, yuv420p, CRF 19, faststart, no audio |
| Render timings | Worker render 45.003 / 45.771 / 46.623 / 43.766 / 43.148 / 42.843 s (15.87–16.39 fps effective); full browser workflow 74.56 / 75.13 / 76.31 / 73.51 / 72.23 / 71.56 s |
| Independent media validation | 6/6 all ffprobe spec checks, exact decoded frame counts, duration within 1 frame, faststart `ftyp,moov,free,mdat`, full decode error-free, 0 audio streams; gallery Chrome playback 6/6 ended |
| Data parity | 6/6 pinned dataset equals fresh snapshot #5 bundle dataset; derived copy reconciliation passes; only V01 data.headline is manual (“Scored vs allowed, every possession”); fixture/threshold/window changes auto-update copy |
| Preview/export parity | Full-res preview↔MP4 mean abs RGB diff 1.356–1.425 start, 1.578–1.807 mid, 1.850–1.975 end; luma correlation 0.99924–0.99974; UI preview iframe↔scaled MP4 diff 6.56–7.70 |
| Scene boundaries | Browser UI checks 6/6 exact frame boundaries (V01 f527→f528, V02/V03 f569→f570, V04 f515→f516, V05/V06 f521→f522), data→close scene switch; selected-scene playback stops at end |
| Browser feature QA | 49/49 checks on composition #27: frame seek/step/keyboard, play/pause, zoom, timeline scrub, drag/Alt-key reorder, add/duplicate/remove scene, lock enforcement + persistence, timing/style/copy edits, undo/redo, manual save/reopen, revision restore, autosave failure + local draft recovery, invalid config block, refresh cancel/apply + stale warning + manual preservation, dashboard rename/duplicate/resume |
| Renderer error QA | Separate local server with invalid `M9_FFMPEG` produced actionable error UI + Retry (`Could not start FFmpeg… Verify FFmpeg is installed with libx264 support or set M9_FFMPEG…`); failed outputs kept in unique folders with `error.txt`; concurrent render rejected (409) |
| New gallery | `data/exports/m9/studio/M9_2026-12-21_studio_v1/gallery.html`; local URL `http://127.0.0.1:8000/studio-exports/m9/studio/M9_2026-12-21_studio_v1/gallery.html`; 113 files / 51,016,090 bytes (~48.65 MiB) incl. media copies, posters, screenshots, parity sheets/frames, JSON reports, validation/metadata |
| Tests | `studio/tests/test_m9_studio.py`: **12 passed**; full suite **123 passed** (111 prior + 12 M9.4) |
| Django / frontend / workspace | check 0 issues; makemigrations no changes; migrate --check clean; `verify_workspace` ok/errors [] (only pre-existing R14 gaps); frontend typecheck/build pass |
| Approved M9.3 v2 | Six MP4s/gallery/metadata/thumbnails/storyboards/source_data untouched; independent `validate_m9_prototypes` recheck 6/6 passed 0 errors 0 warnings (its validation_report timestamp refreshed) |
| Preservation | Projects count 25 / max id 165, validation projects 94–98/149/150/165, 18 export versions, jobs 18/19/31, snapshot #5 current; M1–M8 workflows preserved; nothing pushed/published/deployed |

### M9.4 changes

- **Models/persistence:** `VideoComposition` pinned snapshot + compact dataset + editable scenes/editor settings + stale flags; `VideoCompositionRevision` full state payloads for create/save/autosave/rename/duplicate/restore/pre-refresh/data-refresh/lock; `VideoRenderVersion` progress/status/error/unique output/validation metadata.
- **Data/scenes:** `m9_studio_data.py` (compact datasets, strict controls, exact insufficient-data messages, dataset diff); `m9_studio_scenes.py` (copy derivation, manual-edit reconciliation, refresh sync/stale warnings, style/timing validation, deterministic multi-scene composition document + runtime + preflight layout JS).
- **Engine:** `m9_engine.py` composition preflight/render/stills/inspection using the same streaming JPEG→FFmpeg pipeline; actionable FFmpeg startup/pipe errors; M9.3 API preserved.
- **Service/API:** `m9_studio.py` + `m9_studio_api.py` + URLs: CRUD, rename/duplicate, save/autosave, revisions/restore, preview/document, refresh diff/apply, bounded single background render worker with progress reporter thread and post-encode validation, download/download guards, CSRF; `/studio-exports/m9/` static serving.
- **Frontend:** `video.tsx` dashboard/editor + timeline + properties tabs + preview iframe + safe-zone overlay + undo/redo + autosave/local recovery + revision restore + refresh diff modal + export modal with progress, playback, download, validation frames; NAV/routes `/video` and `/video/<id>`; styles.
- **Docs/review:** added `docs/M9.4_REVIEW.md` with per-template acceptance matrix, paths, timings, defects, limitations; updated architecture/progress/test report/README.

### M9.3 historical state (approved, preserved)

M9.3 was explicitly approved by the user as the visual direction and remains at local commit `04c8382`. Its canonical gallery is `data/exports/m9/prototypes/M9_2026-12-21_prototypes_v2/gallery.html`; earlier M9.0–M9.3 details below are retained as historical record. M9.4 did not modify any approved v2 video/gallery/metadata/thumbnail/storyboard/source_data file.

## M9.3 historical exact state

| Check | Count / result |
|---|---:|
| M9 prototype videos | **6**: V01-V03 Wednesday, V04-V06 Sunday; silent, 1080x1920, CFR 30 fps, H.264 High/yuv420p, CRF 19, faststart |
| Durations / frames | V01 25.0 s/750; V02 26.0 s/780; V03 26.0 s/780; V04 24.0 s/720; V05 24.0 s/720; V06 24.0 s/720 (**4,470 frames total**) |
| MP4 sizes | 2,704,924 / 2,771,522 / 2,855,706 / 2,171,688 / 2,323,823 / 2,241,333 bytes; total 15,068,996 bytes (~14.4 MiB) |
| Canonical output | `data/exports/m9/prototypes/M9_2026-12-21_prototypes_v2/` (earlier `M9_2026-12-21_prototypes` preserved) |
| Gallery / validation / metadata | `gallery.html` (6 playable videos, relative paths, no external URLs); `validation_report.json` `ok:true` 6/6 passed 0 errors 0 warnings; `metadata.json` |
| Source data | 6 per-video `source_data/V0*_source_data.json` + index; deep-equal fresh snapshot #5 evidence; independent parity recomputation passed |
| Thumbnails / storyboards / mobile QA | 6 thumbnails (1080x1920), 6 storyboards (1320px sheets), 5 sampled 390x693 mobile frames per video + mobile contact sheets + `overview_final_mobile.png` |
| Playback / decode / faststart / blackdetect | Actual Chrome playback to `ended` at 4x muted 6/6; full `ffmpeg -v error` decode 6/6; faststart `ftyp,moov,free,mdat` 6/6; 0 blackdetect segments; 0 audio streams |
| Layout / copy / guides | 0 layout issues; 0 guides in DOM; 0 HTTP requests during scene render; 0 banned public terms; hook complete by 2.0 s; final hold 4.1-4.7 s |
| Snapshot / fixture | Snapshot #5 (20 Dec 2026, 2026-2027); 20 teams, 363 players, 170 completed/210 unplayed games; Sunday fixture Bayern vs Olympiacos Tue 22 Dec 2026 Round 19 Time TBC (top M5-ranked fixture of next Athens week 21-27 Dec) |
| M9.1 design storyboards | `data/exports/m9/design_system/M9_2026-12-21_storyboards/`: Wednesday/Sunday clean storyboard + mobile review PNG/HTML, `design_tokens.json`, `layout_audit.json` (0 issues) |
| M9 tests | `studio/tests/test_m9.py`: **9 passed**; full suite **111 passed** (102 prior + 9 M9) |
| Django / frontend / workspace | check 0 issues; no changes detected by makemigrations; migrate --check clean; `verify_workspace` pass (only pre-existing R14 gaps); frontend typecheck/build pass |
| Render performance (canonical v2) | Export 310.762 s wall for 4,470 frames; per video 47.0-52.4 s (~14.9-15.3 fps); Python CPU 27.234 s; validation 74.937 s; output dir 38,128,216 bytes (~36.4 MiB) |
| Resource note | Wall-clock, Python CPU, output disk measured; per-process Chromium/FFmpeg peak RSS not separately instrumented |
| Preservation | M1-M8 code behavior preserved; existing projects/exports/assets/archive untouched; date-only test robustness fixes in test_m4/test_m7; user project 165 and all prior validation projects preserved |

### M9 changes

- **M9.0 audit:** `docs/M9_ARCHITECTURE.md` documents M5/M6/M7/M8 inspection, legacy reels/QA reusable techniques vs rejected patterns, toolchain (Playwright Chromium, local fonts, FFmpeg/ffprobe with libx264), hardware/disk expectations, architecture and reproducible commands.
- **M9.1 design:** `m9_design.py` portrait shell with safe margins top 180/bottom 320/left 72/right 140, exact Wednesday/Sunday palettes, official local C&S logo, clean white type, guides never exported; `m9_storyboards.py` + `export_m9_storyboards` produce clean M9.1 storyboards and mobile review sheets.
- **M9.2 engine:** `m9_components.py`/`m9_engine.py` deterministic frame clock (`renderFrame(frame)` pure from frame/fps/scene/evidence), native SVG/HTML/CSS component animations (19/19 required capabilities implemented+tested; no gaps), explicit exact endpoints, shared scales/zero baselines, count-up/ranking reorder/line/radar/heatmap/stacked/percentile/quiz/timeline/split-screen/reference lines, no moving screenshots; Playwright JPEG q96 frames streamed to FFmpeg stdin.
- **M9.3 delivery:** `m9_evidence.py` data-driven V01-V06 scene/source_data builders; `m9_prototypes.py` + `export_m9_prototypes` render six MP4s, thumbnails, storyboards, gallery, metadata, source_data and run `m9_validate.py`; standalone `validate_m9_prototypes`; six playable silent MP4s and gallery delivered under `M9_2026-12-21_prototypes_v2`; final review in `docs/M9_REVIEW.md`; hard stop for explicit user visual approval.

## M8 history

M8 remains complete at `c3cbdc4`; the M8 exact state below is preserved as historical record. M9 did not modify M8 exports, validation projects, launchers or archive.

## M8 exact state

| Check | Count / result |
|---|---:|
| Canonical ideas registered | **90** (60 Wednesday / 30 Sunday) |
| Availability | **90 available full** / **0 partial** / **0 blocked** / **0 implementation gaps** |
| M4.1 blocked/partial IDs rechecked and resolved | **10** (#15, #16, #32, #35, #51, #52, #55, #56, #57, #78) |
| M8 audit renders | **90 / 90** at 1080x1350 + 90 phone-width 390x488 previews + 90 HTML; 0 overflow, 0 clipped SVG text, 0 banned public-copy, 0 render failures |
| Chart families accessible | **20 / 20** (19 renderer functions, 17 base primitives, 3 alternates); ORTG-vs-DRTG scatter violations 0 |
| Backend tests | **102 passed** (M8 adds 10 in `test_m8.py`; test_m4 21; test_m5 5; test_m6 9; test_m7 14) |
| Django checks / pending migrations | 0 issues / none (new migration `analytics.0002_playergamelog`) |
| Frontend typecheck / build | pass / pass |
| Browser QA | full fresh Wednesday/Sunday flows; 10 QA scenarios; 0 normal console errors (1 expected synthetic 503); 0 broken images; 12/12 mobile routes 390px no overflow; 28 screenshots |
| Validation ZIP audit | **18 / 18** ZIPs / **75 slides** (projects 94-97, 149-150 x native/square/story; project 98 preserved with 0 exports) passed CRC/order/dimensions/captions/alt/public validation/quiz pre-reveal |
| Player log ingestion | 160/160 completed games; 3,829 raw rows; 3,599 participating rows (230 zero-minute DNP excluded); 311 players; 0 quality issues; 161 bounded first-run requests; cached rerun 0 requests |
| Active analytics ingestion | 361 rows; 361 matched; 295 nonzero ast_pct; zeros preserved as real zeros |
| Windows launcher verification | isolated clean workspace with spaces: install exit 0; relaunch/reuse same PID; stop/restart persistence; safe DB backup; port-conflict/missing-venv/missing-DB errors exit 1 actionable |
| Temp browser projects cleaned | 161-164 removed; validation projects 94-98, 149-150 preserved untouched |

### M8 changes

- **Phase 14 data/audit:** added `PlayerGameLog` model + `sync_game_logs` bounded cached ingestion (active-season analytics + one request per completed game with quality reconciliation); bundle now carries exact `player_game_logs` and center three-attempt rate history; resolved #15/#16/#32/#35/#51/#52/#55/#56/#57/#78 with real supported data; kept honest missing-cache blocks (tested synthetically); added `export_m8_audit` producing machine-readable matrix JSON/CSV + 90 renders + gallery + summary; independent metric verification tests in `test_m8.py` (PPP/positional denominators, shooting totals, quarter/OT reconciliation, rolling form, transfers, history, fixtures/dedup/Athens dates/double rounds, filters, ORTG/DRTG guard).
- **Phase 14 UI/QA:** clearly separated local snapshot revalidation (0 external calls) from explicit live sync in M7 wizards and Data Manager with direct `Data Manager - Live sync ->` path; fixed ranked-bar fills, line-series edge/final label clipping, slope label margins, duplicate surname line labels, #78 wording, quiz/clue alt prefix; verified full fresh Wednesday/Sunday flows, editing/copy/locks/regeneration/revisions/save/reopen/calendar/export/ZIP re-download, 10 QA scenarios, quiz leak safety, empty week, failure/retry/cancellation/duplicate prevention, mobile 390px and legacy routes.
- **Phase 15 Windows packaging:** root `install_studio.bat` and `start_studio.bat`; helpers `tools/install_studio.py`, `tools/start_studio.py`, `tools/serve_studio.py`; pinned pip/npm deps, isolated `.venv`, npm ci/typecheck/build, Playwright Chromium verification, SQLite online backup before migrations, Django checks/migrate --check; loopback-only waitress start, prerequisite/database readiness, bounded health check, already-running reuse, actionable port-conflict/missing-dependency errors, default-browser open, runtime PID/log metadata; health endpoint adds `service`, `ready`, `database.pending_migrations`; alternate local port CSRF trust via `STUDIO_PORT`.
- **Docs:** rewrote README, added INSTALLATION, USER_GUIDE, CONTENT_LIBRARY, TEMPLATE_GUIDE, BACKUP_RESTORE, refreshed DESIGN_SYSTEM, ARCHITECTURE, API_REFERENCE, METRIC_DICTIONARY, KNOWN_LIMITATIONS, TEST_REPORT and this progress file; added final `docs/M8_REVIEW.md` with M1-M8 acceptance matrix and readiness verdict.

## M5 exact state

> Historical M5 baseline table (superseded for current counts by M6/M7/M8 sections above).

| Check | Count / result |
|---|---:|
| Registered canonical ideas preserved | **90** |
| Availability preserved | **80 available / 2 partial / 8 blocked / 0 absent calculators** (M5 baseline; M8 current: 90/0/0/0) |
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
- M8 temporary browser/retry projects 161-164 and their jobs/exports were cleaned after QA; validation projects 94-98, 149-150 and 18 export versions / 75 slides remain unchanged and were independently re-audited. M8 browser evidence: `data/exports/m8/M8_2026-12-14_qa/` (`browser_validation.json`, `zip_audit.json`, `launcher_verification.json`, 28 screenshots).
- M8 audit machine-readable matrix/gallery: `data/exports/m8/M8_2026-12-15_audit/` (`matrix.json`, `matrix.csv`, `summary.json`, 90 renders + 90 phone previews + 90 HTML, `gallery.html`, `M8_audit_gallery_2026-12-15.png`).
- `data/history/raw/` and `data/history/game_logs/` are local, gitignored caches; `data/backups/` and `data/runtime/` are local/gitignored launcher artifacts.

## Test results

| Check | Result |
|---|---|
| `pytest -q` | **143 passed (133.17s (0:02:13))** (M1-M9.6) |
| `test_m9.py` | **9 passed** |
| `test_m9_video_templates.py` | **10 passed** (M9.6 template library) |
| `test_m9_convert.py` | **10 passed** (M9.5 + native histogram/legacy blocker + coverage update) |
| `manage.py export_m9_6_templates` | matrix (90 rows, 373 supported pairs) / plan / create (20 sample comps) / render-templates (20 full 1080x1920 30fps) / render-ideas (91 draft 540x960 24fps); checkpoints + reports |
| `manage.py sync_game_logs --cached-only` | 160/170 cached games imported, 3,829 rows, 0 quality issues, 10 uncached listed, 0 network requests |
| `manage.py sync_history --cached-only` | 10 cached completed seasons imported, 0 network requests |
| M9.6 post-QA + Chrome playback | 111/111 MP4 media/parity/layout/evidence checks PASS; installed Chrome 111/111 playback PASS + served gallery page ok |
| `test_m4.py` | **21 passed** |
| `test_m5.py` | **5 passed** |
| `test_m51.py` | **5 passed** |
| `test_m6.py` | **9 passed** |
| `test_m7.py` | **14 passed** |
| `test_m8.py` | **10 passed** |
| `manage.py export_m9_storyboards` | Wednesday/Sunday clean storyboards + mobile review; 0 layout issues; guides 0 |
| `manage.py export_m9_prototypes` | 6 silent MP4s; validation `ok:true`, 6/6 passed, 0 errors; 4,470 frames; 310.8 s export + 74.9 s validation |
| `manage.py validate_m9_prototypes --dir ...` | standalone validation command verified on canonical v2 directory |
| `manage.py sync_game_logs` | 160/160 completed games, 3,829 rows, 0 quality issues, bounded cached requests |
| `manage.py export_m8_audit` | 90/90 available + rendered, 0 failures, 20/20 families, 0 ORTG/DRTG scatter violations |
| `manage.py export_m7_gallery` | 2 validation projects / 6 export versions / 30 slides / gallery + manifest (preserved) |
| `manage.py export_m6_gallery` | 5 validation projects / 12 export versions / 45 slides / gallery + manifest (preserved) |
| `manage.py export_m51_gallery` | 6 projects / 25 ordered slides / before-after gallery + manifest (preserved) |
| `manage.py export_m5_gallery` | 4 projects / 18 ordered slides / gallery + manifest (preserved) |
| `manage.py check` | 0 issues |
| `manage.py makemigrations --check --dry-run` | No changes detected (new `analytics.0002_playergamelog` applied) |
| `manage.py verify_workspace` | Pass; only pre-existing R14 gaps |
| `manage.py build_m3_gallery` | 6/6 M3 exports (historical) |
| `npm.cmd run typecheck` | Pass |
| `npm.cmd run build` | Pass |
| `manage.py export_m4_matrix` | historical v12 preserved: 90 - 80 - 2 - 8 - 0 - 82/82 - 0 failures |
| M8 ZIP audit (validation projects) | 18/18 ZIPs, 75 slides passed |
| M8 isolated Windows install/start | passed (see `docs/TEST_REPORT.md` and `launcher_verification.json`) |

Browser validation: M5 baseline dashboard/Matchup Center/editor flows; M5.1 dashboard (4 status cards, 2 action cards, 4 discoveries, 6 recent rows), Matchup Center (20 fixtures, 3 suggestions, Time TBC), duplicated Wednesday editor lock/edit/reorder/save/revisions/snapshot/preview/export workflow, quiz preview 3 dots with clean cover/question and explained reveal, single editor preview, 390px dashboard, Matchup Center, carousel, quiz, single, Create, Ideas and Discovery routes all scrollWidth 390 with zero horizontal overflow and no console errors. M6 browser validation: dashboard M6 panel; `/projects` search/filter/history/duplicate/archive/restore; project 94 plan bar/copy studio/manual caption/5 alt fields/3 export versions/preview 5; temp copy hand edit persistence + manual badge + unsupported `99.9` warning; temp square UI export 13 files verified + ZIP HTTP 200; project 97 single status/alt; project 96 quiz pre-reveal clean + reveal alt answer; `/exports` filters/re-download; calendar week 7 days / month 35 cells December 2026 / UI assign A+B 2027-02-10 / duplicate warning present + dismissed / unschedule; M3 project 2 and M5.1 project 72 smoke; all six M6 390px routes scrollWidth 390; 0 console errors. All 45 M6 validation slides/ZIPs checked, 15 phone previews and selected native/square/story PNGs plus gallery inspected; all 25 M5.1 native/phone PNGs and earlier gallery inspected previously. M7 browser validation (fresh desktop session per workflow): dashboard/create/Matchup Center visible Generate actions; Wednesday 5 distinct candidates with previews/key figures/sample/filters/source/reasons, stats 60 evaluated / 8 blocked / 2 partial / repeat suppression list, Refresh validated data mode `refreshed_local` snapshot #3 external calls 0, alternate candidate selected, progress observed -> Draft job #21 (5 slides, validation passed), caption edit save/reload persisted + manual badge, M6 native export UI ZIP 486532 bytes/13 files verified; Sunday default publication Sunday 2026-12-13 -> Mon 14–Sun 20 Dec, double round rounds 17+18, 20 verified/0 excluded, 18 weeks including empty, empty week 2027-02-14 state, remove/reorder/restore selection, 30 evaluated/30 supported per fixture, alternate angle 48->41 + preview refresh, job #22 Draft 6 slides preserving fixture order/date/round/Time TBC, copy 3 alternatives + distinct IG/FB + 6 alts + clean validation, M6 native export UI ZIP 613286 bytes/14 files verified; regression Matchup Center + M6 project 94; all six 390px routes (dashboard, create, both generate pages, projects 149/150) scrollWidth 390; 0 console errors. All 6 M7 ZIPs/30 slides verified; 10 M7 phone previews and selected native/square/story PNGs plus gallery (1860x4957) and screenshots inspected. Temp browser projects 155/156 cleaned. M9.6 browser validation: installed Google Chrome via Playwright channel=chrome, 16/16 checks pass, 0 page/console errors (expected blocked 422/409 HTTP console messages recorded separately): library 20 cards, search quiz -> T12/T13/T14, filters series Sunday 13 / duration 60 / adaptation quiz / scatter / idea #55 -> T01,T20, `/ideas` Night After Night -> `/video/templates?idea=55`, T01 preview clock advances, T20 idea #55 native histogram preview 8 bins/bars, T04 alternate idea/duration/style, T06 idea #46 30s duration_conflict 422 + 60s recovery 1800f, incompatible API 422, T01 create/edit/save/reopen/lock, pinned refresh 409 template_pinned, real UI export render #49 450f 1080x1920@30fps validation+playback ok download matches disk, T20 histogram composition created, synthetic pinned stale-snapshot notice, M9.4 #16 / M9.5 #34 editor + convert preview #166/coverage + prior galleries 200; 18 screenshots; installed Chrome playback 111/111 + served gallery page ok=True.

## Known limitations

Full current list with per-ID residual limitations is maintained in `docs/KNOWN_LIMITATIONS.md` and summarized in `docs/M8_REVIEW.md`. Current headline limitations:

1. **Cache dependency for formerly blocked ideas:** #15/#16/#35/#51/#52/#55/#56 need bounded cached game logs (`manage.py sync_game_logs`); #57/#78 and other historical ideas need completed-season history (`manage.py sync_history`). Without caches they return honest missing-ingestion blocks (tested synthetically) instead of estimates.
2. **M8 workspace has 0 blocked/partial canonical ideas:** all 10 M4.1 blocked/partial IDs are resolved using supported data; residual constraints are definitions/sampling caveats, not missing calculators.
3. **Overtime source flag:** `extra_periods` is 0 on 9 overtime games in snapshot #3; Studio detects OT from final points minus regulation quarter sum, records regulation/OT points and excludes OT from quarter/half split ideas with disclosure; no extra-period scores are invented.
4. **#57 definition:** player-level season-over-season points-per-game change across latest two completed seasons; players matched by source player id across teams; multi-team seasons combined weighted by games played.
5. **#78 definition:** center 3PA and assists per team game by season from source Center rows; completed seasons only.
6. **Source CV is never scoring variation; derived games played is never an exact share denominator; zero-minute DNP rows excluded from game-log participation.**
7. **Three alternate chart treatments** (rolling lines -> line series, quadrant -> scatter, timeline -> line series) are not independent primitives; 20 families, 19 renderers, 17 primitives.
8. **Local-only Studio:** single-user loopback; no publishing, external scheduling, cloud packaging, deployment, credentials exposure, paid services, real AI calls or external backend changes.
9. **Data Manager live sync vs local revalidation:** M7 wizard refresh is local-only (0 external calls); explicit live sync is Data Manager -> Sync data (new projects only; frozen projects keep bundles).
10. **Deterministic copy only; phone previews are review artifacts outside ZIPs; tip times Time TBC; verified history conditional; pre-existing R14 legacy assets/docs missing.**
11. **Launcher browser-open test note:** default-browser opening uses standard-library `webbrowser.open` with verified loopback URL; automated launcher checks used `--no-browser` to avoid desktop windows.
12. **Fresh clean workspace:** installer/start create schema and launchers; Data Manager Sync data + `sync_history` + `sync_game_logs` are required to populate basketball data.
13. **M9.6 template compatibility vs rendering:** compatibility is compiler dry-run at listed durations (373 supported idea-template pairs); only 20 full template defaults (1080x1920 30fps) + 91 draft idea samples (540x960 24fps, clearly labelled draft QA, not production) were rendered. Other ideas/durations/styles/fixtures preview/edit/export on demand.
14. **M9.6 #55 cached logs:** 160/170 completed games locally cached; 10 uncached API game ids listed and never inferred. Legacy snapshots without player logs explicitly block #55 (`blocked_missing_ingestion`); source `cv` is never used.
13. **M9.6 template compatibility vs rendering:** compatibility is compiler dry-run at listed durations (373 supported idea-template pairs); only 20 full template defaults (1080x1920 30fps) + 91 draft idea samples (540x960 24fps, clearly labelled draft QA, not production) were rendered. Other ideas/durations/styles/fixtures preview/edit/export on demand.
14. **M9.6 #55 cached logs:** 160/170 completed games locally cached; 10 uncached API game ids listed and never inferred. Legacy snapshots without player logs explicitly block #55 (`blocked_missing_ingestion`); source `cv` is never used.
13. **M9.6 template compatibility vs rendering:** compatibility is compiler dry-run at listed durations (373 supported idea-template pairs); only 20 full template defaults (1080x1920 30fps) + 91 draft idea samples (540x960 24fps, clearly labelled draft QA, not production) were rendered. Other ideas/durations/styles/fixtures preview/edit/export on demand.
14. **M9.6 #55 cached logs:** 160/170 completed games locally cached; 10 uncached API game ids listed and never inferred. Legacy snapshots without player logs explicitly block #55 (`blocked_missing_ingestion`); source `cv` is never used.
13. **M9.6 template compatibility vs rendering:** compatibility is compiler dry-run at listed durations (373 supported idea-template pairs); only 20 full template defaults (1080x1920 30fps) + 91 draft idea samples (540x960 24fps, clearly labelled draft QA, not production) were rendered. Other ideas/durations/styles/fixtures preview/edit/export on demand.
14. **M9.6 #55 cached logs:** 160/170 completed games locally cached; 10 uncached API game ids listed and never inferred. Legacy snapshots without player logs explicitly block #55 (`blocked_missing_ingestion`); source `cv` is never used.

## Resume protocol

Read `docs/M9.6_REVIEW.md`, `docs/VIDEO_TEMPLATE_LIBRARY.md`, `docs/M9.5_REVIEW.md`, `docs/M9_ARCHITECTURE.md` (sections 3-5), `docs/KNOWN_LIMITATIONS.md`, `docs/M8_REVIEW.md` and prior milestone reviews, this file. Run:

```powershell
.\.venv\Scripts\python.exe studio\manage.py check
.\.venv\Scripts\python.exe studio\manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pytest studio\tests\test_m9_video_templates.py -q
.\.venv\Scripts\python.exe -m pytest studio\tests\test_m9_convert.py -q
npm.cmd --prefix studio\frontend run typecheck
npm.cmd --prefix studio\frontend run build
```

Inspect the M9.6 gallery (`data/exports/m9/templates/M9_2026-12-21_library_v1/gallery.html`, local URL `/studio-exports/m9/templates/M9_2026-12-21_library_v1/gallery.html`), matrix (`matrix/m9_6_idea_template_matrix.json|.csv`), `reports/m9_6_validation_report.md|.json`, `reports/frame_parity_layout_report.json`, `reports/m9_6_browser_qa.json`, `reports/chrome_playback_report.json`, `docs/M9.6_REVIEW.md` and `docs/VIDEO_TEMPLATE_LIBRARY.md`. Open local Studio `/video/templates` (filters, connected idea #55 ideal examples), `/video/templates?idea=55`, `/ideas`, `/video`, `/video/56` (synthetic stale snapshot notice), `/video/61` (browser-created T01 export), `/video/62` (browser-created T20 histogram), sample compositions `/video/36`-`/video/55`, and `/studio-api/v1/m9/templates/`. Preserved galleries: `data/exports/m9/prototypes/M9_2026-12-21_prototypes_v2/gallery.html`, `data/exports/m9/studio/M9_2026-12-21_studio_v1/gallery.html`, `data/exports/m9/studio/M9_2026-12-21_convert_v1/gallery.html`. If data caches are missing, run `manage.py sync_history --cached-only` and `manage.py sync_game_logs --cached-only` (offline, cached) or the normal bounded sync commands; use Data Manager `sync_data` for a fresh active snapshot. Re-run `manage.py export_m9_6_templates --phase matrix|plan|create|render-templates|render-ideas` only if regenerating samples (resumable checkpoints; never overwrites prior galleries/exports). **M9.6 is the current hard stop; M9.7 audio or any later phase must not start without a new explicit instruction.** Nothing pushed/published/deployed.
