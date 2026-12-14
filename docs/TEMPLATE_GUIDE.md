# Template and Format Guide

This guide lists the approved templates, chart families, editorial slide types and export formats available in Catch & Stats Studio. For visual rules see `docs/DESIGN_SYSTEM.md`; for all 90 ideas and caveats see `docs/CONTENT_LIBRARY.md`.

## 1. M3 approved workflows (six templates)

Available manually at `/create` and in the full editor; all frozen-bound and snapshot-pinned:

| Template key | Series | Purpose | Key controls |
|---|---|---|---|
| `pace_vs_ppp` | Wednesday | Pace vs points-per-possession differential scatter | Team qualification, focus team, median lines |
| `usage_vs_ts` | Wednesday | Usage vs true shooting scatter | Qualified players, min minutes, highlights |
| `three_point_snipers` | Wednesday | Three-point attempts vs accuracy | Attempt floor, pool, highlights |
| `team_matchup` | Sunday | Team matchup comparison | Confirmed fixture, metric set, highlights |
| `positional_matchup` | Sunday | Guard/forward/center comparison | Confirmed fixture, featured position; team-possession denominator |
| `recent_form` | Sunday | Last-N completed-game form | Confirmed fixture, window; upcoming games excluded |

## 2. M4/M8 90-idea chart families (20)

| Family | Key | Status in M8 |
|---|---|---|
| Scatter comparison | `scatter` | Accessible; no ORTG vs DRTG scatter permitted |
| Ranked bar | `ranked_bar` | Accessible; bars render horizontally with highlights |
| Paired comparison bar | `paired_bar` | Accessible incl. large phone-readable positional cards (#48/#49) |
| Stacked share | `stacked_share` | Accessible; positional/team shares |
| Line series | `line_series` | Accessible; edge labels anchored to avoid clipping |
| Slope comparison | `slope` | Accessible; wide margins for player/team labels |
| Radar / percentile profile | `radar` | Accessible |
| Similarity twin | `similarity` | Accessible |
| Blind quiz / reveal | `quiz_reveal` | Accessible; answer hidden until reveal (#84) |
| Clue reveal | `clue_reveal` | Accessible; answer hidden until reveal (#85) |
| Profile card | `profile_card` | Accessible |
| Distribution histogram | `histogram` | Accessible via #55 game-log scoring CV (M8) |
| Range bar | `range_bar` | Accessible; regulation quarter range |
| Quadrant map | `quadrant` | Accessible; rendered via scatter with medians (alternate treatment) |
| Record table | `record_table` | Accessible |
| Rolling form lines | `rolling_lines` | Accessible; rendered via line series (alternate treatment) |
| Split bars | `split_bars` | Accessible; halves/venue splits |
| Historical timeline | `timeline` | Accessible; rendered via line series (alternate treatment) |
| Category composite | `category_combo` | Accessible |
| Small multiples | `small_multiple` | Accessible |

20 families are implemented with 19 distinct renderer functions, 17 independent base primitives and 3 alternate treatments.

## 3. Editorial carousel slide types (M5/M5.1/M6/M7)

| Slide kind | Role | Notes |
|---|---|---|
| `cover` | Opening question / issue cover | Must contain a clear basketball question; one subject/fixture context only |
| `main` | Main evidence chart | One selected idea, evidence-backed |
| `matchup` | Sunday game-specific chart/angle | Actual teams, date, round and Time TBC labels |
| `comparison` | Complementary player/situational analysis | Different supported concept; no filler |
| `highlight` | Stat/profile cards | Relevant context only |
| `takeaway` | Closing analysis cards | Generated from selected evidence |
| `quiz` | Question/clues with hidden answer | No answer stored/rendered in question slide |
| `reveal` | Separate answer slide | Only place answer appears; includes explanation/alt naming answer |
| `closing` | Closing discussion question | Sunday closing names actual selected games |
| `custom` | Free editable text slide | Editor-supplied; still validated for copy issues |

Supported generated Draft shapes:

- Wednesday subject idea: cover + main chart + relevant context/profile + takeaway (about 4-5 slides; quiz carousel is cover + quiz + reveal).
- Wednesday single image: one designed evidence graphic; single quiz stays question-only.
- Sunday with 1-3 confirmed fixtures in confirmed order: cover + primary (+ optional complementary) slide(s) per game (quiz concept adds question + reveal pair) + closing question.
- No unrelated filler: generator starts from selected idea/fixtures, preserves subject/filters/order, and fails validation rather than padding with unrelated content.

## 4. Editorial rules

- One verified basketball finding per graphic; units, sample, filters and source date are always retained.
- Wednesday uses orange/gold Stat Drop palette; Sunday uses blue/turquoise Matchup Watch palette.
- Team names are primary; abbreviation marks sit in reserved logo slots; no authentic logos/photos are fabricated.
- Quiz answers never leak into pre-reveal slides, captions, hashtags, engagement questions or public ZIP metadata; reveal alt text may name the answer.
- No ORTG vs DRTG scatter, no predictive "matchup edge" claims, no causal claims from correlation.
- Tip times are absent from the source and shown as Time TBC; no explicit postponement flag is invented.
- Partial/blocked data is labeled; none is silently substituted with another metric.

## 5. Output formats (M6 Export Center)

| Format | Canvas | Intended use | ZIP contents |
|---|---|---|---|
| Native | 1080x1350 | Feed (4:5) | `slides/NN.png` in order, captions, alt, hashtags, engagement question, source attribution, `source_data.json`, `metadata.json`, optional `evidence.csv` |
| Square | 1080x1080 | Feed square | Same public text files and ordered slides reflowed at 1080x1080 |
| Story | 1080x1920 | Story (9:16) | Same public text files and ordered slides reflowed at 1080x1920 |

Phone-width 390px previews used in M6/M7/M8 reviews are review artifacts outside publishing ZIPs. M5.1 390x488 phone PNGs are downscales of native slides; M6 adds genuine square/story CSS reflow.

## 6. Themes and editing

- **Global theme / Design**: colors, typography, layout, branding, numbering, footer and annotation controls.
- **Per-slide Design/Data controls**: edit copy, design overrides and template-appropriate data controls; chart axes/scales remain evidence-bound to protect units.
- **Versioning**: manual save/autosave/restore, pre-update revisions and explicit Update Project Data diff/confirm.
- **Copy Studio**: deterministic offline English templates; hand-edited fields are tracked per field and preserved unless explicitly overwritten.
