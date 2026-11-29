"""Column distributions with explicit row selection and bounded result payloads.

Full-data histograms and top categories aggregate in the query engine, without
collecting source rows into Python. Sampling is reproducible across columns of
one version.
"""

from typing import Literal

from fastapi import HTTPException
from pydantic import BaseModel, Field

from ... import assets, storage
from ...query_models import CrossFilter, RelatedFilter, TableFilter, TableQuery

DEFAULT_ROWS = 10_000
MAX_ROWS = 1_000_000
CATEGORY_SPILL_GROUPS = 200_000


class DistributionRequest(BaseModel):
    table_filters: list[TableFilter] = Field(default_factory=list, max_length=100)
    filters: list[CrossFilter] = Field(default_factory=list, max_length=100)
    related_filters: list[RelatedFilter] = Field(default_factory=list, max_length=20)
    relationship_revision: int | None = Field(default=None, ge=0)
    category_offset: int = Field(default=0,ge=0,le=1000000)
    category_search: str = Field(default='',max_length=200)
    column: str = Field(min_length=1, max_length=10000)
    mode: Literal["auto", "all", "random", "first", "last"] = "auto"
    row_limit: int = Field(default=DEFAULT_ROWS, ge=1, le=MAX_ROWS)
    bins: int = Field(default=12, ge=1, le=50)
    top_n: int = Field(default=10, ge=1, le=50)


def aggregate(frame, *, numeric, spec):
    """Return only bin/category counts; never transfer the full column to Python."""
    import polars as pl
    from ... import polars_engine as p

    decimal=isinstance(frame.collect_schema()['value'],pl.Decimal)
    value = pl.col("value")
    valid = value.is_not_null()
    if numeric and not decimal:
        valid = valid & value.is_finite()
    stats = p.collect(
        frame.select(
            pl.len().alias("rows"),
            value.is_null().sum().alias("missing"),
            valid.sum().alias("valid"),
            *(
                [
                    value.filter(valid).min().alias("low"),
                    value.filter(valid).max().alias("high"),
                ]
                if numeric
                else []
            ),
        )
    ).row(0, named=True)
    rows = stats["rows"]
    result = {
        "analyzed_rows": rows,
        "denominator": rows,
        "missing_count": stats["missing"],
        "invalid_count": rows - stats["missing"] - stats["valid"],
        "valid_count": stats["valid"],
        "bins": [],
        "categories": [],
        "other_count": 0,
    }
    if not stats["valid"]:
        return result
    if numeric:
        low, high = stats["low"], stats["high"]
        from .exact_bins import edges as precise_edges,bin_value
        precise=precise_edges(low,high,spec.bins)
        if precise is not None:
            if len(precise)==1:result['bins']=[bin_value(low,high,stats['valid'],True)]
            else:
                counts=p.collect(frame.select([(valid&(value>=lower)&((value<=upper) if i==len(precise)-2 else (value<upper))).sum().alias(str(i)) for i,(lower,upper) in enumerate(zip(precise,precise[1:]))])).row(0)
                result['bins']=[bin_value(lower,upper,counts[i],i==len(precise)-2) for i,(lower,upper) in enumerate(zip(precise,precise[1:]))]
        elif low == high:
            result["bins"] = [
                {
                    "lower": low,
                    "upper": high,
                    "upper_inclusive": True,
                    "count": stats["valid"],
                }
            ]
        else:
            edges = sorted(
                set(
                    [low]
                    + [
                        low * (1 - i / spec.bins) + high * (i / spec.bins)
                        for i in range(1, spec.bins)
                    ]
                    + [high]
                )
            )
            expressions = [
                (
                    valid
                    & (value >= lower)
                    & ((value <= upper) if index == len(edges) - 2 else (value < upper))
                )
                .sum()
                .alias(str(index))
                for index, (lower, upper) in enumerate(zip(edges, edges[1:]))
            ]
            counts = p.collect(frame.select(expressions)).row(0)
            result["bins"] = [
                {
                    "lower": lower,
                    "upper": upper,
                    "upper_inclusive": index == len(edges) - 2,
                    "count": counts[index],
                }
                for index, (lower, upper) in enumerate(zip(edges, edges[1:]))
            ]
    else:
        grouped=frame.filter(valid).select(value.cast(pl.String)).group_by('value').len()
        if spec.category_search:
            grouped=grouped.filter(pl.col('value').str.to_lowercase().str.contains(spec.category_search.lower(),literal=True))
        # A window total reuses the grouped relation instead of grouping twice.
        ranked=p.collect(grouped.with_columns(pl.len().alias('_category_total'))
                         .sort(['len','value'],descending=[True,False]).slice(spec.category_offset,spec.top_n))
        result['category_total']=int(ranked['_category_total'][0]) if ranked.height else p.collect(grouped.select(pl.len())).item()
        result['category_offset']=spec.category_offset
        result['has_more_categories']=spec.category_offset+spec.top_n<result['category_total']
        result["categories"] = [
            {
                "value": item["value"],
                "count": item["len"],
                "percentage": item["len"] / rows * 100,
            }
            for item in ranked.to_dicts()
        ]
        result["other_count"] = stats["valid"] - sum(
            item["count"] for item in result["categories"]
        )
    return result


def unavailable():
    """Complex/binary values need preparation before a scalar distribution."""
    return {'status':'unavailable',
            'reason':'unsupported_type','kind':'categorical','analyzed_rows':0,
            'total_rows':None,'denominator':0,'coverage':'partial',
            'valid_count':0,'missing_count':0,'invalid_count':0,
            'bins':[],'categories':[],'other_count':0}


@storage.pinned_entry
@storage.metadata_entry
def distribution(identifier: str, spec: DistributionRequest, *, worker: bool = False):
    from ..relationships.execution import scope
    with scope(identifier,spec.related_filters,spec.relationship_revision):
        return _distribution(identifier,spec,worker=worker)


def _distribution(identifier: str, spec: DistributionRequest, *, worker: bool = False):
    # Match normal dataset visibility and immutable-version authorization without
    # storage.get's legacy uncached whole-dataset profiling fallback.
    assets.visible("dataset", identifier)
    resolved = storage.resolve_identifier(identifier)
    definition = storage.definition(resolved)
    if definition["kind"] in {"join", "pivot"} or definition.get("preparation"):
        storage.authorize_payload({"identifier": resolved})
    # Always use the authorized pinned source. Cached ingestion previews cannot
    # satisfy a requested sample, tail or full-data observation window.
    from ... import polars_engine as p
    import numpy as np
    import polars as pl

    from ...execution import backend
    from ..relationships.execution import spill_reason
    preferred=backend()
    reason=(spill_reason() or p.unsafe_reason(resolved)) if preferred=='polars' else None
    source_identifier=identifier if spec.related_filters else resolved
    frame=schema=None
    if preferred=='polars' and not reason and spec.mode=='all':
        from .quality import cached_profile
        profile=cached_profile(resolved) or {}
        column=next((col for col in profile.get('columns',[]) if col['name']==spec.column),{})
        dtype=column.get('dtype')
        if dtype is None:
            frame=p.source(source_identifier)
            schema=frame.collect_schema()
            if spec.column in schema:
                dtype=p.dtype_name(schema[spec.column])
        groups=column.get('unique')
        if groups is None:
            groups=profile.get('rows')
        if dtype=='VARCHAR' and (groups is None or groups>CATEGORY_SPILL_GROUPS):
            reason='High-cardinality category counts use disk spill'
    if preferred=='duckdb' or reason:
        from .distribution_sql import summarize as sql_summary
        return {'dataset_id':identifier,'version_id':resolved,'column':spec.column,'status':'ready',
                **sql_summary(source_identifier,spec),'fallback_reason':reason}
    if frame is None:
        frame = p.source(source_identifier)
        schema = frame.collect_schema()
    if spec.column not in schema:
        raise HTTPException(422, "Unknown distribution column")
    if schema[spec.column].is_nested() or schema[spec.column] in {pl.Binary, pl.Object}:
        return {'dataset_id':identifier,'column':spec.column,
                **unavailable(), 'version_id':resolved}
    from ..tables.operations import polars_filter
    frame=polars_filter(frame,TableQuery(filters=spec.filters,table_filters=spec.table_filters),{name:str(dtype) for name,dtype in schema.items()})
    numeric = schema[spec.column].is_numeric()
    frame = frame.select(pl.col(spec.column).alias("value"))
    total = None if spec.mode == "all" else p.collect(frame.select(pl.len().alias("rows"))).item()
    mode = (
        ("random" if total > 100_000 else "all") if spec.mode == "auto" else spec.mode
    )
    count = min(spec.row_limit, total) if total is not None else 0
    if mode == "first":
        selected = frame.head(count)
    elif mode == "last":
        selected = frame.tail(count)
    elif mode == "random" and count < total:
        # Uniform row indices without replacement; a fixed seed makes mini/detail
        # and different columns comparable. No N > total sampling error.
        indices = (
            np.random.default_rng(42).choice(total, size=count, replace=False).tolist()
        )
        selected = (
            frame.with_row_index("_row")
            .filter(pl.col("_row").is_in(indices))
            .select("value")
        )
    else:
        selected = frame
    # Materialize only bounded subsets once: virtual joins may emit rows in a
    # different order on another scan. Reuse this subset for counts and bins.
    if mode != "all" and count < total:
        selected = p.collect(selected).lazy()
    summary = aggregate(selected, numeric=numeric, spec=spec)
    if total is None:
        total = summary["analyzed_rows"]
    result = {
        "dataset_id": identifier,
        "version_id": resolved,
        "column": spec.column,
        "kind": "numeric" if numeric else "categorical",
        "status": "ready",
        "engine": "polars",
        "total_rows": total,
        "observation_basis": mode,
        "requested_rows": None if mode == "all" else spec.row_limit,
        "coverage": "full" if summary["analyzed_rows"] == total else "partial",
        **summary,
    }

    return result


def distribution_job(identifier: str, spec: DistributionRequest):
    from ... import accounts

    accounts.assert_active()
    return distribution(identifier, spec, worker=True)
