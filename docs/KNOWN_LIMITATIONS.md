# Known Limitations

1. **Pre-existing R14 gap.** 42 legacy asset rows and 3 document rows point to missing `data/R14/...` files that were already absent before M1; no recoverable copies were found. All non-R14 legacy paths resolve.
2. **No authentic team logos/photos/team colors.** Current Catch & Stats code/public API exposes no such fields. M2.2 uses reserved logo slots, prominent short names/full names and series palettes. Licensed upload paths are documented.
3. **Pinned snapshot lineage.** M2.2 intentionally uses the M2.1/v6 snapshot id 1 and same fixtures for direct comparison; current snapshot id 3 was byte-equivalent at last check.
4. **No season filter on deployed `player-game-stats`.** M2.2 does not depend on it; additive proposal only, no backend change.
5. **M3+ not built.** No 90-idea registry, full editor, carousel builder, caption AI, export history package, calendar or automatic workflows.
6. **No publishing, push, deployment or external backend changes.**
7. Public graphics omit internal snapshot/validation details by design; those remain in metadata.
