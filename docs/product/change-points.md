# Detect multiple change points with ruptures

**English** · [한국어](change-points.ko.md)

Choose **Analysis → Time series and change detection → Multiple change points (ruptures)** to segment a completed sequence into regimes. Use this offline analysis for shifts in location or distribution. A detected boundary alone establishes neither a real-time alarm nor statistical significance.

## Configure an ordered signal

1. Choose 1–10 numeric measurements. Multiple columns form one joint signal. Automatic selection reuses stored statistics and excludes the order key. In latest-window mode, missing values outside the selected interval need not disqualify a column. Full analysis requires complete measurements throughout.
2. Set an order column (numeric or temporal first). For repeated timestamps, add tie-breakers such as `time → sequence`. Keys must be complete and jointly unique across the source. Filter to one coherent sensor, subject or series before proceeding.
3. Choose the latest ordered window (default) and enter N, or request the full dataset. If N is absent the API uses the algorithm limit. A shorter dataset uses all rows. N above the cap is clamped. Full analysis stops if its limit is exceeded.
4. Choose the algorithm, cost, minimum segment length, grid spacing and either penalty or number of boundaries. Preflight reports invalid length, ordering and missing data before execution.

Defaults are PELT, L2 cost, penalty 10, minimum 10 observations per segment, candidate step 5 and standardized measurements. Tune these values to the signal and units.

| Control | Meaning |
| --- | --- |
| PELT | Penalized segmentation. Increasing the penalty usually reduces the number of boundaries. |
| Binary segmentation, bottom-up, sliding window, dynamic programming, KernelCPD | Request 1–50 change points. Check that the signal length permits the requested segments. |
| L2 / L1 / RBF / Normal costs | Detect mean changes, robust location changes, kernel-based distribution changes or mean/covariance changes respectively. Normal uses the library's diagonal covariance correction. |
| KernelCPD | Linear, RBF or cosine kernel. Cosine requires nonzero vectors after preprocessing. |
| Candidate spacing and window width | Smaller steps cost more and allow finer boundaries. KernelCPD ignores the spacing control. Sliding-window width must be at least twice the minimum segment and less than the series length. |
| Standardization | Equalizes measurement scales. Segment summaries use original units. |

## Scope and output

RBF or Normal costs, dynamic programming and KernelCPD are limited to 3,000 rows. Other combinations allow 20,000. The latest-window policy uses every row in the selected interval, sorted by the requested key. Random samples, silent missing-row removal and interpolation would alter the sequence. Prepare missing or infinite values in the selected interval. For a longer period at the same budget, aggregate the time series first. More than 500 detected boundaries requires a larger penalty or minimum segment length.

For 20,100 observations and a latest window of 240, the earlier 19,860 are excluded. A dotted boundary at 80.5 separates positions 80 and 81 in the selected window. The X axis shows ordered observations from 1, not elapsed time. A terminal endpoint closes the final segment. Zero changes still produces one segment. The chart displays the first measurement and at most 3,000 observations, retaining both sides of each boundary. Detection and segment statistics use the full selected window.

The boundaries table shows positions and actual order keys on both sides. The segments table shows limits, count, mean and population standard deviation (ddof=0) for each measurement. Sort, filter or export the selected table. `analysis_window` records policy, requested size, applied cap, total/selected/excluded counts, first/last keys and source offset.

Send metrics, figure or table to a dashboard as a saved run. Refresh the analysis explicitly when the source or desired scope changes. The agent discovers the method with `analysis_catalog`, recommends features, validates and runs it. Use `AnalysisConfig.change_points`, `order_columns`, overflow `latest` or `error`, and `window_rows`. The result tool returns bounded summaries and omits individual boundary keys. [ruptures documentation](https://centre-borelli.github.io/ruptures-docs/) · [Analysis scope](analysis-scope.md) · [Model settings](model-parameters.md)
