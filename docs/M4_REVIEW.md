# M4 Review — Phases 4B–6

> **Superseded for status counts by `docs/M4.1_REVIEW.md` (2026-12-14).** M4.1 corrected the source-CV labelling, blocked #16/#35 share estimates, imported ten completed seasons, and changed the exact counts to 80 available / 2 partial / 8 blocked / 82 rendered. This document remains as the M4 review record and should be read with M4.1.

Status: **M4 complete; reviewed; corrected by M4.1.**
Date: 2026-12-14 (Europe/Athens)
Scope: shared chart engine, full 90-idea registry, evidence-based discovery, library search/filters/favorites/duplication, preview/create integration, render matrix and accessible-design gallery.
Hard stop: **M5, carousel building, calendar automation and publishing are not started.**

## Result in one line

The Studio now registers all **90 canonical ideas** (60 Wednesday, 30 Sunday), computes **76** of them from the frozen snapshot, honestly blocks **14** for missing datasets, reports **0 implementation gaps**, renders **76/76** computable ideas without layout failures, and exposes the whole set through a working library, detail/preview surface, discovery console and M3-compatible project workflow.

## Exact counts

| Check | Count |
|---|---:|
| Registered canonical ideas | **90** |
| Wednesday · Stat Drop | **60** |
| Sunday · Matchup Watch | **30** |
| Available | **68** |
| Partial data | **8** |
| Blocked: missing dataset | **14** |
| Blocked: implementation gap | **0** |
| Computable (available + partial) | **76** |
| Actually rendered at 1080×1350 | **76** |
| Rendered with no layout/footer overflow | **76 / 76** |
| Render failures | **0** |
| Planned visualization types covered | **20 / 20** |
| Automated tests | **52 passed** |

The machine-readable per-ID evidence is:

- `data/exports/m4/M4_2026-12-14_v6/matrix.json`
- `data/exports/m4/M4_2026-12-14_v6/matrix.csv`
- `data/exports/m4/M4_2026-12-14_v6/summary.json`
- `data/exports/m4/M4_2026-12-14_v6/renders/` — PNG, 390×488 phone PNG and HTML for every rendered idea
- `data/exports/m4/M4_2026-12-14_v6/M4_gallery_2026-12-14.png`
- `data/exports/m4/M4_2026-12-14_v6/gallery.html`

Previous render directories v1–v5 are preserved. v6 is the current review artifact.

## Canonical source mapping

`data/social-series.html` is the canonical mapping. The registry is generated from its exact IDs, series, titles and metric text:

- Parsed and validated as IDs 1–90 with no missing or duplicate ID.
- 60 Wednesday and 30 Sunday rows.
- Titles and metric mappings are stored in the committed runtime registry `studio/content/idea_registry.json`.
- `content.0004_seed_idea_registry` seeds the canonical rows on a fresh database.
- `manage.py sync_idea_registry` refreshes the JSON and canonical rows without deleting custom ideas.
- The display copy is English and uses the original plan titles.

## What is live

### 1. Ideas Library (`/ideas`)

- All 90 canonical rows, plus any custom ideas.
- Search across title, metric, chart, entity, headline and required data.
- Filters by series, entity, status, visualization type, favorites and custom ideas.
- Honest status pills: available, partial data, blocked missing data, implementation gap.
- Live evidence headline, sample text, chart name, render-gate result and visual-clarity score.
- Favorite/unfavorite, preview modal, idea detail and create project.
- The M2.2 archive is preserved separately at `/ideas/archive`; `/ideas` is now the M4 registry.
- A blocked idea opens an explanation of the missing dataset, not a substitute chart.

### 2. Idea detail (`/ideas/<id>`)

- Exact registry metadata and availability.
- Real calculator preview inside the approved 1080×1350 frame, with Feed 1080 / Phone 390 toggles.
- Template-appropriate controls: fixture/week, min completed games, minutes, attempts, qualification, team/player focus, seasons/game window where applicable.
- Evidence tab: source, data date, season, snapshot, sample, units, filters, findings, qualifications, warnings and required data.
- History tab: view, preview, favorite, duplicate, saved, dismissed, create and export activity.
- Duplicate as custom idea, with an explicit title and inherited calculation/chart/status.
- Create project from the current controls.
- Blocked ideas show the reason and required data; no preview is fabricated.

### 3. Discovery console (`/discover`)

- Evidence-ranked candidates from the real computable pool.
- Weights are fixed and visible: **distinctiveness 30%, reliability 20%, novelty 20%, timeliness 15%, visual clarity 15%**.
- Five score bars per candidate plus an expandable explanation for every component.
- Save candidate: adds a favorite and records saved-candidate activity.
- Dismiss candidate: records a dismissal and suppresses repeats for 14 days.
- Created projects suppress the same idea for 7 days.
- Previews/views lower novelty for three days rather than hiding the idea.
- Saved items are excluded by default and can be included with **Include saved**.
- Series switch, diversity cap (at most three per visualization and five per entity), and a suppressed-candidate disclosure list.
- Every candidate links to its real calculation and preview.

### 4. Preview and create integration

- Preview uses the same `render_evidence_html` output as projects and exports.
- Creating an idea project stores the frozen bundle, config, evidence, headline, subtitle and deterministic captions under `template_key="idea:<id>"`.
- The existing M3 project editor opens idea projects with the same controls, live preview, evidence tab, copy/captions, save, export and history.
- Blocked create requests return HTTP 422 with the missing-data reason; no project row is created.
- Exported filename segments are sanitized, so `idea:1` becomes `idea_1` on Windows. This defect was found in browser validation and fixed.

### 5. M4 archive and preserved M2.2/M3 work

- `/ideas/archive` preserves the six approved M2.2 designs and links to the M3 export history.
- The six M3 workflows remain live at `/create` and `/projects/2`–`/projects/7`.
- A seventh saved project, `/projects/9`, is retained as M4 validation evidence: an idea-1 project saved and exported at 1080×1350 with a 390×488 phone file.
- No prior M2.2 or M3 export was overwritten or deleted.

## The 20 visualization types

All 20 planned visualization families are implemented in `studio/analytics/services/m4_charts.py` and represented by at least one real idea:

| Family | Registry rows | Representative rendered row |
|---|---:|---|
| Scatter comparison | 25 | 01 |
| Ranked bar | 17 | 13 |
| Paired comparison bar | 3 | 03 |
| Stacked share | 4 | 41 |
| Line series | 9 | 60 |
| Slope comparison | 2 | 79 |
| Radar / percentile profile | 1 | 81 |
| Similarity twin | 3 | 82 |
| Blind quiz / reveal | 1 | 84 |
| Clue reveal | 1 | 85 |
| Profile card | 2 | 87 |
| Distribution histogram | 1 | 55 |
| Range bar | 2 | 61 |
| Quadrant map | 1 | 88 |
| Record table | 7 | 26 |
| Rolling form lines | 2 | 53 |
| Split bars | 3 | 63 |
| Historical timeline | 4 | 75 |
| Category composite | 1 | 89 |
| Small multiples | 1 | 90 |

The gallery contact sheet shows one representative per family. The full matrix contains every rendered idea, including all 25 scatters and 17 ranked bars.

## Availability and data gaps

### Available (68)

All 68 have a calculator, real snapshot values, supported chart, filters, evidence and a rendered 1080×1350 PNG. Sunday rows resolve a selected real confirmed upcoming fixture. No Sunday idea uses an ORTG/DRTG scatter.

### Partial (8)

| ID | Idea | Why partial |
|---:|---|---|
| 15 | Who Delivers Every Night? | Scoring SD is derived from the source coefficient of variation; player game logs are not normalized. |
| 16 | One-Man Army | Games played derived from season total attempts divided by per-game attempts; the min-5-GP flag is not a game count. |
| 35 | Who Runs the Offense? | Same derived games-played limitation. |
| 55 | Night After Night | Source-provided coefficient of variation; no independent game-log reconstruction. |
| 57 | Biggest Improvers | Team-level implementation across the two normalized seasons; player season history is unavailable. |
| 75 | How the Game Changed | Two normalized seasons only; historical three-point volume is unavailable and disclosed. |
| 77 | Is Scoring Getting Easier? | Two-season league comparison, not a long historical trend. |
| 80 | Dominant Seasons | Two normalized team seasons only; no longer historical span claimed. |

### Blocked: missing dataset (14)

| ID | Idea | Missing dataset / reason |
|---:|---|---|
| 10 | A Decade of Pace | Only 2025-26 and 2026-27 team data; a decade needs at least eight historical seasons. |
| 30 | The Three-Point Revolution | Historical league three-point attempts by season are not normalized. |
| 32 | Creators or Scorers? | Every current `ast_pct` value is zero; no valid assist-rate field exists. |
| 40 | Becoming a Playmaker | Player career seasons are not normalized. |
| 51 | Who’s Heating Up? | Player game logs are not normalized; the min-5 flag cannot stand in for five games. |
| 52 | Who’s Cooling Down? | Player game logs are not normalized; last-five true shooting cannot be derived. |
| 56 | The Roller Coaster | Player game-by-game scoring is not normalized. |
| 58 | From Bench to Star | No player career season history. |
| 59 | The Breakout Season | No player career season history. |
| 72 | Prime vs Prime | Historical player peak seasons are not normalized. |
| 73 | Same Age, Different Eras | Historical player-season ages are not normalized. |
| 74 | The Making of a Superstar | Player career history is not normalized. |
| 76 | Great Shooting Seasons | Historical player shooting seasons are not normalized. |
| 78 | The Modern Center | Historical center three-point/assist splits are not normalized. |

These are **data gaps**, not implementation gaps. The fallback is an honest blocked state with required data, not a generic chart or invented numbers.

## Calculation and evidence rules

- Only completed games feed performance calculations; confirmed upcoming fixtures are used only for Sunday selection.
- Team PPP and allowed PPP are points per possession, not mislabeled per-game values.
- PPP differential per 100 is `(PPP - allowed PPP) × 100`.
- Player games played are derived from `season total attempts / per-game attempts` and explicitly labelled; the min-5-GP flag is never used as a game count.
- The 50/40/90 table applies attempt floors (50 2PA, 25 3PA, 30 FTA) plus the 50/40/90 threshold check.
- Positional shares use the three-position sum as the denominator; allowed shares use the opponent positional sum.
- Percentile profile bars use higher-is-better orientation for allowed points per possession and turnover rate.
- Similarity is standardized Euclidean distance across the registry's named metrics; the displayed score is a distance-derived similarity, not a probability.
- The historical ideas use only the two normalized team seasons and state that limitation on the graphic.
- Public copy uses full terms; the M4 public-copy scan rejects PPP, ORTG, DRTG, snapshot, matchup edge and validation.
- Units, sample size, source, data date and qualifications remain on public graphics.

## Discovery scoring details

For each active idea:

```text
total = distinctiveness*0.30 + reliability*0.20 + novelty*0.20
      + timeliness*0.15 + visual_clarity*0.15
```

- Distinctiveness: standardized effect size of the evidence leader.
- Reliability: sample size against the calculator's target, reduced for partial coverage.
- Novelty: starts at 100; saved/favorite and recent preview/view activity lower it; recent dismissals/creations suppress the idea.
- Timeliness: data age and temporal scope, capped by the selected fixture's proximity.
- Visual clarity: the chart family's clarity score recorded in the registry.
- Ranking enforces chart/entity diversity, then fills to the requested limit.
- Ranking and the per-ID matrix are cached for 300 seconds and invalidated by snapshot/custom-idea changes.
- No external requests are made by discovery. It reads the frozen local bundle only.

## Data retrieval and caching boundary

M4 adds no mass external retrieval. It uses the validated local snapshot bundle, the committed registry and the existing M3 sync path. The only local generation step is `sync_idea_registry`, which reads `data/social-series.html`; it does not call the external API. Missing datasets remain missing rather than triggering speculative scraping.

## Tests and checks

| Check | Result |
|---|---|
| `pytest -q` | **52 passed** |
| `test_m4.py` | **14 passed** |
| `manage.py check` | 0 issues |
| `manage.py makemigrations --check --dry-run` | No changes detected |
| `manage.py verify_workspace` | Pass (pre-existing R14 gaps only) |
| `manage.py build_m3_gallery` | 6/6 M3 exports |
| `npm.cmd run typecheck` | Pass |
| `npm.cmd run build` | Pass |
| `manage.py export_m4_matrix` | 90 registered · 68 available · 8 partial · 14 blocked · 0 gaps · 76/76 rendered · 0 failures |

`studio/tests/test_m4.py` covers:

- exact 90-row canonical registry and 60/30 split;
- all 20 chart types and required calculation/data/filter fields;
- all 90 evidence evaluations (68 available, 8 partial, 14 blocked);
- 76 successful HTML renders and public-copy hygiene;
- Sunday confirmed-fixture selection and no ORTG/DRTG scatter axes;
- derived games played, 50/40/90 thresholds, two-season timeline;
- real similarity/paired-value calculations;
- all six M3 templates still building and rendering;
- discovery weights, score recomputation and diversity;
- dismissal, creation, saved-item and preview suppression;
- library/detail/preview/favorite/duplicate/create APIs;
- M3 project editor compatibility, save, preview and render for an idea project;
- blocked create 422 and CSRF protection;
- Windows-safe idea export filenames;
- the latest machine-readable matrix and all 76 PNG/phone files.

## Browser validation

Chromium, local Studio, real snapshot #3:

- `/ideas`: 90 cards; search “Every Possession” → 1; Sunday → 30; blocked → 14; custom-only → 1 during validation; favorites-only → correct; favorite toggle; preview modal with real iframe headline; create project.
- Created `idea:1` project: changed min completed games, preview updated, saved, exported 1080×1350 and 390×488, filename `m3_009_idea_1_111116.png`.
- `/ideas/1`: min-games control changed, evidence updated to “min 10 completed games”, history visible, duplicate created custom idea 1001 with base 1.
- `/discover`: 20 candidates, five weight chips, save and dismiss messages, suppressed disclosure and open-idea navigation.
- `/projects/2`: M3 Pace project opened, preview rendered, saved successfully.
- All six M3 render pages (`/studio/render/2`–`7`) returned HTTP 200.
- Mobile 390px: library, detail and discovery have no horizontal overflow; preview modal is 390px wide and does not overflow.
- No browser console errors and no unexpected API 4xx in the final pass.

Defects found and fixed during M4:

- player field alias for idea 28;
- ranked-bar density causing footer overflow;
- empty 50/40/90 record table produced no chart node;
- idea 71 mixed units on one slope axis → historical record table;
- idea 79 mixed units → positional-share slope with labelled/coloured series;
- duplicate partial-data notes;
- authored replacement-character separators → ASCII-safe season labels;
- idea 66 record chart type;
- `idea:1` colon in Windows export filename;
- mobile discovery overflow from a non-wrapping panel label;
- quadrant labels were swapped;
- slope series lacked labels;
- detail serialization reported `can_preview=false` for an available idea;
- 3-point snapshot angle/leader copy corrections.

## Validation state retained

- Canonical ideas: 90. Custom test idea 1001 was deleted after validation.
- Validation favorites and idea activity were cleared so discovery starts with an unsuppressed pool.
- One M4 validation project is retained as evidence: `Project` 9, “M4 validation · Does Faster Mean More Efficient?”, with its 1080×1350 and 390×488 exports.
- M3 projects 2–7 remain unchanged.
- M3 final exports and the M2.2 v7 archive remain in place.
- The latest M4 matrix/gallery is v6; earlier M4 render directories remain preserved.

## Unimplemented work / explicitly out of scope

M5+ is not started:

- carousel builder;
- content calendar automation;
- automatic publishing or scheduling to any external service;
- AI caption service;
- external backend changes;
- deployment, push, credentials or paid services.

Not implemented because the data is not normalized (blocked ideas above):

- player career season history;
- player game logs / last-five splits;
- historical league three-point volume;
- historical player ages and peak seasons;
- historical center three-point/assist splits;
- a valid assist-percentage field in the current snapshot.

These are recorded as missing datasets. They are not counted as implementation gaps.

## Honest limitations

1. Fourteen ideas cannot be computed until the missing datasets are normalized. They are not approximated.
2. Eight partial ideas disclose derivations or two-season coverage; they are not presented as full coverage.
3. Discovery is a transparent weighted ranking, not a machine-learning recommender. Its explanations are component scores, not causal claims.
4. The render gate checks 1080×1350 canvas and footer overflow; it does not substitute for editorial review of every headline.
5. Export requires local Playwright/Chromium.
6. The Studio remains a single-user local tool with no authentication or publishing.
7. The M3 six-workflow editor remains the quick path; the M4 library is broader but does not automatically schedule or publish.

## Open the Studio

- Dashboard: `http://127.0.0.1:8000/`
- 90-idea library: `http://127.0.0.1:8000/ideas`
- Discovery: `http://127.0.0.1:8000/discover`
- Idea detail: `http://127.0.0.1:8000/ideas/1`
- M2.2 archive: `http://127.0.0.1:8000/ideas/archive`
- M3 create: `http://127.0.0.1:8000/create`
- Saved projects: `http://127.0.0.1:8000/projects`
- M4 validation project: `http://127.0.0.1:8000/projects/9`

## Review verdict

M4's acceptance criteria are met for the implemented scope: exact registry, actionable calculations where the data supports them, visible filters, honest availability, 20 visualization families, favorites/duplication/custom ideas, evidence-based discovery with the required weights and repeat suppression, M3 compatibility, per-ID matrix, rendered gallery and mobile checks. The remaining gaps are missing datasets, not hidden implementation gaps, and no M5+ work was started.
