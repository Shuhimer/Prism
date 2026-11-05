import sqlite3
import pytest
from fastapi.testclient import TestClient
from app import storage
from app.main import app

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite3')
    with TestClient(app) as client:yield client


def database(tmp_path,kind):
    path=tmp_path/('input.'+kind)
    if kind=='sqlite':connection=sqlite3.connect(path)
    else:
        import duckdb
        connection=duckdb.connect(str(path))
    try:
        connection.execute('CREATE TABLE sales(id INTEGER,amount DOUBLE)')
        connection.execute('INSERT INTO sales VALUES(1,12.5),(2,30.5)')
        connection.execute('CREATE TABLE customers(id INTEGER)')
        connection.execute('CREATE VIEW hidden_view AS SELECT * FROM sales')
        if kind=='sqlite':connection.commit()
    finally:connection.close()
    return path

