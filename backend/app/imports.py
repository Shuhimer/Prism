"""Stream uploads to disk and normalize files with bounded-memory readers."""
import os
import shutil
import tempfile
from pathlib import Path
from uuid import uuid4

import pyarrow as pa
import pyarrow.parquet as pq
from fastapi import HTTPException, UploadFile

from . import engine, storage

MAX_UPLOAD_BYTES=int(os.environ.get('DATA_VIZ_MAX_UPLOAD_BYTES',str(5*1024**3)))


async def spool(file: UploadFile):
    name=Path(file.filename or 'data.csv').name
    suffix=Path(name).suffix.lower()
    if suffix not in {'.csv','.json','.jsonl','.ndjson','.parquet','.xlsx','.xls'}:
        await file.close(); raise HTTPException(422,'CSV, JSON, JSONL, Parquet, Excel 파일을 선택해 주세요.')
    folder=storage.catalog_path().parent/'uploads'
    folder.mkdir(parents=True,exist_ok=True)
    path=folder/f'{uuid4().hex}{suffix}'
    size=0
    try:
        with path.open('wb') as output:
            while chunk:=await file.read(1024*1024):
                size+=len(chunk)
                if size>MAX_UPLOAD_BYTES: raise HTTPException(413,'업로드 제한을 초과했습니다. 서버 파일 가져오기를 사용해 주세요.')
                output.write(chunk)
    except BaseException:
        path.unlink(missing_ok=True);raise
    finally: await file.close()
    return name,path


def reader(path):
    suffix=path.suffix.lower()
    if path.is_dir():
        files=sorted(path.rglob('*.parquet'))
        if not files: raise HTTPException(422,'Parquet 파일이 없는 디렉터리입니다.')
        return f'read_parquet([{",".join(engine.literal(item) for item in files)}],hive_partitioning=true,union_by_name=true)'
    if suffix=='.parquet': return f'read_parquet({engine.literal(path)})'
    if suffix=='.csv': return f'read_csv({engine.literal(path)},header=true,auto_detect=true,sample_size=20480,strict_mode=true)'
    if suffix in {'.json','.jsonl','.ndjson'}:
        return f'read_json({engine.literal(path)},format={engine.literal("array" if suffix==".json" else "newline_delimited")},maximum_object_size=33554432,map_inference_threshold=-1,sample_size=-1)'
    raise HTTPException(422,'지원하지 않는 파일 형식입니다.')


def excel_to_parquet(source, destination):
    """Two bounded passes infer types without losing late non-null Excel values."""
    import datetime
    import openpyxl
    import xlrd
    workbook=None;writer=None
    try:
        if source.suffix.lower()=='.xlsx':
            workbook=openpyxl.load_workbook(source,read_only=True,data_only=True)
            def iterate(): return workbook.worksheets[0].iter_rows(values_only=True)
        else:
            workbook=xlrd.open_workbook(source,on_demand=True)
            def iterate(): return ([cell.value for cell in row] for row in workbook.sheet_by_index(0).get_rows())
        iterator=iterate();header=next(iterator,None)
        if not header: raise HTTPException(422,'Excel 헤더를 확인해 주세요.')
        names=[str(value) if value is not None else f'column_{index+1}' for index,value in enumerate(header)]
        if len(set(names))!=len(names): raise HTTPException(422,'Excel 열 이름이 중복됩니다.')
        types=[set() for _ in names];count=0
        for row in iterator:
            if not any(value is not None for value in row): continue
            count+=1
            for index,value in enumerate(row[:len(names)]):
                if value is None or (isinstance(value,str) and not value.strip()): continue
                types[index].add('bool' if isinstance(value,bool) else 'int' if isinstance(value,int) else 'float' if isinstance(value,float) else 'str')
        if not count: raise HTTPException(422,'데이터 행이 없습니다.')
        kinds=['str' if 'str' in values or ('bool' in values and len(values)>1) else 'float' if 'float' in values else 'int' if 'int' in values else 'bool' if 'bool' in values else 'str' for values in types]
        arrow={'str':pa.string(),'float':pa.float64(),'int':pa.int64(),'bool':pa.bool_()}
        schema=pa.schema([pa.field(name,arrow[kind]) for name,kind in zip(names,kinds)])
        writer=pq.ParquetWriter(destination,schema)
        iterator=iterate();next(iterator,None);batch=[]
        batch_rows=max(1,min(10000,100000//len(names)))
        def write(records): writer.write_table(pa.Table.from_pylist(records,schema=schema),row_group_size=batch_rows)
        for row in iterator:
            if not any(value is not None for value in row): continue
            record={}
            for index,(name,kind) in enumerate(zip(names,kinds)):
                value=row[index] if index<len(row) else None
                if isinstance(value,str) and not value.strip(): value=None
                if value is not None:
                    if kind=='str': value=value.isoformat() if isinstance(value,(datetime.date,datetime.datetime)) else str(value)
                    elif kind=='float': value=float(value)
                    elif kind=='int': value=int(value)
                    else: value=bool(value)
                record[name]=value
            batch.append(record)
            if len(batch)>=batch_rows: write(batch);batch=[]
        if batch: write(batch)
    except HTTPException: raise
    except Exception as exc: raise HTTPException(422,'Excel 파일을 읽을 수 없습니다. 첫 시트의 헤더와 자료형을 확인해 주세요.') from exc
    finally:
        if writer: writer.close()
        if workbook:
            if hasattr(workbook,'close'): workbook.close()
            elif hasattr(workbook,'release_resources'): workbook.release_resources()


def inference_rows(path):
    """Keep wide schema inference proportional to a cell budget, not rows alone."""
    import csv
    import json
    try:
        with path.open(encoding='utf-8-sig',newline='') as stream:
            if path.suffix.lower()=='.csv': width=len(next(csv.reader(stream),[]))
            else:
                first=stream.readline(32*1024**2+1)
                if len(first)>32*1024**2: raise HTTPException(413,'JSON 레코드 크기가 입력 예산을 초과했습니다.')
                value=json.loads(first);width=len(value) if isinstance(value,dict) else 1
        return max(1,min(20480,200000//max(1,width)))
    except HTTPException: raise
    except (ValueError,UnicodeError): return 1000


def ingest(name, path, remove=False, *, allow_empty=False):
    from .cluster.context import enabled
    if not enabled() and not remove and (path.is_dir() or path.suffix.lower()=='.parquet'):
        return register_snapshot(name,path)
    identifier=uuid4().hex
    folder=storage.catalog_path().parent/'files';folder.mkdir(parents=True,exist_ok=True)
    destination=folder/f'{identifier}.parquet'
    staging=destination.with_suffix('.partial')
    try:
        if path.suffix.lower() in {'.xlsx','.xls'}: excel_to_parquet(path,staging)
        elif path.suffix.lower()=='.parquet':
            from . import polars_engine as p
            schema=p.pl.scan_parquet(path).collect_schema()
            if not schema or any(dtype.is_nested() for dtype in schema.values()): raise HTTPException(422,'중첩 없는 표를 준비해 주세요.')
            shutil.copyfile(path,staging)
        elif path.suffix.lower()=='.csv':
            from . import polars_engine as p
            inference=inference_rows(path)
            frame=p.pl.scan_csv(path,infer_schema=False,low_memory=True) if path.suffix.lower()=='.csv' else p.pl.scan_ndjson(path,infer_schema_length=inference,low_memory=True)
            schema=frame.collect_schema()
            if not schema or any(dtype.is_nested() for dtype in schema.values()): raise HTTPException(422,'중첩 없는 표를 준비해 주세요.')
            if not p.SLOTS.acquire(timeout=120): raise HTTPException(503,'입력 변환 대기열이 가득 찼습니다.')
            try: frame.sink_parquet(staging,compression='zstd',row_group_size=max(1,min(122880,262144//len(schema))),engine='streaming')
            finally: p.SLOTS.release()
        else:
            with engine.session() as connection:
                relation=reader(path)
                columns=engine.schema(connection,f'SELECT * FROM {relation}')
                if not columns or any('[]' in dtype or dtype.startswith(('STRUCT','MAP','UNION')) for dtype in columns.values()): raise HTTPException(422,'중첩 없는 표를 준비해 주세요.')
                row_group=max(2048,min(122880,262144//len(columns)))
                connection.execute(f"COPY (SELECT * FROM {relation}) TO {engine.literal(staging)} (FORMAT PARQUET, COMPRESSION ZSTD, ROW_GROUP_SIZE {row_group}, ROW_GROUP_SIZE_BYTES '8MB')")
        from .features.datasets.inference import normalize_file
        # Typed Parquet (including database extraction) preserves source semantics.
        if path.suffix.lower() != '.parquet':
            normalize_file(staging)
        staging.replace(destination)
        return storage.register(name,{'kind':'file','path':str(destination.relative_to(storage.catalog_path().parent))},identifier,allow_empty=allow_empty)
    except BaseException as exc:
        staging.unlink(missing_ok=True);destination.unlink(missing_ok=True)
        if isinstance(exc,(HTTPException,KeyboardInterrupt,SystemExit)): raise
        raise HTTPException(422,'파일을 가져올 수 없습니다. 일관된 자료형과 파일 형식을 확인해 주세요.') from exc
    finally:
        if remove: path.unlink(missing_ok=True)


def resolve_import(relative):
    root=Path(os.environ.get('DATA_VIZ_IMPORT_ROOT',str(Path(__file__).resolve().parents[2]/'data'/'inbox'))).resolve()
    path=(root/relative).resolve()
    if not path.is_relative_to(root) or not path.exists(): raise HTTPException(422,'가져오기 디렉터리 안의 파일이나 폴더를 지정해 주세요.')
    if path.is_dir() and any(not item.resolve().is_relative_to(root) for item in path.rglob('*.parquet')): raise HTTPException(422,'디렉터리 밖을 가리키는 파일은 가져올 수 없습니다.')
    return path


def register_snapshot(name,path):
    root=Path(os.environ.get('DATA_VIZ_IMPORT_ROOT',str(Path(__file__).resolve().parents[2]/'data'/'inbox'))).resolve()
    files=sorted(path.rglob('*.parquet')) if path.is_dir() else [path]
    if not files: raise HTTPException(422,'Parquet 파일이 없습니다.')
    snapshots=[]
    for item in files:
        resolved=item.resolve()
        if not resolved.is_relative_to(root): raise HTTPException(422,'허용된 가져오기 경로 밖의 파일입니다.')
        stat=resolved.stat();snapshots.append({'path':str(resolved.relative_to(root)),'size':stat.st_size,'mtime_ns':stat.st_mtime_ns})
    return storage.register(name,{'kind':'file','external_files':snapshots,'hive_partitioning':path.is_dir()})


def checked_paths(definition):
    root=Path(os.environ.get('DATA_VIZ_IMPORT_ROOT',str(Path(__file__).resolve().parents[2]/'data'/'inbox'))).resolve()
    paths=[]
    for item in definition['external_files']:
        path=(root/item['path']).resolve()
        if not path.is_relative_to(root): raise HTTPException(422,'허용된 가져오기 경로 밖의 파일입니다.')
        if not path.is_file(): raise HTTPException(409,'등록된 Parquet 파일이 변경 또는 삭제되었습니다. 다시 가져와 주세요.')
        stat=path.stat()
        if stat.st_size!=item['size'] or stat.st_mtime_ns!=item['mtime_ns']: raise HTTPException(409,'등록된 Parquet 스냅샷이 변경되었습니다. 다시 가져와 주세요.')
        paths.append(path)
    return paths
