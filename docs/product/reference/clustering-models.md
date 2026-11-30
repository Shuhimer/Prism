# Cluster numeric data

English · [한국어](clustering-models.ko.md)

[User guide](../user-guide.md) · [Chart and analysis methods](../chart-analysis-expansion.md)

For numeric observations without a target, choose between probabilistic components, hierarchical merging or density and noise.

## Gaussian mixture

Select 1–10 numeric features and 1–8 components; a single feature and component are supported. Choose diagonal, spherical, full or tied covariance. Configure covariance regularization, initializations, maximum iterations, tolerance and seed. Review convergence, component weights/means/covariances and membership entropy. Warnings flag constants and nonconvergence.

Fit and plot use the same standardized valid cohort and a limited projection (a strip for one dimension). Means and covariances in the table use original units; inspect the status for unrepresentable numbers. Membership is model-based and component numbers are arbitrary identifiers.

Auto uses a uniform sample of up to 10,000 valid rows, further bounded by the workload of covariance, features, components, starts and iterations. The UI shows the permissible N in advance. Full (strict) blocks over-budget runs. Compare AIC/BIC only for identical features, standardization and cohort. Save component summaries, tables and plots to a dashboard.

## Agglomerative clustering

Choose 1–20 numeric features and 1–20 clusters. At least two complete observations and at least as many as requested clusters are required. Ward linkage requires Euclidean distance. Complete, average and single linkage also support Manhattan and cosine. Features are compared in a fixed standardized space. Check warnings for constants, tied distances and centered zero vectors with cosine distance.

Auto selects up to 2,000 complete observations uniformly and limits distance-matrix size because cost grows quadratically with rows and with feature count. Strict mode checks the budget before execution. Inspect cluster sizes, summaries and the limited projection. A 2D projection need not represent all dimensions. Interpret sample cluster shares within the fitted cohort. To reproduce a sample, retain source version, row order, backend and seed. Results can be sent to a dashboard.

## HDBSCAN density clustering

HDBSCAN uses fixed standardization, Euclidean distance and scikit-learn's brute-force algorithm. Choose 1–20 numeric features, minimum cluster size and minimum samples. A minimum samples setting of zero uses minimum cluster size. Neighbors include the observation itself. Settings larger than the cohort are flagged in advance.

Select EOM or leaf, whether to allow a single cluster, and selection epsilon in standardized distance units. Leaf requires epsilon zero. Use EOM for positive epsilon. Examine cluster count, noise count and fraction, and the standardized projection. All-noise is a valid outcome. Membership strength is not a calibrated prediction probability.

Auto samples up to 2,000 complete rows uniformly. Squared observations × feature count is capped at 100 million and estimated distance-matrix storage at 64 MiB. Strict mode checks those budgets before starting. Sampling can change densities, assignments and proportions. Limited summaries distinguish omitted clusters and rows from noise; the plot retains all fitted observations. Save summaries, tables and projections to a dashboard.

[GaussianMixture](https://scikit-learn.org/stable/modules/generated/sklearn.mixture.GaussianMixture.html) · [AgglomerativeClustering](https://scikit-learn.org/stable/modules/generated/sklearn.cluster.AgglomerativeClustering.html) · [Linkage methods](https://docs.scipy.org/doc/scipy/reference/generated/scipy.cluster.hierarchy.linkage.html) · [HDBSCAN](https://scikit-learn.org/stable/modules/generated/sklearn.cluster.HDBSCAN.html)
