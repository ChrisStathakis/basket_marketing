# Known Limitations

1. **R14 missing assets.** 42 `library_asset` rows and 3 `library_textdoc` rows point to missing `data/R14/...` files. These were already absent before M1; no recoverable copies were found in the workspace or archive. All non-R14 legacy paths resolve.
2. **No authentic team logos/photos/colors.** The current Catch & Stats backend and frontend expose no such fields or endpoints. The Studio uses team abbreviation marks and the series palette. Licensed uploads are supported in the Asset Library paths.
3. **`player-game-stats` season filter not deployed.** M2 does not use it. The additive proposal is documented; no production backend was modified.
4. **M2 snapshot alignment.** The PNGs use snapshot id 1 (20:25 EET) while the current snapshot id 2 (20:44 EET) has identical counts/quality.
5. **M3+ not built.** The 90-idea registry, discovery engine, full Post Creator, Carousel Builder, caption AI, export ZIP/history, calendar, automatic workflows and one-click packaging are pending.
6. **No automatic publishing.** The new Studio is read-only toward external platforms. Legacy publishing remains separate under `/legacy/`.
7. **M2 is a vertical-slice visual gate.** The six images are not the mass template library and must not be treated as such.
