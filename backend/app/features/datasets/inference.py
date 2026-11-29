"""Full-column inference. Missing and blank cells never vote for a type."""
from pathlib import Path

import polars as pl

INFERENCE_BATCH_COLUMNS = 8
WIDE_CSV_MIN_COLUMNS = 512
BOUNDED_CSV_MAX_CELLS = 2_000_000
BOUNDED_CSV_MAX_BYTES = 16 * 1024**2
WIDE_INFERENCE_BATCH_COLUMNS = 64
WIDE_OUTPUT_BATCH_CELLS = 262_144


def _infer_expressions(frame, names, collect):
    if not names:
        return []
    expressions=[]
    probes=[];candidates={}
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
    stats=collect(frame.select(probes)).row(0,named=True)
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
    if temporal or float_checks:stats.update(collect(frame.select(temporal+float_checks)).row(0,named=True))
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
    return expressions


def infer_plan(frame, selected=None):
    from ... import polars_engine as pe
    columns=[name for name,dtype in frame.collect_schema().items() if dtype==pl.String and (selected is None or name in selected)]
    expressions=[]
    for start in range(0,len(columns),INFERENCE_BATCH_COLUMNS):
        names=columns[start:start+INFERENCE_BATCH_COLUMNS]
        expressions.extend(_infer_expressions(frame,names,pe.collect))
    return frame.with_columns(expressions) if expressions else frame


def _wide_batches(schema):
    names=list(schema)
    for start in range(0,len(names),WIDE_INFERENCE_BATCH_COLUMNS):
        batch=names[start:start+WIDE_INFERENCE_BATCH_COLUMNS]
        yield batch,[name for name in batch if schema[name]==pl.String]


def _combine_columns(chunks):
    return pl.DataFrame([column for chunk in chunks for column in chunk.iter_columns()])


def _normalize_bounded_csv(path, target):
    from fastapi import HTTPException
    from ... import polars_engine as pe

    def collect(frame):
        return frame.collect(engine='in-memory')

    if not pe.SLOTS.acquire(timeout=120):
        raise HTTPException(503,'입력 변환 대기열이 가득 찼습니다.')
    try:
        # The original CSV bounds text bytes and the footer bounds decoded cells.
        # Read once and keep each inference plan narrow, including its final casts.
        raw=pl.read_parquet(path,low_memory=True)
        normalized=[]
        for names,strings in _wide_batches(raw.schema):
            chunk=raw.select(names)
            normalized.append(chunk.with_columns(_infer_expressions(chunk.lazy(),strings,collect)))
        _combine_columns(normalized).write_parquet(target,compression='zstd')
    finally:
        pe.SLOTS.release()


def _normalize_streaming_csv(path, target, original, schema):
    from contextlib import ExitStack
    from fastapi import HTTPException
    from pyarrow.parquet import ParquetFile, ParquetWriter
    from ... import polars_engine as pe

    # Establish one type per column from the entire source before rewriting any
    # data, then evaluate the same casts on narrow column slices of each batch.
    plans=[]
    for names,strings in _wide_batches(schema):
        expressions=[]
        for start in range(0,len(strings),INFERENCE_BATCH_COLUMNS):
            expressions.extend(_infer_expressions(original,strings[start:start+INFERENCE_BATCH_COLUMNS],pe.collect))
        plans.append((names,expressions))
    if not pe.SLOTS.acquire(timeout=120):
        raise HTTPException(503,'입력 변환 대기열이 가득 찼습니다.')
    try:
        with ExitStack() as resources:
            reader=resources.enter_context(ParquetFile(path))
            batch_rows=max(1,WIDE_OUTPUT_BATCH_CELLS//len(schema))
            batches=reader.iter_batches(batch_size=batch_rows,use_threads=False)
            writer=None
            if reader.metadata.num_rows==0:
                batches=(reader.schema_arrow.empty_table(),)
            for batch in batches:
                raw=pl.from_arrow(batch)
                normalized=_combine_columns(raw.select(names).with_columns(expressions)
                                            for names,expressions in plans)
                table=normalized.to_arrow()
                if writer is None:
                    writer=resources.enter_context(ParquetWriter(target,table.schema,compression='zstd'))
                writer.write_table(table,row_group_size=batch_rows)
    finally:
        pe.SLOTS.release()


def normalize_file(path, *, csv_bytes=None):
    path=Path(path)
    original=pl.scan_parquet(path)
    schema=original.collect_schema()
    if not any(dtype==pl.String for dtype in schema.values()):return
    wide_csv=csv_bytes is not None and len(schema)>=WIDE_CSV_MIN_COLUMNS
    bounded=False
    if wide_csv and csv_bytes<=BOUNDED_CSV_MAX_BYTES:
        from pyarrow.parquet import read_metadata
        rows=read_metadata(path).num_rows
        bounded=0<rows*len(schema)<=BOUNDED_CSV_MAX_CELLS
    target=path.with_name(path.name+'.inferred')
    try:
        if bounded:
            _normalize_bounded_csv(path,target)
        elif wide_csv:
            _normalize_streaming_csv(path,target,original,schema)
        else:
            infer_plan(original).sink_parquet(target,compression='zstd',engine='streaming')
        target.replace(path)
    finally:target.unlink(missing_ok=True)
