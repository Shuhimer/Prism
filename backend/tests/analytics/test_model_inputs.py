"""Empty managed results fail cleanly without leaking derived assets or files."""
import pandas as pd
import pytest
from fastapi import HTTPException
from app import storage,models
from app.analysis import AnalysisConfig


def test_empty_managed_inference_is_a_validation_error_and_leaves_no_outputs(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.db')
    source=storage.save('training',pd.DataFrame({'x':[1.,2.,3.,4.,5.,6.],'z':[2.,3.,4.,5.,6.,7.],'y':[3.,5.,7.,9.,11.,13.]}))
    trained=models.train(source['id'],AnalysisConfig(method='regression',features=['x','z'],target='y'))
    path=tmp_path/'files'/'empty.parquet';pd.DataFrame({'x':pd.Series([],dtype='float64'),'z':pd.Series([],dtype='float64')}).to_parquet(path,index=False)
    empty=storage.register('empty managed result',{'kind':'file','path':'files/empty.parquet'},allow_empty=True)
    with storage.connect() as conn:before=conn.execute('SELECT count(*) FROM datasets').fetchone()[0]
    before_files=set(tmp_path.rglob('*.parquet'))
    with pytest.raises(HTTPException) as error:models.predict(trained['model_id'],empty['id'])
    assert error.value.status_code==422
    with storage.connect() as conn:assert conn.execute('SELECT count(*) FROM datasets').fetchone()[0]==before
    assert set(tmp_path.rglob('*.parquet'))==before_files
