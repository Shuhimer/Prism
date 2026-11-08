# C08-D01 — interval planning and nested clustering

Source catalogs contain interval bands and flat KMeans/DBSCAN/GMM clusters, but no Gantt or agglomerative hierarchy. Recommend **Gantt + agglomerative clustering**: task duration and nested similarity are distinct from earlier time-series/statistical purposes.

Gantt needs typed start/end, task label and optional resource; preserve duplicate labels as separate intervals and reject end-before-start. Bound lanes/tasks explicitly without random hiding. Point predicates must use native task/start/end identity, selecting all exact duplicates honestly. An overlap brush cannot become only a start-time filter; either implement both interval predicates or disable it initially.

Agglomerative uses standardized complete numeric rows, explicit linkage/metric/cut count and a settings-specific bounded cohort. Ward requires Euclidean distance. Quadratic distance memory needs actual measurements and a conservative fit-row cap; auto may sample complete rows, exact must not silently do so. Report selected cohort, cluster sizes/centroids, linkage semantics and bounded hierarchy diagnostics without labeling distances as probabilities. No prediction simulation or model persistence initially. AI receives cluster aggregates, never row assignments or leaf-level linkage arrays; public diagnostics remain selected-artifact scoped.
