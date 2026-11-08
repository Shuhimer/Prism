# C01-D02 · Actual debate response

I accept ECDF + chi-square as C01: full-data distributions and categorical roles create reusable foundations. Dumbbell remains the next goal-distinct chart. I challenge ECDF's novelty framing because an ECDF analysis already exists: the new builder chart must add persistent, configurable dashboard use, with consistent distribution semantics. Welch/KS and GMM expand familiar numerical paths; chi-square first closes the categorical-input gap. OHLC and seasonal decomposition need stronger domain/ordering contracts and can follow.

Compact discovery: ECDF belongs under distribution, searchable by “누적 비율 / percentile / cumulative / ECDF”; chi-square under variable relationships, searchable by “범주 / 교차표 / 독립성 / chi-square”. Keep icon + readable label; show one selected-method purpose sentence and brief field tips, not large explanatory blocks. Include category in MethodPicker search.

Required roles: ECDF shows “Measured column (numeric)”, optional “Comparison group”, “Cumulative proportion”; hide irrelevant aggregation/X roles. Chi-square shows two searchable selectors, “Row category” and “Column category”, accepting text or numeric codes. Exclude the already selected counterpart; preserve explicit labels even when no options remain. Do not expose numeric feature selection, measured-Y language or empty-features execution gates for this method. Existing `Analysis.tsx:132,170,188,204` needs those categorical exceptions.

Acceptance criteria:

- ECDF exact mode states exact distinct-value steps. High cardinality defaults to full-data binned cumulative approximation, explicitly marked on chart, result note and dashboard snapshot; never silently sample or label approximation exact. Preserve count/valid/excluded totals and bin boundaries in a result table. Reserve 422 for invalid input or an explicitly requested unsupported exact mode, with a recovery action.
- Chi-square defaults to no automatic category merging. Distinct columns required; preflight names missing/invalid roles, reports valid/excluded rows and sparse expected cells. Display observed/expected tables, χ², degrees of freedom, p and Cramér's V; warn visibly when approximation assumptions fail.
- Main UI, keyboard flow, dashboard editor/restore and Agent catalog/schema agree on IDs, defaults, required roles, approximation mode and warnings. Tooltips are supplemental; errors and approximation disclosure remain visible.

No source edits. This document responds to the other agents' actual D01 positions relayed by root.
