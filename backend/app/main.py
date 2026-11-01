"""Local development API: bounded CSV uploads and numeric summaries."""

import io
import json
import math

import pandas as pd
from fastapi import FastAPI, HTTPException, UploadFile

app = FastAPI(title="Data Visualization API", version="0.1.0")
MAX_BYTES = 5 * 1024 * 1024
MAX_ROWS = 50_000
MAX_COLUMNS = 100


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/analyze")
async def analyze(file: UploadFile):
    try:
        content = await file.read(MAX_BYTES + 1)
    finally:
        await file.close()
    if len(content) > MAX_BYTES:
        raise HTTPException(413, "CSV 파일은 5 MiB 이하여야 합니다.")
    try:
        frame = pd.read_csv(io.BytesIO(content), encoding="utf-8-sig", nrows=MAX_ROWS + 1)
    except (UnicodeDecodeError, pd.errors.ParserError, pd.errors.EmptyDataError, ValueError):
        raise HTTPException(422, "헤더가 있는 UTF-8 CSV 파일을 선택해 주세요.") from None
    if len(frame) > MAX_ROWS or len(frame.columns) > MAX_COLUMNS:
        raise HTTPException(422, "CSV는 50,000행, 100열 이하로 준비해 주세요.")
    if frame.empty:
        raise HTTPException(422, "분석할 데이터 행이 없습니다.")

    numeric = frame.select_dtypes(include="number")
    summary = []
    for name in numeric.columns:
        values = numeric[name].replace([float("inf"), float("-inf")], float("nan"))
        stats = {}
        for key, value in {"mean": values.mean(), "min": values.min(), "max": values.max()}.items():
            stats[key] = float(value) if pd.notna(value) and math.isfinite(value) else None
        summary.append({"column": str(name), "count": int(values.count()), **stats})

    # pandas normalizes NaN, Infinity and missing cells to JSON null.
    preview = json.loads(frame.head(100).to_json(orient="records", force_ascii=False))
    return {
        "rows": len(frame),
        "columns": [{"name": str(name), "dtype": str(dtype), "missing": int(frame[name].isna().sum())}
                    for name, dtype in frame.dtypes.items()],
        "summary": summary,
        "preview": preview,
    }
