"""Project stored analysis results into bounded aggregate evidence for the agent."""

from fastapi import HTTPException


def project(job, args, *, safe_text):
    """Project bounded evidence from a job already authorized by the caller."""
    if job["kind"] != "analysis":
        raise ValueError("Analysis job required")
    result = {
        "id": job["id"],
        "status": job["status"],
        "error": safe_text(job.get("error")) if job.get("error") else None,
    }
    if job["status"] != "succeeded":
        result["recovery"] = (
            "For failed/cancelled jobs, correct inputs or use successful analyses and charts. Never attach this job to a dashboard until it succeeds."
        )
        return result
    source = (job.get("result") or {}).get("analysis")
    if not source:
        raise ValueError("Analysis result missing")
    result["physical_version_id"] = (source.get("provenance") or {}).get(
        "physical_version_id"
    )
    if args.column_index is not None:
        entries = source.get("column_results")
        if (
            not isinstance(entries, list)
            or not entries
            or args.column_index >= len(entries)
        ):
            raise HTTPException(
                422, "Select a column index from this authorized analysis batch."
            )
        entry = entries[args.column_index]
        from ..analytics.welch_receipts import correction

        family = correction(source.get("multiple_testing"))
        if family is None:
            family = next(
                (
                    correction(item.get("result", {}).get("multiple_testing"))
                    for item in entries
                    if correction(item.get("result", {}).get("multiple_testing"))
                    is not None
                ),
                None,
            )
        result.update(
            column_index=args.column_index,
            column=entry.get("column"),
            column_status=entry.get("status"),
            requested_family_size=len(entries),
        )
        if source.get("method") == "bootstrap_mean_ci":
            from ..analytics.bootstrap_receipts import interval_family

            receipt = interval_family(source.get("interval_family"))
            if receipt is not None:
                result["interval_family"] = receipt
        if (
            source.get("method") == "welch_anova"
            and source.get("welch_contrasts") is not None
        ):
            from ..analytics.contrast_receipts import family_receipt

            receipt = family_receipt(source["welch_contrasts"])
            if receipt is not None:
                result["welch_contrasts"] = {
                    **receipt,
                    "column_requested_comparisons": receipt.get("pairs_per_feature"),
                    "column_available_p_values": 0
                    if entry.get("status") != "succeeded"
                    else receipt.get("column_available_p_values"),
                }
        if family is not None:
            result["multiple_testing"] = family
        if entry.get("status") != "succeeded":
            return {
                **result,
                "method": source.get("method"),
                "error": safe_text(entry.get("error", "Column analysis failed."))[:500],
                "metrics": [],
                "tables": [],
                "notes": [
                    "The selected column failed; no computed result is available."
                ],
                "available_views": {"summary": True, "plot": False, "tables": []},
                "scope": "Authorized failed-column explanation; the parent job may contain other successful columns.",
            }
        from ..analytics.column_batches import select_result

        source = select_result(source, args.column_index)
    from ..analytics.diagnostic_contract import diagnostic_projection
    from ..analytics.approved_evidence import CLASSIFIERS

    if (args.class_offset or args.class_limit != 20) and (
        source.get("method") not in CLASSIFIERS or args.diagnostic_key is not None
    ):
        raise HTTPException(
            422,
            "Class-label paging requires an authorized classifier result, without a diagnostic selector.",
        )
    if (args.contrast_offset or args.contrast_limit != 20) and not isinstance(
        source.get("welch_contrasts"), dict
    ):
        raise HTTPException(
            422, "Contrast paging requires an authorized saved Welch contrast family."
        )
    if args.diagnostic_key is not None:
        projected = diagnostic_projection(source, args.diagnostic_key, for_agent=True)
        return {
            **result,
            **projected,
            "status": job["status"],
            "diagnostic_status": "available",
            "dataset_id": source.get("dataset_id"),
            "available_views": {
                "summary": True,
                "plot": bool((source["diagnostics"][args.diagnostic_key]).get("plot")),
                "tables": [
                    {"table_index": i, "title": table.get("title", "")}
                    for i, table in enumerate(
                        source["diagnostics"][args.diagnostic_key].get("tables", [])
                    )
                ],
            },
            "scope": "Only stored diagnostic aggregates; individual observations, probabilities and predictions are excluded.",
        }
    from ..analytics.scenario_receipts import is_scenario, agent_summary

    if is_scenario(source):
        return {
            **result,
            **agent_summary(source, offset=args.class_offset, limit=args.class_limit),
        }
    return _aggregate_result(source, result, args)


def _aggregate_result(source, result, args):
    from ..analytics.diagnostic_contract import available_diagnostics

    result.update(
        {
            key: source[key]
            for key in (
                "dataset_id",
                "method",
                "parameters",
                "source_rows",
                "used_rows",
                "dropped_rows",
                "sampled",
                "population_rows",
                "sample_rows",
                "provenance",
                "filters",
                "automatic_selection",
                "applied_parameters",
            )
            if key in source
        }
    )
    if source.get("column_results"):
        result["column_results"] = [
            {
                "column_index": i,
                "column": entry["column"],
                "status": entry["status"],
                "error": entry.get("error"),
                "metrics": entry.get("result", {}).get("metrics", []),
                "has_plot": bool(entry.get("result", {}).get("plot")),
            }
            for i, entry in enumerate(source["column_results"])
        ]
    result["available_views"] = {
        "summary": True,
        "plot": bool(source.get("plot")),
        "tables": [
            {"table_index": i, "title": table.get("title", "")}
            for i, table in enumerate(source.get("tables", [])[:101])
        ],
    }
    result["metrics"] = source.get("metrics", [])[:30]
    result["notes"] = source.get("notes", [])[:10]
    from ..analytics.evaluation import public_evaluation

    evaluation = public_evaluation(source.get("evaluation"))
    if evaluation is not None:
        result["evaluation"] = evaluation
    available = available_diagnostics(source)
    if available:
        result["available_diagnostics"] = available
    if source["method"] == "fisher_exact" and isinstance(source.get("inference"), dict):
        # This receipt contains bounded aggregate inference, including missing
        # component statuses that cannot be represented by numeric cards alone.
        from ..analytics.inference_receipts import public_fisher_receipt

        result["inference"] = public_fisher_receipt(source["inference"])
    if source["method"] == "gaussian_mixture":
        from ..analytics.mixture_receipts import authorized_mixture_receipt

        mixture = authorized_mixture_receipt(source.get("mixture_model"))
        if mixture is not None:
            result["mixture_model"] = mixture
    result["tables"] = []
    if source["method"] == "hdbscan":
        from ..analytics.density_receipts import (
            authorized_density_receipt,
            authorized_density_tables,
            authorized_density_profiles,
        )

        receipt = authorized_density_receipt(source.get("density_model"))
        if receipt is not None:
            result["density_model"] = receipt
        result["tables"] = authorized_density_tables(source)
        result["cluster_profiles"] = authorized_density_profiles(source)
    if source["method"] == "bootstrap_mean_ci":
        from ..analytics.bootstrap_receipts import (
            interval_receipt,
            interval_columns,
            interval_family,
            interval_table,
            interval_overview_policy,
            interval_metrics,
        )

        result["metrics"] = interval_metrics(source.get("bootstrap_interval"))
        receipt = interval_receipt(source.get("bootstrap_interval"))
        if receipt is not None:
            result["bootstrap_interval"] = receipt
        family = interval_family(source.get("interval_family"))
        if family is not None:
            result["interval_family"] = family
        if source.get("column_results"):
            result["column_results"] = interval_columns(source["column_results"])
            result["interval_reporting"] = interval_overview_policy(
                source["column_results"]
            )
            result["automatic_selection"] = {
                "strategy": "per_column",
                "effective_mode": "per_column",
            }
        table = interval_table(source)
        result["tables"] = [table] if table is not None else []
    if source["method"] == "agglomerative_clustering":
        from ..analytics.agglomerative_receipts import (
            authorized_hierarchy_receipt,
            authorized_hierarchy_tables,
            authorized_cluster_profiles,
        )

        receipt = authorized_hierarchy_receipt(source.get("agglomerative_model"))
        if receipt is not None:
            result["agglomerative_model"] = receipt
        result["tables"], result["hierarchy_summary"] = authorized_hierarchy_tables(
            source
        )
        result["cluster_profiles"] = authorized_cluster_profiles(source)
    if source["method"] == "seasonal_decompose":
        from ..analytics.seasonal_receipts import (
            public_decomposition_receipt,
            authorized_phase_tables,
        )

        receipt = public_decomposition_receipt(source.get("decomposition"))
        if receipt is not None:
            result["decomposition"] = receipt
        result["tables"], result["phase_summary"] = authorized_phase_tables(source)
    if source["method"] == "welch_anova":
        from ..analytics.welch_receipts import (
            welch_receipt,
            welch_columns,
            welch_combined_table,
            welch_detail_tables,
            correction,
        )

        batch = bool(source.get("column_results"))
        if batch:
            result["column_results"] = welch_columns(source["column_results"])
            combined = welch_combined_table(source, compact=True)
            result["tables"] = [combined] if combined is not None else []
            result["group_details"] = {
                "omitted": True,
                "reason": "Use column_index for full authorized group aggregates.",
                "requested_columns": len(source["column_results"]),
                "detail_group_limit": 20,
            }
            # All per-column counts are preserved below; duplicating the full
            # selection list would exceed the existing tool budget at 30×20.
            result["automatic_selection"] = {
                "strategy": "per_column",
                "effective_mode": "per_column",
            }
        else:
            receipt = welch_receipt(source.get("welch_test"), full=True)
            if receipt is not None:
                result["welch_test"] = receipt
            result["tables"] = welch_detail_tables(source.get("welch_test"))
        family = correction(source.get("multiple_testing"))
        if family is not None:
            result["multiple_testing"] = family
    if source["method"] == "ks_2samp":
        from ..analytics.ks_receipts import (
            public_ks_receipt,
            public_ks_columns,
            public_ks_combined_table,
            public_ks_selection,
        )

        receipt = public_ks_receipt(source.get("ks_test"))
        if receipt is not None:
            result["ks_test"] = receipt
        if source.get("column_results"):
            result["column_results"] = public_ks_columns(source["column_results"])
        selection = public_ks_selection(source.get("automatic_selection"))
        if selection is not None:
            result["automatic_selection"] = selection
        combined = public_ks_combined_table(source.get("tables", []))
        if combined is not None:
            result["tables"] = [combined]
    # These methods' tables contain aggregate statistics/coefficient summaries.
    # Other methods may include individual observations, ECDF/QQ or predictions.
    if source["method"] in {
        "descriptive",
        "correlation",
        "ttest",
        "anova",
        "regression",
        "chi_square",
        "mcnemar",
        "fisher_exact",
    }:
        tables = source.get("tables", [])
        # The first chi-square table repeats metrics. Prefer the observed and
        # expected cell counts so sparse-table interpretation has both inputs.
        aggregate_titles = {
            "chi_square": {"Observed counts", "Expected counts"},
            "mcnemar": {"Metrics", "Transition counts"},
            "fisher_exact": {"Metrics", "Observed counts"},
        }
        allowed_titles = aggregate_titles.get(source["method"])
        indices = [
            index
            for index, table in enumerate(tables)
            if allowed_titles is None or table.get("title") in allowed_titles
        ]
        receipts = []
        for index in indices[:2]:
            table = tables[index]
            columns = table.get("columns", [])[:20]
            rows = table.get("rows", [])
            result["tables"].append(
                {
                    "title": table.get("title", ""),
                    "columns": columns,
                    "rows": [
                        {key: row.get(key) for key in columns} for row in rows[:40]
                    ],
                }
            )
            receipts.append(
                {
                    "source_index": index,
                    "title": table.get("title", ""),
                    "source_rows": len(rows),
                    "returned_rows": min(40, len(rows)),
                    "rows_truncated": len(rows) > 40,
                    "columns_truncated": len(table.get("columns", [])) > 20,
                }
            )
        result["table_summary"] = {
            "source_tables": len(tables),
            "returned_tables": len(result["tables"]),
            "omitted_tables": len(tables) - len(result["tables"]),
            "table_limit": 2,
            "row_limit": 40,
            "column_limit": 20,
            "tables": receipts,
        }
    if source["method"] == "ruptures":
        # Segment summaries are aggregates. Boundary keys may identify observations.
        result["segmentation"] = source.get("segmentation", {})
        result["analysis_window"] = {
            k: v
            for k, v in source.get("analysis_window", {}).items()
            if k not in {"first_order_key", "last_order_key"}
        }
        for table in source.get("tables", []):
            if table.get("title") == "Segment summaries":
                result["tables"].append({**table, "rows": table.get("rows", [])[:40]})
    from ..analytics.approved_evidence import (
        CLASSIFIERS,
        REGRESSORS,
        ARTIFACT_TABLES,
        existing_tables,
        mean_receipt,
        hotelling_receipt,
        inference_columns,
        mean_tables,
        confusion_receipt,
        method_receipts,
        bound_method_tables,
    )

    if source["method"] in CLASSIFIERS | REGRESSORS | {"pca"} | set(ARTIFACT_TABLES):
        result["tables"], result["table_summary"] = existing_tables(source)
    from ..analytics.additional.catalog import INDEPENDENT as ADDITIONAL_INDEPENDENT

    if source["method"] in ADDITIONAL_INDEPENDENT and source.get("column_results"):
        from ..analytics.additional.evidence import columns as additional_columns

        result["column_results"] = additional_columns(source)
    result.update(method_receipts(source))
    if source.get("method") in {"ecdf", "qq"}:
        from ..analytics.approved_evidence import distribution_scope_table

        if result.get("distribution_diagnostic") is not None:
            result["tables"] = [
                distribution_scope_table(result["distribution_diagnostic"])
            ]
        for item, entry in zip(
            result.get("column_results", []), source.get("column_results", [])
        ):
            item.update(method_receipts(entry.get("result") or {}))
    confusion = confusion_receipt(source)
    if confusion is not None:
        result["confusion_matrix"] = confusion
    if source["method"] in CLASSIFIERS | REGRESSORS | {
        "pca",
        "ttest",
        "onesample_t",
        "paired_t",
        "hotelling",
    }:
        from ..analytics.diagnostic_contract import safe_metrics

        result["metrics"] = safe_metrics(source.get("metrics"))
    mean = mean_receipt(source.get("mean_inference"))
    if mean is not None:
        result["mean_inference"] = mean
        result["tables"] = mean_tables(source, mean)
    if source["method"] in {"ttest", "onesample_t", "paired_t"} and source.get(
        "column_results"
    ):
        result["column_results"] = inference_columns(source["column_results"])
        result["automatic_selection"] = {
            "strategy": "per_column",
            "effective_mode": "per_column",
        }
        result["tables"] = []
        result["table_summary"] = {
            "source_tables": len(source.get("tables", [])),
            "returned_tables": 0,
            "reason": "All per-column interval/effect/status evidence is retained in column_results; use column_index for full selected tables.",
        }
    hotelling = hotelling_receipt(source.get("hotelling"), include_features=True)
    if hotelling is not None:
        result["hotelling"] = hotelling
        result["tables"] = [
            {
                "title": "Hotelling reference and differences",
                "columns": list(hotelling["features"][0])
                if hotelling.get("features")
                else [],
                "rows": hotelling.get("features", []),
            }
        ]
    result["scope"] = (
        "Only computed aggregate summaries; plots and individual observations are excluded. Tables and notes may be truncated."
    )
    result = bound_method_tables(result)
    if source.get("welch_contrasts") is not None:
        from ..analytics.contrast_receipts import attach_agent

        result = attach_agent(
            result, source, offset=args.contrast_offset, limit=args.contrast_limit
        )
    if source.get("method") in CLASSIFIERS:
        from ..analytics.approved_evidence import class_label_page

        result = class_label_page(
            result, source, offset=args.class_offset, limit=args.class_limit
        )
    return result
