# C08-D04 — actual peer contracts and precision/sampling edge cases

Read all four D03 files. Accept x=start/y=end/group=task/resource and native VARCHAR membership, with no overlap brush. Milestones depend on native equality, not collapsed float width. Shared permissions must include IN for both typed endpoints; source replay must distinguish adjacent nanoseconds and select all exact duplicate tuples.

The 500 versus 2,000 interval cap needs a measured payload/renderer decision. Prefer bounded full 2,000 only if viewport scrolling retains every record and metadata states source/valid/displayed counts; otherwise use the measured lower cap explicitly. Neither option justifies hidden latest sampling.

Agglomerative's sampling seed must match its controls: inference assigns h.seed to cohort sampling, while shared adaptive code historically fixes seed42. Either implement the method-specific requested seed or hide the ineffective control; never attach a fake estimator random_state. Full-cohort linkage may remain input-order/tie dependent despite being deterministic.

Keep fixed standard scaling explicit; reject Ward/non-Euclidean and cosine centered-zero vectors before fit. Test one-feature/one-cluster and zero-distance Euclidean baselines separately from cosine failures. Public diagnostics omit model arrays and hidden-feature centroids; authorized aggregate tables cannot become a leaf/assignment escape hatch. Actual 3-catalog wire tests remain mandatory as contracts grow.

Actual coordinator/compute resolution: agglomerative alone applies h.seed to cohort sampling through an explicit Selection.sampling_seed override, default42; other methods retain their existing seed behavior. Same-seed repeatability, changed-seed cohort evidence and the returned seed must be tested. Deterministic linkage receives no random_state parameter.
