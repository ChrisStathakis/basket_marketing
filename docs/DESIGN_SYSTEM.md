# Design System — M2.2 / M3

## Canvas and hierarchy

- 1080 × 1350 px for Instagram/Facebook feed; 390 × 488 phone preview from the same render.
- 64–72 px safe margins.
- One verified basketball finding per graphic.
- Large condensed headline, supporting subhead, one chart/table, concise footer.
- Team names are primary for Sunday; abbreviations sit inside reserved logo slots.
- Detailed methods/internal validation live in metadata, not on the graphic.
- Preview and PNG use the same server-rendered HTML/SVG.

## Palettes

### Wednesday — STAT DROP

`#0B1120` background · `#111C30` surface · `#F97316` primary · `#FBBF24` highlight · `#FB923C` secondary · `#F8FAFC` text · `#94A3B8` muted · `#263449` grid.

### Sunday — MATCHUP WATCH

`#081426` background · `#10233D` surface · `#38BDF8` primary · `#2DD4BF` highlight · `#60A5FA` secondary · `#F8FAFC` text · `#94A3B8` muted · `#203B55` grid.

## Typography

Bahnschrift headlines; Segoe UI supporting copy; tabular numerals. Headline 76–106 px, subhead 32 px, direct scatter labels 26 px, axis/reference text 20–22 px, values 30–48 px, footer 17 px. Verified at 390px phone width.

## Interaction design (M3)

- Wednesday cards/actions use the orange identity; Sunday cards/actions use blue/turquoise.
- Editor layout: controls/copy/evidence on the left, live preview on the right; Feed 1080 and Phone 390 preview modes.
- Controls expose only template-appropriate inputs and always show the source date and frozen snapshot.
- Unavailable evidence renders an explicit “Not enough data for this view” panel; export is disabled.
- Usage reference lines use a clean under-chart legend rather than an in-plot label over the point cloud.
- Captions are generated drafts with source/filters/sample; manual edits are retained and can be regenerated.

## Encoding rules

- Team short names: Olympiacos, Partizan, Baskonia, Paris, ASVEL, Dubai and equivalent recognizable aliases for the rest of the league.
- Fixture date/round in prominent bands.
- Opponent cards separated with primary/highlight top borders and a central VS.
- No invented logos, photos or team colors.
- Team-logo slots are reserved for licensed assets.
- No ORTG vs DRTG scatter.
- No “Matchup Edge” or predictive claim in positional content.
- Recent Form: G{N} individual values at endpoints; N-game averages in separate labeled cards. The approved default is five games (G5).
- Public copy excludes snapshot IDs, validation messages and internal abbreviations; units/sample/period remain.
