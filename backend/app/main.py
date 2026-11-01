"""Local-first visual analysis workspace API."""
import io
import json
from urllib.parse import quote

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import Response
from starlette.concurrency import run_in_threadpool

from . import storage
from .analysis import AnalysisConfig, run
from .charts import ChartConfig, prepare
from .ingestion import profile, read_upload

app = FastAPI(title='Prism · Data Workspace API', version='0.2.0')
# Keep the starter endpoint's original upload limit and response contract.
MAX_BYTES = 5 * 1024 * 1024


@app.get('/api/health')
def health():
    return {'status': 'ok'}


@app.post('/api/analyze')
async def analyze(file: UploadFile):
    _, frame = await read_upload(file, max_bytes=MAX_BYTES)
    return profile(frame)


@app.get('/api/datasets')
def datasets():
    return storage.list_datasets()


@app.post('/api/datasets')
async def upload_dataset(file: UploadFile):
    filename, frame = await read_upload(file)
    return await run_in_threadpool(storage.save, filename, frame)


@app.post('/api/demo')
def demo():
    rng = np.random.default_rng(42)
    n = 240
    categories = np.array(['Analytics', 'Platform', 'Consulting', 'Support'])
    regions = np.array(['Seoul', 'Busan', 'Tokyo', 'Singapore'])
    cost = rng.normal(150, 35, n).clip(30)
    revenue = cost * rng.uniform(1.3, 2.5, n)
    frame = pd.DataFrame({'date': pd.date_range('2026-01-01', periods=n).strftime('%Y-%m-%d'), 'category': categories[np.arange(n) % 4], 'region': regions[rng.integers(0, 4, n)], 'revenue': revenue.round(2), 'cost': cost.round(2), 'orders': rng.integers(8, 65, n), 'satisfaction': rng.normal(4.1, .45, n).clip(1, 5).round(2)})
    return storage.save('비즈니스 샘플 · 2026', frame)


@app.get('/api/datasets/{identifier}')
def dataset(identifier: str):
    name, created, frame = storage.load(identifier)
    return {'id': identifier, 'name': name, 'created_at': created, **profile(frame)}


@app.post('/api/datasets/{identifier}/chart')
def chart(identifier: str, config: ChartConfig):
    _, _, frame = storage.load(identifier)
    return prepare(frame, config)


@app.post('/api/datasets/{identifier}/analysis')
def analysis(identifier: str, config: AnalysisConfig):
    _, _, frame = storage.load(identifier)
    try:
        return run(frame, config)
    except (ValueError, np.linalg.LinAlgError) as exc:
        raise HTTPException(422, '선택한 데이터로 분석을 계산할 수 없습니다. 변수의 변동, 유효 행 수와 매개변수를 확인해 주세요.') from exc


@app.get('/api/datasets/{identifier}/export')
def export_data(identifier: str, format: str = 'csv'):
    name, _, frame = storage.load(identifier)
    out = io.BytesIO()
    if format == 'csv':
        # Neutralize spreadsheet formulas when exporting uploaded text.
        safe = frame.copy()
        for col in safe.select_dtypes(include=['object', 'string']):
            safe[col] = safe[col].map(lambda value: "'" + value if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@', '\t', '\r')) else value)
        content = safe.to_csv(index=False).encode('utf-8-sig')
        mime = 'text/csv; charset=utf-8'
    elif format == 'json':
        content = frame.to_json(orient='records', force_ascii=False, date_format='iso').encode()
        mime = 'application/json'
    elif format == 'parquet':
        frame.to_parquet(out, index=False)
        content, mime = out.getvalue(), 'application/vnd.apache.parquet'
    elif format == 'xlsx':
        with pd.ExcelWriter(out, engine='openpyxl') as writer:
            frame.to_excel(writer, index=False, sheet_name='Data')
            for row in writer.sheets['Data'].iter_rows():
                for cell in row:
                    if cell.data_type == 'f':
                        cell.data_type = 's'
        content, mime = out.getvalue(), 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    else:
        raise HTTPException(422, '지원하는 내보내기 형식: csv, json, parquet, xlsx')
    filename = quote(f'{name.rsplit(".", 1)[0]}.{format}')
    return Response(content, media_type=mime, headers={'Content-Disposition': f"attachment; filename*=UTF-8''{filename}"})
