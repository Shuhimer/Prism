"""Full-column, streaming inference. Missing/blank cells never vote for a type."""
from pathlib import Path
import polars as pl


def infer_plan(frame, selected=None):
    from ... import polars_engine as pe
    columns=[name for name,dtype in frame.collect_schema().items() if dtype==pl.String and (selected is None or name in selected)]
    if not columns:return frame
    expressions=[]
    for start in range(0,len(columns),8):
        names=columns[start:start+8];probes=[];candidates={}
        for index,name in enumerate(names):
            text=pl.col(name).str.strip_chars()
            clean=pl.when(text.str.to_lowercase().is_in(['','null'])).then(None).otherwise(text)
            candidates[name]=clean
            # Cheap full-column shape/count probes gate costly date parsers. A wide
            # numeric or ordinary text table must not run every temporal parser.
            probes += [clean.count().alias(f'{index}:n'),clean.str.contains(r'^[-+]?0\d').any().alias(f'{index}:zero'),
                clean.cast(pl.Int64,strict=False).count().alias(f'{index}:integer'),clean.cast(pl.Float64,strict=False).count().alias(f'{index}:float'),
                clean.str.contains(r'^[1-9][0-9]{7}$').sum().alias(f'{index}:compact_date'),
                clean.str.contains(r'^[1-9][0-9]{7}(?:[01][0-9]|2[0-3])[0-5][0-9][0-5][0-9]$').sum().alias(f'{index}:compact_datetime'),
                clean.str.contains(r'^\d{4}-\d{1,2}-\d{1,2}').sum().alias(f'{index}:iso'),
                clean.str.to_lowercase().is_in(['true','false']).sum().alias(f'{index}:boolean')]
        stats=pe.collect(frame.select(probes)).row(0,named=True)
        temporal=[];float_checks=[];options={}
        for index,name in enumerate(names):
            clean=candidates[name];count=stats[f'{index}:n'];choices=[]
            if count:
                if stats[f'{index}:compact_date']==count:choices.append(('compact_date',clean.str.strptime(pl.Date,'%Y%m%d',strict=False)))
                if stats[f'{index}:compact_datetime']==count:choices.append(('compact_datetime',clean.str.strptime(pl.Datetime,'%Y%m%d%H%M%S',strict=False)))
                if stats[f'{index}:iso']==count:
                    choices += [('date',clean.str.strptime(pl.Date,'%Y-%m-%d',strict=False)),('datetime_tz',clean.str.strptime(pl.Datetime('us','UTC'),'%+',strict=False)),('datetime',pl.coalesce([clean.str.strptime(pl.Datetime,'%Y-%m-%dT%H:%M:%S%.f',strict=False),clean.str.strptime(pl.Datetime,'%Y-%m-%d %H:%M:%S%.f',strict=False)]))]
                temporal += [expr.count().alias(f'{index}:{kind}') for kind,expr in choices]
                if not stats[f'{index}:zero'] and stats[f'{index}:integer']!=count and stats[f'{index}:float']==count:
                    integer_token=clean.str.contains(r'^[+-]?\d+$').fill_null(False)
                    exact=clean.cast(pl.Int128,strict=False);floated=clean.cast(pl.Float64,strict=False).cast(pl.Int128,strict=False)
                    float_checks.append((integer_token & (exact.is_null() | floated.is_null() | (exact!=floated))).any().alias(f'{index}:lossy_float'))
            options[name]=choices
        if temporal or float_checks:stats.update(pe.collect(frame.select(temporal+float_checks)).row(0,named=True))
        for index,name in enumerate(names):
            clean=candidates[name];count=stats[f'{index}:n'];value=pl.lit(None) if not count else None
            # Keep compact-calendar precedence over numeric identifiers; ISO forms
            # cannot be numeric or boolean, so their parser order is unchanged.
            if count:
                for kind,expr in options[name]:
                    if stats[f'{index}:{kind}']==count:value=expr;break
                if value is None and not stats[f'{index}:zero']:
                    if stats[f'{index}:integer']==count:value=clean.cast(pl.Int64,strict=False)
                    elif stats[f'{index}:float']==count and not stats.get(f'{index}:lossy_float',False):value=clean.cast(pl.Float64,strict=False)
                if value is None and stats[f'{index}:boolean']==count:value=clean.str.to_lowercase().replace_strict({'true':True,'false':False},default=None,return_dtype=pl.Boolean)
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
