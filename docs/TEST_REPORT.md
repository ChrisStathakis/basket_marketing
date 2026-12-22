# Test Report - M1 through M9.10

## M9.10 final checks (latest)

Date: 2026-12-22 (Europe/Athens). Snapshot #5 (20 Dec 2026, 2026-2027). M9.10 Final QA and Packaging.

| Command / check | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q` (real workspace, final code) | **176 passed** in 180.91 s (0:03:00); temp `DATA_ROOT` isolation; real m5/m6 file counts unchanged; no concurrent real jobs |
| Clean-package `pytest -q` (final release zip) | **171 passed, 5 skipped** in 180.39 s (0:03:00); expected local legacy archive/media/historical-gallery/prototype skips |
| `studio\tests\test_m9_10_release.py` | **7 passed** (FFmpeg/libx264 check + errors, port fallback/strict/reuse/PID verification, shutdown middleware token, stop PID mismatch/graceful, release manifest/checksum/exclusions, health PID) |
| `studio\manage.py check` | 0 issues |
| `studio\manage.py makemigrations --check --dry-run` | No changes detected |
| `studio\manage.py migrate --check` | clean (rc 0) |
| `npm.cmd --prefix studio\frontend run typecheck` / `npm.cmd --prefix studio\frontend run build` | pass / pass (Vite 7.3.1; app.js 641.71 kB / gzip 171.42 kB; app.css 155.68 kB) |
| Release package | `release\CatchStatsStudio_M9.10_2026-12-22.zip` — 212 files, 2,670,236 B, SHA-256 `6ff23179562cc0555b763bb3fa6581b08b0a67de144db4cb5d505fc30d4aec28`; manifest 212/212 hashes verified; zero forbidden files |
| Clean packaged install/start/stop (path with spaces) | install exit 0; launcher verification **12/12** (FFmpeg check, loopback-only, fallback 8050→8051 with unrelated dummy listener untouched, health PID match, reuse, strict-port error, stop ignores unrelated port, probe project, graceful safe stop only Studio, restart preserves probe, reinstall safe backup `studio_db_20261222_101601.sqlite3` + live preservation, invalid FFmpeg error, clean manifest); stop fallback check **ok** |
| Isolated workflow/API/MP4 QA | **18/18**: 90/90 ideas + 20 templates matrix 90/90 + conversion coverage 20/90; 6 official examples captions/ZIP CRC/MP4 probe+decode; fresh Wed All Formats #30, fresh Sun Carousel #31, conversion #111; 5 profiles MP4 probe/decode; fresh draft #133 silent + ZIP; fresh audio #134 AAC 48k stereo 3 tracks + ZIP; active/queued cancel + safe retry #135–#137; restart recovery #138 interrupted/#139 completed ok |
| Installed Chrome browser QA (desktop + 390px mobile) | **22/22**, 0 page/console errors, 16 screenshots; Wednesday/Sunday UI packages #34/#35, templates/T20 #55, Reel editor/template/converted provenance, Convert to Reel modal, All Formats/audio playback, Export Center preview + MP4/ZIP downloads, 14 mobile routes 0 px overflow |
| Preservation audit | **ok=True**: 14,822/14,822 baseline files (4,751,385,225 B) unchanged; 0 missing/mismatches/unexpected new files; evidence `data\exports\m9\release\M9_2026-12-22_release_v1\`; real Studio 8001 untouched |

M9.10 deliverables: launchers check FFmpeg/ffprobe + libx264, loopback-only startup, automatic occupied-port fallback without touching other apps (+ `--strict-port`), running-Studio reuse, safe `stop_studio.bat`; clean local release package with manifest/checksum excluding secrets/databases/runtime exports/caches; isolated clean packaged install/start/stop in a path with spaces; install/run/update/backup/recovery docs; pytest temp `DATA_ROOT` isolation; isolated workflow/API/MP4/browser/restart QA; preservation audit; `docs\M9.10_REVIEW.md`. Nothing pushed/published/deployed; hard stop for review.

## M9.5 final checks (historical)

Date: 2026-12-21 (Europe/Athens). Snapshot #5 (20 Dec 2026, 2026-2027). M9.5 Convert Post or Carousel to Reel.

| Command / check | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q` | **132 passed** in 113.98s (123 prior M1-M9.4 + 9 M9.5) |
| `.\.venv\Scripts\python.exe -m pytest studio\tests\test_m9_convert.py -q` | **9 passed** (all 20 native stage builders, conversion, conflicts/selection, quiz secrecy/pairing, locked content, copy/config, unsupported/blocked/missing evidence, missing imagery/stale/manual copy, idempotency, pinned refresh, revisions/duplicate, API/CSRF) |
| `npm.cmd run typecheck` / `npm.cmd run build` (in `studio\frontend`) | pass / pass (`app.js` ~520 kB, `app.css` ~130 kB) |
| `studio\manage.py check` | 0 issues |
| `studio\manage.py makemigrations --check --dry-run` | No changes detected (M9.5 migration `content.0009_videocomposition_conversion_source` applied) |
| `studio\manage.py migrate --check` | clean |
| Browser UI QA (`m95_browser_qa.py`) | **8/8 scenarios OK**: single editor (cases 1/7/8), carousel editor (cases 2/3/6), My Projects list (cases 4/5); preset sweep 15/30/45/60 + style sweep editorial/punchy/cinematic per case; unsaved prompt Save & continue (#174) + Cancel/Use saved revision (#173); UI idempotency (#34 existing, created:false); invalid-config probes 9/9 expected; edit/save/reopen/export/download per case |
| Independent post-QA (`m95_post_qa.py`) | **OVERALL True**: media 8/8, frozen-evidence numeric parity 8/8, preview/export 24/24 (MAD 1.3077-1.9835, luma corr 0.99901-0.99971), layout issues 0, preservation True |
| Real Google Chrome playback (`m95_chrome_playback.py`) | **8/8**: decoded 1080x1920, played from start, seeked to final second, reached ended=True at exact duration; zero errors |
| Preservation | Sources #166-#173 unchanged; original projects/counts/export versions/non-CV compositions unchanged; renders +8; CV comps 0 -> 8; disposable #174 +1 prompt-save revision only |
| New gallery (`M9_2026-12-21_convert_v1`) | 108 files / 63,867,363 bytes (60.91 MiB); 8 playable MP4 copies, source-to-Reel comparisons, posters, screenshots, parity/mobile sheets, reports |

M9.5 deliverables: working Convert to Reel in single/carousel editors and My Projects; four duration presets (30s default), three animation styles, editable storyboard scene inclusion/headline overrides, live preview, unsaved Save-or-saved-revision prompt, cancel without mutation, idempotent create, pinned source/revision/snapshot provenance, locked-content and quiz/reveal pair enforcement, missing imagery fallback marks, conflict explanations + explicit scene selection, native animated chart/text scenes, independent edit/save/reopen/export through M9.4 video editor. New versioned gallery: `data\exports\m9\studio\M9_2026-12-21_convert_v1\gallery.html`; local URL `http://127.0.0.1:8000/studio-exports/m9/studio/M9_2026-12-21_convert_v1/gallery.html`. Original absolute MP4 paths: see `docs\M9.5_REVIEW.md`. M9.4 gallery and exports untouched; no M9.6 started.

M9.5 defects fixed during QA: missing `esc` import; quiz question required empty answer before reveal; quiz/reveal M5 mutual `pair_id` canonical pair key; scatter axis ticks/callout overflow outside safe box; line chart unresolved CSS theme token + final x-label collision + duplicate season subhead; missing-imagery fallback tile dropped by 4-tile hook cap; boilerplate/repeated cover/takeaway/quiz/closing copy de-duplicated; locked-vs-quiz conflict reason precedence; M3 synthetic scatter subhead `... vs`; export auto-start duplicate-request guard. Details: `docs\M9.5_REVIEW.md`.

## M9.4 final checks (historical)

Date: 2026-12-21 (Europe/Athens). Snapshot #5 (20 Dec 2026, 2026-2027). M9.4 Video Studio & Timeline Editor.

| Command / check | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q` | **123 passed** in 101.62s (111 prior + 12 M9.4) |
| `.\.venv\Scripts\python.exe -m pytest studio\tests\test_m9_studio.py -q` | **12 passed** |
| `npm.cmd run typecheck` / `npm.cmd run build` (in `studio\frontend`) | pass / pass |
| `studio\manage.py check` | 0 issues |
| `studio\manage.py makemigrations --check --dry-run` | No changes detected (M9.4 migration `content.0008` applied) |
| `studio\manage.py migrate --check` | clean |
| `studio\manage.py verify_workspace` | `ok:true`, `errors:[]`, DB integrity ok; only pre-existing R14 legacy asset gaps |
| `studio\manage.py validate_m9_prototypes --dir data\exports\m9\prototypes\M9_2026-12-21_prototypes_v2` | **6/6 passed**, 0 errors, 0 warnings; approved v2 MP4s/gallery/metadata untouched (its validation_report.json timestamp refreshed) |
| Six browser-UI workflows (`m94_six_workflows.py`) | **6/6 OK**: create, rename, data controls, timing/transition edits, live preview, boundary check, manual save, reload/reopen, export, in-modal playback to ended, download 200 |
| Independent post-QA (`m94_post_qa.py`) | media **6/6**, data parity **6/6**, full-res preview↔export **18/18** points (MAD 1.36–1.98, luma corr ≥0.99924) |
| Browser supplement (`m94_browser_supplement.py`) | exact scene boundary UI **6/6**, UI preview iframe↔scaled MP4 **18/18** (MAD 6.56–7.70) |
| Browser feature QA (`m94_browser_features.py`, comp #27) | **49/49 checks pass**: seeking/playback/zoom/scrub, drag+Alt-key reorder, add/duplicate/remove, lock enforcement+persistence, timing/style edits, undo/redo, save/reopen, revision restore, autosave failure + local draft recovery, invalid config blocked with exact reason, refresh Cancel/Apply + stale warnings + manual preservation, dashboard rename/duplicate/resume |
| Renderer error UI (separate server, invalid `M9_FFMPEG`) | actionable error + Retry rendered in modal; failed output folder kept with `error.txt`; unit tests cover concurrent render rejection, no overwrite, lock release |
| New gallery playback (`m9_validate.playback_check`) | **6/6 videos played to ended**, 6 cards, 0 errors, no external URLs |

M9.4 deliverables: new versioned gallery `data\exports\m9\studio\M9_2026-12-21_studio_v1\gallery.html` (media copies, posters, screenshots, parity sheets/frames, reports, validation_report.json, metadata.json); six UI-exported MP4s with original absolute paths in `docs\M9.4_REVIEW.md`. All six: 1080×1920, CFR 30 fps, H.264 High/yuv420p, CRF 19, faststart, no audio, exact decoded frames (714/750/750/696/702/702), duration within 1 frame, full decode clean, Chrome playback ended, data parity against fresh snapshot #5 bundle, copy reconciliation verified (only V01 manual headline). Render worker 42.8–46.6 s per video; full browser workflow 71.6–76.3 s each.

M9.4 defects fixed during QA: redo stack ref timing; unlock+edit same-save lock flow; renderer worker ORM-in-Playwright event loop (progress reporter thread); auto-derived copy/manual tracking across controls/fixture/threshold changes (all six workflows re-exported); new-scene preview seek; scene row readability/safe-zone label; export summary sample times; short-video validation sampling. Details: `docs\M9.4_REVIEW.md`.

## M9.3 final checks (historical)

Date: 2026-12-21 (Europe/Athens). Snapshot #5 (20 Dec 2026, 2026-2027). M9.0-M9.3 Video & Reels Studio.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q` | **111 passed** (102 M1-M8 + 9 M9) |
| `.\.venv\Scripts\python.exe -m pytest studio\tests\test_m9.py -q` | **9 passed** |
| `studio\manage.py export_m9_storyboards` | Wednesday/Sunday clean M9.1 storyboards + mobile review; 0 layout issues; guides 0 |
| `studio\manage.py export_m9_prototypes` | 6 MP4 prototypes rendered; validation `ok:true`, 6/6 passed, 0 errors; 4,470 frames; 310.8 s export + 74.9 s validation |
| `studio\manage.py validate_m9_prototypes --dir data\exports\m9\prototypes\M9_2026-12-21_prototypes_v2` | verified independently (see meta/validation report) |
| `studio\manage.py check` | 0 issues |
| `studio\manage.py makemigrations --check --dry-run` | No changes detected |
| `studio\manage.py migrate --check` | clean |
| `studio\manage.py verify_workspace` | pass; only pre-existing R14 legacy gaps |
| `npm.cmd run typecheck` / `npm.cmd run build` (in `studio\frontend`) | pass / pass |

M9 deliverables: `data\exports\m9\prototypes\M9_2026-12-21_prototypes_v2\` (6 silent MP4s, gallery.html, thumbnails, storyboards, source_data, metadata.json, validation_report.json, validation_frames). All six: 1080x1920, CFR 30 fps, H.264 High/yuv420p, CRF 19, faststart, no audio, exact frame counts, full decode clean, Chrome playback to ended, 0 blackdetect segments, 0 layout/guide/banned-copy/HTTP issues, independent data parity passed. M9.1 storyboards: `data\exports\m9\design_system\M9_2026-12-21_storyboards\`. Full evidence/performance/limitations: `docs\M9_REVIEW.md` and `docs\M9_ARCHITECTURE.md`.

Test-only date-hardening fixes: discovery include-saved test uses limit 90; M7 Sunday job tests freeze `_today` to 2026-12-14; no M1-M8 production behavior changed.

## M8 final checks (historical)

Date: 2026-12-15 (Europe/Athens). Snapshot #3 (13 Dec 2026, 2026-2027). M8 Phases 14-15.

| Command | Result |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q` | **102 passed** |
| `.\.venv\Scripts\python.exe -m pytest studio/tests/test_m8.py -q` | **10 passed** |
| `studio/manage.py check` | **0 issues** |
| `studio/manage.py makemigrations --check --dry-run` | **No changes detected** |
| `studio/manage.py verify_workspace` | **Pass**; only pre-existing R14 legacy gaps |
| `npm.cmd run typecheck` (in `studio/frontend`) | **Pass** |
| `npm.cmd run build` (in `studio/frontend`) | **Pass** |
| `studio/manage.py export_m8_audit` | **90/90 available + rendered, 0 failures, 20/20 families** |
| `studio/manage.py export_m7_gallery --reuse-exports` (prior validation intact) | **6 packages / 30 slides** present and re-audited |
| `studio/manage.py sync_game_logs` (first full bounded run) | **160/160 completed games; 3,829 rows; 0 quality issues; 161 bounded requests; cached rerun 0 requests** |

Test counts by file (102 total): `test_archive.py` 1, `test_legacy.py` 7, `test_m21_logic.py` 5, `test_m3.py` 16, `test_m4.py` 21, `test_m5.py` 5, `test_m51.py` 5, `test_m6.py` 9, `test_m7.py` 14, `test_m8.py` 10, `test_metrics.py` 4, `test_quality.py` 4, `test_sync_fallback.py` 1.

## M8 Phase 14 - independent audit and fixes

### Metrics, units, filters and denominators

- **PPP/positional:** across all 20 teams, source PPP equals aggregate points / possessions within 1e-3; `ppp_diff = ppp - allowed_ppp`; scorer positional PPP sums to team PPP/allowed PPP within 1e-3; positional shares use the three-position sum denominator (sums to 1.0) and are explicitly team-possession based, never individual defensive efficiency.
- **Shooting:** team eFG, TS%, TOV%, three-point rate reproduced exactly from completed team-game totals; player eFG reconciled for >250 players (max diff ~0.0001); player TS within source rounded tolerance (~0.0033 using derived games).
- **Quarter/overtime:** 320 team-game rows audited; 18 rows = 9 overtime games where source `extra_periods` is 0; each OT row's final points = regulation quarter sum + inferred overtime points; regulation sums tied in every OT game; final margin equals OT margin. Quarter/half ideas #61-#65 disclose regulation-only periods and exclusion of overtime.
- **Rolling form:** 220 upcoming fixtures never appear in team-game logs/form; #60 uses last five completed games and matches independent mean PPP-diff recomputation; form max 12 rows sorted.
- **Player transfers:** 32 multi-team player-season groups found; line-series history emits one weighted point per season; #57 matches by source player id across teams and weights multiple team rows by games; independent weighted recomputation matches top-10 rows; transfer player across the two latest seasons verified.
- **History:** 10 completed seasons only; active 2026-27 absent; #78 modern center first/last season values independently recomputed from source Center rows; #57/#50/#71/#79 use latest two completed seasons labels.
- **Fixtures/dedup/Athens/double rounds:** 220 upcoming fixtures unique by date/round/teams; 160 completed logs disjoint; 16 calendar weeks Monday-Sunday; 18 selectable weeks incl. double/empty; synthetic duplicate/played/ambiguous fixtures excluded with reasons; Athens date boundary (UTC 22:30 -> next day Athens) checked; publication Sunday mapping 13 Dec -> 14-20 Dec and 20 Dec -> 21-27 Dec; invalid Monday rejected.
- **Filters:** all new player game-log ideas expose Min 5 GP qualification, Min minutes per game and units/sample/qualifications; window 3-20 configurable for #51/#52/#56, focus player override works, filtering changes pools; #15 y-axis verified from game-log population SD rather than source cv*score; #16/#35 verified from exact logs/team totals.

### 90-idea audit result

Machine-readable: `data/exports/m8/M8_2026-12-15_audit/matrix.json`, `matrix.csv`, `summary.json`, `renders/` (90 native 1080x1350 PNG + 90 phone 390x488 PNG + 90 HTML), `gallery.html`, `M8_audit_gallery_2026-12-15.png` (1860x12168).

| Metric | Result |
|---|---:|
| Registered canonical ideas | **90** (60 Wed / 30 Sun) |
| Available (full coverage) | **90** |
| Partial / missing-source / missing-ingestion / implementation gaps | **0 / 0 / 0 / 0** |
| Rendered OK | **90 / 90** |
| Overflow / clipped SVG text / banned public-copy / render failures | **0 / 0 / 0 / 0** |
| Chart families accessible | **20 / 20** (19 renderers / 17 primitives / 3 alternates) |
| ORTG vs DRTG scatter violations | **0** |

Rechecked M4.1 IDs resolved: #15, #16, #32, #35, #51, #52, #55, #56, #57, #78. Synthetic missing-cache edges keep honest `blocked_missing_ingestion` blocks (or #32 labeled partial fallback) and are tested in `test_m8.py` without mutating public validation projects. M7 generation tests updated to new 60/60 Wednesday availability and synthetic blocked-row handling.

### Visual review and M8 defects fixed

- Ranked-bar fills invisible due inline span -> added `display:block` (fixes #16/#35 and all ranked-bar ideas).
- Line-series edge labels clipped (#51) and adjacent final labels overlapped (#78) -> first/last anchored start/end and adjacent final regular label replaced.
- Slope left labels clipped (#57) -> widened left/right margins to 230/170px.
- #78 headline said "Threes" for attempts -> corrected to "Three-Point Attempts".
- Duplicate surnames on line legends (#51/#52) -> team short added when surname duplicated (e.g., Wright (Olimpia Milano)).
- Quiz alt prefix used "Clue slide" for blind player quiz -> "Quiz slide" for `quiz_reveal`, "Clue slide" for `clue_reveal`; reveal alt double period removed.
- Quarter/half splits overtime disclosure notes added; #57 multi-team season aggregation by games fixed; source `extra_periods` missing flag handled via reconciliation; M8 local-vs-live sync UI distinction and Data Manager link added; `/studio-exports/m8/` route added.

## Browser QA (Phase 14)

Artifacts: `data/exports/m8/M8_2026-12-14_qa/browser_validation.json`, `screens/` (28 PNG screenshots).

- **Fresh desktop Wednesday session:** dashboard -> Generate Wednesday Content -> local data status/sync distinction/Data Manager link -> actual local refresh (`refreshed_local`, snapshot #3, external calls 0, 5 candidates retained) -> synthetic failed refresh (503 error shown, candidates retained) -> synthetic offline fallback + fresh warning UI checks -> candidate list 5 distinct subjects -> alternate candidate selected (Tj Shorts / Who Runs the Offense?) -> progress/Cancel observed -> Draft completed (job #27, validation passed) -> editor Draft status, no planned date -> slide 2 locked, regeneration retained locked slide with message -> Copy 3 alternatives, distinct IG/FB, 4 alt texts, validation ok -> hand edit saved/reloaded with Hand-edited badge -> Revisions ledger 3 saves -> calendar planned 2026-12-16 and visible in calendar -> native (with evidence.csv), square, story ZIP exports (4 slides each; 13/12/12 files; 1080x1350/1080x1080/1080x1920; CRC/order/dimensions/captions/alt/public validation/no local paths/no bundle passed) -> Export Center re-download all 3 SHA-matched.
- **Fresh desktop Sunday session:** dashboard -> Generate Sunday Preview -> local sync distinction/Data Manager link -> default publication Sunday dynamically 2026-12-20 (next Athens week) -> empty week 2027-02-14 honest state/no confirm -> selected double-round publication Sunday 2026-12-13 -> Mon 2026-12-14..Sun 2026-12-20, rounds 17+18, double round pill, 20 verified, Time TBC -> 3 fixtures selected/reordered/restored -> confirmed [Paris vs Olympiacos, Olympiacos vs Partizan, ASVEL vs Dubai] -> 3 x 30 evaluated/30 supported/0 unavailable -> alternate primary angle changed (41 -> 60) with previews -> Draft completed (job #28, 9 slides incl. quiz+reveal for ASVEL vs Dubai complementary, because non-quiz player concepts used earlier; validation passed) -> order/dates/rounds/Time TBC/cover question/closing question verified -> copy 3 alternatives, distinct IG/FB, 9 alts, validation ok; edit saved/reloaded; calendar 2026-12-20; native/square/story exports (9 slides each; 18/17/17 files) verified; Export Center re-download SHA-matched; revisions 4 -> restore restored revision #258 and created revision 5, status remained Draft.
- **Quiz leak checks:** idea #84 preview answer hidden before `Reveal answer` click and visible after; project 96 pre-reveal alt/captions/alternatives contain no LDLC/ASVEL/Villeurbanne, reveal alt names the answer (`copy` validation ok); Sunday temp Draft #162 quiz #84 pre-reveal slides/captions clean, reveal alt names answer, job validation `quiz_hidden: true`. (A browser heuristic initially included reveal alt in pre-reveal set and was corrected; `test_m6`/`test_m7`/`test_m8` assertions cover this.)
- **10 QA scenarios:** pace/differential (#4), usage/TS (#11), 3PT (#21), history (#78), interactive quiz (#84), three-game preview (Sunday), positions (#48), key players (#34), home/away (#66), double round (2026-12-13 week) all verified.
- **Edge cases:** empty week; simulated 503 local refresh; offline fallback UI; fresh-snapshot UI; real failure/retry flow (blocking project suppressed selected idea -> job failed -> blocker archived -> same job #29 retry succeeded creating project #164); duplicate idempotency key API created false/same job; queued cancel returned cancelled with no project; no unrelated filler/banned internal copy; missing images 0; frozen projects 94-98,149,150 unchanged before/after.
- **Mobile 390px:** 12/12 routes (`/`, `/create`, `/ideas`, `/discover`, `/generate/wednesday`, `/generate/sunday`, `/data`, `/projects`, `/calendar`, `/exports`, `/projects/149`, `/projects/150`) scrollWidth 390/bodyScrollWidth 390, no horizontal overflow, 0 broken images, 0 console errors; screenshots inspected for readability/themes.
- **Legacy routes:** `/legacy/` 200 with original Greek legacy UI; `/ideas/archive` 200; `/publish/` redirects to `/legacy/publish/` 200.
- **Console errors:** 0 normal desktop/mobile; 1 expected console 503 from synthetic failed-refresh route recorded separately in `synthetic_console_errors`.
- Temp browser projects 161-164 and their jobs/exports were cleaned afterward; validation projects 94-98,149-150 remain (DB 18 export versions, jobs 18/19).

## M6/M7 validation package audit

Independent `zip_audit.json` checked all **18** completed validation ZIPs (projects 94,95,96,97,149,150 x native/square/story): **18/18 passed, 75 slides total**. Each ZIP verified CRC, required files, contiguous ordered `slides/NN.png`, exact PNG dimensions per format, non-blank pixels, metadata format/dimensions/slide count/snapshot #3/public copy validation, distinct captions (longer Facebook), alt line count == slide count, hashtags/engagement question/attribution, optional evidence.csv on native packages, no local paths and no frozen bundle. Project 96 quiz pre-reveal clean and reveal alt names answer.

## Windows launcher verification (Phase 15)

Evidence: `data/exports/m8/M8_2026-12-14_qa/launcher_verification.json`.

- Isolated clean workspace with spaces and no `.venv`/`node_modules`/`data`/DB/built frontend: `C:\Users\lirag\AppData\Local\Temp\opencode\M8 Install Test\Catch Stats Studio`.
- Actual `install_studio.bat` exit 0 from another cwd: Python 3.12.10 `.venv`, pinned pip install + pip check, npm ci (82 packages) + typecheck + build, frontend assets ready, Playwright Chromium verified, migrations applied, Django check ok, no pending migrations.
- Second install created safe SQLite backup and preserved probe project; latest backup `data\backups\studio_db_20261215_002127.sqlite3` contained the probe row.
- `start_studio.bat 8012 --no-browser` from another cwd exit 0; health `ok:true`, `service:catch-stats-studio`, `ready:true`, db ok, pending migrations 0; runtime JSON `server_pid` matched listener; relaunch detected already-running and reused same PID; stop/restart preserved probe project.
- Error tests: port conflict (dummy loopback listener on 8124) exit 1 actionable; missing `.venv` exit 1 actionable; missing `db.sqlite3` exit 1 actionable. Real workspace already-running Studio at 8000 detected with exit 0 no duplicate.
- Loopback only `127.0.0.1`; browser open uses `webbrowser.open(correct URL)`; automated runs used `--no-browser` to avoid desktop side effects (noted limitation).

## Defects fixed during M8

1. Ranked-bar fills CSS; line-series edge/final label anchoring; slope margins; #78 wording.
2. Duplicate surname legend disambiguation; quiz/clue alt prefix and reveal alt punctuation.
3. #57 multi-team season aggregation and player-id transfer matching; line history aggregation.
4. Overtime inference/disclosure; half/quarter regulation notes.
5. Local snapshot revalidation vs live sync UI distinction + Data Manager link; Data Manager description.
6. Health endpoint service/readiness/pending-migration fields; `STUDIO_PORT` CSRF trusted origin for alternate local port.
7. Launcher fixes: batch delayed expansion for `BOOT_PY`; waitress unsupported kwarg removed; actual `server_pid` recorded; bounded health timeout kills process tree; missing DB check before creating empty SQLite; ASCII console messages.
8. Test robustness: date-dependent M5/M7 expectations made deterministic/current-date aware; M4/M7 tests updated to 90/90 availability with synthetic blocked-cache tests preserved.
9. `/studio-exports/m8/` static route added.

## Historical milestone checks (preserved)

- M7: 91 passed at M7 commit `e6f9c95`; M7 validation projects 149/150 and 6 ZIPs/30 slides; gallery 1860x4957.
- M6: 77 passed; 12 ZIPs/45 slides; projects 94-98; gallery 1860x8374.
- M5.1: 68 passed; 6 projects/25 slides; 25 native + 25 phone inspected.
- M5: 63 passed; 4 projects/18 slides; 8/8 mobile routes.
- M4.1: 58 passed; 90 registry 80/2/8 initially; 82/82 renders; 19/20 families (M8 resolves remaining 10 IDs and histogram).
- M3/M2.2/M1 regression: 6 M3 workflows, projects 2-7, archive, legacy routes and assets preserved; `verify_workspace` only pre-existing R14 gaps.


## M9.6 - Video Template Library

- Full automated suite: **143 passed in 133.17s (0:02:13)** (includes new `studio/tests/test_m9_video_templates.py` 10 tests and updated `studio/tests/test_m9_convert.py` 10 tests).
- `test_m9_video_templates.py` covers: exact 20-template registry/titles/default+selectable durations; native animated compile of all 20 templates at every allowed duration with exact frame totals, no screenshots/images, copy limits and forbidden betting/ORTG-DRTG copy; quiz secrecy + separate reveal ordering (T12/T13/T14); confirmed-upcoming fixture enforcement + unconfirmed rejection (T06/T07/T08/T18); observed-history-only T17 ranking race + insufficient-history block; T20 three distinct non-quiz discoveries + #55 histogram bins and T01 #55 stat hero; 90-row compatibility matrix required fields, counts, per-template coverage, #55 reconciliation + CSV; legacy missing-log explicit block; preview/create API, pinned refresh 409, edit/save/lock rejection/restore/duplicate/stale warning/CSRF; library filters/connected-idea/for-idea endpoints.
- Django check 0 issues; `makemigrations --check --dry-run` No changes detected; frontend `npm run typecheck` + `npm run build` pass.
- Matrix/renders: `manage.py export_m9_6_templates --phase matrix` -> 90 rows, 90 available, 90 compatible, 373 supported / 127 recommended pairs, 0 blocked current ideas; `--phase create` -> 20 editable template sample compositions #36-#55; `--phase render-templates` -> 20/20 full 1080x1920 CFR30 H.264 High yuv420p CRF19 silent faststart MP4s validated by M9.4 export validation (17550 frames, 1064.66s worker render); `--phase render-ideas` -> 91/91 draft 540x960 24fps samples validated (59040 frames, 2566.33s render).
- Post-QA: 111/111 ffprobe/decode/exact frame+duration/faststart/nonblank/blackdetect checks PASS; deterministic Chromium still vs decoded MP4 frame parity full MAD 1.4251-1.8509 / corr 0.99901-0.99970, draft MAD 1.4730-2.4044 / corr 0.99896-0.99970; 0 safe-zone/clipping issues across all 20 full templates and 91 drafts; evidence parity 20/20 + 91/91; #55 real logs 238 players / 8 bins / median 0.59 and legacy blocked checks PASS; preservation audit PASS (5692 files, 16 comps, 17 renders unchanged).
- Browser QA (installed Google Chrome via Playwright channel=chrome): **16/16 checks PASS**, 0 page errors, 0 unexpected console errors, 18 screenshots; real UI create/edit/save/reopen/lock + export (#49, 450f, 1080x1920@30fps, validation ok, playback ok, download matches disk); T20 histogram composition created; duration conflict 422 -> 60s recovery; pinned refresh 409; synthetic stale-snapshot banner; M9.4/M9.5 editor/convert/prior gallery regressions PASS.
- Installed Google Chrome playback: **111/111** MP4s (full 20/20, draft 91/91) decoded, played from start, seeked to final second and reached ended; served gallery page loaded in Chrome with 20 template cards, 91 idea video elements, 90 detail rows, working #55 filter and playable first template video.
- Reports: `data/exports/m9/templates/M9_2026-12-21_library_v1/reports/m9_6_validation_report.json|.md`, `frame_parity_layout_report.json`, `m9_6_browser_qa.json`, `chrome_playback_report.json`, per-idea `reports/idea_samples/*.json`; matrix `matrix/m9_6_idea_template_matrix.json|.csv`.
