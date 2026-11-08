"""Disk-backed downloads: no full export is buffered in Python memory."""
import tempfile
from pathlib import Path
from fastapi import HTTPException
from . import engine, storage


def export(identifier, format):
    if format not in {'csv','json','parquet','xlsx'}: raise HTTPException(422,'지원하는 형식: csv, json, parquet, xlsx')
    dataset=storage.get(identifier)
    if format=='xlsx':
        from .features.exports.xlsx import validate
        validate(dataset)
    folder=storage.catalog_path().parent/'exports';folder.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(suffix='.'+format,dir=folder,delete=False) as file: path=Path(file.name)
    try:
        from . import execution, polars_engine as p
        if execution.backend()=='polars' and not p.unsafe_reason(identifier):
            from .polars_exports import write
            write(identifier,path,format,dataset)
            return path,dataset['name'].rsplit('.',1)[0]+'.'+format
        sql=engine.source(identifier)
        with engine.session() as connection:
            if format=='xlsx':
                from .features.exports.xlsx import write
                cursor=connection.execute(sql)
                def records():
                    while batch:=cursor.fetchmany(10000):yield from batch
                write(path,[column['name'] for column in dataset['columns']],records())
            else:
                if format=='csv':
                    terms=[]
                    for column in dataset['columns']:
                        col=engine.ident(column['name'])
                        if column['dtype']=='VARCHAR': col=f"CASE WHEN regexp_matches(ltrim({col}), '^[=+@\\-]') THEN chr(39)||{col} ELSE {col} END"
                        terms.append(f'{col} AS {engine.ident(column["name"])}')
                    sql=f'SELECT {",".join(terms)} FROM ({sql})'
                    # UTF-8 BOM is written without holding the result in memory.
                    connection.execute(f'COPY ({sql}) TO {engine.literal(path)} (FORMAT CSV, HEADER TRUE)')
                    bom=path.with_suffix('.bom.csv')
                    with bom.open('wb') as output,path.open('rb') as source:
                        import shutil
                        output.write(b'\xef\xbb\xbf');shutil.copyfileobj(source,output,1024*1024)
                    path.unlink();bom.replace(path)
                elif format=='json': connection.execute(f'COPY ({sql}) TO {engine.literal(path)} (FORMAT JSON, ARRAY TRUE)')
                else: connection.execute(f'COPY ({sql}) TO {engine.literal(path)} (FORMAT PARQUET, COMPRESSION ZSTD, ROW_GROUP_SIZE 122880)')
        return path,dataset['name'].rsplit('.',1)[0]+'.'+format
    except BaseException:
        path.unlink(missing_ok=True);raise
