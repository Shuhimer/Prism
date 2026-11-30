# Navigate the workspace

English · [한국어](navigation.ko.md)

[Home](workspaces.md) is the starting point for choosing a workspace or viewing a dashboard. In the editing workspace, the primary menus follow common tasks. You can switch between them in any order.

| Area | Use it to |
| --- | --- |
| Data | Register, delete, correct source types and inspect lineage in **Data management**. Review rows and distributions in **Data exploration**. Build transformations, joins and pivots in **Data preparation**. Map cross-dataset filter keys in **Data relationship model**. |
| Visualization | Choose charts, map axes, configure aggregates and send results to a dashboard in **Chart builder**. |
| Analysis | Choose a method in one of twelve subject areas. Reopen saved runs in **Analysis history and comparison**. |
| Reporting | Arrange and edit widgets, view reports, share dashboards and schedule deliveries in **Dashboard builder**. |
| Settings | Edit personal preferences and use administration features available to your role. |

Menu navigation moves focus to the new page and starts at the top, including actions such as **Use in preparation**. When the agent changes the screen it keeps focus in chat. Hover, focus or tap **?** for contextual help. Close it with Escape or an outside click. Derived datasets show whether versions are pinned. Expand the list for individual input versions.

## Jump to a named item

Open the workspace search in the top bar with **Ctrl+K** on Linux or Windows, or **⌘K** on Mac. Search for a screen, analysis area, dataset or dashboard in the current workspace. Choosing a dataset opens its exploration view. Choosing a dashboard opens that board. Use arrow keys and Enter to open a result, or Escape to close.

## Menu placement and library

Under **Settings → Display and analysis → Menu position**, choose top (default) or left navigation. Your choice is saved as a personal preference.

- With top navigation, menus appear beside the logo. The logo goes Home and settings opens at the upper right.
- Left navigation displays group names. Hover or click a group to open its submenu. The current area and screen are bold.
- In the top menu, use ←/→ between groups and ↓ to open. In the left menu use ↑/↓ between groups and → to open. Inside either submenu, use ↑/↓ and Enter, or Escape to return. Tap to open on touchscreens.
- Library visibility is independent of menu position. Hide the dataset/dashboard list and reopen it using the handle at the left edge. Screen-level selectors remain usable while the list is hidden.

## Settings and browser history

Settings takes over the screen and names the current workspace. Closing it returns to the previous work context, including the selected dataset and board. The URL's `settings` parameter identifies the page. For example, `/?view=work&workspace=analytics-team&settings=preferences` opens display and analysis preferences. Other IDs include `profile`, `models`, `accounts` and `language`. Links to unavailable management items fall back to personal settings. Back and Forward navigate into and out of settings. Changing tabs or leaving a dirty form prompts for confirmation.

Search for a setting by purpose, such as default theme, or by integration, such as JDBC. Available results depend on your role.

## Work library and source data

Register sources in **Data management**. Search and sort by name on the **Datasets** and **Dashboards** library tabs. Each tab remembers its search. Right-click an item or focus it and press **Shift+F10** to open available actions, including deletion where permitted. Existing confirmation and authorization apply. The relationship model maps filter propagation between datasets. Use preparation when you want to physically combine the data.

## Analysis menu

| Area | Examples |
| --- | --- |
| Descriptive statistics and distributions | Summary statistics, normal Q–Q, ECDF, normal/gamma/Weibull fits |
| Exploratory analysis and correlation | Pearson, Spearman, Kendall tau-b, variance inflation factors |
| Statistical inference and tests | t-tests, ANOVA, nonparametric and categorical tests, normality, mean confidence intervals |
| Regression | Linear, polynomial, Poisson, GAM splines, regularized, trees, neighbors, Bayesian Ridge, mixed effects, boosting, model comparison |
| Classification | Logistic, random forest, gradient boosting, decision trees, SVM, k-nearest neighbors, Gaussian naive Bayes, XGBoost, LightGBM, CatBoost |
| Clustering | K-means, mini-batch K-means, hierarchical, DBSCAN, spectral, BIRCH, Gaussian mixture, HDBSCAN |
| Time series | Autoregression, ARIMA/SARIMA, Holt–Winters, ETS, GARCH, Prophet, seasonal decomposition |
| Anomaly and change detection | Isolation Forest, LOF, one-class SVM, robust Z-scores, IQR fences, HBOS, ruptures, CUSUM, Pettitt |
| Associations and patterns | Apriori, FP-Growth, Eclat |
| Dimensionality reduction and features | PCA, Kernel PCA, FastICA, NMF, Truncated SVD, t-SNE, UMAP, mutual information |
| Optimization and decisions | Linear and mixed-integer linear programming |
| Survival | Kaplan–Meier and Cox |
| Analysis history and comparison | Restore, compare, simulate or send saved runs to dashboards |

Each of the 102 executable methods has one primary area. Within an area familiar methods appear first by editorial order. The API and agent also expose cross-cutting methodological tags. Causal/experimental inference, deep learning/unstructured data and generative AI analyses do not appear as runnable methods. [Methodology catalog](analysis-methodology.md)

## Keep your place

The breadcrumb identifies the area and screen. The context bar shows the current dataset and shortcuts to exploration, preparation, analysis, charts and dashboards. Reports and print views omit working controls.

Returning to analysis for the same dataset within a session preserves your current settings and result. Refreshing the browser or changing dataset may clear drafts. Use history to restore a saved run. Changing analysis area switches the method selection to that area. Reopening history takes you to the original method's area, where you can compare, simulate when supported or send the result to a dashboard. Dashboard filters belong to the dashboard and do not silently constrain unrelated analysis or preparation.

## Agent navigation

The agent uses the same server taxonomy through `analysis_catalog`. Screen context includes the current area ID and menu path and excludes raw rows, arbitrary DOM and credentials. Browse the roughly 10 KB summary first. Pass up to eight method IDs in `methods` for role, setting and scope details. Tool responses have a 64 KB budget. `run_analysis` takes the executable method ID. `describe_screen` supplies context, and `supported_features` exposes the same catalog and supported scope. Select **Open analysis** on a result card to inspect the run. Permissions, filter checks and proposal application still apply.

## Layout and scrolling

Exploration prioritizes the table, analysis the inputs and results, chart building the preview and settings, and dashboard editing the canvas. Hyperparameters are in advanced settings. Sharing and scheduling are in the dashboard and settings. Analysis results are stored snapshots. Filtering a dashboard does not retrain a model. [Analysis guide](analytics.md)

On desktop the library and main content scroll independently. On narrow screens use chart builder shortcuts for **Chart type**, **Preview** and **Chart settings**. The agent panel keeps its close and input controls within the viewport. [Relationship modeling](dataset-relationships.md)
