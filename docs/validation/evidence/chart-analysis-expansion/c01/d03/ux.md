# C01-D03 · Minimal UI contract

Accepted: exact ECDF through 5,000 distinct values; otherwise common-edge, full-count cumulative histograms with 60 default bins and explicit approximation. Pearson chi-square only: two categorical roles serialized as `features=[row,column]`, no sampling/latest, Fisher or Yates. Existing analytical ECDF remains unchanged.

Smallest frontend edits:

- `types.ts`, `catalog.ts`, `pickerCatalog.ts`, navigation metadata: register IDs and purpose/search text; categorize ECDF as distribution and chi-square as relationships. `MethodPicker.tsx`: include category in search. Reuse existing gallery, icon+text and selected-description areas.
- `builderContract.ts`, `ChartInputs.tsx`: ECDF belongs to no-X/distribution sets, numeric Y caption “Measured column”, optional group, bins 5–60 labeled “Approximation resolution”; a brief tip says exact ≤5,000 distinct values, otherwise full-data approximation. No aggregation, X, extra measures, point-cap or ordering controls.
- `ChartThumbnail.tsx`: ascending step illustration. Chart rendering/localized options: measured-value horizontal axis, cumulative proportion vertical axis, group labels and explicit exact/approximation subtitle. Reuse existing caption/result note for counts, common bins and disclosure.
- `Analysis.tsx`, `MethodGuidance.tsx`: chi-square alone uses two named searchable categorical selectors. Hide numeric FeatureSelector/recommendations, unrelated target/group and sample/latest scope choices. Reuse result metrics, observed/expected tables, notes and dashboard actions; add no new panels.

Switching: preserve valid numeric Y entering ECDF, otherwise first numeric; clear X/multiple measures/time controls, set optional group empty and bins=60 if invalid. Preserve valid title/color/filter. Entering chi-square retains only two distinct existing columns if explicitly compatible, otherwise leave missing roles empty; do not silently choose numeric predictors. Changing either role invalidates results. Returning to other methods applies existing numeric defaults. Restored runs preserve serialized settings.

Metadata-only checks cover existence, numeric ECDF measure, distinct categorical roles and bin bounds. Server checks own finite/valid rows, distinct cardinality, group/cell capacity, empty filtered data and expected-count diagnostics. Never label metadata estimates as executed counts.

Keyboard acceptance: purpose/English/ID/category search, focusable selected option, labeled role selectors, visible errors and focusable reset. Results expose cumulative data/count tables and observed/expected tables, visible approximation/sparse warnings, and equivalent dashboard/Agent metadata. Exact click filters ≤value; approximate click filters <upper, final bin ≤max; brush uses measurement interval. Tooltips describe these boundaries without replacing visible mode disclosure.
