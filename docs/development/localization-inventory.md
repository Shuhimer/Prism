# Duplicate locale labels

English · [한국어](localization-inventory.ko.md)

Run `node scripts/inventory-locale-duplicates.mjs` from the repository root to list keys that display the same label in each locale. The JSON report also identifies the locales that agree on each English group. Use `--summary` for counts.

The current inventory contains 108 English groups, including 30 with matching labels in all 12 locales. The report normalizes Unicode, whitespace, and case. Check the source usages before merging keys. For example, identical translations can refer to different actions, and distinct translations can describe the same action in different grammatical forms.

The chart send controls now use `Send to dashboard` and `Destination dashboard`, with the same translations as `대시보드로 보내기` and `보낼 대시보드`. During the migration, a missing canonical translation can use its legacy key. Existing callers still resolve the legacy keys directly. Remove the aliases and legacy catalog entries after their remaining callers and supported older catalogs have migrated.

Run `node scripts/check-locales.mjs` to verify source coverage, matching catalog keys, and placeholders.
