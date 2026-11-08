"""Scalar metadata classifiers must not revive unsupported nested legacy types."""
import pytest
from app.engine import numeric,temporal

@pytest.mark.parametrize('dtype',['BIGINT[]','DOUBLE[]','INT64[3]','DECIMAL(12,2)[]','TIMESTAMP[]','DATE[4]','LIST(INT64)','STRUCT(a INT)'])
def test_nested_types_are_neither_numeric_nor_temporal(dtype):
    assert not numeric(dtype)
    assert not temporal(dtype)

@pytest.mark.parametrize('dtype',['INT64','BIGINT','DOUBLE','DECIMAL(12,2)','NUMERIC(38,10)','UINT32','FLOAT64'])
def test_scalar_numeric_support_is_preserved(dtype):
    assert numeric(dtype)

@pytest.mark.parametrize('dtype',['DATE','TIMESTAMP','TIMESTAMP WITH TIME ZONE','TIMESTAMP_NS'])
def test_scalar_temporal_support_is_preserved(dtype):
    assert temporal(dtype)

@pytest.mark.parametrize('engine',['polars','duckdb'])
def test_binary_parquet_registration_has_json_safe_consistent_preview(engine,tmp_path,monkeypatch):
    import json
    import polars as pl
    from decimal import Decimal
    from app import imports,storage
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',engine)
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'binary.sqlite')
    path=tmp_path/'binary.parquet'
    pl.DataFrame({'amount':[Decimal('1.23'),None,Decimal('2.34')],'binary':[b'ab',None,b'\x00\xff']}).write_parquet(path)
    result=imports.ingest('binary.parquet',path,remove=True)
    assert [r['binary'] for r in result['preview']]==['6162',None,'00ff']
    json.dumps(result,allow_nan=False)
    assert result['rows']==3 and next(c for c in result['columns'] if c['name']=='binary')['numeric'] is False
