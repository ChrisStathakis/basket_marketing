# Catch & Stats Studio - Implementation Progress

Last updated: 2026-12-22 (Europe/Athens)
Current milestone: **M9.10 - Final QA and Packaging - complete, awaiting review**
Current phase: **M9.10 final QA and packaging — FFmpeg/libx264 dependency checks in install/start launchers, loopback-only startup, automatic occupied-port fallback without disturbing other apps (plus --strict-port), running-Studio reuse, safe stop_studio.bat with PID/service verification + token-protected graceful shutdown and verified fallback, clean 212-file local release package with manifest + SHA-256 (6ff23179562cc0555b763bb3fa6581b08b0a67de144db4cb5d505fc30d4aec28), isolated clean packaged install/start/stop verification in a path with spaces (12/12 launcher checks), install/run/update/backup/recovery docs, pytest temp DATA_ROOT isolation, isolated packaged workflow/API/MP4 QA 18/18, installed-Chrome desktop+mobile QA 22/22, real isolated kill/restart recovery ok, full pytest 176 passed, clean-package pytest 171 passed/5 skipped, Django checks/migration drift/typecheck/build clean, preservation audit 14,822/14,822 baseline files unchanged, local evidence + M9.10 review**
Next action: **Review `docs/M9.10_REVIEW.md`, the local release package `release\CatchStatsStudio_M9.10_2026-12-22.zip` (SHA-256 `6ff23179562cc0555b763bb3fa6581b08b0a67de144db4cb5d505fc30d4aec28`), and evidence `data\exports\m9\release\M9_2026-12-22_release_v1\`. Nothing pushed/published/deployed. HARD STOP after M9.10 for user review.**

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
| M9.7 - Audio and Music System | Complete; awaiting review | Local Audio Library `/video/audio` (9 original non-vocal built-ins + validated MP3/WAV/M4A/AAC/OGG imports, credit/license/provenance, protected/reference-safe rename/delete); editor Audio tab for M9.4 timelines, M9.5 converted reels and M9.6 templates (explicit music/narration/effects, offset/trim/gain/mute/fades/loop, scene/frame anchors following reorder/duration, warnings, locks preserved, undo/redo, autosave, save/reopen, revision restore, duplicate); no-autoplay Web Audio preview matching export plan with pause/resume/seek/scrub/mute and no overlap; silent-by-default export, AAC stereo 48 kHz peak-protected two-stage FFmpeg mux, cancel/retry/no-overwrite, missing-file refusal; 87/87 Chrome browser checks; 6 new isolated playable examples (silent, music only, music + effects, narration non-speech fixture, short-loop T01 template, long-trim converted CV reel) with 154/154 numeric checks; Chrome playback 6/6 + QA renders; versioned gallery; 20/20 template families and 5,692/5,692 baseline files preserved; 152 tests; committed locally on top of `2e4573e`; awaiting review; nothing pushed |
| M9.8 - Automatic Reels Generation | Complete; awaiting review | User-selected formats before generating in existing M7 Wednesday/Sunday workflows (Post/Carousel/Reel/All Formats; Single Matchup Reel/Three Games to Watch/Carousel/All Formats); connected All Formats package (Post + Carousel + editable M9.4 vertical Reel + real MP4 via existing single-render path + Story 1080x1920 + IG/FB/Reel captions + hook thumbnail + complete ZIP/manifest) from one pinned snapshot lineage; real M9.6 template compatibility/compiler (T08 accurate 1/2/3-game titles/kickers) with M9.5 conversion fallback; silent export default + opt-in M9.7 built-in local audio only on new generated Reel compositions; quiz answer hidden before reveal incl. captions, alt texts, artifacts copy, lineage and hook thumbnail; deterministic copy/validation + M6 native/story exports; package history/detail/manifest/download/regenerate `/packages`; 37/37 Chrome UI checks + 18/18 390px mobile checks + 6 example packages 177/177 numeric checks + 4/4 gallery MP4 playback + 90/90 URLs; preservation audit 5,692/5,692 baseline files + 16 comps + 17 renders + prior M9.6/M9.7 galleries untouched; 161 tests; versioned gallery; committed locally on top of `8793d5e`; awaiting review; nothing pushed |
| M9.9 - Render Queue and Export Center | Complete; awaiting review | Persistent local render queue (`VideoRenderVersion` extended, `content.0012_videorender_queue`) with Studio-started single worker (default concurrency 1), lock file `data/runtime/m9_render_queue.lock` + heartbeat, priority/FIFO ordering, state machine queued→preparing→rendering→encoding→validating→completed/failed/cancelled, real time-based frame progress + ETA after enough frames, queued+active cancellation, safe retry creating new rows/output folders (originals preserved), failure cleanup, restart interruption recovery (active rows failed Interrupted with partial MP4 removed; queued rows resume), five profiles (540x960@24 draft, 1080x1920@30 default, 1080x1920@60, 1080x1080@30 square, 1080x1350@30 feed; H.264 High yuv420p CRF 18-21 CFR faststart CPU; silent default + optional AAC 48 kHz), Export Center `/exports` with status/preview/MP4+ZIP bundle downloads, editor profile selector + live status/ETA/cancel/retry, M9.8 Reel/All Formats integration, 6 real samples 134/134 numeric checks, 25/25 Chrome browser checks desktop+390px mobile, 66/66 gallery URLs + 6/6 Chrome playback, real Studio kill/restart recovery ok, M9.8 integration ok, preservation audit ok=True, versioned gallery; committed locally on top of `970ddfa`; awaiting review; nothing pushed |
| M9.10 - Final QA and Packaging | Complete; awaiting review | Windows launchers check FFmpeg/ffprobe + libx264, loopback-only startup, occupied-port automatic fallback without touching other apps (+ `--strict-port`), running-Studio reuse, safe `stop_studio.bat` (health PID/service verification + token graceful shutdown + verified fallback); clean release package `release/CatchStatsStudio_M9.10_2026-12-22.zip` (212 files, 2,670,236 B, SHA-256 `6ff23179562cc0555b763bb3fa6581b08b0a67de144db4cb5d505fc30d4aec28`) + manifest/checksum excluding secrets/databases/runtime exports/caches; isolated clean packaged install/start/stop in path with spaces 12/12 launcher checks; docs install/run/update/backup/recovery; pytest temp `DATA_ROOT` isolation; isolated packaged workflow/API/MP4 QA 18/18 (90 idea compatibility, 6 official examples, fresh Wed All Formats #30, fresh Sun Carousel #31, conversion #111, all 5 profiles MP4 probe/decode, draft #133 silent, audio #134 AAC 48k, cancel/retry #135–#137, ZIP CRC); restart recovery ok (#138 interrupted / #139 completed); Chrome desktop+mobile 22/22 (16 screenshots, 14 mobile routes 0 overflow); full pytest 176 passed; clean-package pytest 171 passed/5 skipped; Django check/migration drift/typecheck/build clean; preservation audit 14,822/14,822 baseline files unchanged; local commits `87d6732`, `b3edde4`; nothing pushed |
| Full roadmap M1-M9.10 | 9 milestones + M9.4/M9.5/M9.6/M9.7/M9.8/M9.9/M9.10 complete | M9.4 `d748d4c`; M9.5 `a92798e`; M9.6 `2e4573e`; M9.7 `8793d5e`; M9.8 `970ddfa`; M9.9 `b72a102`; M9.10 local commits `87d6732` + `b3edde4` + final docs commit, awaiting review; nothing pushed |

## M9.10 exact state

| Check | Count / result |
|---|---:|
| Launchers | `install_studio.bat`/`start_studio.bat` check FFmpeg/ffprobe + `libx264` via `tools/runtime_checks.py`; `serve_studio.py` loopback-only waitress (`127.0.0.1`) with health `pid` + token-protected shutdown endpoint; `start_studio.py` prefers requested/default port, falls back across consecutive loopback ports using exclusive-bind availability + health probe (other apps never touched), reuses running Studio with matching PID, supports `--strict-port`/`--max-port-tries`; `stop_studio.bat` + `tools/stop_studio.py` stop only verified Studio PID/service (graceful token request, then verified process-tree fallback), refuse PID mismatch/unrelated listeners, mark runtime stopped |
| Release package | `release/CatchStatsStudio_M9.10_2026-12-22.zip` — 2,670,236 bytes, 212 files / 6,696,156 uncompressed bytes, SHA-256 `6ff23179562cc0555b763bb3fa6581b08b0a67de144db4cb5d505fc30d4aec28`; sidecar `.zip.sha256` + `.manifest.json`; built by `tools/package_release.py` whitelist; excludes `local_settings.py`/`.env`/databases/`data/exports`/`data/audio`/`data/snapshots`/`data/history`/`data/runtime`/`data/backups`/legacy media/`archive`/`.venv`/`node_modules`/caches/milestone review logs/private workspace paths; manifest 212/212 hashes verified; zero forbidden files |
| Clean packaged install/start/stop | Extracted final package to `C:\Users\lirag\AppData\Local\Temp\opencode\M9.10 Final Release Test\Catch Stats Studio` (spaces in path); checksum + 212 manifest hashes verified; `install_studio.bat` exit 0 (Python 3.12.10, FFmpeg/ffprobe 9.0.2 libx264, pinned pip/npm, Chromium, migrations, checks); launcher verification **12/12** (dummy unrelated listener on preferred 8050 untouched, fallback to 127.0.0.1:8051, loopback-only listener, health PID match, reuse PID unchanged, strict-port actionable error, stop unrelated port ignored, probe project created, graceful safe stop only Studio, restart preserved probe, reinstall safe backup `studio_db_20261222_101601.sqlite3` with probe integrity OK + live preservation, invalid `M9_FFMPEG` actionable failure, clean manifest no secrets/runtime data); stop fallback check **ok** (invalid token → 403 graceful rejection → verified PID fallback stop); clean-package pytest **171 passed, 5 skipped** in 180.39 s |
| Isolated workflow/API/MP4 QA | **18/18** in isolated QA workspace (port 8060, copied local official snapshot #5 + caches, DB paths rewritten): 90/90 ideas, 20 templates matrix 90/90 compatible, conversion coverage 20 types/90 ideas, T20/#55 histogram + T01 + T08 previews; 6 official examples (#24/#2/#3/#4/#7/#6) captions/ZIP CRC/images/MP4 probe+decode (audio #2 AAC 48k stereo; silent 0 audio); fresh Wed All Formats #30 (job #75, 34.5 s, idea #45, T01 15 s, 450 f, 1,593,909 B silent MP4, ZIP 3,922,069 B/21, captions 253/408/232, post/carousel 1080×1350, story/thumb 1080×1920); fresh Sun Carousel #31 (job #76, 2.9 s, fixture 1324, pub 2026-12-27, angles 68/20, ZIP 856,215 B/11, captions 299/505, Time TBC warning); conversion #111 CV 30 s 900 f idempotent; 5 profiles existing MP4 probe/decode; fresh draft #133 540×960@24 120 f 199,249 B silent + ZIP 702,608 B CRC/no storage_path; fresh audio #134 AAC stereo 48k 3 tracks 150 f 741,844 B + ZIP 1,307,399 B; queue active #135/queued #136 cancelled no MP4, retry #137 completed 540×960@24 120 f distinct output; restart recovery #138 failed Interrupted partial removed/error.txt + #139 completed draft 120 f valid in 6.57 s after 2.41 s restart |
| Browser QA (installed Chrome desktop + 390px mobile) | **22/22**, 0 page/console errors, 16 screenshots: dashboard, 90 ideas, templates 20/matrix/quiz filter/T20 #55 preview, editor preview/scenes/tabs/export modal 5 profiles, template #112 + converted #111 provenance, audio #104 Audio tab + library, Convert to Reel modal preview/storyboard/presets, Wednesday UI Post package #34 (captions + ZIP 386,837 B CRC), Sunday empty week + angles + UI Carousel package #35 (captions + ZIP 2,200,643 B CRC), All Formats #30 page images/captions/silent playback, audio Reel #2 playback audio bytes >0, Export Center 5 chips/worker/preview 540×960/browser MP4 download SHA match + ZIP CRC, prior routes smoke, 14 mobile routes overflow 0 px + convert modal fits (x22 w346) |
| Tests / checks | Real workspace `pytest -q`: **176 passed in 180.91 s** (final code; real m5/m6 file counts unchanged 636→636 / 667→667); clean-package pytest: **171 passed, 5 skipped in 180.39 s**; new `test_m9_10_release.py`: 7 passed; `manage.py check`: 0 issues; `makemigrations --check --dry-run`: no changes; `migrate --check`: clean; `npm typecheck`: pass; `npm build`: pass (app.js 641.71 kB / gzip 171.42 kB, app.css 155.68 kB) |
| Preservation audit | **ok=True**: 14,822/14,822 baseline files (4,751,385,225 bytes) unchanged — missing 0, SHA-256 mismatches 0, size mismatches 0, unexpected new files 0; only allowed evidence dir `data/exports/m9/release/M9_2026-12-22_release_v1/` created (40 manifest files + manifest = 41 files, 18,076,199 bytes); excluded ephemeral `data/runtime/m9_render_queue.lock`; real Studio 8001 still healthy/snapshot #5 untouched |
| Evidence | `data/exports/m9/release/M9_2026-12-22_release_v1/reports/{package_verification,launcher_verification,stop_fallback_verification,workflow_qa,browser_qa,restart_recovery,mp4_validation,test_checks,preservation_audit}.json`, `screenshots/` (16), `downloads/` (13), `package/` (checksum+manifest copies), `gallery_manifest.json` |

### M9.10 changes

- **Launchers/tooling:** new `tools/runtime_checks.py`, `tools/stop_studio.py`, `tools/package_release.py`, `stop_studio.bat`; updated `tools/install_studio.py` (FFmpeg check + summary), `tools/start_studio.py` (FFmpeg check, bind-aware port fallback/reuse/strict, runtime token/metadata), `tools/serve_studio.py` (loopback waitress create_server, token shutdown endpoint, PID/token runtime), `studio/analytics/api.py` (health `pid`), `studio/library/management/commands/import_data.py` (portable ffprobe fallback).
- **Tests/isolation/docs:** new `studio/tests/conftest.py` (temp `DATA_ROOT`), `studio/tests/test_m9_10_release.py` (7 tests); clean-package skips in `test_m4.py`/`test_m8.py`/`test_archive.py`/`test_legacy.py`; updated `README.md`, `docs/INSTALLATION.md`, `docs/BACKUP_RESTORE.md`, `docs/USER_GUIDE.md`, `docs/KNOWN_LIMITATIONS.md`, `.gitignore`, `docs/M9.10_REVIEW.md`; this progress update.
- **Artifacts (local/gitignored):** `release/CatchStatsStudio_M9.10_2026-12-22.{zip,zip.sha256,manifest.json}`; `data/exports/m9/release/M9_2026-12-22_release_v1/`; isolated QA and final-package temp workspaces.

## M9.9 exact state

| Check | Count / result |
|---|---:|
| Queue model & worker | `VideoRenderVersion` statuses `queued/preparing/rendering/encoding/validating/completed/failed/cancelled` + `profile/width/height/fps/crf/priority/attempt/retry_of/cancel_requested/worker_id/started_at/heartbeat_at` (`content.0012_videorender_queue` applied). New `analytics/services/m9_queue.py`: plan persisted in each fresh timestamped folder (`plan.json`), Studio-started daemon worker thread (`m9-render-queue-*`, concurrency 1) claiming next row by priority DESC / created_at ASC / id ASC with conditional update, lock file `data/runtime/m9_render_queue.lock` (`worker_id,pid,heartbeat,current_render_id`) for cross-process safety with dead-PID immediate takeover; start/stop joins outside locks; lazy startup through Studio API/service calls + explicit `POST /studio-api/v1/m9/export-center/worker/start/` |
| State machine & progress/ETA | `queued` (0%, "Queued for local render") → `preparing` (preflight) → `rendering` (frames, time-based ~0.35 s progress callbacks for all fps) → `encoding` (audio mux / MP4 finalize) → `validating` (ffprobe/decode/frames/duration/audio) → `completed` (100%). `metadata.stage_history` records timestamped status transitions for every render (including brief silent encoding). Reporting thread persists frames_done/frames_total/render_fps/eta_seconds/eta_text/elapsed_seconds; ETA computed after >=8 frames and >=0.5 s elapsed from average real fps; exposed in API/editor/Export Center (`ETA 0:18`, `ETA 0:05`, `ETA 0:09` observed in real UI). Failures → `failed` with clear message + `error.txt`; cancels → `cancelled` |
| Cancellation / retry / no overwrite | Queued cancel immediate (`Cancelled before start`, no MP4); active cancel via DB cancel_requested + in-memory event (frame loop / FFmpeg mux abort), partial MP4/temp removed, `cancelled=true`, error.txt; completed cancel 409 `render_not_cancellable`. Retry only failed/cancelled (409 `render_not_retryable` otherwise) → new queued row linked `retry_of`, fresh plan + timestamped output folder/MP4 (original preserved, never overwritten); `error.txt` kept on failure; validation failure keeps partial MP4 for diagnosis but never offers completed. |
| Restart / interruption recovery | On lock takeover new worker runs `recover_interrupted(force=True)`: active rows from dead workers → `failed` stage `Interrupted`, `interrupted=true`, clear message, partial MP4 removed, `error.txt` written, stage history appended; queued rows intact and resume in order. Periodic `recover_stale()` marks orphaned active rows with old/missing heartbeat without touching fresh live rows. Real kill/restart QA: active 60fps #92 killed at rendering 12% (31/300, ETA 0:16) + queued #93 → after Studio restart #92 failed Interrupted/partial removed and #93 completed draft 540x960@24 120 f/5.0 s valid in different folder in 7.9 s (`reports/restart_recovery.json` ok=True) |
| Output profiles | `vertical_1080x1920_30` (default, CRF19 native), `vertical_1080x1920_60` (CRF20 native, true 60 Hz sampling via continuous `renderFrameAt`), `draft_540x960_24` (CRF21 scaled 0.5, 24 Hz sampling), `square_1080x1080_30` (CRF19 contain-fit on themed background), `feed_1080x1350_30` (CRF19 contain-fit 759x1350 centered); optional CRF override 18?21 integer only (422 otherwise); CPU libx264 High yuv420p CFR faststart preset medium; silent default (0 audio streams/no mp4a/soun atoms) or opt-in M9.7 AAC LC stereo 48 kHz peak-protected mux; `m9_audio.validate_audio_output(..., fps=...)` fps-aware tolerance; `validate_rendered_video` profile-aware (dims/fps/frames/duration/proportional validation frames 540x960/540x540/540x675) |
| Export Center API/UI | New `analytics/m9_9_api.py` + URLs: `GET /studio-api/v1/m9/export-center/` (worker status, counts, 5 profiles, renders ordered active→queued priority/FIFO→recent history, filters status/profile/composition_id), detail, cancel 202, retry 202 new row, MP4 download, complete ZIP bundle (`manifest.json`, `profile.json`, `composition.json`, `README.txt`, `video/<file>.mp4`, `frames/{start,mid,end}.png`; CRC verified, cached per render, no storage_path/machine paths), worker start; CSRF on POSTs. New `frontend/src/export_center.tsx` (`M99ExportCenter`) at top of `/exports` (nav **Export Center**, M6/M3/M2 history preserved below): worker badge/id/pid/heartbeat/concurrency 1, state counts, profile chips/filters, cards with live progress/stage/frames/fps/ETA/queue position, cancel, failed/cancelled error + Retry safely, completed preview video + frames + validation/audio stats + Download MP4/ZIP bundle/Open MP4/path; polls 650 ms; responsive `.m99-*` styles mobile 390px 0 overflow |
| Editor & M9.8 integration | Editor Export modal adds 5-profile selector before starting (removed auto-start on open), dynamic spec/CRF/audio description, posts `{profile}`, live queued/preparing/rendering/encoding/validating status + progress/stage/frames/fps/ETA (180 ms polling), cancel any active state, safe retry creating new queued render, completed preview/validation/audio stats + Download MP4 + Download ZIP bundle + Open Export Center; active renders reopen on reload; dashboard shows `Export Center & Render Queue · N active / M queued`. `m9_8_generate._render_reel_composition` updated for new states/cancel/900 s bound; real M9.8 Wednesday Reel pkg #25/job #69 (idea #16, T03 30 s, render #94 900 f 3,268,341 B) and All Formats pkg #26/job #70 (idea #35, T03 30 s, render #95 900 f 3,300,442 B, ZIP 5,505,430 B/20 files) completed through the queue in 62.8 s / 68.2 s; rows visible/playable/downloadable in Export Center (legacy MP4 download #95 HTTP 200 3,300,442 B); render ZIP bundles built |
| Browser QA (Chrome desktop + mobile) | Installed Google Chrome via Playwright channel=chrome on `http://127.0.0.1:8001`: **25/25 checks, 0 failed, 0 errors, 0 page errors, 0 unexpected console errors**, 07:36:56 → 07:38:47 EET (1 min 51 s), 14 screenshots, QA comp #109 / audio comp #104. Dashboard queue counts; 5 profile options; draft 540x960@24 render #112 completed (seen queued→preparing→rendering→validating→completed, ETA 0:04, row history incl. encoding, 120 f 5 s 199,249 B 6.7 s, preview 540x960 plays, real browser MP4 download sha matches DB + ffprobe/full decode + ZIP bundle 702,627 B CRC OK); Export Center row preview playback 540x960 (audio bytes 0) + M6/M3 panels intact; queue ordering single concurrency (#113 60fps active 19.0 s while #114 queued position #1 progress 0 → UI cancel queued → #113 completed 300 f 60fps); active cancel #115 (ETA 0:05) → cancelled no MP4 → Retry #116 completed in different folder original preserved; real failure #117 (missing plan) clear error/error.txt/no MP4 → Retry #118 completed original preserved; optional audio editor export #119 states queued→preparing→rendering→encoding→validating→completed, ETA 0:09, 3 tracks AAC LC 48000 Hz stereo peak −16.832 dBFS 0 clipped, Chrome playback audio decoded 38,453 B, download 741,844 B; M9.8 rows #94/#95 in Export Center + playback/download; legacy pages smoke; mobile 390x844 Export Center overflow 0 (102 cards/88 videos rendered), modal width 390/overflow 0/profile select fits/5 options |
| Six real playable samples (numeric) | **134/134 checks PASS** across renders #120/#90/#87/#88/#89/#91 (22/22 each silent, 24/24 audio): vertical30 #120 1080x1920@30 CRF19 150 f 5.0 s 616,581 B render 9.388 s ETA 8.5 s bundle 1,183,306 B; vertical60 #90 1080x1920@60 CRF20 300 f 520,193 B 17.827 s ETA 15.6 s bundle 1,063,174 B; draft24 #87 540x960@24 CRF21 120 f 199,249 B 6.384 s ETA 5.4 s bundle 702,605 B; square30 #88 1080x1080@30 CRF19 150 f 285,907 B 8.660 s ETA 7.1 s bundle 547,942 B; feed30 #89 1080x1350@30 CRF19 150 f 396,601 B 8.722 s ETA 7.2 s bundle 760,075 B; audio30 #91 1080x1920@30 CRF19 150 f 741,844 B 9.519 s render/9.896 s total ETA 8.6 s 3 tracks AAC LC 48k stereo peak −16.832 dBFS 0 clipped bundle 1,307,398 B. All ffprobe H.264 High yuv420p, exact frames, duration Δ 0.0 ms, faststart moov<mdat, full decode clean, all 5 stage-history states, live ETA observed, ZIP CRC/content/manifest/no storage_path; frames dims 540x960/540x540/540x675 |
| Chrome gallery playback | `reports/chrome_gallery_playback.json` **ok=True**: 66 gallery URLs HTTP 200, no external URLs/no storage_path, 6 cards/6 videos; **6/6 videos played** in installed Chrome (currentTime 1.528–1.595 s after 1.6 s, expected dimensions 1080x1920 / 540x960 / 1080x1080 / 1080x1350), audio decoded bytes **0** for 5 silent profiles and **44,564** for opt-in AAC sample; 0 page/console errors |
| Compatibility & preservation | Audit **ok=True**: 5,692/5,692 baseline files unchanged; 16 baseline comps + 17 baseline renders unchanged; M9.6/M9.7 gallery/report hashes unchanged; M9.8 gallery/manifest/report + 6 example package dirs/ZIPs intact; compositions ≤74 with audio only explicit M9.7 set #67/#68/#70–#74; old endpoints/downloads/history preserved; M9.8 real integration through queue verified |
| Versioned gallery | `data/exports/m9/queue/M9_2026-12-22_queue_v1/` (local URL `/studio-exports/m9/queue/M9_2026-12-22_queue_v1/gallery.html`): `gallery.html`, `gallery_manifest.json`, `media/<slug>/{reel.mp4,poster.png,frame_start/mid/end.png}` x6, `bundles/<slug>_bundle.zip` x6, `reports/` (`m9_9_validation_report.md`, `m9_9_validation_results.json`, `m9_9_browser_qa.json`, `chrome_gallery_playback.json`, `restart_recovery.json`, `m98_integration.json`, `samples_raw.json`, Chrome screenshots), `screenshots/` (14 QA PNGs), `downloads/` (3 latest QA browser downloads) |

### M9.9 changes

- **Backend:** `content/models.py` extended `VideoRenderVersion` + `content/migrations/0012_videorender_queue.py`; new `analytics/services/m9_queue.py` (profiles/CRF, plan JSON, persistent worker thread, lock file/heartbeat, claim/execute state machine, real progress/ETA, cancel/retry, recovery, Export Center ZIP bundle, queue status/counts); `m9_engine.py` output_profile viewport/scale/contain transform, continuous `renderFrameAt` sampling for 24/60 fps, real-time progress callbacks; `m9_studio_scenes.py` `renderFrameAt` + profile-aware layout preflight (`window.M9_LAYOUT`); `m9_audio.py` fps-aware `validate_audio_output(..., fps=)`; `m9_studio.py` queue-backed `create_render/cancel_render/retry_render/run_render_inline`, profile-aware `validate_rendered_video` (generic width/height/fps checks, proportional validation frames), queue-aware `_render_summary` (status_label, profile, ETA/frames/fps, zip_url, queue_position, light mode) and serialization; `m9_studio_api.py` export profiles/crf/priority body, retry endpoint, lazy queue start; `m9_8_generate.py` new render statuses/cancel/timeout integration; new `analytics/m9_9_api.py` + routes in `studio/studio/urls.py`.
- **Frontend:** new `frontend/src/export_center.tsx` (`M99ExportCenter`); `video.tsx` profile selector, no auto-start before profile choice, live queue states/ETA, cancel/retry, ZIP/Export Center links, dashboard queue CTA/copy; `main.tsx` Export Center nav/panel + copy; `styles.css` `.m99-*` responsive Export Center/modal styles.
- **Tests/docs/artifacts:** new `studio/tests/test_m9_9.py` (8 tests); `studio/tests/test_m9_studio.py` render-worker test updated to queue semantics; `docs/M9.9_REVIEW.md`; this progress update; real queue gallery/samples/reports under `data/exports/m9/queue/M9_2026-12-22_queue_v1/` (git-ignored runtime); real M9.8 packages #25/#26.

## M9.8 exact state

| Check | Count / result |
|---|---:|
| Formats & UI | M7 Wednesday panel: **Post, Carousel, Reel, All Formats**; Sunday panel: **Single Matchup Reel, Three Games to Watch, Carousel, All Formats**; format chosen before generating; real Reel preview (template/route/duration/style) via `POST /studio-api/v1/m9/generate/reel-preview/`; opt-in M9.7 local audio checkbox + `music_bed`/`music_and_stings` preset with “Silent export is the default” note; Sunday single-game fixture selector for Single Matchup Reel and connected Post; T08 option reflects selected fixture count/order; template/duration resets on candidate/fixture/format change; `/packages` nav **Reel Packages** lists saved packages with series filter, detail, ZIP/manifest download and regenerate |
| Wednesday workflow | Evaluates all 60 canonical ideas with availability/suppression/ranking/exclusions; preview/change candidate selection, style and timing; M9.6 real compatibility probing per idea (recommended/quiz templates first) + durations; auto fallback to M9.5 conversion from generated M9.1 Draft (explicit `route=conversion` available); structured conflicts (`incompatible_template`, `duration_conflict`, `invalid_style`, `invalid_duration`, `repeat_suppressed`, 404 unknown idea); repeat suppression recorded through M7 discovery activity + project history; alternative candidates verified in gallery ex02 (#19) and QA #17 (#30) |
| Sunday workflow | Selected publication Sunday → next Athens Monday–Sunday window; double-round weeks supported (e.g. publication 2027-01-10 → 20 fixtures · double round); verified confirmed-upcoming fixture dates/order and 30 concepts per fixture; primary/complementary/alternate angles; manual selection/reorder; **Single Matchup Reel** (one fixture), **Three Games to Watch** (T08 supports 1–3 ordered confirmed fixtures with accurate “One/Two/Three Games to Watch” titles, `GAME i/N` kickers, closing question; default T08 without `fixture_ids` still requires 3), **Carousel**, **All Formats**; empty weeks safe (2027-02-14 state, no filler, generation disabled); rescheduled/fixture-mismatch/single-game-not-selected rejected honestly; tip times Time TBC warning |
| Connected All Formats package | One pinned snapshot/evidence lineage across Post #/Carousel #/Story/Reel: 1080x1350 Post + 1080x1350 Carousel slides + editable 1080x1920@30fps vertical Reel with real MP4 via existing single M9.4 render path + 1080x1920 Story graphic + deterministic Instagram/Facebook/Reel captions (source attribution, hashtags, headline alternatives, alt texts) + 1080x1920 hook thumbnail + complete package ZIP (`manifest.json`, `lineage.json`, `captions.json`, caption txt files, `thumbnail.png`, M6 export ZIPs+PNGs, `reel/reel.mp4`, validation frames) + public manifest/detail with local URLs and no `storage_path` |
| Reel templates & conversion | Real M9.6 template compatibility (`idea_compatibility` + compile dry-run at each duration) and real compiler via `create_template_composition(..., bundle=...)`; T08 extended with ordered `fixture_ids` (1–3) and accurate labels; quiz templates T12/T13/T14 prioritized for quiz ideas; M9.5 conversion fallback when no template supports selection (explicit route available); M9.6 library (20 templates) intact; T08 default behavior unchanged |
| Optional local audio | Silent export default for every generated Reel (no `audio` key, 0 audio streams, no `mp4a`/`soun` atoms, silent validator OK); opt-in per new generated Reel only: `music_bed` (built-in Orange Pulse Wednesday / Blue Floor Sunday loop offset 0.3 s, gain −14 dB, fades 0.5/0.8, loop on, master −1 dB) or `music_and_stings` (+ built-in opening sting frame 0 and closing button on last scene, gain −8 dB); applied via `m9_studio.save_composition` to the new composition; pre-existing compositions untouched; real AAC 48 kHz stereo render validated |
| Quiz secrecy | `_secret_tokens_for_quiz` extracts only player identities before parentheses in quiz answers (team context public; generic Player A/B labels ignored); quiz Reel captions use generic safe copy; reveal-slide alt texts / headline alternatives filtered from package captions **and** public `artifacts.post/carousel.copy`; Wednesday quiz lineage hides subject; validation rescans captions/alt texts/lineage/name; quiz thumbnail is the generic hook frame before separate reveal (T12 example 05 carousel: cover/quiz/reveal slide order, answer only on slide 3; QA T12 Reel: leaked tokens [], secret tokens 6) |
| Captions, thumbnails, evidence consistency | IG/FB captions from M6 deterministic copy or Reel copy; Reel caption from public hook/closing copy + source attribution + hashtags; FB longer than IG; no internal/editor language; public copy English; hook thumbnail extracted from actual rendered MP4 at `sample_times.start` via FFmpeg to 1080x1920 `thumbnail_1080x1920.png` (source `reel_mp4_hook_frame_1080x1920`, URL `/studio-exports/m9/studio/<dir>/thumbnail_1080x1920.png`, fallback render start frame); all 16 existing Reel packages refreshed; current-scope Wednesday carousel wrapper bug fixed (`SEASON 2026–27 season` + `2026–27 · current season` instead of historical “10 completed seasons”; example 01 regenerated to pkg #24) |
| Jobs, safety & recovery | M7 job idempotency preserved (same key+request returns same job/package; different request 409 `idempotency_conflict`); repeat suppression; job waits synchronously for real MP4 render (bounded 300 s, progress mapped, cancellation polled; cancel cancels active render); failure/cancel cleans only job-created projects/exports/compositions/renders/package/ZIP; retry same key completes; explicit regenerate creates new job (`regenerate_of`) + new package and preserves original; no overwrite; no M9.9 queue; package failure/cancel never touches completed packages; legacy M7 requests without `format` unchanged |
| Browser QA (Chrome) | Installed Google Chrome via Playwright channel=chrome on `http://127.0.0.1:8001`: **37/37 checks passed, 0 failed, 0 errors**, 18:50:08 → 18:55:03 EET (4 min 55 s), 11 screenshots; page errors 0; unexpected console errors 0 (4 expected 422/409 HTTP console messages recorded separately; 10 sandboxed-preview notices ignored). Covered: Wednesday candidates/options/preview/conflicts/idempotency API, Wednesday Reel cancel job #59 mid-render → retry → pkg #16 (comp #95 T01 15 s punchy opt-in audio, render #77, 3 tracks, AAC 48k stereo, peak −18.912 dBFS, 0 clipped), repeat suppression, alternate candidate + silent default Wed All Formats pkg #17 (idea #30, post #192, carousel #193, comp #96, render #78), edit/save/reopen comp #96 (revisions 2) + package reopen, Sunday empty week 2027-02-14, Sunday quiz single reel pkg #18 (angle #84 → T12 Guess the Player 20 s/600 f silent, comp #97, render #79, secret tokens hidden incl. DOM/thumbnail), Sunday All Formats pkg #19 (3 games [1337,1340,1333], T08 60 s/1800 f silent, comp #98, render #80, post #195, carousel #194), regenerate pkg #6 → pkg #20 (job #64), prior pages regression smoke; all 4 package ZIP downloads CRC OK with manifest; package Reel videos played in Chrome (audio decoded bytes >0 for opt-in audio, 0 for silent) |
| Mobile 390×844 check | Installed Chrome mobile viewport: **18/18 checks, 0 page/console errors, 0 px horizontal overflow** on Wednesday formats/Reel preview, Sunday workbench/formats/T08 options, package #4 detail (video fits, 4 artifacts, captions fit) and `/packages` list (20 rows at check time); 19:11:55 → 19:12:13 EET; fixed existing M7 concept preview overflow (`min-width:0`/`max-width:100%`, `minmax(0,1fr)`) |
| Six example packages (numeric) | **177/177 checks PASS** across packages #24/#2/#3/#4/#7/#6 (jobs #68/#33/#34/#35/#38/#37): ex01 Wed All Formats pkg #24 (T04 25 s silent, 750 f, 2,554,736 B, ZIP 4,577,251 B/19 files, 38/38); ex02 Wed Reel opt-in audio pkg #2 (T05 30 s punchy, 900 f, 3,714,466 B AAC LC 48k stereo 197.1 kbps peak −18.912 dBFS 0 clipped, ZIP 4,577,498 B/11, 35/35); ex03 Sun Single pkg #3 (T11 30 s silent, 900 f, 2,875,300 B, ZIP 3,768,535 B/11, 32/32); ex04 Sun All Formats pkg #4 (T08 Three Games to Watch 60 s silent, 1800 f, 8,042,418 B, post + 9-slide carousel + story, ZIP 11,562,280 B/25, 39/39); ex05 Sun Carousel quiz pkg #7 (4 slides, answer hidden, ZIP 865,090 B/11, 18/18); ex06 Wed Post pkg #6 (ZIP 360,889 B/8, 15/15). All MP4s full-decode clean, 1080x1920 30/1 H.264 High yuv420p CRF19 faststart moov<mdat, container Δ 0.0 ms, 0 audio streams for silent / 1 AAC for opt-in; preview/export resolved-plan consistency 0 diffs; PNG dims 1080x1350/1080x1920; hook thumbnails 1080x1920 from real MP4; ZIP CRC OK |
| QA package validation | pkg #16 Wed Reel 15 s audio OK (450 f, 2,026,272 B, AAC 48k stereo peak −18.912, 0 clipped); pkg #17 Wed All Formats 15 s silent OK (450 f, 1,899,646 B, 0 audio streams); pkg #18 Sunday quiz Reel 20 s silent OK (600 f, 2,394,565 B); pkg #19 Sunday All Formats 60 s silent OK (1800 f, 8,042,418 B); pkg #20 regenerated Post OK; post-patch real job #65 (58.6 s) → pkg #21 Sunday Single Reel Crvena Zvezda vs Baskonia T18 30 s silent (render #81, 900 f, 3,055,334 B MP4, ZIP 4,059,458 B, hook thumbnail 1080x1920 source `reel_mp4_hook_frame_1080x1920`) |
| Chrome gallery playback | Gallery `M9_2026-12-21_packages_v1`: **90/90 local URLs HTTP 200**, 6 cards, 4 videos, 6 download links, 0 external URLs/images, no `storage_path`; **4/4 gallery Reels played** in installed Chrome 19:22:26 → 19:22:50 EET: 01 (25 s) currentTime 2.2695 s audio bytes 0 video 341,790; 02 (30 s) 2.2643 s audio **62,500** video 318,693; 03 (30 s) 2.2704 s audio 0 video 324,928; 04 (60 s) 2.3117 s audio 0 video 353,853; 0 page/console errors; Studio package page #1 thumbnail 1080x1920 hook source verified; package #21 hook thumbnail verified |
| Compatibility & preservation | Audit **ok=True**: 5,692/5,692 baseline files size+SHA-256 unchanged; 16 baseline compositions + 17 baseline renders unchanged; M9.6 and M9.7 galleries/reports hashes unchanged; 35 projects ≤ #175 preserved; no old silent comp gained `audio` (only M9.7 audio compositions #67/#68/#70–#74 have audio); snapshots #1/#2/#3 historical + #5 current; 23 local `GenerationPackage` rows (6 curated examples + QA/regenerated/versions); legacy M7 path unchanged (`test_m7.py` 14 passed) |
| Versioned gallery | `data/exports/m9/generate/M9_2026-12-21_packages_v1/` (87 files, 52,528,837 B): `gallery.html` (local URL `/studio-exports/m9/generate/M9_2026-12-21_packages_v1/gallery.html`), `gallery_manifest.json`, `gallery_work.json`, `packages/example_01..06_*` (each with `package.zip`, `manifest.json`, `captions.json`, `thumbnail.png`, images, `reel.mp4`/`frames/` where Reel), `reports/` (`m9_8_validation_report.md`, `m9_8_validation_results.json`, `m9_8_browser_qa.json`, `chrome_playback_report.json`, `m9_8_mobile_check.json`, Chrome/mobile screenshots), `screenshots/` (11 QA screenshots), `media/` |
| Tests / checks | `pytest -q`: see Test results table below (final full suite + targeted rerun); `manage.py check`: 0 issues; `makemigrations --check --dry-run`: no changes (`content.0011_generationpackage` applied); `npm typecheck`: pass; `npm build`: pass; temporary QA scripts/logs under `C:\Users\lirag\AppData\Local\Temp\opencode\` (not in repo) |

### M9.8 changes

- **Backend:** `content.GenerationPackage` model + migration `content.0011_generationpackage`; new `analytics/services/m9_8_generate.py` (formats, compatibility/preview, reel build with M9.6 template / M9.5 conversion, T08 1–3 fixture support, optional M9.7 audio preset, render wait/cancel/timeout, M6 exports, deterministic captions, quiz secrecy filtering, 1080x1920 hook thumbnail extraction from real MP4, package validation, complete ZIP, serialization, regenerate, cleanup); new `analytics/m9_8_api.py` + URL routes in `studio/studio/urls.py`; `m7_generate.py` package dispatch + minimal refactor (`_validate_wednesday_selection(..., allow_repeat=False)`, `_prepare_sunday_plan`/`_create_sunday_project`, `serialize_job` package payload, cleanup hook); `m9_video_templates.py` T08 ordered `fixture_ids` + One/Two/Three labels + bundle-aware `create_template_composition`; `m5_editorial.py` current-scope Wednesday carousel wrapper accuracy fix.
- **Frontend:** new `frontend/src/m9_8.tsx` (`M98FormatChooser`, `M98ReelOptions`, `M98PackageDetail`, `M98JobPackage`, `M98PackagesPage`); `m7.tsx` format chooser/reel options/package job result/template reset on candidate/fixture/format changes; `main.tsx` `/packages` route/nav **Reel Packages**/dashboard link + copy; `styles.css` `.m98-*` styles and M7 mobile preview overflow constraints.
- **Docs & artifacts:** `docs/M9.8_REVIEW.md`, this progress update; new versioned gallery + reports/screenshots under `data/exports/m9/generate/M9_2026-12-21_packages_v1/` (git-ignored runtime); `studio/tests/test_m9_8.py` (9 tests).

## M9.7 exact state

| Check | Count / result |
|---|---:|
| Audio Library | `/video/audio` (nav **Audio Library**, dashboard button); **9 original non-vocal built-in assets** generated deterministically with Python stdlib into `data/audio/builtin/` (48 kHz stereo pcm_s16le, provenance/credit/license explicit, no samples/voices/network): music Orange Pulse 8 s, Blue Floor 10 s, Quiet Countdown 6 s; SFX Number Tick 0.14 s, Bar Transition 0.38 s, Reveal Chime 0.60 s, Ranking Change 0.42 s, Opening Sting 0.70 s, Closing Button 0.55 s; `manage.py sync_audio_library` (+ API self-heal); built-ins protected from rename/delete |
| Local imports | Explicit local MP3/WAV/M4A/AAC/OGG upload; ffprobe validates real container/codec↔extension match, audio stream, duration 0.05–900 s, ≤32 MiB; clear structured errors (`unsupported_audio_type`, `audio_codec_mismatch`, `invalid_audio_file`, `audio_no_stream`, `audio_too_large`, `audio_too_long`, `audio_asset_missing`, `invalid_audio_config`, `invalid_effect_anchor`, `narration_source_invalid`, `audio_file_missing`, `builtin_asset_protected`, `asset_in_use`, `render_cancelled`); originals untouched, immutable `data/audio/uploads/upload_<uuid><ext>` storage, metadata filename never used as path, `storage_path` never in public payloads/render metadata; credit/license/source/notes persisted; rename metadata-only; referenced uploads cannot be deleted (409 with composition list) |
| Editor audio tracks | Audio tab on every M9.4 V01–V06 timeline, M9.5 converted reel (`CV`) and M9.6 template (`T01`–`T20`): explicit Music (offset, trim in/out, gain −36…+12 dB, mute, fade in/out, loop, remove), uploaded-only Narration (same minus loop; built-ins rejected; never auto-loops), Sound effects (6 presets + custom with `timeline_frame` / `scene_start` / `scene_end` + signed frame offset, gain, fades, trims, mute, seek-to-cue), Master gain −24…+6 dB, `Enable audio` default **OFF** (silent); resolved readouts from the same server plan as export; warnings for invalid/at-or-beyond offsets, trim out clamped, fades clamped, non-loop early ends, narration loop requests, parked/missing scenes, out-of-range frames, missing files, enabled-but-silent; edits part of undo/redo, autosave, manual save, reload/reopen, revision restore (validated) and duplicate; scene locks preserved; old compositions never get audio automatically |
| Preview engine | `AudioPreviewEngine` (Web Audio): **no autoplay** — AudioContext created only on explicit Play/Audition (0 on library/dashboard/editor/old comps, reload); 1 context reused per session; resolved plan schedule verified: opening 0.000 s, music 0.500 s (loopStart 0 / loopEnd 8.0), narration 1.000 s (trim offset 0.5, duration 4.0), tick 1.500 s, reveal 4.000 s, bar transition 17.500 s, closing 18.000 s; decoded buffers 48 kHz stereo; composition clock from `AudioContext.currentTime` (playhead frame 45 vs audio-expected 42, drift 3 frames including 60 ms lead); pause at frame 50 → live sources 0, playhead frozen; resume scheduled only 5 remaining tracks with mid-track offsets (music 1.1667 s, narration 1.1667 s / dur 3.3333 s); seek/scrub to frame 204 (6.80 s) stopped audio and restarted 3 remaining tracks (music offset (6.8−0.5) mod 8 = 6.30 s, closing, bar); mute excluded/re-included 8.0 s music (6↔7 audible); status `ACTIVE · 7 track(s) · synced to composition clock`; no overlapping sources |
| Export pipeline | Silent default = no audio stream (0 audio streams; old silent comps + explicit toggle off); enabled = existing 1080×1920 CFR 30 H.264 High yuv420p CRF19 faststart silent render to temp `video_silent.mp4` → second FFmpeg mux with `-c:v copy`, per-track `aresample=48000` → `aformat` stereo fltp → `atrim` source window → `aloop` (music loop) or `atrim` → `volume` → `afade` in/out → `adelay` → `amix normalize=0` (or single chain / `anullsrc`) → master volume → `alimiter=limit=0.891:level=0:latency=1` → `apad,atrim` to planned duration → AAC 192k stereo 48 kHz, `-t`, `+faststart`; final validation: video checks + 1 AAC-LC stereo 48 kHz stream, full decode, container/PCM duration within one frame, 0 clipped/near-clip, peak ≤ −0.5 dBFS, non-blank frames; temp removed; path-free `audio_summary`/`audio_tracks`/`audio_validation` stored; never overwrites (timestamp+random folder); bounded single render preserved |
| Missing / muted / invalid / cancel / retry | Missing unmuted selected asset/file → `AudioError audio_file_missing` (422) **before** any render row (editor warning + export refusal, never silent success); muted missing file allowed; enabled with no audible tracks → explicit silent AAC track + `silent_reason` warning; invalid configs 422; new `POST .../renders/<render_id>/cancel/` (202) signals worker; QA render #50 cancelled → `failed`, `cancelled=true`, target MP4 absent, UI “Export cancelled” + Retry; Retry → render #51 completed 720 f / 24.0 s / 3,288,421 B / 46.094 s render + 1.017 s mix = 47.122 s / 15.28 fps / 22/22 spec checks / AAC 48000 Hz 2 ch 7 tracks / peak −8.066 dBFS / 0 clipped / 1.02 s mix / validation OK; download SHA-256 `d465ecc8…fca0a1` equals studio file; Chrome video playback currentTime 1.55 s, muted false, `webkitAudioDecodedByteCount` 44,449; UI silent re-export render #52 completed 2,666,542 B distinct folder, `audio_mode=silent`, 0 audio streams, Chrome audio decoded bytes 0 |
| Browser QA (Chrome) | Installed Google Chrome via Playwright channel=chrome: **87/87 checks passed, 0 failed, 0 errors**, 2 min 46 s (17:15:45–17:18:31 EET), 19 screenshots captured (14 curated into gallery); comp #67 isolated V06 24 s created via UI, 7 audible tracks (Orange Pulse loop, uploaded narration fixture, 5 anchored effects), master −1.5 dB; invalid trim error + cleared; offset 999 s warning + resolved silent; enable toggle silent↔audio; mute/unmute 6↔7; scene reorder frames `{0, 540, 120, 45, 525}` → `{0, 540, 0, 465, 405}` with undo/redo verified; scene 1 duration 4.0→5.0 s `{0, 570, 150, 45, 555}` (manual tick kept at 45); lock disables timing & preserves cues; autosave rev #224 + manual save rev #225; reload restores all fields/frames with 0 AudioContext; restore create rev #223 silent, restore #225 recovers full audio (revs #226/#227); referenced asset delete 409 blocked + rename keeps references/resolved metadata refresh; duplicate #68 copies plan; silent render #52; missing-file refusal (render count 3→3) then restore clears warning; 4 console 404 messages only from deliberate missing-file asset fetches, expected HTTP 422/409 rejections logged separately |
| Compatibility & preservation | **20/20** M9.6 template families T01–T20 serialize silent with silent render spec and no `audio` key; old silent comps V01 #16, V02 #17, V03 #19, V05 #20, V06 #21, CV #34, T01 #36, T20 #55 opened in Chrome editor silent, 0 AudioContext, no audio key added; baseline `m96_preservation_baseline.json`: **5,692/5,692** files size+SHA-256 unchanged, 16/16 comps, 17/17 renders unchanged; 39 existing comps ≤#62 (0 with audio key), 38 old render rows intact (36 completed); M9.6 gallery files untouched |
| Test suites | `pytest -q`: **152 passed in 184.43 s** (M1–M9.7); `test_m9_audio.py`: **9 passed** in 33.2 s; targeted M9.4–M9.6 suites: 32 passed in 57.6 s; `manage.py check`: 0 issues; `makemigrations --check --dry-run`: no changes (`content.0010_audioasset` applied); `npm typecheck`: pass; `npm build`: pass (app.js ~593 kB) |
| Isolated playable examples | 6 new compositions #69–#74 / renders #53–#58 (real renderer; 279.81 s total worker time): 01 silent default V01 25.0 s 750 f 3,200,831 B `cf4201e22ed0` 0 audio streams 16/16 checks; 02 music only V02 26.0 s 780 f 3,773,306 B `4a054db98749` AAC LC 48000 stereo 196.6 kbps peak −22.006 dBFS 0 clipped 28/28; 03 music + effects V03 26.0 s 780 f 3,818,241 B `021700b3f7bc` peak −13.312 0 clipped 27/27 (SFX bumps +6.41/+9.74/+8.41/+9.05 dB at frames 132/588/605/756, opening at frame 0); 04 narration fixture (non-speech) V05 24.0 s 720 f 2,825,658 B `7058d5098557` peak −9.261 0 clipped 26/26 (burst onsets 1.495/2.995/4.495 s = −5 ms each; digital silence gaps and after 5.0 s; no auto-loop); 05 short loop T01 15.0 s 450 f 2,150,977 B `f74663883c7d` peak −24.015 0 clipped 28/28 (onset 0.515 s +15 ms; loop correlations 1.0000 / 0.9996; partial third loop audible); 06 long trim CV 30.0 s 900 f 4,438,180 B `da5310bec11a` peak −21.040 0 clipped 29/29 (onset 2.005 s +5 ms; fade-out −57.13 dBFS; last audible 7.945 s; digital silence 8.2–29.8 s); **154/154 numeric checks**, container duration Δ 0.0 ms, decoded PCM Δ 0/−5 ms, full decode clean, faststart, preview/export consistency 6/6 0 diffs |
| Peak protection | Stress test: Orange Pulse +12 dB track gain +6 dB master (estimated unlimited peak **+7.0 dBFS**) + opening SFX +12 dB through same mux → output peak **−0.722 dBFS**, RMS −6.911 dBFS, **0 clipped / 0 near-clip**, validator OK |
| Narration fixture policy | **No real cleared narration recording was supplied or found**; example 04 + QA use a clearly labelled locally generated synthetic **non-speech** 3-tone fixture (asset #24 gallery / #22 QA) for upload/timing/mixing only; no microphone, voice synthesis/cloning; explicitly reported as not real narration |
| Chrome gallery playback | Gallery URL loads; all manifest media/poster/waveform/report/asset URLs HTTP 200; **6/6 gallery videos played** (currentTime 1.94–2.02 s after 2 s, 1080×1920, durations 25/26/26/24/15/30 s, muted false); audio decoded bytes > 0 for 5 audio examples, **0** for silent example 01; QA audio render 48,471 audio bytes vs silent render 0; 0 page/console errors |
| Versioned gallery | `data/exports/m9/audio/M9_2026-12-21_audio_v1/` — `gallery.html` (local URL `/studio-exports/m9/audio/M9_2026-12-21_audio_v1/gallery.html`), `gallery_manifest.json`, `media/` 6 MP4s, `posters/` 18 PNGs, `waveforms/` 6 SVGs, `screenshots/` 17 PNGs, `reports/` (validation md+json, browser QA json, Chrome playback json), `assets/` narration fixture + provenance; absolute MP4 paths + local URLs + provenance + validation tables included |

### M9.7 changes

- **Backend:** `AudioAsset` model + migration `content.0010_audioasset`; `analytics/services/m9_audio.py` (deterministic builtin synthesis, ffprobe validation/import, metadata rename/delete protection, plan normalization/resolution/warnings, render spec + FFmpeg two-stage mux with cancel, audio output validation, PCM analysis); `analytics/m9_audio_api.py` + URL routes; `m9_studio.py` audio-aware normalization/preview/serialization/restore/template/convert/export worker/audio-mode validation/cancel events; `m9_convert._converted_editor_settings` preserves audio; `m9_studio_api.py` AudioError mapping, cancel view, audio fields in preview/export spec; management command `sync_audio_library`.
- **Frontend:** `audio_preview.ts` (`AudioPreviewEngine` with lazy AudioContext, resolved-plan scheduling, AudioContext composition clock, clean stop/restart); `audio_library.tsx` (`AudioLibraryManager`, `M9AudioLibraryPage`); `video.tsx` audio draft state, Audio tab, resolved preview state, audio-aware transport, timeline audio lane/cues, preview overlap/seek/mute handling, dynamic export modal summary/result/cancel/retry, dashboard chip/button, library-asset refresh re-resolution; `main.tsx` Audio Library nav/route `/video/audio`; `styles.css` audio styles.
- **Docs & artifacts:** `docs/AUDIO_GUIDE.md`, `docs/M9.7_REVIEW.md`, this progress update, new versioned gallery + reports + manifest under `data/exports/m9/audio/M9_2026-12-21_audio_v1/`; `.gitignore` ignores runtime `data/audio/`.

## M9.6 historical exact state (preserved)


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
| `pytest -q` (M9.10 final code) | **176 passed in 180.91 s (0:03:00)** (real workspace; temp `DATA_ROOT` isolation; real m5/m6 file counts unchanged 636→636 / 667→667; no concurrent real jobs) |
| Clean-package `pytest -q` (M9.10 final zip) | **171 passed, 5 skipped in 180.39 s (0:03:00)** (expected skips for local legacy archive/media, historical M4/M8 audit galleries and M9.3 prototype report absent from clean package) |
| `test_m9_10_release.py` | **7 passed** (FFmpeg/libx264 check + errors, port fallback/strict/reuse/PID match, shutdown middleware token, stop PID mismatch/graceful, release manifest/checksum/exclusions, health PID) |
| M9.10 release package | `release/CatchStatsStudio_M9.10_2026-12-22.zip`: 212 files, 2,670,236 B, SHA-256 `6ff23179562cc0555b763bb3fa6581b08b0a67de144db4cb5d505fc30d4aec28`; manifest 212/212 hashes verified; zero forbidden files; clean extraction in path with spaces; install exit 0; clean-package pytest pass |
| M9.10 launcher verification (final package) | **12/12** checks: dummy unrelated app on preferred 8050 untouched; fallback 127.0.0.1:8051 loopback-only; health PID match; reuse; strict-port error; stop ignores unrelated port; probe created; graceful safe stop only Studio; restart preserves probe; reinstall backup `studio_db_20261222_101601.sqlite3` integrity + probe preserved; invalid FFmpeg actionable; clean manifest no secrets/runtime data; stop fallback check ok (invalid token → 403 → verified PID force stop) |
| M9.10 workflow/API/MP4 QA | **18/18** isolated packaged checks: 90/90 ideas + 20 templates matrix 90/90 + conversion coverage 20/90; 6 official examples (#24/#2/#3/#4/#7/#6) captions/ZIP CRC/MP4 probe+decode (audio #2 AAC 48k stereo, silent 0 audio); fresh Wed All Formats #30 (idea #45 T01 15 s, 450 f, 1,593,909 B silent MP4, ZIP 3,922,069 B/21, captions 253/408/232); fresh Sun Carousel #31 (fixture 1324, pub 2026-12-27, angles 68/20, ZIP 856,215 B/11, captions 299/505); conversion #111 CV 30 s 900 f; 5 profiles existing MP4 probe/decode; fresh draft #133 540×960@24 120 f 199,249 B silent + ZIP 702,608 B CRC/no storage_path; fresh audio #134 AAC 48k stereo 3 tracks 150 f 741,844 B + ZIP 1,307,399 B; queue active #135/queued #136 cancelled no MP4, retry #137 completed 540×960@24 120 f distinct output; restart recovery #138 failed Interrupted partial removed/error.txt + #139 completed draft 120 f valid 6.57 s after 2.41 s restart |
| M9.10 browser QA (Chrome desktop + 390px mobile) | **22/22** checks, 0 page/console errors, 16 screenshots: dashboard, 90 ideas, templates 20/matrix/quiz filter/T20 #55 preview, editor preview/scenes/tabs/export modal 5 profiles, template #112 + converted #111 provenance, audio #104 Audio tab + library, Convert to Reel modal, Wednesday UI Post #34 captions+ZIP 386,837 B CRC, Sunday empty week/angles + UI Carousel #35 captions+ZIP 2,200,643 B CRC, All Formats #30 page images/captions/silent playback, audio Reel #2 playback audio bytes >0, Export Center 5 chips/worker/preview 540×960/browser MP4 download SHA match + ZIP CRC, prior routes smoke, 14 mobile routes overflow 0 px + convert modal fits (x22 w346) |
| M9.10 preservation audit | **ok=True**: 14,822/14,822 baseline files (4,751,385,225 B) unchanged; missing 0; SHA-256 mismatches 0; size mismatches 0; unexpected new files 0; allowed new evidence dir only (40 manifest files + manifest = 41 files, 18,076,199 B); excluded ephemeral `data/runtime/m9_render_queue.lock`; real Studio 8001 healthy/snapshot #5 untouched |
| `pytest -q` (M9.9 historical) | **169 passed in 188.40 s (0:03:08)** (M1?M9.9; final full suite on final code, Studio stopped, no concurrent real jobs) |
| `test_m9_audio.py` | **9 passed** in 33.2 s (M9.7 audio library/editor/export/cancel/API/old silent contract) |
| M9.7 browser QA (Chrome) | **87/87 checks**, 0 failed, 0 errors; comp #67, duplicate #68; renders #50 cancelled, #51 audio 47.12 s, #52 silent 45.07 s; 19 screenshots captured (14 curated into gallery) |
| `test_m9_8.py` | **9 passed in 38.10 s** targeted final re-run on final code (M9.8 formats/preview/T08 labels/conflicts, Wednesday All Formats + real M6 exports + ZIP, silent default vs opt-in audio, M9.5 conversion fallback/errors, quiz secrecy, Sunday single/three/all + fixture errors, job idempotency/cancel/retry/regenerate/API/CSRF, stale warnings); included in full suite |
| M9.8 browser QA (Chrome) | **37/37 checks**, 0 failed, 0 errors, 0 page errors, 0 unexpected console errors (4 expected 422/409 HTTP console messages recorded separately; 10 sandboxed-preview notices ignored); 18:50:08 → 18:55:03 EET; 11 screenshots; 4 package ZIP downloads CRC OK; user flows Wed Reel cancel/retry + opt-in audio, Wed All Formats alternate/silent, edit/save/reopen, Sunday empty week, Sunday quiz T12 single reel, Sunday All Formats T08 3 games, regenerate, regression smoke |
| M9.8 mobile 390×844 (Chrome) | **18/18 checks**, 0 page/console errors, 0 px overflow across Wednesday/Sunday/packages pages; fixed M7 preview frame mobile overflow; 4 screenshots |
| M9.8 gallery examples (numeric) | **177/177 checks** across packages #24/#2/#3/#4/#7/#6 (38+35+32+39+18+15); 4 real MP4s full decode clean, ffprobe H.264 High yuv420p 1080x1920 30/1 faststart, Δ 0.0 ms, 3 silent (0 audio streams) + 1 opt-in AAC 48k stereo peak −18.912 dBFS 0 clipped; preview/export consistency 0 diffs; ZIP CRC OK; hook thumbnails 1080x1920; quiz secrecy verified |
| M9.8 QA/post-patch packages (numeric) | pkg #16 Wed Reel 15 s audio OK; #17 Wed All Formats 15 s silent OK; #18 Sunday quiz Reel 20 s silent OK; #19 Sunday All Formats 60 s silent OK; #20 regenerated Post OK; post-patch real job #65 → pkg #21 Sunday Single Reel T18 30 s silent (52.9 s render, hook thumbnail 1080x1920) OK |
| M9.8 Chrome gallery playback | **4/4** gallery Reels played in installed Chrome (currentTime 2.26–2.31 s after 2 s, 1080x1920, audio decoded bytes 62,500 for opt-in audio ex02 / 0 for silent ex01/03/04); **90/90** local URLs HTTP 200; 0 page/console errors |
| M9.8 preservation audit | **ok=True**: 5,692/5,692 baseline files unchanged; 16 baseline comps + 17 baseline renders unchanged; M9.6/M9.7 galleries untouched; old silent comps unchanged; 20/20 template library intact |
| `test_m9_9.py` | 8 new tests (profiles geometry/CRF/ETA; all 5 profiles real engine+ffprobe/full-decode validation; priority/FIFO ordering + positions + no overwrite; worker failure clear error/retry/new folders; real progress/ETA + active cancel + API retry; queued cancel/non-cancellable/single worker; restart recovery interrupts active + resumes queued; Export Center API/CSRF/downloads/ZIP) |
| M9.9 browser QA (Chrome desktop + 390px mobile) | **25/25 checks**, 0 failed, 0 errors, 0 page/console errors; 07:36:56 → 07:38:47 EET; 14 screenshots; dashboard/editor profiles, draft24 live states+ETA+preview+MP4/ZIP downloads, Export Center preview/list, queue ordering single concurrency queued cancel, active cancel+retry, real failure+retry, audio export encoding state+AAC48k+playback, M9.8 rows/legacy download, regression pages, mobile 0 overflow |
| M9.9 gallery samples (numeric) | **134/134 checks** across 6 real queue renders (#120 vertical30 150f 616,581 B; #90 vertical60 300f 520,193 B; #87 draft24 120f 199,249 B; #88 square 150f 285,907 B; #89 feed 150f 396,601 B; #91 audio30 150f 741,844 B AAC LC 48k stereo peak −16.832 dBFS 0 clipped); all profiles ffprobe/full decode/Δ0.0 ms/faststart/stage history/ETA/ZIP CRC |
| M9.9 Chrome gallery playback | **ok=True**: 66 gallery URLs HTTP 200; 6/6 videos played in installed Chrome (1.528–1.595 s after 1.6 s, correct dims), silent audio bytes 0 / opt-in audio 44,564; 0 page/console errors |
| M9.9 real restart recovery | **ok=True**: Studio killed mid-render (#92 60fps at 12%, 31/300, ETA 0:16) with #93 queued; after restart new worker recovered #92 as failed Interrupted (partial MP4 removed, error.txt kept) and resumed #93 to completed draft 540x960@24 120 f 5.0 s valid in 7.9 s |
| M9.8 queue integration | **ok=True**: real Wednesday Reel pkg #25/job #69 (idea #16 One-Man Army, T03 30 s, render #94 900 f 3,268,341 B, 62.8 s) + All Formats pkg #26/job #70 (idea #35 Who Runs the Offense?, T03 30 s, render #95 900 f 3,300,442 B, ZIP 5,505,430 B/20 files, 68.2 s); stage histories incl. encoding; Export Center rows playable/downloadable |
| M9.9 preservation audit | **ok=True**: 5,692/5,692 baseline files unchanged; 16 comps + 17 renders; M9.6/M9.7 galleries unchanged; M9.8 gallery/packages intact; old comps ≤74 with audio only M9.7 audio set |
| M9.7 gallery examples (numeric) | **154/154 checks** across comps #69–#74 / renders #53–#58; 279.81 s render; 0 clipped; preview/export consistency 6/6; peak stress +7.0 dBFS → −0.722 dBFS |
| M9.7 Chrome gallery playback | 6/6 gallery videos + QA audio/silent renders played; audio decoded bytes >0 for audio files / 0 for silent; all URLs HTTP 200; 0 errors |
| M9.7 compatibility/preservation | 20/20 templates silent; 5,692/5,692 baseline files unchanged; 16 baseline comps + 17 baseline renders unchanged; 39 comps ≤#62 no audio key; 38 old renders intact |
| `manage.py sync_audio_library` | 9 built-in original non-vocal WAVs registered (3 loops + 6 SFX), 48 kHz stereo pcm_s16le |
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

Browser validation: M5 baseline dashboard/Matchup Center/editor flows; M5.1 dashboard (4 status cards, 2 action cards, 4 discoveries, 6 recent rows), Matchup Center (20 fixtures, 3 suggestions, Time TBC), duplicated Wednesday editor lock/edit/reorder/save/revisions/snapshot/preview/export workflow, quiz preview 3 dots with clean cover/question and explained reveal, single editor preview, 390px dashboard, Matchup Center, carousel, quiz, single, Create, Ideas and Discovery routes all scrollWidth 390 with zero horizontal overflow and no console errors. M6 browser validation: dashboard M6 panel; `/projects` search/filter/history/duplicate/archive/restore; project 94 plan bar/copy studio/manual caption/5 alt fields/3 export versions/preview 5; temp copy hand edit persistence + manual badge + unsupported `99.9` warning; temp square UI export 13 files verified + ZIP HTTP 200; project 97 single status/alt; project 96 quiz pre-reveal clean + reveal alt answer; `/exports` filters/re-download; calendar week 7 days / month 35 cells December 2026 / UI assign A+B 2027-02-10 / duplicate warning present + dismissed / unschedule; M3 project 2 and M5.1 project 72 smoke; all six M6 390px routes scrollWidth 390; 0 console errors. All 45 M6 validation slides/ZIPs checked, 15 phone previews and selected native/square/story PNGs plus gallery inspected; all 25 M5.1 native/phone PNGs and earlier gallery inspected previously. M7 browser validation (fresh desktop session per workflow): dashboard/create/Matchup Center visible Generate actions; Wednesday 5 distinct candidates with previews/key figures/sample/filters/source/reasons, stats 60 evaluated / 8 blocked / 2 partial / repeat suppression list, Refresh validated data mode `refreshed_local` snapshot #3 external calls 0, alternate candidate selected, progress observed -> Draft job #21 (5 slides, validation passed), caption edit save/reload persisted + manual badge, M6 native export UI ZIP 486532 bytes/13 files verified; Sunday default publication Sunday 2026-12-13 -> Mon 14–Sun 20 Dec, double round rounds 17+18, 20 verified/0 excluded, 18 weeks including empty, empty week 2027-02-14 state, remove/reorder/restore selection, 30 evaluated/30 supported per fixture, alternate angle 48->41 + preview refresh, job #22 Draft 6 slides preserving fixture order/date/round/Time TBC, copy 3 alternatives + distinct IG/FB + 6 alts + clean validation, M6 native export UI ZIP 613286 bytes/14 files verified; regression Matchup Center + M6 project 94; all six 390px routes (dashboard, create, both generate pages, projects 149/150) scrollWidth 390; 0 console errors. All 6 M7 ZIPs/30 slides verified; 10 M7 phone previews and selected native/square/story PNGs plus gallery (1860x4957) and screenshots inspected. Temp browser projects 155/156 cleaned. M9.6 browser validation: installed Google Chrome via Playwright channel=chrome, 16/16 checks pass, 0 page/console errors (expected blocked 422/409 HTTP console messages recorded separately): library 20 cards, search quiz -> T12/T13/T14, filters series Sunday 13 / duration 60 / adaptation quiz / scatter / idea #55 -> T01,T20, `/ideas` Night After Night -> `/video/templates?idea=55`, T01 preview clock advances, T20 idea #55 native histogram preview 8 bins/bars, T04 alternate idea/duration/style, T06 idea #46 30s duration_conflict 422 + 60s recovery 1800f, incompatible API 422, T01 create/edit/save/reopen/lock, pinned refresh 409 template_pinned, real UI export render #49 450f 1080x1920@30fps validation+playback ok download matches disk, T20 histogram composition created, synthetic pinned stale-snapshot notice, M9.4 #16 / M9.5 #34 editor + convert preview #166/coverage + prior galleries 200; 18 screenshots; installed Chrome playback 111/111 + served gallery page ok=True. M9.7 browser validation: installed Google Chrome via Playwright channel=chrome on real Studio UI, 87/87 checks pass, 0 page errors, 0 unexpected console errors (4 console 404 logs only during deliberate missing-file test; expected 422/409 HTTP rejections recorded separately): Audio Library 9 built-ins + 4 invalid upload rejections + valid WAV narration fixture #22 & MP3 #23 uploads + metadata rename + explicit audition (1 context/1 source on click, 0 contexts on load/reload); dashboard silent chip + Audio Library link; created isolated V06 composition #67 via UI (0 AudioContext on editor load, silent default); added Orange Pulse loop (offset 0.5 s, trim 0–8 s, −8 dB, loop, fades 0.4/0.8), uploaded narration fixture (offset 1.0 s, trim 0.5–4.5 s, −2 dB, fades 0.05/0.15, never loops), 5 effects (opening frame 0, closing scene 3 start, reveal scene 2 start, custom tick scene 1 start +45f, custom bar transition scene 2 end −15f), master −1.5 dB, 7 audible tracks; invalid trim error + cleared; offset 999 s warning + resolved silent + cleared; enable toggle silent↔audio; mute/unmute 6↔7 audible; Web Audio instrumentation: 7 scheduled sources with exact plan-matching relative starts/offsets/loop bounds, clock drift 3 frames, pause live 0 & frozen frame 50, resume 5 remaining tracks with mid-track offsets, seek/scrub frame 204 (6.80 s) stops & restarts 3 remaining tracks (music offset 6.30 s), mute excludes/re-includes music, single context throughout; scene reorder moved scene-anchored effect frames `{0,540,120,45,525}`→`{0,540,0,465,405}` with undo/redo verified; scene 1 duration 4.0→5.0 s moved scene effects `{0,570,150,45,555}` keeping manual tick 45; lock disabled timing & preserved cues; autosave rev #224, manual save rev #225, reload restores all fields/cues with 0 AudioContext, revision restore create #223 silent → audio #225 recovered (revs #226/#227), duplicate #68 copied plan; referenced asset delete blocked 409 + rename kept references and refreshed resolved metadata; audio export render #51 720f/24 s/47.12 s/22 spec checks/AAC 48k stereo 7 tracks/peak −8.066 dBFS/0 clipped/validation OK/download SHA-256 match/Chrome video playback currentTime 1.55 s audio decoded 44,449 bytes; cancelled render #50 no MP4 published; explicit silent render #52 0 audio streams; missing-file export refusal (renders 3→3) + restore; old #16/#34/#36/#55 silent & untouched; 19 screenshots captured (14 curated in gallery). Installed Chrome gallery playback: 6/6 videos played + QA renders, audio decoded bytes >0 / 0 for silent, all URLs 200.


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

15. **M9.7 narration fixture (no real narration recording):** no cleared human narration recording was supplied or found; verification/examples use a clearly labelled synthetic non-speech 3-tone test fixture; no microphone capture, voice synthesis or voice cloning exists.
16. **M9.7 numerical vs listening:** all audio checks are automated/numerical (ffprobe, full decode, PCM diagnostics, onset/envelope analysis, Web Audio instrumentation, Chrome video decode counters); no human listening test was performed and subjective mix/musical quality is not claimed.
17. **M9.7 preview vs export fidelity:** preview and export consume the same server-resolved plan and QA verified 0 metadata differences, but preview uses Web Audio linear ramps + `DynamicsCompressorNode` and export uses FFmpeg `volume`/`afade`/`alimiter` + AAC 192 kbps; not bit-identical; Chrome may reject preview decoding for a file FFmpeg can still export.
18. **M9.7 AAC metadata duration nuance:** per-stream ffprobe `duration` can differ by up to ~42.7 ms (two AAC frames) on sparse/silent-tailed tracks while container duration delta is 0.0 ms and decoded PCM delta ≤ 5 ms (within one 30 fps frame); validation enforces one-frame tolerance on container/decoded PCM and allows AAC frame granularity on stream metadata.
19. **M9.7 scope:** audio library/editor/preview/export only for existing timelines/converted reels/templates; no audio for M9.8 auto-generation, no M9.9 render queue, no publishing/deployment/network; runtime `data/audio/` and galleries under `data/exports/` are local/git-ignored (built-ins regenerate via `manage.py sync_audio_library`).

20. **M9.8 verification is automated/numerical (no human listening or subjective design-quality test):** ffprobe, full FFmpeg decode, PCM peak/clip/duration, ZIP CRC, PNG header dimensions, preview/export resolved-plan diffs, installed-Chrome DOM/Web Audio/video decode counters, and visual inspection of selected example PNGs/screenshots (ex01 thumbnail/story/carousel cover, ex04 T08 hook thumbnail, ex05 quiz/reveal slides, mobile package screenshots). Subjective mix/music quality, typography taste or platform upload rendering are not claimed.
21. **M9.8 local port 8001 note:** port 8000 was occupied by an unrelated local `Stock Manager` runserver (`D:\envs\server312`); Studio verification and all M9.8 URLs used `http://127.0.0.1:8001`; no unrelated process/file was touched. The same relative paths work on 8000 when free.
22. **M9.8 audio scope:** every generated Reel is silent by default (0 audio streams, no audio key on the new composition). Optional M9.7 built-in local audio (`music_bed`/`music_and_stings`) is opt-in and applied only to newly generated Reel compositions via `m9_studio.save_composition`; old silent compositions remain silent and untouched. No microphone capture, voice synthesis, uploads or external media calls were added for M9.8.
23. **M9.8 scope guard:** M9.8 only — no M9.9 render queue/background scheduler, no publishing/external scheduling/deployment/pushes/credentials/paid services/external backend edits/external media calls. Reel MP4 rendering waits synchronously (bounded 300 s, cancellable) on the existing M9.4 single-render path inside the explicit user-run M7/M9.8 job.
24. **M9.8 conversion preview / render coverage:** the Reel preview endpoint previews real M9.6 template compilation; M9.5 conversion preview is only available after a generated Draft source project exists (`conversion_preview_unavailable` structured error in preview). Template compatibility is compiler dry-run based; 9 real Reel MP4s exist in the curated/QA/post-patch evidence set (earlier QA/version renders remain in local DB history).
25. **M9.8 local QA/version history:** local Studio DB keeps 23 `GenerationPackage` rows = 6 curated gallery examples + QA/regenerated packages + preserved earlier example-01 versions (#1, #22, #23; final curated #24) and QA iterations (#8–#21), plus failed/cancelled QA jobs. Runtime `data/exports/` and `data/audio/` are local/git-ignored; the new gallery is local on disk only.
26. **M9.8 test isolation nuance:** `test_m6.py`/`test_m7.py` cleanup fixtures diff the real `data/exports/m6` tree (pre-existing behavior); do not run real generation jobs concurrently with pytest. The final example 01 (#24) was regenerated and validated with tests stopped; the final full suite ran with no concurrent real jobs.

27. **M9.9 verification is automated/numerical only (no human listening or subjective design-quality test):** ffprobe, full FFmpeg decode, PCM peak/clip checks, ZIP CRC, PNG dimensions, stage-history state machine, live queue telemetry/ETA, installed Chrome decode/UI checks and a real process kill/restart test. Subjective mix quality, typography taste and platform upload re-encoding are not claimed.
28. **M9.9 square/feed profiles are contain-fit:** 1080x1080 and 1080x1350 keep the complete 1080x1920 stage scaled to fit and centered on the themed background (no evidence/footer crop; no per-scene typography reflow). Draft 540x960@24 is uniform 0.5 scale sampled at 24 Hz; vertical 1080x1920@60 is true 60 Hz sampling of the same deterministic timeline. CRF defaults 19/20/21 (allowed 18–21); CPU libx264 preset medium.
29. **M9.9 single Studio-process worker:** one daemon worker thread with default concurrency 1; lock file + heartbeat prevents two live processes from processing the same queue. Queued rows persist and resume after Studio restart; an active row interrupted by Studio stop/restart is marked failed `Interrupted` (partial MP4 removed, error.txt kept) and requires explicit safe retry rather than auto-resuming partial work.
30. **M9.9 brief silent encoding state:** silent renders pass through `encoding` only while finalizing the MP4 container (sub-second, may be missed by live polling); every render records `metadata.stage_history` including `encoding`, and audio-mux renders show `encoding` visibly (~0.36 s mix in 5 s samples). All state counts/filters remain available.
31. **M9.9 local history volume:** Export Center lists up to 200 recent renders (active → queued → newest history) with status/profile filters; repeated QA/gallery runs left ~100 local render rows and preview `<video preload="metadata">` elements. No pagination yet; very large local histories would benefit from a default limit/pagination. Runtime `data/exports/` and `data/audio/` are local/git-ignored; the M9.9 gallery is local on disk only.
32. **M9.9 test isolation:** never run real generation/export jobs concurrently with pytest because legacy `test_m6.py`/`test_m7.py` cleanup fixtures diff the real data/exports/m6 tree; final full suite and real job/browser evidence were produced separately.
33. **M9.9 scope guard:** M9.9 only — no M9.10, publishing, external scheduling, deployment, pushes, credentials, paid services, external media/network calls or non-local services. Local port 8001 note: port 8000 is occupied by an unrelated local Stock Manager runserver; no unrelated process/file was touched.

34. **M9.10 FFmpeg dependency:** both install and start launchers require `ffmpeg`/`ffprobe` on `PATH` (or `M9_FFMPEG`/`M9_FFPROBE`) with `libx264`; missing FFmpeg stops startup with an actionable error before binding any port.
35. **M9.10 port fallback/safe stop scope:** automatic fallback tries up to 25 consecutive loopback ports (configurable), never touches other applications, and `--strict-port` fails fast. `stop_studio.bat` stops only verified Studio instances (health service + PID match), using token-protected graceful shutdown then verified process-tree fallback; active renders interrupted by a stop are marked failed `Interrupted` on next worker start and require explicit safe retry; queued renders resume.
36. **M9.10 release package excludes data:** package contains source/launchers/tools/operational docs/tests+fixture/pinned dependency manifests/built frontend/branding only; excludes secrets/local overrides, databases, snapshots/history, runtime exports/media/audio, backups, caches, virtualenvs, `node_modules`, archive, private workspace data and milestone review/progress logs. Fresh installs start with an empty database until local snapshots/caches are supplied or explicit live sync is run.
37. **M9.10 test isolation/clean-package skips:** pytest uses a temporary `DATA_ROOT` (`studio/tests/conftest.py`) and never writes real `data/exports`/`data/audio`/`data/runtime`; clean-package pytest skips 5 local legacy archive/media/historical gallery/prototype tests (real workspace full suite 176 passed; clean package 171 passed / 5 skipped). Do not run real jobs concurrently with pytest.
38. **M9.10 verification boundaries:** automated/numerical MP4/ffprobe/full-decode/ZIP CRC/Chrome checks only (no human listening or subjective design review); launcher browser-open path not visually automated (checks used `--no-browser`); no Windows service/desktop shortcut/firewall automation; QA used local official snapshot #5 + copied local caches/fixtures in an isolated workspace (port 8060), not the real workspace DB; real Studio 8001 untouched; nothing pushed/published/deployed.

## Resume protocol

Read `docs/M9.10_REVIEW.md` first, then `docs/M9.9_REVIEW.md`, `docs/M9.8_REVIEW.md`, `docs/M9.7_REVIEW.md`, `docs/AUDIO_GUIDE.md`, `docs/M9.6_REVIEW.md`, `docs/VIDEO_TEMPLATE_LIBRARY.md`, `docs/M9.5_REVIEW.md`, `docs/M9_ARCHITECTURE.md` (sections 3-5), `docs/INSTALLATION.md`, `docs/BACKUP_RESTORE.md`, `docs/KNOWN_LIMITATIONS.md`, `docs/M8_REVIEW.md` and prior milestone reviews, this file. Run (do not run real generation/export jobs concurrently with pytest):

```powershell
.\.venv\Scripts\python.exe studio\manage.py check
.\.venv\Scripts\python.exe studio\manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m pytest studio\tests\test_m9_audio.py -q
.\.venv\Scripts\python.exe -m pytest studio\tests\test_m9_8.py -q
.\.venv\Scripts\python.exe -m pytest studio\tests\test_m9_9.py -q
.\.venv\Scripts\python.exe -m pytest studio\tests\test_m9_10_release.py -q
.\.venv\Scripts\python.exe -m pytest studio\tests\test_m9_studio.py -q
.\.venv\Scripts\python.exe -m pytest studio\tests\test_m9_video_templates.py studio\tests\test_m9_convert.py studio\tests\test_m9_studio.py -q
npm.cmd --prefix studio\frontend run typecheck
npm.cmd --prefix studio\frontend run build
```

**M9.10 release evidence first:** `release/CatchStatsStudio_M9.10_2026-12-22.zip` (SHA-256 `6ff23179562cc0555b763bb3fa6581b08b0a67de144db4cb5d505fc30d4aec28`) + `.zip.sha256` + `.manifest.json`; `data/exports/m9/release/M9_2026-12-22_release_v1/` (`gallery_manifest.json`, `reports/` package/launcher/stop-fallback/workflow/browser/restart/mp4/test/preservation reports, `screenshots/` 16, `downloads/` 13, `package/` checksum+manifest); `docs/M9.10_REVIEW.md`; `docs/INSTALLATION.md` and `docs/BACKUP_RESTORE.md` for install/run/update/backup/recovery. Launchers: `install_studio.bat`, `start_studio.bat`, `stop_studio.bat`; release builder `tools/package_release.py`.

**M9.9 gallery preserved:** `data/exports/m9/queue/M9_2026-12-22_queue_v1/gallery.html` (local URL `http://127.0.0.1:8001/studio-exports/m9/queue/M9_2026-12-22_queue_v1/gallery.html`; Studio `http://127.0.0.1:8001/exports`; port 8001 note above), `gallery_manifest.json`, `media/` 6 profile samples, `bundles/` 6 render ZIPs, `reports/m9_9_validation_report.md|.json`, `reports/m9_9_browser_qa.json`, `reports/chrome_gallery_playback.json`, `reports/restart_recovery.json`, `reports/m98_integration.json`, `screenshots/` (14) and `docs/M9.9_REVIEW.md`. Open `/exports` (Render Queue & Export Center), `/video/103` (5s gallery sample composition) and `/video/104` (opt-in audio sample), or any composition editor Export MP4 modal (5 output profiles).

**M9.8 gallery preserved:** `data/exports/m9/generate/M9_2026-12-21_packages_v1/gallery.html` (local URL `http://127.0.0.1:8001/studio-exports/m9/generate/M9_2026-12-21_packages_v1/gallery.html`), `gallery_manifest.json`, `gallery_work.json`, `packages/example_01..06_*/`, `reports/m9_8_validation_report.md|.json`, `reports/m9_8_browser_qa.json`, `reports/m9_8_mobile_check.json`, `reports/chrome_playback_report.json`, `screenshots/` and `docs/M9.8_REVIEW.md`. Studio `/packages`, `/generate/wednesday`, `/generate/sunday` and package pages `/packages?package=24`, `?package=2`, `?package=3`, `?package=4`, `?package=7`, `?package=6` remain available.

Inspect the preserved M9.7 gallery (`data/exports/m9/audio/M9_2026-12-21_audio_v1/gallery.html`, local URL `/studio-exports/m9/audio/M9_2026-12-21_audio_v1/gallery.html`), `gallery_manifest.json`, `reports/m9_7_validation_report.md|.json`, `reports/m9_7_browser_qa.json`, assets/narration provenance, `docs/M9.7_REVIEW.md` and `docs/AUDIO_GUIDE.md`. Open local Studio `/video/audio` (Audio Library: 9 built-ins + uploaded WAV narration fixture #22/#24, MP3 test bed #23), `/video` (audio chips: #67 `Audio: AAC 48k`, old comps `Silent export`), `/video/67` (QA audio composition with 7 tracks, master −1.5 dB, renders #50 cancelled / #51 audio / #52 silent), `/video/68` (duplicate), example compositions `/video/69`–`/video/74` (silent default, music only, music + effects, non-speech narration fixture, T01 short loop, CV long trim), old/template comps `/video/16`, `/video/34`, `/video/36`, `/video/55`, and `/studio-api/v1/m9/audio/assets/`. Built-ins regenerate with `manage.py sync_audio_library`; runtime audio/renders live under git-ignored `data/audio/` and `data/exports/`. Preserved galleries: `data/exports/m9/templates/M9_2026-12-21_library_v1/gallery.html`, `data/exports/m9/studio/M9_2026-12-21_convert_v1/gallery.html`, `data/exports/m9/studio/M9_2026-12-21_studio_v1/gallery.html`, `data/exports/m9/prototypes/M9_2026-12-21_prototypes_v2/gallery.html`. If data caches are missing, run `manage.py sync_history --cached-only` and `manage.py sync_game_logs --cached-only` (offline, cached) or the normal bounded sync commands; use Data Manager `sync_data` for a fresh active snapshot. **M9.10 is complete and awaiting user review; nothing pushed/published/deployed. Hard stop after M9.10 for review.**
