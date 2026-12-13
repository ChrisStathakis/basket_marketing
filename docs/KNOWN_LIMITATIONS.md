# Known Limitations

1. **R14 missing legacy files.** 42 `library_asset` rows and 3 `library_textdoc` rows point to `data/R14/...` files that were already absent before M1; no recoverable copies were found in the workspace or archive. All non-R14 legacy paths resolve.
2. **No authentic team logos/photos/team colors.** Current Catch & Stats code and public API expose no such fields. M2.1 uses team abbreviation marks, full team names, player names and the series palettes. Licensed upload paths are documented in the Asset Library.
3. **M2.1 pins the v6 snapshot lineage.** Pinned snapshot id 1; current snapshot id 3 is byte-equivalent for the four normalized raw payloads. This is intentional for direct before/after comparison.
4. **`player-game-stats` season filter not deployed.** M2.1 does not use it. The additive proposal is documented; no production backend changes.
5. **M3+ not built.** No 90-idea registry, full editor, carousel builder, caption AI, ZIP/export history, calendar or automatic workflows.
6. **No automatic publishing, production deployment or push.**
7. **Pre-existing data quality caveats** (small samples, mixed API percentage scales, positional source anomalies) remain documented in the metric dictionary and snapshot metadata.
