# Catch & Stats Studio - User Guide

Catch & Stats Studio is a local, single-user editorial workspace for EU-based basketball statistics. It works from a validated frozen snapshot; it never posts to social networks, schedules external posts or changes the public Catch & Stats backend.

## 1. Starting Studio

Use `install_studio.bat` once (it checks Python, Node/npm, FFmpeg/ffprobe with libx264 and Playwright Chromium), then `start_studio.bat` in the workspace root. Startup checks dependencies and the database, launches a loopback-only server and opens `http://127.0.0.1:8000/` (or the preferred port you pass). If Studio is already running for this workspace it opens the existing instance; if the preferred port is occupied by another application it automatically uses the next free loopback port without touching that application. Stop safely with `stop_studio.bat`. See `docs/INSTALLATION.md` for setup, release-package update, port fallback, troubleshooting and `docs/BACKUP_RESTORE.md` for backup/recovery.

The sidebar gives access to: Dashboard, Create Content, Generate Wednesday, Generate Sunday, Discover Insights, Ideas Library, Matchup Center, My Projects, Content Calendar, Asset Library, Export History, Data Manager, Settings and Legacy Studio.

## 2. Data status: local revalidation vs live sync

- **Refresh validated data (local)** on the Generate Wednesday / Generate Sunday pages re-validates the frozen local snapshot. It makes **0 external calls**, shows snapshot ID/source date/season/age warnings, falls back visibly if refresh fails, and never changes saved projects.
- **Data Manager -> Sync data** is the explicit read-only live fetch from Catch & Stats. It writes a new validated snapshot for new projects after the quality gate. Saved projects keep their frozen snapshot bundle.
- On a fresh workspace with no snapshot, open Data Manager and click **Sync data** first. Historical ideas need `manage.py sync_history`; exact game-log ideas need `manage.py sync_game_logs`.

## 3. Dashboard, discovery and Idea Library

- **Dashboard** (`/`) shows API/snapshot status, active season, warnings, quick actions for Wednesday/Sunday generation, manual creation, Matchup Center, Calendar and Export Center, discovery candidates and recent projects.
- **Discover Insights** (`/discover`) ranks active ideas using distinctiveness 30%, reliability 20%, novelty 20%, timeliness 15%, visual clarity 15%, with suppression for recent dismissals/creations/saved items and explainable component scores.
- **Ideas Library** (`/ideas`) lists all 90 canonical ideas with honest status counts, search, series/entity/status/chart filters, favorites, custom duplication and detail pages (`/ideas/<id>`) with live previews, evidence filters, facts, qualifications, warnings, required data and history. In the validated M8 workspace: 90 available, 0 partial, 0 blocked, 0 implementation gaps; 20/20 chart families accessible.
- Blocked ideas explain the missing dataset instead of showing a substitute chart. If game-log/history caches are absent in a fresh workspace, affected ideas block honestly with instructions.

## 4. Generate Wednesday Content (on-demand)

Open `/generate/wednesday` from the dashboard, Create Content, sidebar or dashboard action card.

1. Data status panel shows the validated local snapshot and the distinction from Data Manager live sync.
2. The workflow evaluates all 60 Wednesday ideas against the selected snapshot, excludes blocked/insufficient ideas, labels partial ideas and suppresses recent repeats from discovery activity and project/calendar history.
3. Up to five distinct, explainable candidates are shown with preview, key figures, sample, filters, source attribution, score components and selection reason. Choose or change the candidate.
4. Choose **Coherent carousel** or **Single image** and click **Generate editable Draft**.
5. The job panel shows progress/stage, a Cancel control while running, failure/retry handling and idempotent draft creation. A completed job links to the editable Draft; nothing is published or scheduled.
6. Quiz concepts keep answers hidden until a separate reveal slide; single-image quizzes are question-only.

## 5. Generate Sunday Preview (on-demand)

Open `/generate/sunday` from the dashboard, Create Content, Matchup Center (carries the selected publication week) or sidebar.

1. Choose a **Publication Sunday** in Europe/Athens. The preview window is the following Monday-Sunday with explicit dates; selectable weeks include double rounds and empty weeks.
2. Fixtures are verified/deduplicated; played and ambiguous games are excluded with reasons; missing tip times are shown as Time TBC.
3. Up to three matchups are suggested using the existing M5 ranking (standings 30%, style contrast 25%, form 20%, positional differences 15%, verified history 10%; missing components excluded and weights renormalized). You can select, remove, reorder and confirm the games manually.
4. Evaluating a selection scores all 30 Sunday concepts per matchup using the selected game context. Recommended primary is the strongest supported angle; complementary prefers a player or situational analysis when available. Any supported concept can be changed; quiz concepts remain available and leak-safe.
5. Generate creates a fixture-ordered editable carousel Draft with a specific cover, distinct basketball stories for each selected game and a closing discussion question. Quiz angles add a question + separate reveal pair.
6. Empty weeks show an explicit no-fixture state and disable generation. Confirm/retry handles changed/played fixtures honestly.

## 6. Editing a Draft

Generated and manual projects open in the unified editor (`/projects/<id>`):

- **Carousel editor**: slide rail with reorder, duplicate, delete, lock/approve and regeneration; stage preview (Feed 1080 / Phone 390); inspector tabs Slide, Data controls, Copy, Design, Evidence, Revisions, Exports.
- **Single editor**: Data controls, Copy, Design, Evidence, Revisions, Exports with live preview.
- **Plan bar**: status (Draft / In Review / Ready / Exported / Published / Archived), planned date (Athens), Unschedule, Archive/Restore and calendar/export links. Status changes and scheduling are manual only.
- **Copy Studio**: three evidence-backed headline alternatives, short Instagram caption / longer Facebook caption, engagement question, hashtags, source attribution and per-slide alt text. Hand edits are marked and preserved; validation flags unsupported numbers, qualification conflicts, internal/editor language, stale copy and quiz answer leaks.
- **Locks and regeneration**: locking/approving a slide keeps it out of regeneration while unlocked slides refresh; manual copy fields are preserved across save, reopen, revisions and regeneration.
- **Revisions**: every manual save/autosave/restore/update is recorded; restore is explicit and creates a new revision.
- **Update data**: shows a snapshot/evidence diff and only changes the project after explicit Confirm, preserving manual copy and locked slides.

## 7. Export Center and ZIP packages

From a project's Exports tab or `/exports`:

- Choose **Native 1080x1350**, **Square 1080x1080** or **Story 1080x1920**; preview all slides; optionally include `evidence.csv` (native validation examples include it).
- **Export package (PNG + ZIP)** renders slides with font/asset waits and validates canvas/footer overflow, clipping, blank slides, dimensions and order before packaging.
- A ZIP contains `slides/01.png...NN.png` in project order, `instagram_caption.txt`, `facebook_caption.txt`, `alt_texts.txt`, `hashtags.txt`, `engagement_question.txt`, `source_attribution.txt`, `source_data.json`, `metadata.json` and optional `evidence.csv`. No data bundle or local filesystem paths are included.
- Every run creates a unique sequence ID; previous exports are never overwritten. Export Center history supports filters, slide previews, PNG links, ZIP re-download and safe retry for failed versions.
- Public copy validation must pass to export; quiz reveal answers appear only on the reveal slide/alt and never in pre-reveal slides/captions/alt.

## 8. Content Calendar and My Projects

- `/projects` lists saved projects with search, filters, status, planned date, duplicate, reversible archive/restore, project/export history.
- `/calendar` shows Europe/Athens week/month views with Wednesday orange Stat Drop and Sunday blue/turquoise Matchup Watch slots, upcoming slots, unscheduled projects and conflict warnings (duplicate assignment, same idea, repeated player/matchup/findings in the schedule window). Drag-and-drop or assign a date; conflicts can be reviewed/dismissed. Nothing is pushed externally.

## 9. Manual creation and legacy compatibility

- Manual creation remains available at `/create`: six approved M3 workflows (Pace vs PPP Differential, Usage vs True Shooting, Three-Point Snipers, Team Matchup, Positional Matchup, Recent Form Comparison), M4 idea projects, and M5/M5.1 carousels/single posts.
- The legacy Studio at `/legacy/` and legacy routes/assets are preserved unchanged.

## 10. Data backup and recovery

Use `install_studio.bat` for safe automatic backup before migrations, `stop_studio.bat` for safe shutdown, or follow `docs/BACKUP_RESTORE.md` to copy/restore `studio\db.sqlite3`, `data\`, snapshots, history caches, audio and exports. Never edit the database while Studio is running. Backups, exports and secrets are gitignored. Release-package update/recovery steps are in `docs/INSTALLATION.md` and `docs/BACKUP_RESTORE.md`.
