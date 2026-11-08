# C04-D01 · BI UI/UX priorities

Source catalogs now include mosaic/Fisher but no OHLC chart or Gaussian mixture analysis. Recommend OHLC/candlestick + Gaussian mixture to broaden time-domain and clustering purposes after categorical work.

OHLC has a distinct goal: inspect within-period range and open-to-close direction. Its five required roles must be explicit: typed time, open, high, low and close. Reusing generic measure/bound fields internally is acceptable only with those visible names. Explain input grain and duplicate-time behavior; never silently merge different assets. Validate low ≤ open/close ≤ high and preserve valid record/exclusion counts. Direction needs shape/fill or text as well as color. Financial conventions must not leak into ordinary interval bands.

Gaussian mixture should explain soft component membership, with component count and covariance type as useful controls. Keep seed/iterations and regularization in existing parameter disclosures. Responsibilities are fitted model allocations, not calibrated confidence or real-world class certainty. Show component weights, convergence, selected cohort and scaling policy; provide a text/table equivalent to plots.

Challenge OHLC's specialist scope: a missingness map would serve broader BI preparation. If OHLC wins, keep one coherent series and focused role helpers rather than adding trading dashboards. Mixture sample/budget behavior must be explicit and reproducible.
