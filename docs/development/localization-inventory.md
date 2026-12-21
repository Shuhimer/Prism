# Duplicate locale labels

English · [한국어](localization-inventory.ko.md)

Run `node scripts/inventory-locale-duplicates.mjs` from the repository root to list keys that display the same label in each locale. The JSON report identifies locales that agree on each English group, both exactly and after normalization. Use `--summary` for counts.

The current inventory contains 88 English groups. Ten have matching labels in all 12 locales after normalizing Unicode, whitespace, and case. None match exactly across all locales. Check where each label is used before merging keys. Even identical translations can refer to different actions.

The migration consolidated the previous 20 exact groups. Dashboard send controls, column searches, loading indicators and connection test approvals use the same messages wherever they display the same wording.

Analysis tables resolve labels separately from result field IDs. Both `ci_low` and `ci_lower` display the same lower-bound label while keeping their own values, filters and sorts. The bootstrap table uses its own resampling label. Statistical tests can share a finding phrase while each test retains its own assumptions and caveats.

Run `node scripts/check-locales.mjs` to verify source coverage, matching catalog keys, and placeholders.
