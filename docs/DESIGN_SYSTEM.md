# Design System - M2.2 through M8

## Canvas and hierarchy

- Native feed: **1080x1350** (4:5); Square: **1080x1080**; Story: **1080x1920** (9:16).
- M5.1 phone preview: 390x488 downscale; M6/M7/M8 phone review previews: 390px wide review artifacts outside publishing ZIPs.
- 64-72px safe margins; one verified basketball finding per graphic; large condensed headline, supporting subhead, one chart/table, concise footer.
- Team names are primary for Sunday; abbreviation marks sit in reserved logo slots.
- Detailed methods/internal validation live in project/export metadata, not on the public graphic.
- Preview and PNG use the same server-rendered HTML/SVG; square/story inject responsive CSS reflow and re-run overflow/font/asset checks before export.

## Palettes (both approved themes)

### Wednesday - STAT DROP
`#0B1120` background -> `#111C30` surface -> `#F97316` primary -> `#FBBF24` highlight -> `#FB923C` secondary -> `#F8FAFC` text -> `#94A3B8` muted -> `#263449` grid.

### Sunday - MATCHUP WATCH
`#081426` background -> `#10233D` surface -> `#38BDF8` primary -> `#2DD4BF` highlight -> `#60A5FA` secondary -> `#F8FAFC` text -> `#94A3B8` muted -> `#203B55` grid.

Both themes are dark editorial surfaces with orange/gold for Wednesday and blue/turquoise for Sunday; M8 mobile and desktop screenshots plus every rendered audit slide were checked for consistency, contrast and clipping.

## Typography

Bahnschrift headlines; Segoe UI supporting copy; tabular numerals. Headline 76-106px, subhead 32px, direct scatter labels 26px, axis/reference text 20-22px, values 30-48px, footer 17px. Verified at 390px phone width; cards and stat blocks enlarge primary values and labels for phone readability.

## Interaction design

- Wednesday cards/actions use orange; Sunday cards/actions use blue/turquoise.
- Editor layout: controls/copy/evidence on the left, live preview on the right; Feed 1080 / Phone 390 preview modes.
- M7 generation wizards use dark panels with clear status pills, candidate previews, job progress/cancel/retry panels and explicit local-snapshot vs Data Manager live-sync distinction.
- M8 data status panel adds a highlighted sync-distinction note and a direct **Data Manager - Live sync ->** button so local revalidation is never confused with live fetching.
- Controls expose only template-appropriate inputs and always show source date and frozen snapshot.
- Unavailable/blocked evidence renders an explicit unavailable state; export is disabled; no substitute metric.
- Usage reference lines use an under-chart legend rather than an in-plot label over the point cloud.

## Encoding rules

- Recognizable team short names (Olympiacos, Partizan, Baskonia, Paris, ASVEL, Dubai, etc.); no invented logos, photos or team colors.
- Fixture date/round in prominent bands; missing tip time shown as Time TBC.
- Team-logo slots reserved for licensed assets (remain empty/reserved marks).
- **No ORTG vs DRTG scatter.**
- No predictive "Matchup Edge" claim in positional content; positional PPP is team-possession-based descriptive comparison.
- Recent Form: G1..GN individual values at endpoints; N-game averages in separate labelled cards; completed games only.
- Public copy excludes snapshot IDs, validation messages and internal abbreviations; units/sample/period remain.

## M8 chart/design fixes

- Ranked-bar fills now render (`display:block` on `.m4-rank-fill`) so horizontal bars show colored magnitude instead of dark tracks across all ranked-bar ideas.
- Line-series edge x-axis labels anchor start/end and the final label replaces an adjacent regular label to prevent clipping/overlap (#51, #52, #78 and other line/timeline charts).
- Slope comparison left margin widened to 230px/right 170px so long player names and values are not clipped (#57).
- Scatter/line labels disambiguate duplicate surnames with team short names (#51/#52).
- Quarter/half split notes explicitly disclose regulation-only periods and exclusion of overtime points (#61-#65).
- Alt text distinguishes "Quiz slide" vs "Clue slide" for quiz types and avoids double periods on reveal alt text.

## Templates and formats

See `docs/TEMPLATE_GUIDE.md` for the six M3 templates, 20 chart families, ten editorial slide kinds and native/square/story ZIP format details.
