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
MAX_COLUMNS = 100


def records(frame: pd.DataFrame):
    return json.loads(frame.to_json(orient='records', force_ascii=False, date_format='iso'))


def parse(content: bytes, filename: str) -> pd.DataFrame:
    suffix = Path(filename).suffix.lower()
    try:
        stream = io.BytesIO(content)
        if suffix == '.csv':
            frame = pd.read_csv(stream, encoding='utf-8-sig', nrows=MAX_ROWS + 1)
        elif suffix == '.json':
            obj = json.loads(content.decode('utf-8-sig'))
            if not isinstance(obj, list) or not all(isinstance(row, dict) for row in obj):
                raise ValueError('JSON must be an array of records')
            frame = pd.DataFrame(obj)
            if any(isinstance(value, (list, dict)) for row in obj for value in row.values()):
                raise ValueError('Nested JSON is not a table')
        elif suffix in {'.xlsx', '.xls'}:
            frame = pd.read_excel(stream, nrows=MAX_ROWS + 1, engine='openpyxl' if suffix == '.xlsx' else 'xlrd')
        elif suffix == '.parquet':
            file = pq.ParquetFile(stream)
            if file.metadata.num_rows > MAX_ROWS or len(file.schema_arrow.names) > MAX_COLUMNS:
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
        raise HTTPException(422, '파일을 읽을 수 없습니다. UTF-8 CSV, JSON 레코드 배열, 일반 표 형태의 Parquet 또는 Excel 첫 시트를 확인해 주세요. 최대 50,000행·100열입니다.') from exc
    if frame.empty or len(frame) > MAX_ROWS or len(frame.columns) > MAX_COLUMNS:
        raise HTTPException(422, '데이터는 1~50,000행, 1~100열이어야 합니다.')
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
        for name in frame], 'summary': summary, 'preview': records(frame.head(100))}
