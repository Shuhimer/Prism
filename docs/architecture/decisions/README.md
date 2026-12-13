# Architecture and product decisions

English · [한국어](README.ko.md)

These decisions describe the current implementation and its intended boundaries. Earlier reviews and discussions are available in Git history before the documentation cleanup. The decisions do not commit the project to future delivery dates.

## 1. Server-side data processing and separate execution roles

Prism uses Parquet and Polars lazy or streaming execution by default. DuckDB assists operations that need to spill to disk. Browsers receive bounded queries, aggregates, or samples. The API, Celery workers, and dispatcher run separately. PostgreSQL job state, leases and fencing, and immutable S3 files support retries and multiple API instances. Adding pods increases concurrent job capacity. A single query does not automatically run across pods. [Cluster architecture](../cluster.md)

## 2. Input versions and explicit reruns

Online SQL datasets refresh a snapshot under the same dataset ID and retain the previous version if the refresh fails. Derived preparation results indicate direct-parent version changes. Users run the recipe to generate new output. Prism does not automatically rebuild all descendants or guarantee a common point in time across databases. Users declare semantic metadata. Input tokens identify inputs but cannot certify source freshness. [Result contracts](../../product/result-contracts.md)

## 3. Interpreting and reusing analysis

Live queries, saved analyses, and saved AI explanations distinguish inputs, filters, and execution times. Statistical comparisons include effects, uncertainty, and the rows included or excluded. Regression comparisons use common complete cases, the same holdout, training-only scaling, and a baseline model. They assume independent observations. Prism accepts verifiable model artifacts created by the service and disallows arbitrary pickle uploads.

## 4. Reports and sharing

Send charts and analyses to the dashboard as unplaced widgets, arrange them on the canvas, then present or schedule the report. The report view fits the available width by default and supports manual adjustment. Cross-filters reach charts and tables using the same dataset or a propagation path in a saved relationship model. External sharing uses authenticated recipient grants and a projection of public fields. It grants no access to the underlying dataset or personal model.

## 5. Optional AI assistance

Internal operations use text models and structured tools. Image attachments require a compatible model. Users apply proposed changes and explicitly generate and save AI widget explanations. Reopening a widget or changing its filters displays mismatched conditions without automatically invoking the model. Prism records workspace call limits and provider usage. Call limits count requests rather than currency. [AI operations](../../operations/ai-agent.md)

## 6. Verification built into the feature contract

Checks cover dependency locks, clean installs, both engines, multiple API and worker instances, permissions, retention, browsers, container images, and Helm. Users can revisit job inputs and results and inspect performance by stage. These checks establish neither a universal 100-million-row SLA nor live account coverage for every external provider. [Validation scope](https://github.com/Shuhimer/Prism/blob/master/docs/validation/README.md)

## Candidates for further review

The minimum implementation contracts for F00/F01/F02/F04/F06–F13 remain in [Result contracts](../../product/result-contracts.md). Candidates include personal saved views (F03), data-dependent delivery holds and previous-version policies (F05), and incremental refresh, DirectQuery, and CDC (F14). Organization-wide per-dataset ACLs, RLS, and CLS, automatic preparation-leakage checks, and automatic retraining and publication are outside the scope of these decisions. Before adoption, establish user demand, source load, consistency, cancellation, authorization, and recovery requirements.
