# Catch & Stats Studio — Implementation Progress

Last updated: 2026-12-14 (Europe/Athens)
Current milestone: **M4 (Phases 4B–6) complete — awaiting review**
Current phase: **90-idea registry, shared visualization engine, evidence-based discovery and library-to-project integration**
Next action: **User review of M4. Do not begin M5, carousel automation, calendar automation or publishing.**

## Completion summary

| Scope | Status | Acceptance |
|---|---|---:|
| M1 — Phases 0–2 | Complete | 14 / 14 |
| M2.2 — final visual polish | Approved by user | 12 / 12 |
| M3 — Phase 4A functional MVP | Complete and approved | 6 / 6 workflows + cross-cutting checks |
| M4 — Phases 4B–6 | Complete, awaiting review | 90 registered, 68 available, 8 partial, 14 blocked, 0 implementation gaps, 76/76 rendered |
| Full roadmap M1–M8 | 4 / 8 milestones | M5 not started |

M5+ is not implemented: no carousel builder, calendar automation, automatic publishing, AI caption service or external deployment.

## M4 — what was built

### Canonical registry

- `data/social-series.html` parsed into the exact 90 rows: 60 Wednesday · Stat Drop and 30 Sunday · Matchup Watch.
- Exact permanent IDs, series, original titles and metric descriptions.
- Runtime registry: `studio/content/idea_registry.json`.
- Refresh command: `manage.py sync_idea_registry` (also supports `--no-db`).
- Seed migration: `content.0004_seed_idea_registry`.
- 20 visualization types declared in `analytics/services/m4_catalog.py`.

### Calculations and availability

- `analytics/services/m4_ideas.py` contains per-idea calculators, config normalization, evidence construction and template dispatch for `idea:<id>`.
- Availability tiers: **68 available, 8 partial, 14 blocked, 0 implementation gaps**.
- Blocked IDs are missing datasets, not missing code: 10, 30, 32, 40, 51, 52, 56, 58, 59, 72, 73, 74, 76, 78.
- Partial IDs: 15, 16, 35, 55, 57, 75, 77, 80.
- Sunday ideas always resolve a real confirmed upcoming fixture from the selected week. No Sunday ORTG/DRTG scatter exists.
- Player games played are derived from season total attempts divided by per-game attempts; the min-5-GP flag is not a game count.
- Public graphics retain source, data date, sample, units, qualifications and warnings; internal abbreviations are sanitized.

### Shared visualization engine

- `analytics/services/m4_charts.py` implements all 20 families: scatter, ranked bar, paired bar, stacked share, line series, slope, radar/percentile profile, similarity, quiz/reveal, clue reveal, profile card, histogram, range bar, quadrant, record table, rolling lines, split bars, timeline, category composite, small multiples.
- Shared M4 CSS is injected into the existing M2.2/M3 page renderer.
- `render_evidence_html` dispatches idea projects into the same renderer used by previews and PNG exports.

### Discovery

- `analytics/services/m4_discovery.py` ranks only computable ideas.
- Weights: distinctiveness 30, reliability 20, novelty 20, timeliness 15, visual clarity 15.
- Each candidate exposes component scores and human-readable explanations.
- Dismissals suppress for 14 days; created projects for 7 days; previews/views lower novelty for 3 days; saved candidates are excluded unless included.
- Diversity cap: at most three per visualization and five per entity before filling the requested limit.
- Ranking/matrix cache: 300 seconds, invalidated by snapshot or custom-idea changes. No external requests.

### Studio UI

- `/ideas`: M4 library with 90 cards, search, series/entity/status/visualization filters, favorites-only/custom-only, preview modal, favorites and direct detail links.
- `/ideas/<id>`: registry metadata, real preview, controls, evidence, history, duplicate-as-custom and create project.
- `/discover`: ranked candidates, score bars, explanations, save/dismiss, suppressed list and open-idea navigation.
- `/ideas/archive`: preserved M2.2 archive.
- Dashboard, Create Content, My Projects, Matchup Center, Export History, Data Manager, Asset Library and Settings remain live.
- Idea projects use the existing M3 editor: controls, live preview, copy/captions, save, export, exports history and frozen-snapshot behavior.

### Data model additions

- `content.ContentIdea` expanded with canonical metadata and custom-idea lineage.
- `content.IdeaFavorite`.
- `content.IdeaActivity` for views, previews, opens, favorites, saves, dismissals, creates, exports and duplication.
- Migration `content.0003_contentidea_base_idea_contentidea_blocked_reason_and_more`.
- Migration `content.0004_seed_idea_registry`.

### API

`analytics/m4_api.py` adds:

- `GET /studio-api/v1/m4/ideas/`
- `GET /studio-api/v1/m4/ideas/<id>/`
- `POST /studio-api/v1/m4/ideas/<id>/preview/`
- `POST /studio-api/v1/m4/ideas/<id>/favorite/`
- `POST /studio-api/v1/m4/ideas/<id>/duplicate/`
- `POST /studio-api/v1/m4/ideas/<id>/create/`
- `POST /studio-api/v1/m4/ideas/<id>/open/`
- `GET /studio-api/v1/m4/discovery/`
- `POST /studio-api/v1/m4/discovery/<id>/save/`
- `POST /studio-api/v1/m4/discovery/<id>/dismiss/`
- `GET /studio-api/v1/m4/matrix/`

M3 endpoints remain compatible. Idea projects are created with `template_key="idea:<id>"` and open in the existing M3 editor.

## M3 preservation

The six approved workflows remain unchanged in behavior:

1. Pace vs PPP Differential
2. Usage vs True Shooting
3. Three-Point Snipers
4. Team Matchup
5. Positional Matchup
6. Recent Form Comparison

M3 projects 2–7 remain saved and editable. The approved M2.2 v7 exports and gallery remain intact. All prior M3 exports remain untouched.

## Current data and snapshots

- Active season: `2026-2027` (API id 6), resolved dynamically.
- Current validated snapshot: **#3**, 13 Dec 2026, status success.
- Data: 20 current team-season rows, 361 player-season rows (277 min-5-GP qualified), 380 games (160 completed / 220 upcoming), 760 team-game rows.
- Frozen M2.2 snapshot #1 remains preserved.
- M3 and M4 projects freeze snapshot #3.
- Confirmed upcoming weeks: 16, including six double-round weeks. Current week 14–20 Dec 2026 has 20 games over Rounds 17–18.

## Final M4 artifacts

- Matrix: `data/exports/m4/M4_2026-12-14_v6/matrix.json`
- CSV: `data/exports/m4/M4_2026-12-14_v6/matrix.csv`
- Summary: `data/exports/m4/M4_2026-12-14_v6/summary.json`
- Renders: `data/exports/m4/M4_2026-12-14_v6/renders/` (76 PNGs + 76 phone PNGs + HTML)
- Gallery PNG: `data/exports/m4/M4_2026-12-14_v6/M4_gallery_2026-12-14.png`
- Gallery HTML: `data/exports/m4/M4_2026-12-14_v6/gallery.html`

Counts: **90 registered · 68 available · 8 partial · 14 blocked · 0 implementation gaps · 76 rendered · 76/76 overflow-clean · 0 failures.** Earlier M4 render versions v1–v5 are preserved.

## Final M3 exports retained

1. `data/exports/m3/2026-12-14/m3_002_pace_vs_ppp_095541.png`
2. `data/exports/m3/2026-12-14/m3_003_usage_vs_ts_095649.png`
3. `data/exports/m3/2026-12-14/m3_004_three_point_snipers_095550.png`
4. `data/exports/m3/2026-12-14/m3_005_team_matchup_095554.png`
5. `data/exports/m3/2026-12-14/m3_006_positional_matchup_095558.png`
6. `data/exports/m3/2026-12-14/m3_007_recent_form_095602.png`

M3 gallery: `data/exports/m3/2026-12-14/M3_gallery_2026-12-14.png` plus `gallery.html` and `gallery_manifest.json`.

## Validation state retained

- Canonical ideas: 90. The validation custom idea was removed after testing.
- Validation favorites/activities were cleared so discovery starts unsuppressed.
- One M4 validation project remains: `Project` 9, “M4 validation · Does Faster Mean More Efficient?”, with a 1080×1350 PNG and 390×488 phone export.
- M3 projects 2–7 remain unchanged.

## Test results

| Check | Result |
|---|---|
| `pytest -q` | **52 passed** |
| `test_m4.py` | **14 passed** |
| `manage.py check` | 0 issues |
| `manage.py makemigrations --check --dry-run` | No changes detected |
| `manage.py verify_workspace` | Pass; only pre-existing R14 gaps |
| `manage.py build_m3_gallery` | 6/6 M3 exports |
| `npm.cmd run typecheck` | Pass |
| `npm.cmd run build` | Pass |
| `manage.py export_m4_matrix` | 90 · 68 · 8 · 14 · 0 · 76/76 · 0 failures |
| Browser validation | Library, detail, preview, create, save/export, duplicate, discovery, M3 regression, 390px mobile |

## Known limitations

1. **14 ideas remain blocked by missing datasets**, not implementation gaps: historical league pace/3PA, player career/game logs/ages/peak seasons, historical center splits, and the zero-valued assist-percentage field.
2. **8 partial ideas disclose derivations** such as source-CV scoring variation, derived games played, team-level improvers and two-season-only history.
3. **Discovery is transparent heuristics**, not a trained recommender.
4. **No authentic team logos/photos/colors**; the approved abbreviation and palette system continues.
5. **Local export dependency:** Playwright/Chromium must be available; blocked/overflowing exports return explicit errors.
6. **Local single-user Studio:** no authentication, collaboration, background queue or remote deployment.
7. **No M5+ scope:** no carousel builder, calendar automation, auto-publishing or AI caption service.
8. **Pre-existing R14 gap:** 42 legacy asset rows and 3 document rows point to files missing before M1; all non-R14 paths resolve.
9. **Public graphics intentionally omit internal snapshot/validation terminology**; metadata retains the evidence lineage.

## Resume protocol

Read this file, `docs/M4_REVIEW.md`, `docs/M3_REVIEW.md`, `docs/M2_VISUAL_REVIEW.md` and `docs/METRIC_DICTIONARY.md`, then run the checks above. Inspect `data/exports/m4/M4_2026-12-14_v6/matrix.json` and the gallery. Wait for user review before starting M5 or any expansion beyond the 90 canonical ideas.
