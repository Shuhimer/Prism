# C01-D01 · BI UI/UX, accessibility and cognitive load

Read-only review of the actual 34-chart / 42-analysis catalog and builder/analysis interfaces. No source edits.

Candidates: dumbbell chart (compare before/after values by category); diverging stacked chart (compare ordered positive/negative responses around a reference); chi-square independence with Cramér's V (relationship between categorical columns); seasonal decomposition (separate observed values into trend, seasonal component and residual). Existing interval bands, percent stacking, regression and forecasting do not cover these exact goals. Priority: dumbbell and chi-square.

Evidence: `frontend/src/catalog.ts` and `pickerCatalog.ts` list existing methods; chart descriptions currently contain English names rather than user goals. `ChartTypeGallery.tsx:13` searches descriptions/categories, but cards only show chart names. `MethodPicker.tsx:14` omits category from its search text. `ChartInputs.tsx` provides shared mapping controls; `MethodGuidance.tsx` puts method background in a disclosure.

Challenge: adding complex variants before clarifying goals increases choice burden. Required roles and short purpose text should be visible; extended theory can remain in tooltips/disclosures. Dumbbell requires category/start/end roles, same-column and nonnumeric checks, and distinct point shapes plus direct labels. Chi-square needs two categorical roles, observed/expected tables, sparse-cell diagnostics and effect size. Decomposition needs explicit time regularity and period rules before execution.

Validation proposal: keyboard goal search → select → assign roles → recover from invalid input → execute → send to dashboard. Check duplicate roles, invalid types, empty filtered inputs, excessive categorical cardinality, sparse expected counts, irregular time and insufficient periods. Results must retain text/table equivalents; color cannot be the only state cue. Agent, dashboard editor and main UI must share IDs, defaults and validation.
