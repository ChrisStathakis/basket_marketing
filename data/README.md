> **Archive note (2026-12-13):** the old `catchandstats_promo`, `catchandstats_tier_promo`, `catchstats_ad`, `top8_2026_27`, `posts`, `reels`, `carousel` and `reddit` projects were archived reversibly to `archive/2026-12-13/projects/`. The legacy rebuild scripts under `data/scripts/build/` were repointed to the archived `catchandstats_promo` bundle, syntax-checked, and dependency-checked; they are preserved for provenance and are not used by the active Studio. The active Studio does not depend on those scripts. All non-R14 legacy asset paths remain in place. See `archive/2026-12-13/RESTORE.md`.

# CATCH & STATS — Team Advanced drop (2026-27, 14 games)

Snapshot: **2026-12-03**
Source: **https://www.catchandstats.com/team-advanced-stats**
Sample: **20 teams · 14 completed games each**

## Start here

- Production report: `reports/production_reports/production_report_2026-12-03.md`
- QA: `reports/production_reports/qa_report.md`
- Delivery manifest: `reports/production_reports/delivery_manifest.json`
- Validation: `research/statistical_validation/validation_report.md`
- Fact checks: `research/statistical_validation/fact_check_claims.csv`

## Deliverables

**Reels (1080×1920, 30fps, H.264, silent)**
```
videos/reels/reel_01_no_winning_position_mix_9x16.mp4  29s
videos/reels/reel_02_attack_the_five_9x16.mp4          30s
videos/reels/reel_03_paris_guard_trap_9x16.mp4         31s
videos/shorts/position_mix_animated_9x16.mp4           10s
```

Each video has its caption + tags in a same-name `.txt` right beside it
(`reel_01_no_winning_position_mix_9x16.txt`, etc.), so there is no folder hunting.

The animated short now includes a `GUARDS / FORWARDS / CENTERS` legend. The
pre-legend version is preserved as `position_mix_animated_9x16_original.mp4`.

**Carousels (1080×1350)**
```
carousels/team_analysis/no_winning_position_mix/  5 slides
carousels/matchups/attack_the_five/               5 slides
```

**Static graphics (1080×1350)**
```
images/team_analysis/position_mix_stacked_2026-27.png
images/team_analysis/net_rating_ladder_2026-27.png
images/statistical_insights/center_share_vs_net.png
images/statistical_insights/defensive_allowance_heatmap.png
images/statistical_insights/guard_share_vs_guard_defense.png
images/statistical_insights/league_position_averages.png
images/comparisons/center_paradox_card.png
images/comparisons/elite_defense_center_hole.png
```

## The three stories

1. **There is no winning position mix.** Center share vs net: r = −0.139. Valencia (8.2%) and Crvena (8.8%) win with elite center defense; Besiktas (36.7%) is 6-8.
2. **Attack the five.** PAO and Fener are 1st/2nd vs guards, 3rd/1st vs forwards, 13th/14th vs centers. The gap is worth 3.3–3.6 pts/game at 75 possessions.
3. **The Paris guard trap.** 62.3% guard share, 0.707 guard pts/poss (#1), but 0.567 allowed to guards (#18) and −1.21 net.

## Rebuild

```powershell
cd D:\projects\potential_projects\videos
node data/scripts/build/fetch_data.js
node data/scripts/build/render.js
node data/scripts/build/make_anim.js
node data/scripts/build/make_video_smooth.js
python data/scripts/build/qa.py
```

## Notes

- Net rating is computed as **ORtg − DRtg**; the site's NET column showed `+0.0` during the snapshot.
- `AVG PTF` on the site is a fantasy-point average, not point differential, and was not used as margin.
- 14-game sample. Every asset carries the caveat.
- No website screenshots, dashboards or navigation appear in the final content.
