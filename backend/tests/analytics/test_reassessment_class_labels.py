"""Preflight class choices must match actual fitted-label normalization."""
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app import storage
from app.main import app
from ..support.analysis_jobs import complete


@pytest.mark.parametrize('engine',['duckdb','polars'])
@pytest.mark.parametrize('kind,positive',[('bool','False'),('integer','0'),('float','0.0'),('signed_zero','-0.0')])
def test_preflight_fitted_classes_match_native_target_types(tmp_path,monkeypatch,engine,kind,positive):
    monkeypatch.setenv('DATA_VIZ_MODE','local');monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',engine)
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'class-types.sqlite3')
    target={'bool':[False]*40+[True]*40,'integer':[0]*40+[1]*40,
            'float':[0.]*40+[1.]*40,'signed_zero':[-0.]*40+[0.]*40}[kind]
    with TestClient(app) as client:
        dataset=storage.save('native target labels',pd.DataFrame({'x':np.arange(80,dtype=float),'target':target}))['id']
        config={'method':'logistic_classification','features':['x'],'target':'target','classification_positive_class':positive}
        checked=client.post(f'/api/datasets/{dataset}/analysis/validate',json=config)
        job=complete(client,client.post(f'/api/datasets/{dataset}/analysis?background=true',json=config))
        source=job['result']['analysis']
        assert checked.status_code==200 and checked.json()['valid'],checked.text
        assert {level['label'] for level in checked.json()['class_levels']}==set(source['plot']['labels'])
        assert checked.json()['positive_class']==source['classification']['positive_class']==positive
