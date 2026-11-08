# C01-D04 · Adversarial UX review

Three blocking scenarios:

1. A quiet dashboard hides captions and optional titles: “ECDF” alone would misrepresent binned results as exact. Put the mode in the plot's semantic Y-axis label, “Cumulative proportion (binned approximation)”, with matching series/accessible description. Exact mode says “Cumulative proportion (exact)”. Keep this label in compact rendering/export; do not rely on widget headings or add a persistent footer. Tooltip and data table state bin bounds, cumulative count/denominator, boundary inclusivity and mode. Precision-loss metadata adds a visible plot label qualifier and full tooltip/table warning; do not infer a warning merely from dtype.

2. A horizontal brush receives `config.x=''` because the measured role is Y. Existing `chartInteraction.ts:38` would target an empty column for continuous X. Register ECDF as lineX and explicitly map its brush to `config.y`, as KDE does. Click retains server-supplied prefix predicates; brush selects a measurement interval, never cumulative-proportion Y. Verify linked count at exact ties, interior upper edges and maximum.

3. A text-only dataset cannot run chi-square through numeric defaults, recommendations or empty-feature gates. Two explicit selectors must populate exactly two scalar categorical roles; missing/duplicate role messages identify the field. Preserve typed NULL versus empty-string groups and distinguish their displayed labels. Server preflight reports full counts and sparse cells; no sampling/latest or fake numeric helper.

Minimal controls remain Y/group/resolution and two categorical selectors. Search purpose/English/ID/category, use a step icon plus text, retain keyboard focus on selection, and expose selected-card purpose without expanding every card. Test twelve-group legend scrolling, the shared 5,000-point threshold, common-edge approximation and quiet-dashboard labels at narrow widths. Result tables remain reachable by keyboard and available for dashboard snapshots.
