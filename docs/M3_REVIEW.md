# M3 Review — Phase 4A Functional MVP

Status: **M3 complete; awaiting review.**
Date: 2026-12-14 (Europe/Athens)
Scope: six approved M2.2 workflows, turned into editable, snapshot-bound projects inside the local Django/React Studio.
Hard stop: **M4, the 90-idea library, carousel builder, calendar automation and publishing are not started.**

## What is live

- **Wednesday · Stat Drop**
  - Pace vs PPP Differential
  - Usage vs True Shooting
  - Three-Point Snipers
- **Sunday · Matchup Watch**
  - Team Matchup
  - Positional Matchup
  - Recent Form Comparison

Every template has a browser entry point on `/create`, a saved project editor on `/projects/:id`, a live draft preview, deterministic Instagram and Facebook captions, project save/reopen, PNG export at 1080×1350, and a 390×488 phone preview.

## Open the Studio

The local server is running at:

- `http://127.0.0.1:8000/`
- Create content: `http://127.0.0.1:8000/create`
- Saved projects: `http://127.0.0.1:8000/projects`
- Project editors: `http://127.0.0.1:8000/projects/2` through `/projects/7`
- M3 review gallery: `D:\projects\potential_projects\videos\data\exports\m3\2026-12-14\gallery.html`

If the server is not running:

```powershell
cd D:\projects\potential_projects\videos
.\.venv\Scripts\python.exe studio\manage.py runserver 127.0.0.1:8000
```

## Acceptance matrix — per template

Legend: ✓ = verified in the actual browser this run. The export parity column is the mean absolute pixel difference between the final PNG and a fresh screenshot of `/studio/render/<project>/` at 1080×1350.

| Template | Entry & data-driven default | Input change changes evidence | Insufficient-state handling | Copy edit + save/reopen | Captions | Export 1080×1350 | Phone 390 | Parity |
|---|---|---|---|---|---|---|---|---|
| Pace vs PPP Differential | ✓ top three OLY/PAO/FBT + median pace | ✓ min games, ASVEL highlight label | ✓ min games 30 → unavailable + export disabled | ✓ custom headline persisted | ✓ source + filters | ✓ | ✓ | 0.0 |
| Usage vs True Shooting | ✓ Nunn/Hifi, 190 qualified, median true shooting | ✓ 40 MPG unavailable; 35% usage changed the leader | ✓ unavailable state | ✓ custom headline; Instagram caption edit persisted | ✓ source + filters | ✓ | ✓ | 0.0 |
| Three-Point Snipers | ✓ Bonga/Grigonis, 25-attempt sample | ✓ 50-attempt floor changed the headline | ✓ 300 attempts → unavailable | ✓ custom headline persisted | ✓ source + filters | ✓ | ✓ | 0.0 |
| Team Matchup | ✓ OLY/PAR, 18 Dec 2026, R18 | ✓ week 17–18 double round; week 21; fixture to Real Madrid–Bayern | ✓ min games 40 → unavailable | ✓ custom headline; stale-copy warning shown | ✓ source + filters | ✓ | ✓ | 0.0 |
| Positional Matchup | ✓ Baskonia forwards, team-possession denominator | ✓ Guards focus; fixture to ASVEL–Dubai | ✓ min games 40 → unavailable | ✓ custom headline persisted | ✓ source + filters | ✓ | ✓ | 0.0 |
| Recent Form Comparison | ✓ ASVEL/Dubai, G5 −37.8 / +28.1, averages −28.1 / +10.0 | ✓ 3-game window → G3 + 3-game averages; fixture to OLY/PAR | ✓ automated synthetic insufficient-window test; current teams all have 16 completed games | ✓ custom headline persisted | ✓ source + filters; G5 intact | ✓ | ✓ | 0.0 |

## Acceptance matrix — cross-cutting

| Requirement | Result |
|---|---|
| Six accessible template entry points | ✓ `/create` cards for all six; nav entry “Create Content”; dashboard quick links |
| Actual Catch & Stats data, dynamic active season | ✓ active season `2026-2027`, current validated snapshot #3 |
| Completed games only for calculations | ✓ frozen bundle excludes unplayed team-games; form rows have no upcoming game ids; 20 teams × 16 completed games |
| Manual refresh + cached status | ✓ “Refresh global data” wired to the existing CSRF-protected sync; create page shows API, snapshot, data date and last sync; offline/cached options path tested |
| Confirmed upcoming fixtures, week selection, double rounds | ✓ 16 upcoming weeks; current week 14–20 Dec has 20 games over Rounds 17–18; week and fixture selectors work |
| Data-driven subjects/dates/findings | ✓ no hardcoded M2.2 subjects in the runtime evidence builders; defaults selected from the frozen bundle |
| Player/team selection, highlights, min games/minutes/attempts, metrics | ✓ all template-appropriate controls present and exercised |
| Editable chart presentation | ✓ highlights, labels, reference lines, metrics, featured position, form window, takeaway toggle |
| Insufficient samples / unavailable data | ✓ explicit public “Not enough data for this view”; editor warning; export blocked |
| Editable English headline/subtitle | ✓ custom copy persisted and reopened |
| Deterministic editable Instagram/Facebook captions | ✓ generated from evidence, source + filters included; caption edit/reload and regenerate tested |
| Project save/reopen | ✓ all six projects reopened with frozen evidence, config and copy |
| Frozen snapshot / manual edits on reload | ✓ project `data_bundle` + saved config/headline/subtitle/captions |
| Global refresh does not silently change saved projects | ✓ simulated a newer current snapshot; project stayed on snapshot #3 with unchanged headline and preview |
| Stale-claim warning when inputs change | ✓ visible warning after changing inputs while custom copy was saved; clears when evidence returns; snapshot-mismatch warning tested |
| Same rendering logic for preview and export | ✓ pixel-perfect 0.0 mean difference for all six |
| PNG download 1080×1350 | ✓ six final native PNGs |
| Phone preview 390×488 | ✓ six final phone PNGs |
| No overwrite of previous exports | ✓ timestamped filenames; 13 M3 exports retained across validation/final runs |
| Source, filters, sample traceability | ✓ public source/sample/units; editor Evidence tab; export metadata |
| M2.2 G5 fix, separate averages, independent schedules | ✓ Recent Form chart uses G5 endpoint values; averages in separate cards; independent dates/opponents retained |
| Positional denominator and descriptive comparison | ✓ “points per team possession”; no projection or “Matchup Edge” claim |
| No ORTG/DRTG scatter | ✓ not used |
| Legacy routes and M2.2 exports preserved | ✓ legacy tests pass; M2.2 directory untouched |
| No publishing, push, deployment, external backend edits | ✓ none performed |

## Final exports

All files are 1080×1350 PNGs. The `_390.png` files next to each are 390×488 phone previews.

1. **Pace vs PPP Differential**
   `D:\projects\potential_projects\videos\data\exports\m3\2026-12-14\m3_002_pace_vs_ppp_095541.png`
   Headline: *The Best Differentials Come at a Slower Pace*
2. **Usage vs True Shooting**
   `D:\projects\potential_projects\videos\data\exports\m3\2026-12-14\m3_003_usage_vs_ts_095649.png`
   Headline: *Nunn Leads High-Usage Scorers in True Shooting*
3. **Three-Point Snipers**
   `D:\projects\potential_projects\videos\data\exports\m3\2026-12-14\m3_004_three_point_snipers_095550.png`
   Headline: *Bonga Leads in Accuracy. Grigonis Brings the Volume.*
4. **Team Matchup**
   `D:\projects\potential_projects\videos\data\exports\m3\2026-12-14\m3_005_team_matchup_095554.png`
   Headline: *Olympiacos vs Partizan: The Efficiency Gap*
5. **Positional Matchup**
   `D:\projects\potential_projects\videos\data\exports\m3\2026-12-14\m3_006_positional_matchup_095558.png`
   Headline: *Baskonia's Forwards Take Center Stage*
6. **Recent Form Comparison**
   `D:\projects\potential_projects\videos\data\exports\m3\2026-12-14\m3_007_recent_form_095602.png`
   Headline: *Dubai and ASVEL: A 38.1-Point Gap per 100*

## Gallery

- **PNG contact sheet:** `D:\projects\potential_projects\videos\data\exports\m3\2026-12-14\M3_gallery_2026-12-14.png`
- **HTML review gallery:** `D:\projects\potential_projects\videos\data\exports\m3\2026-12-14\gallery.html`
- **Manifest / paths:** `D:\projects\potential_projects\videos\data\exports\m3\2026-12-14\gallery_manifest.json`

Open `gallery.html` directly in a browser. It links each card to the saved project, the native PNG and the phone preview.

## Tests and checks

| Check | Result |
|---|---|
| `pytest -q` | **38 passed** (22 existing + 16 M3 tests) |
| `manage.py check` | 0 issues |
| `npm run typecheck` | pass |
| `npm run build` | pass |
| `manage.py verify_workspace` | pass |
| `manage.py build_m3_gallery` | 6/6 latest exports selected |
| Native PNG dimensions | 6/6 at 1080×1350 |
| Phone preview dimensions | 6/6 at 390×488 |
| Preview/export pixel parity | 0.0 mean difference, max difference 0 for all six |
| Visible-copy forbidden-term scan | no `snapshot`, `ppp`, `ortg`, `drtg`, `matchup edge`, `validation` or `descriptive comparison` in rendered public copy |

## Browser validation summary

All six workflows were exercised from `/create` in Chromium:

- Created each project from its template card.
- Changed template-specific inputs and checked the live iframe evidence.
- Forced unavailable states on five templates (Recent Form's live data has enough games; its insufficient-window path is covered by the automated synthetic test).
- Edited the headline; saved; reloaded; confirmed the copy persisted; reset to evidence copy.
- Edited an Instagram caption on Usage; saved; reloaded; confirmed persistence; regenerated captions.
- Exported from the editor; confirmed new filenames, dimensions, phone previews and the export/PNG links.
- Confirmed the stale-copy warning after changing inputs with custom copy active.
- Simulated a newer global snapshot and confirmed the saved project stayed frozen with a visible snapshot-mismatch warning; restored snapshot #3 afterward.

## Snapshot and stale-copy policy

- New projects use the current validated snapshot (#3, 13 Dec 2026).
- Each project freezes a compact data bundle, evidence summary, config and copy.
- Preview and export read the frozen bundle; a global refresh cannot silently rewrite a saved project.
- The editor warns when:
  - saved copy was custom and evidence inputs changed;
  - the global current snapshot is newer than the project snapshot.
- Reopening a project restores the frozen evidence and manual edits. Creating a new project is the supported way to use newer data.

## Known limitations

1. **Player min-games is source-qualified.** The player-season data layer exposes a min-5-GP qualification flag, not an arbitrary games count. The player templates expose “Min 5 GP qualification”, minutes and attempts instead. Team templates expose arbitrary minimum completed games.
2. **Recent Form insufficiency is not reachable with current live data.** All 20 teams have 16 completed games. The G3/G10 window works; the insufficient-window public state is validated with the synthetic M3 test.
3. **No authentic team logos, player photos or team colors.** The current system exposes no licensed artwork. The approved abbreviation slots, recognizable short names, full names and series palettes are used. Space remains reserved for licensed assets.
4. **Export is local.** PNG rendering uses local Playwright/Chromium. If Chromium is unavailable, the export endpoint returns an explicit error instead of a fake file.
5. **Single-user local Studio.** No authentication, collaboration or remote deployment is added in M3.
6. **No M4 scope.** The 90-idea registry, discovery engine, carousel builder, content calendar, publishing and automatic workflows are not started.
7. **No publishing, push or deployment.** No external backend or production data was modified.
8. **Pre-existing legacy R14 gap.** 42 legacy asset rows and 3 document rows point to files missing before M1; all non-R14 paths resolve. This is unchanged.

## Stop point

M3 is complete for review. No M4 work or mass expansion to 90 ideas has begun.
