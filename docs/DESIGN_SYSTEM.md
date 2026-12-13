# Design System — M2.1

## Canvas and hierarchy

- 1080 × 1350 px for Instagram/Facebook feed.
- 64–72 px safe margins.
- One verified basketball finding per graphic.
- One large chart or comparison table; no dashboard panels or chips.
- Huge condensed headline; supporting subhead; direct highlight labels; concise footer.
- Detailed methods live in `metadata.json`, not on the poster.

## Palettes

### Wednesday — STAT DROP

`#0B1120` background · `#111C30` surface · `#F97316` primary · `#FBBF24` highlight · `#FB923C` secondary · `#F8FAFC` text · `#94A3B8` muted · `#263449` grid.

### Sunday — MATCHUP WATCH

`#081426` background · `#10233D` surface · `#38BDF8` primary · `#2DD4BF` highlight · `#60A5FA` secondary · `#F8FAFC` text · `#94A3B8` muted · `#203B55` grid.

## Typography

M2.1 uses the production-compatible local stack: **Bahnschrift** for condensed headlines and **Segoe UI** for supporting text, with tabular numerals. Headline sizes are 82–112 px; body/subhead 32–34 px; chart labels 22–24 px; values 30–54 px. This keeps key text readable in a phone feed.

## Marks and imagery

- Official Catch & Stats logo preserved.
- Team marks are large branded abbreviations from API `code`/`tv_code`; full team names accompany them.
- Player names and values are direct on the chart.
- No authentic team logos/photos/team colors exist in the current system; no invented colors or external scraping.
- Licensed upload paths: `data/assets/teams/<team_id>/`, `data/assets/players/<player_id>/`.

## M2.1 rules

- No ORTG vs DRTG scatter.
- No “Matchup Edge” claim in positional content; positional values are descriptive only.
- Recent-form charts use a shared relative G1–G5 order, while each team’s own dates/opponents are shown separately.
- Sunday numbering is generated as MATCHUP 01/02/03 from the Sunday payload order.
- Rankings/leads are scoped to the exact metric and sample (e.g. 25-attempt 3P sample).
