"""Every preview table keeps exact cells before JSON's browser-number boundary."""
from decimal import Decimal
import pandas as pd
from app import preparation,storage
from app.features.connections.query.execution import run
from ..support.database_files import client


def test_gui_preview_preserves_decimal_and_large_integer_cells(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.db')
    source=storage.save('precision preview',pd.DataFrame({'amount':[Decimal('0.10000000000000000001')]*3,'id':pd.Series([9007199254740992,9007199254740993,9007199254740994],dtype='int64')}))
    result=preparation.run(source['id'],preparation.Recipe(name='Preview',expected_version=source['id'],steps=[{'kind':'calculate','output':'one','expression':'1'}]).model_dump(),True)
    assert result['rows'][1]['amount']=='0.10000000000000000001'
    assert result['rows'][1]['id']=='9007199254740993'


def test_real_sql_preview_preserves_exact_driver_decimal_and_bigint(client,tmp_path):
    import duckdb
    path=tmp_path/'precise.duckdb'
    with duckdb.connect(str(path)) as conn:
        conn.execute('CREATE TABLE sales(id BIGINT, amount DECIMAL(38,20))')
        conn.execute('INSERT INTO sales VALUES (?,?)',[9007199254740993,Decimal('0.10000000000000000001')])
    uploaded=client.post('/api/admin/connections/files',data={'alias':'precise','kind':'duckdb'},files={'file':(path.name,path.read_bytes())});assert uploaded.status_code==200,uploaded.text
    result=run({'connection':'precise','sql':'SELECT id,amount FROM main.sales'},preview=True)
    assert result['rows'][0]=={'id':'9007199254740993','amount':'0.10000000000000000001'}
