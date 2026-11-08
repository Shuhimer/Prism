"""No numeric measure is invented for categorical mosaic populations."""
import pandas as pd
import pytest
from fastapi import HTTPException
from app import storage,sql_charts,polars_charts
from app.charts import ChartConfig
from app.features.visualization.contracts import catalog,validate,selection_roles

@pytest.fixture(autouse=True)
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')


def test_mosaic_roles_do_not_require_numeric_y():
    columns={'a':'VARCHAR','b':'BOOLEAN'}
    config=ChartConfig(kind='mosaic',x='a',group='b',x_type='category')
    validate(config,columns)
    assert selection_roles(config,columns)==[('a','in'),('b','in')]
    meta=next(item for item in catalog()['charts'] if item['kind']=='mosaic')
    assert meta['required_extra']==['group']
    assert not meta['contingency_contract']['numeric_y_required']
    with pytest.raises(HTTPException):validate(config.model_copy(update={'group':'a'}),columns)
    for dtype in ['DATE','TIMESTAMP','INTEGER[]','BLOB']:
        with pytest.raises(HTTPException):validate(config,{'a':'VARCHAR','b':dtype})


def test_one_level_mosaic_is_descriptive_and_both_entrypoints_agree():
    saved=storage.save('one-axis',pd.DataFrame({'a':['only','only','only',None],'b':['X','Y','Y','X']}))
    config=ChartConfig(kind='mosaic',x='a',group='b')
    sql=sql_charts.prepare(saved['id'],config)
    frame=polars_charts.prepare(saved['id'],config)
    assert sql['data']==frame['data'] and sql['selections']==frame['selections']
    assert sql['mosaic']['valid_rows']==3 and sql['mosaic']['excluded_rows']==1
    assert sum(r['count'] for r in sql['data'])==3
    assert sum((r['x1']-r['x0'])*(r['y1']-r['y0']) for r in sql['data'])==pytest.approx(1)
    for selection in sql['selections']:
        assert {c['column'] for c in selection['conditions']}=={'a','b'}
