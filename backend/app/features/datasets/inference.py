"""Full-column, streaming inference. Missing/blank cells never vote for a type."""
from pathlib import Path
import polars as pl


def infer_plan(frame, selected=None):
    from ... import polars_engine as pe
    columns=[name for name,dtype in frame.collect_schema().items() if dtype==pl.String and (selected is None or name in selected)]
    if not columns:return frame
    expressions=[]
    for start in range(0,len(columns),64):
        names=columns[start:start+64];probes=[];candidates={}
        for index,name in enumerate(names):
            raw=pl.col(name);text=raw.str.strip_chars();clean=pl.when(text.str.to_lowercase().is_in(['','null'])).then(None).otherwise(text)
            # Leading-zero identifiers stay strings rather than silently losing digits.
            compact_date=pl.when(clean.str.contains(r'^[1-9][0-9]{7}$')).then(clean).otherwise(None).str.strptime(pl.Date,'%Y%m%d',strict=False)
            compact_datetime=pl.when(clean.str.contains(r'^[1-9][0-9]{7}(?:[01][0-9]|2[0-3])[0-5][0-9][0-5][0-9]$')).then(clean).otherwise(None).str.strptime(pl.Datetime,'%Y%m%d%H%M%S',strict=False)
            options=[('compact_date',compact_date),('compact_datetime',compact_datetime),('integer',clean.cast(pl.Int64,strict=False)),('float',clean.cast(pl.Float64,strict=False)),
                     ('boolean',clean.str.to_lowercase().replace_strict({'true':True,'false':False},default=None,return_dtype=pl.Boolean)),
                     ('date',clean.str.strptime(pl.Date,'%Y-%m-%d',strict=False)),
                     ('datetime_tz',clean.str.strptime(pl.Datetime('us','UTC'),'%+',strict=False)),
                     ('datetime',pl.coalesce([clean.str.strptime(pl.Datetime,'%Y-%m-%dT%H:%M:%S%.f',strict=False),clean.str.strptime(pl.Datetime,'%Y-%m-%d %H:%M:%S%.f',strict=False)]))]
            candidates[name]=(clean,options)
            probes += [clean.count().alias(f'{index}:n'),clean.str.contains(r'^[-+]?0\d').any().alias(f'{index}:zero')]
            probes += [expr.count().alias(f'{index}:{kind}') for kind,expr in options]
            # Float inference must not silently merge integer identifiers. Int64
            # is still exact; check this only when falling through to Float64.
            integer_token=clean.str.contains(r'^[+-]?\d+$').fill_null(False)
            exact=clean.cast(pl.Int128,strict=False)
            floated=clean.cast(pl.Float64,strict=False).cast(pl.Int128,strict=False)
            probes.append((integer_token & (exact.is_null() | floated.is_null() | (exact!=floated))).any().alias(f'{index}:lossy_float'))
        stats=pe.collect(frame.select(probes)).row(0,named=True)
        for index,name in enumerate(names):
            clean,options=candidates[name];count=stats[f'{index}:n'];value=pl.lit(None) if not count else None
            if count:
                for kind,expr in options:
                    if kind in {'integer','float'} and stats[f'{index}:zero']:continue
                    if kind=='float' and stats[f'{index}:lossy_float']:continue
                    if stats[f'{index}:{kind}']==count:value=expr;break
            # Keep meaningful original whitespace in genuinely textual columns.
            if value is None:value=pl.when(pl.col(name).str.strip_chars().str.to_lowercase().is_in(['','null'])).then(None).otherwise(pl.col(name))
            expressions.append(value.alias(name))
    return frame.with_columns(expressions)


def normalize_file(path):
    path=Path(path)
    original=pl.scan_parquet(path)
    if not any(dtype==pl.String for dtype in original.collect_schema().values()):return
    frame=infer_plan(original)
    target=path.with_name(path.name+'.inferred')
    try:
        frame.sink_parquet(target,compression='zstd',engine='streaming')
        target.replace(path)
    finally:target.unlink(missing_ok=True)
