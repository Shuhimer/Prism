# Duplicate locale labels

English · [한국어](localization-inventory.ko.md)

Run `node scripts/inventory-locale-duplicates.mjs` from the repository root to list keys that display the same label in each locale. The JSON report identifies locales that agree on each English group, both exactly and after normalization. Use `--summary` for counts.

The current inventory contains 88 English groups. Ten have matching labels in all 12 locales after normalizing Unicode, whitespace, and case. None match exactly across all locales. Check where each label is used before merging keys. Even identical translations can refer to different actions.

The migration consolidated the previous 20 exact groups. Dashboard send controls, column searches, loading indicators and connection test approvals use the same messages wherever they display the same wording.

Analysis tables resolve labels separately from result field IDs. Both `ci_low` and `ci_lower` display the same lower-bound label while keeping their own values, filters and sorts. The bootstrap table uses its own resampling label. Statistical tests can share a finding phrase while each test retains its own assumptions and caveats.

The 10 normalized groups were reviewed against their uses. Keep their keys separate for now:

| Groups | Decision |
| --- | --- |
| `Lower bound` / `lower bound`, `Upper bound` / `upper bound` | Keep standalone chart and scenario labels distinct from the lowercase missing-role fragments in chart recommendations. |
| `Longitude` / `longitude`, `Latitude` / `latitude` | Keep chart input labels distinct from lowercase recommendation fragments. Coordinate roles must still be confirmed. |
| `Start time` / `start time`, `End time` / `end time` | Keep Gantt input and table labels distinct from lowercase recommendation fragments. |
| `Outside` / `outside` | Keep the standalone joint-input summary label distinct from lowercase status text; `outside` also appears as a data value and must not be renamed. |
| `Status` / `status` | Keep the explicit table header separate from the lowercase result field key, which may also be translated dynamically. Do not rename the field. |
| `Mean` / `interpretationMeanSingle`, `Mean difference` / `interpretationMeanDifference` | Keep standalone table or chart labels distinct from fragments inserted into statistical interpretation sentences. |

These pairs differ in capitalization in some catalogs, so merging them would change visible text or sentence grammar. Normalized equality alone does not establish that the contexts are interchangeable.

Run `node scripts/check-locales.mjs` to verify source coverage, matching catalog keys, and placeholders.
