# C01-D05 · Final vote and frontend commitment

Yes to ECDF + Pearson chi-square with the agreed contracts. I will own frontend implementation after root assignment, excluding locales and root documentation, and preserve existing analytical methods and gallery structure.

ECDF controls: numeric measured Y, optional group, approximation resolution. Defaults preserve valid Y/title/color/filter, clear unrelated roles, and choose 60 bins. Exact full finite-DOUBLE aggregation uses at most 5,000 total plotted points; otherwise all groups share at most 60 bin edges. Maximum twelve groups includes NULL. Exact/approximate semantic axis labels survive quiet dashboards and export. Actual precision warnings remain visible. Click uses supplied cumulative-prefix predicates; horizontal brush targets raw measured Y intervals.

Chi-square controls: explicit row/column category selectors serialized as exactly two features. Both text and numeric codes work. Only auto/exact execution appears; sampling, latest, tuning and model persistence do not. Four result tables, sparse diagnostics and a rectangular heatmap remain accessible. Add `x_labels`/`y_labels` to chart data and rendering while preserving the existing symmetric-label fallback.

Validation: build/typecheck; focused role/default/interaction tests; browser keyboard search→mapping→error recovery→run→dashboard. Cover text-only chi-square, missing/duplicate columns, sparse counts, rectangular labels, NULL versus empty string, exact ties, shared point threshold, common-bin approximation, prefix versus interval linking, twelve-group legend, narrow quiet-dashboard mode labels and precision warnings. Use existing result/table and dashboard actions without new permanent panels.
