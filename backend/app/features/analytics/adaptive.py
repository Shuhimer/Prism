"""Model-aware bounded inputs shared by SQL execution, frame execution and preflight."""

from dataclasses import dataclass
from fastapi import HTTPException
from .scope import policy
from .aggregate_handlers import AGGREGATE_METHODS,SAMPLED_AGGREGATE_METHODS

ORDERED = {"autoregression", "cusum", "pettitt"}
CLASSIFIERS = {
    "logistic_classification",
    "random_forest_classification",
    "gradient_boosting_classification",
}
GROUPED = {"ks_2samp", "ttest", "anova", "mannwhitney", "kruskal", "levene"}
from .additional.catalog import CLASSIFIERS as EXTRA_CLASSIFIERS
CLASSIFIERS |= EXTRA_CLASSIFIERS
GROUPED |= {'bartlett'}
SURVIVAL = {"kaplan_meier", "cox_ph"}
REGRESSIONS = {
    "regression",
    "regression_compare",
    "ridge",
    "lasso",
    "elasticnet",
    "huber",
    "quantile_regression",
    "random_forest_regression",
    "gradient_boosting_regression",
    "svr",
    "pls_regression",
}
NOTES = {
    "pairwise_uniform": "Observation rows with at least two finite measures were sampled together. Correlations use pairwise-valid observations; counts differ between pairs and describe the selected sample.",
    "pairwise_all": "All rows supporting at least one finite variable pair were analyzed. Correlations use pairwise-valid observations; missingness and observation counts differ between pairs.",
    "uniform": "A reproducible random sample of complete observation rows was analyzed. Results describe the sample, not exact whole-population statistics.",
    "subject_uniform": "Complete subject rows were sampled uniformly, retaining duration and censoring together. Results describe the sampled cohort; independence and censoring assumptions still require review.",
    "stratified": "Complete observation rows were sampled within groups/classes. Small strata are retained where feasible; class proportions can differ, so aggregate scores describe this sample.",
    "latest": "The latest contiguous ordered rows were analyzed. Earlier observations are excluded; positions and forecasts refer to this window.",
    "valid_only": "All complete observations were analyzed; missing/nonfinite observations were excluded on the server before bounded loading.",
    "full": "Automatic limit handling: all observations are within scope; whole-data aggregation or batch processing is used where supported.",
}


@dataclass
class Selection:
    strategy: str
    population: int
    eligible: int
    selected: int
    limit: int | None
    groups: list[dict] | None = None
    measurement_dtype: str | None = None
    sampling_seed: int = 42

    def receipt(self):
        receipt = {
            "strategy": self.strategy,
            "population_rows": self.population,
            "eligible_rows": self.eligible,
            "selected_rows": self.selected,
            "limit": self.limit,
            "excluded_invalid_rows": self.population - self.eligible,
            "unselected_eligible_rows": max(0, self.eligible - self.selected),
            "effective_mode": (
                "sample"
                if self.strategy
                in {"uniform", "stratified", "subject_uniform", "pairwise_uniform"}
                else "latest" if self.strategy == "latest" else "exact"
            ),
            "seed": (
                self.sampling_seed
                if self.strategy
                in {"uniform", "stratified", "subject_uniform", "pairwise_uniform"}
                else None
            ),
        }

        if self.groups is not None:receipt['groups']=self.groups
        if self.measurement_dtype is not None:receipt['measurement_dtype']=self.measurement_dtype
        return receipt


def columns_for(request):
    from .additional.catalog import METHODS
    if request.method in METHODS:
        from .additional.contracts import roles
        return roles(request)
    names = (
        [request.target] if request.method == "kaplan_meier" else list(request.features)
    )
    if request.method in REGRESSIONS | CLASSIFIERS | SURVIVAL:
        names.append(request.target)
    if request.method in GROUPED:
        names.append(request.group)
    if request.method in SURVIVAL:
        names.append(request.event_column)
    if request.method in ORDERED:
        names.extend(request.order_keys)
    return list(dict.fromkeys(n for n in names if n))


def budget(request):
    scope = policy(request)
    if request.method in SAMPLED_AGGREGATE_METHODS:
        return min(request.sample_size,scope['sample_limit'])
    cap = min(scope["source_limit"] or 100000, scope["valid_limit"] or 100000)
    if request.tuning.enabled:
        cap = min(cap, scope["tuning_limit"] or 20000)
    return cap


def full(request):
    return policy(request)["streamed"] and not request.tuning.enabled


def guard(request, total):
    from .additional.catalog import get_spec
    spec=get_spec(request.method)
    if spec and spec['family'] in {'forecast','optimization'}:
        raise HTTPException(422,'This method uses its dedicated contiguous-series/all-constraint loader; random row adaptation is not supported.')

    if request.method=='welch_anova':
        from .welch_anova_policy import validate_settings
        validate_settings(request,request.features)
    if request.method=='ks_2samp':
        from .ks_two_sample_scope import validate_settings
        validate_settings(request,request.features)
    if request.method=='hdbscan':
        from .density_hierarchy_policy import validate
        validate(request,request.features)
    if request.method=='bootstrap_mean_ci':
        from .bootstrap_policy import validate
        validate(request,request.features)
    if request.method=='agglomerative_clustering':
        from .agglomerative_policy import validate
        validate(request,request.features)
    if request.method=='gaussian_mixture':
        from .gaussian_mixture_policy import validate
        validate(request,request.features)
    if request.method in AGGREGATE_METHODS:
        modes={'auto','exact','sample'} if request.method in SAMPLED_AGGREGATE_METHODS else {'auto','exact'}
        if request.execution_mode not in modes or request.tuning.enabled or request.persist_model:
            raise HTTPException(422,'Choose a supported categorical-test execution mode without tuning or model storage.')
        if request.execution_mode=='sample' and request.sample_size>policy(request)['sample_limit']:
            raise HTTPException(422,'Fisher explicit samples support at most 8,000 complete pairs.')
    if request.persist_model and request.method == "dbscan" and total > 10000:
        raise HTTPException(
            422,
            "DBSCAN full-row model storage needs at most 10,000 source rows. Disable model storage to analyze an automatic sample.",
        )
    if request.execution_mode == "sample" and request.method in ORDERED | {"ruptures"}:
        raise HTTPException(
            422,
            "Ordered analyses require a contiguous latest window, not random sampling.",
        )
    if request.execution_mode == "latest" and request.method not in ORDERED:
        raise HTTPException(
            422,
            "Latest-row execution is available only for ordered time-series methods.",
        )


def needed(request, total, eligible, distinct=None):
    cap = budget(request)
    return (
        total > 100000
        or eligible > cap
        or request.method == "ecdf"
        and (distinct or 0) > 5000
    )


def quotas(counts, limit, minimum=5):
    """Proportional largest-remainder allocation with a small conditional-stratum floor."""
    if len(counts) > 20:
        raise HTTPException(422, "This analysis supports at most 20 groups/classes.")
    floor = [min(n, minimum) for n in counts]
    if sum(floor) > limit:
        raise HTTPException(
            422,
            "The sample budget cannot retain every group. Increase rows or prepare a defined cohort.",
        )
    remaining = limit - sum(floor)
    capacity = [n - q for n, q in zip(counts, floor)]
    total = sum(capacity)
    if not total:
        return floor
    ideal = [remaining * n / total for n in capacity]
    extra = [min(n, int(v)) for n, v in zip(capacity, ideal)]
    for i in sorted(range(len(counts)), key=lambda i: (-(ideal[i] - extra[i]), i)):
        if sum(extra) >= remaining:
            break
        if extra[i] < capacity[i]:
            extra[i] += 1
    return [a + b for a, b in zip(floor, extra)]


def prepare_sql(connection, source, request, profile, reader=None):
    from ... import engine as e

    reader = reader or e.rows
    total = profile["rows"]
    guard(request, total)
    if full(request) and request.execution_mode != "sample":
        return source, Selection("full", total, total, total, None)
    columns = {c["name"]: c for c in profile["columns"]}
    names = columns_for(request)
    if not names or any(n not in columns for n in names):
        raise HTTPException(
            422,
            "Choose valid features and required target/group/order/event columns before selecting observations.",
        )
    cap = budget(request)
    if request.method in ORDERED:
        from .change_points import ordered_source

        if request.execution_mode == "latest" or total > cap:
            limit = min(cap, request.sample_size, total)
            selected = ordered_source(
                connection, source, request, columns, reader, limit=limit
            )
            return selected, Selection("latest", total, total, limit, cap)
        return source, Selection("full", total, total, total, cap)
    if request.method == "descriptive":
        conditions = "TRUE"
    elif request.method == "correlation":
        conditions = (
            " + ".join(
                f"CASE WHEN {e.finite(n)} IS NOT NULL THEN 1 ELSE 0 END"
                for n in request.features
            )
            + " >= 2"
        )
    else:
        conditions = " AND ".join(
            f'{e.finite(n) if columns[n]["numeric"] else e.ident(n)} IS NOT NULL'
            for n in names
        )
    complete = f"SELECT * FROM ({source}) AS candidates WHERE {conditions}"
    expression = (
        f"count(DISTINCT {e.ident(request.features[0])}) AS distinct_n"
        if request.method == "ecdf"
        else "0 AS distinct_n"
    )
    stats = reader(
        connection,
        f"SELECT count(*) AS n,{expression} FROM ({complete}) AS complete_rows",
    )[0]
    eligible = stats["n"]
    from .additional.catalog import METHODS as EXTRA_METHODS
    if request.method in EXTRA_METHODS:
        if request.execution_mode=='exact' and eligible>cap:
            raise HTTPException(422,f'Exact fitting supports at most {cap:,} complete observations; choose auto/sample.')
        if request.execution_mode!='sample' and eligible<=cap:
            return complete,Selection('valid_only',total,eligible,eligible,cap)
    if request.method=='ks_2samp':
        from .ks_two_sample_scope import groups_sql,public_groups
        ks_groups=groups_sql(connection,source,request,columns)
        dtype=columns[request.features[0]]['dtype']
        if request.execution_mode=='exact' and eligible>cap:
            raise HTTPException(422,f'KS exact execution supports at most {cap:,} complete rows; use auto/sample.')
        if request.execution_mode!='sample' and eligible<=cap:
            return complete,Selection('valid_only',total,eligible,eligible,cap,public_groups(ks_groups),dtype)
    if request.method=='bootstrap_mean_ci':
        if request.execution_mode=='exact' and eligible>cap:
            raise HTTPException(422,f'Bootstrap exact execution has {eligible:,} finite observations but this requested-family/resample budget supports {cap:,}; choose auto/sample or reduce resamples/features.')
        if request.execution_mode!='sample' and eligible<=cap:
            return complete,Selection('valid_only',total,eligible,eligible,cap)
    if request.method=='hdbscan':
        if request.execution_mode=='exact' and eligible>cap:
            raise HTTPException(422,f'HDBSCAN exact execution has {eligible:,} complete rows but the quadratic budget supports {cap:,}; choose auto/sample or filter the source.')
        if request.execution_mode!='sample' and eligible<=cap:
            return complete,Selection('valid_only',total,eligible,eligible,cap)
    if request.method=='agglomerative_clustering':
        if request.execution_mode=='exact' and eligible>cap:
            raise HTTPException(422,f'Agglomerative exact execution has {eligible:,} complete rows but the quadratic budget supports {cap:,}; choose auto/sample or filter the source.')
        if request.execution_mode!='sample' and eligible<=cap:
            return complete,Selection('valid_only',total,eligible,eligible,cap)
    if request.method=='gaussian_mixture':
        if request.execution_mode=='exact' and eligible>cap:
            raise HTTPException(422,f'Gaussian mixture exact execution has {eligible:,} complete rows but these settings support {cap:,}; use auto/sample or reduce model complexity.')
        if request.execution_mode!='sample' and eligible<=cap:
            return complete,Selection('valid_only',total,eligible,eligible,cap)
    if request.execution_mode != "sample" and not needed(
        request, total, eligible, stats["distinct_n"]
    ):
        return source, Selection("full", total, eligible, total, cap)
    if (
        request.execution_mode != "sample"
        and eligible <= cap
        and not (request.method == "ecdf" and stats["distinct_n"] > 5000)
    ):
        return complete, Selection(
            "pairwise_all" if request.method == "correlation" else "valid_only",
            total,
            eligible,
            eligible,
            cap,
        )
    if request.observation_unit in {"time", "grouped"}:
        raise HTTPException(
            422,
            "Automatic random sampling cannot preserve declared temporal/group dependence. Prepare independent observation units or use an ordered analysis; do not relabel dependent data.",
        )
    limit = min(request.sample_size, policy(request)["sample_limit"], cap, eligible)
    connection.execute("SET threads=1")
    if not eligible:
        return complete, Selection("uniform", total, 0, 0, cap)
    key = (
        request.group
        if request.method in GROUPED
        else request.target if request.method in CLASSIFIERS else ""
    )
    if request.method=='ks_2samp':
        sizes=quotas([g['eligible_rows'] for g in ks_groups],limit,minimum=1)
        parts=[f'(SELECT * FROM (SELECT * FROM ({complete}) AS valid_stratum WHERE {e.category(key)}={e.literal(g["raw_label"])}) AS stratum USING SAMPLE reservoir({n} ROWS) REPEATABLE(42))' for g,n in zip(ks_groups,sizes) if n]
        return ' UNION ALL '.join(parts),Selection('stratified',total,eligible,sum(sizes),cap,public_groups(ks_groups,sizes),dtype)
    if key:
        groups = reader(
            connection,
            f"SELECT {e.ident(key)} AS label,count(*) AS n FROM ({complete}) AS strata GROUP BY {e.ident(key)} ORDER BY {e.ident(key)} LIMIT 21",
        )
        sizes = quotas([g["n"] for g in groups], limit)
        parts = [
            f'(SELECT * FROM (SELECT * FROM ({complete}) AS valid_stratum WHERE {e.ident(key)}={e.literal(g["label"])}) AS stratum USING SAMPLE reservoir({n} ROWS) REPEATABLE(42))'
            for g, n in zip(groups, sizes)
            if n
        ]
        return " UNION ALL ".join(parts), Selection(
            "stratified", total, eligible, sum(sizes), cap
        )
    sample_seed=request.hyperparameters.seed if request.method in {'agglomerative_clustering','hdbscan'} or request.method in EXTRA_METHODS else 42
    return (
        f"SELECT * FROM ({complete}) AS complete_rows USING SAMPLE reservoir({limit} ROWS) REPEATABLE({sample_seed})",
        Selection(
            (
                "subject_uniform"
                if request.method in SURVIVAL
                else (
                    "pairwise_uniform" if request.method == "correlation" else "uniform"
                )
            ),
            total,
            eligible,
            limit,
            cap,
            sampling_seed=sample_seed,
        ),
    )


def prepare_frame(frame, request):
    import numpy as np
    import pandas as pd

    total = len(frame)
    guard(request, total)
    if full(request) and request.execution_mode != "sample":
        return frame, Selection("full", total, total, total, None)
    names = columns_for(request)
    if not names or any(n not in frame for n in names):
        raise HTTPException(
            422,
            "Choose valid features and required target/group/order/event columns before selecting observations.",
        )
    cap = budget(request)
    if request.method in ORDERED:
        if request.execution_mode == "latest" or total > cap:
            orders = request.order_keys
            if (
                not orders
                or len(set(orders)) != len(orders)
                or any(n in request.features for n in orders)
            ):
                raise HTTPException(
                    422,
                    "Select distinct order columns separate from measured features.",
                )
            keys = frame[orders]
            if keys.isna().any().any() or keys.duplicated().any():
                raise HTTPException(422, "Order values must be unique and nonmissing.")
            for n in orders:
                if (
                    pd.api.types.is_numeric_dtype(keys[n])
                    and not np.isfinite(keys[n]).all()
                ):
                    raise HTTPException(422, "Order values must be finite.")
            selected = frame.sort_values(orders, kind="stable").tail(
                min(cap, request.sample_size)
            )
            return selected, Selection("latest", total, total, len(selected), cap)
        return frame, Selection("full", total, total, total, cap)
    if request.method=='ks_2samp':
        from .ks_two_sample_scope import groups_frame,public_groups
        ks_groups,ks_keys,valid=groups_frame(frame,request)
    else:
        valid = frame[names].replace([np.inf, -np.inf], np.nan).notna().all(axis=1)
    if request.method == "descriptive":
        valid = pd.Series(True, index=frame.index)
    if request.method == "correlation":
        valid = frame[names].replace([np.inf, -np.inf], np.nan).notna().sum(axis=1) >= 2
    eligible = int(valid.sum())
    if request.method=='ks_2samp':
        dtype=str(frame[request.features[0]].dtype)
        if request.execution_mode=='exact' and eligible>cap:
            raise HTTPException(422,f'KS exact execution supports at most {cap:,} complete rows; use auto/sample.')
        if request.execution_mode!='sample' and eligible<=cap:
            return frame.loc[valid],Selection('valid_only',total,eligible,eligible,cap,public_groups(ks_groups),dtype)
    if request.method=='bootstrap_mean_ci':
        if request.execution_mode=='exact' and eligible>cap:
            raise HTTPException(422,f'Bootstrap exact execution has {eligible:,} finite observations but this requested-family/resample budget supports {cap:,}; choose auto/sample or reduce resamples/features.')
        if request.execution_mode!='sample' and eligible<=cap:
            return frame.loc[valid],Selection('valid_only',total,eligible,eligible,cap)
    if request.method=='hdbscan':
        if request.execution_mode=='exact' and eligible>cap:
            raise HTTPException(422,f'HDBSCAN exact execution has {eligible:,} complete rows but the quadratic budget supports {cap:,}; choose auto/sample or filter the source.')
        if request.execution_mode!='sample' and eligible<=cap:
            return frame.loc[valid],Selection('valid_only',total,eligible,eligible,cap)
    if request.method=='agglomerative_clustering':
        if request.execution_mode=='exact' and eligible>cap:
            raise HTTPException(422,f'Agglomerative exact execution has {eligible:,} complete rows but the quadratic budget supports {cap:,}; choose auto/sample or filter the source.')
        if request.execution_mode!='sample' and eligible<=cap:
            return frame.loc[valid],Selection('valid_only',total,eligible,eligible,cap)
    if request.method=='gaussian_mixture':
        if request.execution_mode=='exact' and eligible>cap:
            raise HTTPException(422,f'Gaussian mixture exact execution has {eligible:,} complete rows but these settings support {cap:,}; use auto/sample or reduce model complexity.')
        if request.execution_mode!='sample' and eligible<=cap:
            return frame.loc[valid],Selection('valid_only',total,eligible,eligible,cap)
    distinct = (
        frame.loc[valid, request.features[0]].nunique()
        if request.method == "ecdf"
        else None
    )
    if request.execution_mode != "sample" and not needed(
        request, total, eligible, distinct
    ):
        return frame, Selection("full", total, eligible, total, cap)
    complete = frame.loc[valid]
    if (
        request.execution_mode != "sample"
        and eligible <= cap
        and not (request.method == "ecdf" and distinct > 5000)
    ):
        return complete, Selection(
            "pairwise_all" if request.method == "correlation" else "valid_only",
            total,
            eligible,
            eligible,
            cap,
        )
    if request.observation_unit in {"time", "grouped"}:
        raise HTTPException(
            422,
            "Automatic random sampling cannot preserve declared temporal/group dependence. Prepare independent observation units or use an ordered analysis; do not relabel dependent data.",
        )
    limit = min(request.sample_size, policy(request)["sample_limit"], cap, eligible)
    if not eligible:
        return complete, Selection("uniform", total, 0, 0, cap)
    key = (
        request.group
        if request.method in GROUPED
        else request.target if request.method in CLASSIFIERS else ""
    )
    if request.method=='ks_2samp':
        sizes=quotas([g['eligible_rows'] for g in ks_groups],limit,minimum=1)
        selected=pd.concat([frame.loc[valid & np.array([key==g['key'] for key in ks_keys])].sample(n=n,random_state=42) for g,n in zip(ks_groups,sizes) if n])
        return selected,Selection('stratified',total,eligible,len(selected),cap,public_groups(ks_groups,sizes),dtype)
    if key:
        groups = list(complete.groupby(key, sort=True, observed=True))
        sizes = quotas([len(g) for _, g in groups], limit)
        selected = pd.concat(
            [g.sample(n=n, random_state=42) for (_, g), n in zip(groups, sizes) if n]
        )
        return selected, Selection("stratified", total, eligible, len(selected), cap)
    sample_seed=request.hyperparameters.seed if request.method in {'agglomerative_clustering','hdbscan'} else 42
    return complete.sample(n=limit, random_state=sample_seed), Selection(
        (
            "subject_uniform"
            if request.method in SURVIVAL
            else "pairwise_uniform" if request.method == "correlation" else "uniform"
        ),
        total,
        eligible,
        limit,
        cap,
        sampling_seed=sample_seed,
    )


def annotate(result, selection, request, frame=None):
    result["parameters"]["execution_mode"] = request.execution_mode
    result["automatic_selection"] = selection.receipt()
    if request.method=='bootstrap_mean_ci' and isinstance(result.get('bootstrap_interval'),dict):
        receipt=result['bootstrap_interval']
        receipt.update(source_rows=selection.population,eligible_rows=selection.eligible,excluded_invalid_rows=selection.population-selection.eligible,cohort_sampling_seed=42)
        for table in result.get('tables',[]):
            if table.get('title')=='Bootstrap mean interval':
                row={key:value for key,value in receipt.items() if key!='resource_budget'}
                table['rows']=[row];table['columns']=list(row)
    if request.method=='hdbscan' and isinstance(result.get('density_model'),dict):
        result['density_model'].update(source_rows=selection.population,eligible_rows=selection.eligible,excluded_invalid_rows=selection.population-selection.eligible)
    if request.method=='agglomerative_clustering' and isinstance(result.get('agglomerative_model'),dict):
        result['agglomerative_model'].update(source_rows=selection.population,eligible_rows=selection.eligible,excluded_invalid_rows=selection.population-selection.eligible)
    if request.method=='ks_2samp' and result.get('ks_test') is not None:
        result['ks_test']['group_counts']=selection.groups
        result['ks_test']['source_measurement_dtype']=selection.measurement_dtype
        plot=result.get('plot') or {}
        dtype=(selection.measurement_dtype or '').upper()
        precision_risk=dtype.startswith(('DECIMAL','NUMERIC','NUMBER','HUGEINT','UHUGEINT')) or ('INT' in dtype and any(abs(point.get('x',0))>=2**53 for point in plot.get('data',[])))
        if isinstance(plot.get('distribution'),dict):
            plot['distribution']['projection_warning']=result['ks_test'].get('projection_warning') if precision_risk else None
        for table in result.get('tables',[]):
            if table.get('title')=='Group observation counts':
                table['rows']=selection.groups
                table['columns']=['label','source_rows','eligible_rows','selected_rows']
    if selection.strategy == "latest" and frame is not None:
        ordered = frame.sort_values(request.order_keys, kind="stable")
        key = lambda i: " | ".join(str(ordered[c].iloc[i]) for c in request.order_keys)
        result["analysis_window"] = {
            "policy": "latest",
            "selected_rows": len(ordered),
            "population_rows": selection.population,
            "excluded_older_rows": selection.population - len(ordered),
            "first_order_key": key(0),
            "last_order_key": key(-1),
            "order_columns": request.order_keys,
        }
    if selection.strategy != "full":
        result["source_rows"] = selection.population
        if result.get("used_rows") is not None:
            result["dropped_rows"] = selection.population - result["used_rows"]
        result["sampled"] = selection.strategy in {
            "uniform",
            "stratified",
            "subject_uniform",
            "pairwise_uniform",
        }
        if result["sampled"]:
            result.update(
                sample_rows=selection.selected, population_rows=selection.population
            )
        result["notes"][0:0] = messages(selection, request)
    return result


def messages(selection, request):
    if selection.strategy == 'uniform' and request.method == 'descriptive':
        scope = ('The requested sample includes every observation in scope.'
                 if selection.selected == selection.population else
                 'A reproducible random sample of observation rows was analyzed.')
        return [scope + ' Each selected column uses its own valid observations.']
    notes = [NOTES[selection.strategy]]
    if selection.strategy in {
        "uniform",
        "stratified",
        "subject_uniform",
        "pairwise_uniform",
    } and request.method in {"dbscan", "lof", "isolation_forest"}:
        notes.append(
            "Neighborhood density and outlier scores describe the selected sample. Review eps, minimum neighbors and contamination; sample labels are not full-population labels."
        )
    if selection.strategy != "full" and request.method == "association_rules":
        notes.append(
            "Rule support and confidence describe the selected transactions; rare patterns may be missed."
        )
    return notes


def public_receipt(value):
    if not isinstance(value, dict):
        return None
    fields = {
        "strategy",
        "population_rows",
        "eligible_rows",
        "selected_rows",
        "limit",
        "excluded_invalid_rows",
        "unselected_eligible_rows",
        "effective_mode",
        "seed",
    }
    return {
        k: v
        for k, v in value.items()
        if k in fields and (v is None or type(v) in (str, int, float, bool))
    }
