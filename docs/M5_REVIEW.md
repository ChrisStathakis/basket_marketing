# M5 Review — Phases 7–9: Dashboard, Matchup Center, Post Creator and Carousel Builder

Status: **M5 complete; awaiting review.**
Date: 2026-12-14 (Europe/Athens)
Scope: real dashboard, selectable Athens matchup weeks, designed single-post editor, multi-slide carousel builder, quiz/reveal separation, revisions and explicit snapshot updates, ordered PNG export, test and browser evidence.
Hard stop: **M6 has not started. No publishing, push, deployment, ZIP export center, calendar automation or external backend change was performed.**

## Result in one line

The Studio now has a real local Dashboard, a Matchup Center with 18 selectable Monday–Sunday weeks (including honest empty weeks), a single-post editor for ready/partial ideas with live evidence, design and copy controls, and a carousel builder that creates, reorders, saves, reopens and exports ordered 1080×1350 sequences. **63 backend tests pass**, frontend typecheck/build pass, and four isolated gallery projects produced **18 native PNGs + 18 phone PNGs** with no render failures. Quiz question slides contain no answer in JSON or HTML; the separate reveal slide contains it.

## Exact state

| Check | Count / result |
|---|---:|
| Registered M4.1 ideas preserved | **90** |
| Availability preserved | **80 available · 2 partial · 8 blocked · 0 implementation gaps** |
| Backend tests | **63 passed** (58 prior + 5 M5) |
| M5 gallery projects | **4** (Wednesday, Sunday, quiz/reveal, single image) |
| Gallery slides | **18** |
| Native PNGs | **18 / 18** at 1080×1350 |
| Phone PNGs | **18 / 18** at 390×488 |
| Render failures | **0** |
| Browser desktop workflows | passed |
| Browser 390px routes | 8/8 with scrollWidth 390 and no console errors |
| Django checks | 0 issues |
| Pending migrations | none |

## 1. Dashboard

Implemented `/` as the M5 dashboard, backed by `GET /studio-api/v1/m5/dashboard/`.

- Real API connectivity status and message.
- Active season `2026-2027`, snapshot #3.
- Last successful sync, snapshot age and stale/offline notices.
- Next confirmed Monday–Sunday fixtures, with date, round, time TBC, home/away and records.
- Wednesday Stat Drop actions: `Build Wednesday story` and `Single image`.
- Sunday action: open the Matchup Center.
- Four real discovery candidates from the existing discovery engine with scores and evidence summary.
- Real favorites and recent projects; recent projects include **Resume editing** / **Review** links.
- Links to Ideas Library, discovery, Data Manager and project list. No placeholder calendar entries or invented actions.

## 2. Matchup Center

Implemented `/matchups` and the M5 matchup APIs.

- Defaults to the upcoming Monday–Sunday in Europe/Athens.
- **18 selectable Monday–Sunday weeks**, including the real fixture weeks, the default week and explicit empty weeks.
- Fixtures are deduplicated by date, round, home and away.
- Double rounds are shown and ranked together.
- Multiple games per team are allowed.
- Tip times are not in the normalized source; every fixture shows **Time TBC** without inventing a time.
- Undated/incomplete games appear in an **Unplaced / date not confirmed** panel. The source exposes no explicit postponement flag; they are never inserted into a week or ranked.
- Suggested three games use the agreed weights:
  - standings strength **30%**
  - style contrast **25%**
  - recent form **20%**
  - positional differences **15%**
  - verified rivalry/history **10%**
- Missing components are removed and the effective weights renormalized. A week with no verified current-season head-to-head shows 33.3% / 27.8% / 22.2% / 16.7% and verified history 0%; a later week with a real meeting restores the 10% component.
- Manual selection, removal, up/down ordering and a selected running order.
- Meaningful opponent analysis: records, pace, points per possession, allowed points per possession, effective shooting, true shooting, turnover rate, offensive rebounding, three-point rate, points/game, assists/turnover, positional tables, home/road splits, quarter scoring, key players, last-five form and current-season head-to-head.
- `Open in editor` creates a real Sunday single project from the selected fixture.
- `Build Sunday carousel` creates a real carousel from the selected order.

## 3. Full Post Creator

The existing M3/M4 project editor is now the M5 single-post editor at `/projects/<id>`.

- Works for M3 workflows, M4 ready ideas and M4 partial ideas; blocked ideas remain blocked and cannot create projects.
- Data controls continue to rebuild real evidence from the frozen bundle. No missing metric is substituted, and the M4.1 share/CV safeguards remain intact.
- Chart/template choice, filters, highlights, thresholds, fixture and week controls.
- Editable headline, subtitle, Instagram/Facebook captions, kicker/issue overrides and annotations.
- Design controls: typography, layout (standard/compact/poster), headline scale, custom accent/highlight/background, branding, automatic numbering, footer note and annotation.
- Live feed/phone preview and full-size saved render.
- Undo/redo with keyboard shortcuts and buttons.
- Save, 3.8s debounced server autosave, local recovery draft, rename through the project title, duplicate, revisions and restore.
- Explicit **Update Project Data** diff: shows snapshot ids/dates and per-slide before/after headline/subtitle/sample; Cancel does nothing; Confirm applies only after the diff is reviewed. Manual copy is preserved and a warning/claims-stale flag is raised if evidence changed. Controls are re-normalized for the new snapshot.
- Saved projects keep their frozen bundle on global refresh.

## 4. Carousel Builder

Implemented at `/projects/<id>` for `kind=carousel`.

- Creation from the Create page, an idea detail page, or selected Matchup Center fixtures.
- Wednesday default: cover + main chart + supporting chart + statistical highlight + takeaway; a single-image option is available.
- Sunday default: cover + two complementary slides per selected game + closing question. One game produces 4 slides; two games produce 6.
- Quiz + separate reveal: adding a quiz creates two slides. The question slide stores no answer and renders no answer; the reveal slide is the only place the answer appears.
- Slide types: cover, main/supporting chart, comparison, statistical highlight, matchup, takeaway, quiz, reveal, closing question and custom text.
- Thumbnails with actual scaled renders; add, duplicate, delete, drag reorder and accessible up/down reorder controls.
- Per-slide edits: headline, subtitle, kicker, issue, template, data controls, text bullets/items/stats/paragraphs, lock/approve, and slide-only design overrides.
- Global theme/typography/numbering/branding/footer controls.
- Automatic slide numbering.
- Full sequence preview with keyboard navigation and phone toggle.
- Regenerate selected/unlocked slides or all unlocked chart slides; locked/approved slides are retained and reported.
- Save/reopen preserves order, evidence, edits, design and answers.
- Ordered PNG export writes a new sequence every time; no earlier filename is overwritten. Each sequence includes native PNG, phone PNG and HTML.

## 5. Acceptance evidence

### Automated

| Command | Result |
|---|---|
| `manage.py check` | 0 issues |
| `manage.py makemigrations --check --dry-run` | No changes detected |
| `pytest -q` | **63 passed** |
| `pytest studio/tests/test_m5.py -q` | **5 passed** |
| `npm.cmd run typecheck` | Pass |
| `npm.cmd run build` | Pass |
| `manage.py export_m5_gallery` | 4 projects, 18 exports, gallery + manifest |

M5 tests cover:

- dashboard payload, real fixtures, discoveries, favorites and recent projects;
- 18 weeks including empty weeks, dedupe, double rounds, Time TBC, ranking weights, renormalization, verified H2H only in a later week, empty-week ranking;
- opponent analysis with quarters, splits, key players and head-to-head;
- Wednesday 5-slide default, Sunday 6-slide two-game default, quiz/reveal no answer leakage in JSON and HTML, add chart from idea;
- save, revisions, duplicate, restore, data-update diff/apply, pre-update snapshot revision and expected-snapshot conflict;
- ordered export dimensions, phone renders, unique sequences and no overwrite.

### Browser / visual

- Dashboard: 4 status cards, 2 series actions, 4 discoveries, 6 recent/favorite rows.
- Matchup Center: 20 fixtures, 3 suggestions, 2 selectable empty weeks, empty-week state, analysis with 6 sections, 8 key players, splits and quarters.
- Sunday build from 2 selected games: 6 slides, cover + 2 matchup/comparison pairs + closing.
- Quiz carousel: question HTML/JSON has **no** `LDLC ASVEL` answer; reveal has it.
- Full sequence preview: 5 dots for the Wednesday gallery, keyboard/phone controls.
- M3 project 2 opens in the M5 editor and saves successfully; M4 project 9 opens; partial idea 32 opens and saves.
- M4 library still reports 90/80/2/8/0; discovery still returns 20 candidates.
- 390px routes: dashboard, Matchup Center, Wednesday carousel, quiz carousel, single editor, Create page, Ideas Library, Discovery — all scrollWidth 390 and console clean.
- Actual PNG sequences inspected at 1080×1350 and 390×488.

## 6. Gallery and artifacts

Gallery folder:

- `data/exports/m5/M5_2026-12-14_gallery_v2/`
- HTML: `data/exports/m5/M5_2026-12-14_gallery_v2/gallery.html`
- PNG: `data/exports/m5/M5_2026-12-14_gallery_v2/gallery.png`
- Manifest: `data/exports/m5/M5_2026-12-14_gallery_v2/manifest.json`
- Local URL: `http://127.0.0.1:8000/studio-exports/m5/M5_2026-12-14_gallery_v2/gallery.html`

Gallery projects / editors:

- Wednesday: `http://127.0.0.1:8000/projects/23` — sequence `m5_023_carousel_20261214_160036` (5 slides)
- Sunday: `http://127.0.0.1:8000/projects/24` — sequence `m5_024_carousel_20261214_160039` (6 slides)
- Quiz/reveal: `http://127.0.0.1:8000/projects/25` — sequence `m5_025_carousel_20261214_160043` (6 slides)
- Single: `http://127.0.0.1:8000/projects/26` — sequence `m5_026_single_20261214_160046` (1 slide)

Sequence directory: `data/exports/m5/2026-12-14/`

Example native slide: `D:\projects\potential_projects\videos\data\exports\m5\2026-12-14\m5_024_carousel_20261214_160039_slide_02.png`

Example local URL: `http://127.0.0.1:8000/studio-exports/m5/2026-12-14/m5_024_carousel_20261214_160039_slide_02.png`

The gallery PNG shows all four sequences at review size; the manifest records absolute paths and Studio URLs for every slide. Gallery v2 uses self-contained thumbnail data and preserves v1 (`M5_2026-12-14_gallery`) as an earlier artifact.

## 7. Preserved work and compatibility

- M3 projects 2–7 remain; project 2 was opened and saved through the M5 editor without content loss.
- M4 validation project 9 remains.
- The M2.2 archive and all prior M4/M4.1 exports remain.
- No prior project was reset, cleaned or overwritten.
- The 90-row M4.1 registry is unchanged: 80 available, 2 partial, 8 blocked, 0 absent calculators.
- No external API mass retrieval was added. Matchup analysis reads the frozen bundle.
- No credentials, publishing, deployment, pushes, paid services or external backend edits.

## 8. Known limitations and remaining work

1. **M5 is complete for phases 7–9; M6 is not started.** No full export center, ZIP packaging, content calendar automation, auto-publishing or AI caption service.
2. **Tip times are absent from the normalized source.** Every fixture shows `Time TBC`. This is honest rather than guessed.
3. **No explicit postponement status in the source.** Undated/incomplete games appear in the Unplaced panel; they are never inserted into a week.
4. **Verified rivalry/history is often unavailable.** The 10% component is included only for a verified current-season head-to-head; otherwise its weight is redistributed. No rivalry metadata is invented. In the default Round 17–18 window no verified meeting exists; later weeks do have verified meetings.
5. **Chart axis/series labels stay evidence-bound.** Editors can change the editorial kicker, issue label, headline, subtitle, annotations, footer, colors, typography and layout, but arbitrary axis relabeling is not exposed because it would risk changing units or scale meaning. This is an intentional integrity guard.
6. **Quiz single-image exports are question-only.** The answer is stripped. A two-slide question/reveal export is supported through the carousel builder, not as one PNG.
7. **Historical/ingestion blockers remain as documented in M4.1:** #15, #16, #35, #51, #52, #55, #56 (missing ingestion) and #78 (missing source), #32/#57 partial. M5 does not revive unsafe estimates.
8. **Local single-user Studio.** No authentication, multi-user collaboration or background queue.
9. **Large local project payloads.** Carousel detail includes preview HTML for thumbnails; the local JSON can be several MB for a large sequence. It is intentionally local and not optimized for remote delivery in M5.
10. **Gallery projects are isolated local validation projects.** They can be deleted after review; their exports and gallery remain.

## 9. Verdict

M5 delivers the requested local dashboard, Matchup Center, full post editor and carousel builder with real evidence, honest missing-data behavior, explicit snapshot updates, recoverable editing and ordered exports. The acceptance matrix above is met for the claimed scope, with the listed limitations clearly separated. **M5 is ready for review; M6 has not started.**
