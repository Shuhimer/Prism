"""Bounded tabular file readers shared by upload and analysis."""
import io
import json
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from starlette.concurrency import run_in_threadpool
from fastapi import HTTPException, UploadFile

MAX_BYTES = 20 * 1024 * 1024
MAX_ROWS = 50_000
MAX_PARSED_CELLS = 2_000_000
MAX_FRAME_BYTES = 128 * 1024 * 1024


def records(frame: pd.DataFrame):
    return json.loads(frame.to_json(orient='records', force_ascii=False, date_format='iso'))


def parse(content: bytes, filename: str) -> pd.DataFrame:
    suffix = Path(filename).suffix.lower()
    try:
        stream = io.BytesIO(content)
        if suffix == '.csv':
            import csv
            header=next(csv.reader(io.StringIO(content.decode('utf-8-sig'))),[])
            chunk_rows=max(1,min(1000,200000//max(1,len(header))))
            pieces=[];cells=0;memory=0
            for chunk in pd.read_csv(stream,encoding='utf-8-sig',nrows=MAX_ROWS+1,chunksize=chunk_rows):
                cells+=chunk.size;memory+=int(chunk.memory_usage(index=True,deep=True).sum())
                if cells>MAX_PARSED_CELLS or memory>MAX_FRAME_BYTES: raise HTTPException(413,'빠른 분석의 메모리 예산을 초과했습니다. 데이터셋 업로드를 사용해 주세요.')
                pieces.append(chunk)
            frame=pd.concat(pieces,ignore_index=True) if pieces else pd.DataFrame()
        elif suffix == '.json':
            obj = json.loads(content.decode('utf-8-sig'))
            if not isinstance(obj, list) or not all(isinstance(row, dict) for row in obj):
                raise ValueError('JSON must be an array of records')
            names=set()
            for row in obj:
                names.update(row)
                if len(names)*len(obj)>MAX_PARSED_CELLS: raise HTTPException(413,'빠른 분석의 셀 예산을 초과했습니다. 데이터셋 업로드를 사용해 주세요.')
            if sum(len(row) for row in obj)>MAX_PARSED_CELLS: raise HTTPException(413,'빠른 분석의 셀 예산을 초과했습니다. 데이터셋 업로드를 사용해 주세요.')
            frame = pd.DataFrame(obj)
            if any(isinstance(value, (list, dict)) for row in obj for value in row.values()):
                raise ValueError('Nested JSON is not a table')
        elif suffix in {'.xlsx', '.xls'}:
            import sys
            if suffix=='.xlsx':
                import openpyxl
                book=openpyxl.load_workbook(stream,read_only=True,data_only=True)
                iterator=book.worksheets[0].iter_rows(values_only=True)
                close=book.close
            else:
                import xlrd
                book=xlrd.open_workbook(file_contents=content,on_demand=True)
                iterator=([cell.value for cell in row] for row in book.sheet_by_index(0).get_rows())
                close=book.release_resources
            try:
                header=next(iterator,[]);rows=[];memory=0
                for row in iterator:
                    if len(rows)>=MAX_ROWS+1: break
                    if (len(rows)+1)*len(header)>MAX_PARSED_CELLS: raise HTTPException(413,'빠른 분석의 셀 예산을 초과했습니다. 데이터셋 업로드를 사용해 주세요.')
                    memory+=sum(sys.getsizeof(value) for value in row)
                    if memory>MAX_FRAME_BYTES: raise HTTPException(413,'빠른 분석의 메모리 예산을 초과했습니다. 데이터셋 업로드를 사용해 주세요.')
                    rows.append(row)
                frame=pd.DataFrame(rows,columns=[str(name) if name is not None else f'Unnamed: {i}' for i,name in enumerate(header)])
            finally: close()
        elif suffix == '.parquet':
            file = pq.ParquetFile(stream)
            if file.metadata.num_rows*len(file.schema_arrow)>MAX_PARSED_CELLS: raise HTTPException(413,'빠른 분석의 셀 예산을 초과했습니다. 데이터셋 업로드를 사용해 주세요.')
            if file.metadata.num_rows > MAX_ROWS:
                raise ValueError('Too many rows or columns')
            # Check expanded size before decompressing a compact, oversized upload.
            if sum(file.metadata.row_group(i).total_byte_size for i in range(file.num_row_groups)) > 128 * 1024 * 1024:
                raise ValueError('Expanded parquet is too large')
            if any(pa.types.is_nested(field.type) for field in file.schema_arrow):
                raise ValueError('Nested parquet is not supported')
            frame = file.read().to_pandas()
        else:
            raise HTTPException(422, 'CSV, JSON, Parquet, Excel(.xlsx, .xls) 파일을 선택해 주세요.')
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(422, '파일을 읽을 수 없습니다. UTF-8 CSV, JSON 레코드 배열, 일반 표 형태의 Parquet 또는 Excel 첫 시트를 확인해 주세요. 최대 50,000행입니다.') from exc
    if frame.empty or len(frame) > MAX_ROWS :
        raise HTTPException(422, '데이터는 1~50,000행이어야 합니다.')
    if frame.size>MAX_PARSED_CELLS or int(frame.memory_usage(index=True,deep=True).sum())>MAX_FRAME_BYTES:
        raise HTTPException(413,'빠른 분석의 메모리 예산을 초과했습니다. 데이터셋 업로드를 사용해 주세요.')
    names = [str(name) for name in frame.columns]
    if len(set(names)) != len(names):
        raise HTTPException(422, '열 이름은 중복될 수 없습니다.')
    frame.columns = names
    for name in frame.select_dtypes(include='object'):
        frame[name] = frame[name].astype('string')
    return frame


async def read_upload(file: UploadFile, max_bytes: int = MAX_BYTES):
    filename = Path(file.filename or 'data.csv').name
    try:
        content = await file.read(max_bytes + 1)
    finally:
        await file.close()
    if len(content) > max_bytes:
        raise HTTPException(413, f'파일은 {max_bytes // 1024 // 1024} MiB 이하여야 합니다.')
    return filename, await run_in_threadpool(parse, content, filename)


def profile(frame: pd.DataFrame):
    from .engine import preview_window
    selected,limit,preview_meta=preview_window(frame.columns)
    numeric = frame.select_dtypes(include='number').replace([float('inf'), -float('inf')], float('nan'))
    summary = []
    for name in numeric:
        values = numeric[name]
        summary.append({'column': name, 'count': int(values.count()), **{
            key: None if pd.isna(value) or not abs(value) < float('inf') else float(value)
            for key, value in {'mean': values.mean(), 'min': values.min(), 'max': values.max()}.items()
        }})
    return {'rows': len(frame), 'columns': [
        {'name': name, 'dtype': str(frame[name].dtype), 'numeric': name in numeric,
         'missing': int(frame[name].isna().sum()), 'unique': int(frame[name].nunique())}
        for name in frame], 'summary': summary, 'preview': records(frame[selected].head(limit)), **preview_meta}
