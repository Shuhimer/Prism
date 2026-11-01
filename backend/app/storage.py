"""Local SQLite dataset catalog. No network services or credentials required."""
import io
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pandas as pd
from fastapi import HTTPException

from .ingestion import profile

DB_PATH = Path(os.environ.get('DATA_VIZ_DATA_DIR', str(Path(__file__).resolve().parents[1] / '.local'))) / 'workspace.sqlite3'


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=20)
    con.execute('CREATE TABLE IF NOT EXISTS datasets (id TEXT PRIMARY KEY, name TEXT NOT NULL, created_at TEXT NOT NULL, rows INTEGER, columns INTEGER, content BLOB NOT NULL)')
    return con


def save(name: str, frame: pd.DataFrame):
    identifier = uuid4().hex
    created = datetime.now(timezone.utc).isoformat()
    data = io.BytesIO()
    frame.to_parquet(data, index=False)
    with connect() as con:
        con.execute('INSERT INTO datasets VALUES (?, ?, ?, ?, ?, ?)', (identifier, name, created, len(frame), len(frame.columns), data.getvalue()))
    return {'id': identifier, 'name': name, 'created_at': created, **profile(frame)}


def list_datasets():
    with connect() as con:
        rows = con.execute('SELECT id, name, created_at, rows, columns FROM datasets ORDER BY created_at DESC').fetchall()
    return [dict(zip(['id', 'name', 'created_at', 'rows', 'column_count'], row)) for row in rows]


def load(identifier: str):
    with connect() as con:
        row = con.execute('SELECT name, created_at, content FROM datasets WHERE id = ?', (identifier,)).fetchone()
    if not row:
        raise HTTPException(404, '데이터셋이 없습니다. 파일을 다시 업로드해 주세요.')
    return row[0], row[1], pd.read_parquet(io.BytesIO(row[2]))
