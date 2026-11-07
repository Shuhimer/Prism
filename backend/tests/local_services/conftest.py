import os
import pytest
from fastapi.testclient import TestClient
from app import storage
from app.main import app

@pytest.fixture(autouse=True)
def local_opt_in():
    if os.environ.get('PRISM_RUN_LOCAL_SERVICES')!='1':pytest.skip('Opt in with PRISM_RUN_LOCAL_SERVICES=1; creates disposable local services')

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'qa.sqlite3')
    with TestClient(app) as value:yield value
