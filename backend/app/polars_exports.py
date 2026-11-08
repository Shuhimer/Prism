"""Streaming sinks and bounded JSON/Excel batches, with no full-data collection."""
from . import polars_engine as p
pl=p.pl


def write(identifier,path,format,profile):
    frame=p.source(identifier);schema=frame.collect_schema()
    if not p.SLOTS.acquire(timeout=120):
        from fastapi import HTTPException
        raise HTTPException(503,'내보내기 작업 대기열이 가득 찼습니다.')
    try:
        if format=='parquet':
            frame.sink_parquet(path,compression='zstd',row_group_size=122880,engine='streaming');return
        if format=='csv':
            expressions=[]
            for name,dtype in schema.items():
                if dtype==pl.String:
                    value=pl.col(name)
                    expressions.append(pl.when(value.str.strip_chars_start().str.contains(r'^[=+@\-]')).then(pl.lit("'")+value).otherwise(value).alias(name))
            if expressions: frame=frame.with_columns(expressions)
            frame.sink_csv(path,include_bom=True,engine='streaming');return
        finite=[pl.when(pl.col(name).is_finite()).then(pl.col(name)).otherwise(None).alias(name) for name,dtype in schema.items() if dtype.is_float()]
        if finite: frame=frame.with_columns(finite)
        if format=='json':
            with path.open('w',encoding='utf-8') as output:
                output.write('[');first=True
                for batch in frame.collect_batches(chunk_size=10000,engine='streaming'):
                    content=batch.write_json()[1:-1]
                    if content:
                        if not first: output.write(',')
                        output.write(content);first=False
                output.write(']')
            return
        from .features.exports.xlsx import write as write_xlsx
        records=(row for batch in frame.collect_batches(chunk_size=10000,engine='streaming') for row in batch.iter_rows())
        write_xlsx(path,list(schema),records)
    except pl.exceptions.PolarsError as exc:
        from fastapi import HTTPException
        raise HTTPException(422,'스트리밍 내보내기에 실패했습니다. 서버 디스크와 스키마를 확인해 주세요.') from exc
    finally: p.SLOTS.release()
