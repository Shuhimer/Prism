"""Virtual joins must not create matches by rounding integer/decimal keys."""
from decimal import Decimal
import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from fastapi import HTTPException
from app import storage,relational,execution
from app.query_models import JoinSpec,JoinKey,TableQuery

@pytest.fixture(autouse=True)
def catalog(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite3')
    monkeypatch.setenv('DATA_VIZ_MODE','local')

def source(name,array):
    folder=storage.catalog_path().parent/'files';folder.mkdir(exist_ok=True)
    path=folder/(name+'.parquet');pq.write_table(pa.table({'key':array,'value':[name]*len(array)}),path)
    return storage.register(name,{'kind':'file','path':str(path.relative_to(storage.catalog_path().parent))})

def join(left,right):
    return relational.create_join(JoinSpec(name='Precision join',left_id=left['id'],right_id=right['id'],keys=[JoinKey(left='key',right='key')],how='inner'))

@pytest.mark.parametrize('left_values,right_values',[
    (pa.array([9007199254740993],type=pa.int64()),pa.array([9007199254740992.0],type=pa.float64())),
    (pa.array([Decimal('0.10000000000000000001')],type=pa.decimal128(38,20)),pa.array([0.1],type=pa.float64())),
    (pa.array([Decimal('0.1')],type=pa.decimal128(10,2)),pa.array([Decimal('0.1')],type=pa.decimal128(12,4))),
])
def test_lossy_numeric_key_families_are_rejected_before_registration(left_values,right_values):
    left,right=source('left',left_values),source('right',right_values);before={row['id'] for row in storage.list_datasets()}
    with pytest.raises(HTTPException) as error:join(left,right)
    assert error.value.status_code==422 and 'lossy' in error.value.detail
    assert {row['id'] for row in storage.list_datasets()}==before

@pytest.mark.parametrize('backend',['polars','duckdb'])
@pytest.mark.parametrize('a,b',[(pa.int32(),pa.int64()),(pa.float32(),pa.float64()),(pa.decimal128(10,2),pa.decimal128(10,2))])
def test_exact_numeric_widening_and_same_decimal_remain_queryable(backend,a,b,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',backend)
    values=[Decimal('1.0'),Decimal('2.0')] if pa.types.is_decimal(a) else [1,2]
    left,right=source('left',pa.array(values,type=a)),source('right',pa.array(values,type=b))
    result=join(left,right);assert execution.query(result['id'],TableQuery())['total_rows']==2
