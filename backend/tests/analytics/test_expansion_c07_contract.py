"""One native ordered cohort across SQL/frame/chart/preflight, without random adapters."""
import numpy as np
import pandas as pd
import pytest
from fastapi import HTTPException
from app import storage,sql_analysis
from app.analysis import AnalysisConfig,run
from app.features.analytics.preflight import check

@pytest.fixture(autouse=True)
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')


def spec(**changes):
    values={'method':'seasonal_decompose','features':['y'],'order_column':'t','hyperparameters':{'seasonal_period':4}}
    values.update(changes)
    return AnalysisConfig(**values)


def test_ordered_dispatch_bypasses_random_adapter_and_scenario_cache(monkeypatch):
    from app.features.analytics import adaptive,scenarios
    monkeypatch.setattr(adaptive,'prepare_sql',lambda *a,**k:pytest.fail('ordered series must not use random/adaptive SQL'))
    monkeypatch.setattr(adaptive,'prepare_frame',lambda *a,**k:pytest.fail('ordered series must not use generic frame adaptation'))
    monkeypatch.setattr(scenarios,'saved_result',lambda *a,**k:pytest.fail('unsupported workflow must reject before saved scenario shortcut'))
    frame=pd.DataFrame({'t':range(24),'y':np.tile([7.,9.,11.,13.],6)})
    saved=storage.save('seasonal',frame)
    for value in [sql_analysis.run(saved['id'],spec()),run(frame,spec())]:
        assert value['used_rows']==24 and value['source_rows']==24
        assert not value.get('sampled',False)
    for changes in [{'execution_mode':'sample'},{'persist_model':True},{'tuning':{'enabled':True}},{'scenario_run_id':'old','scenario':{'values':{'y':1.}}}]:
        with pytest.raises(HTTPException):sql_analysis.run(saved['id'],spec(**changes))


def test_public_catalog_contract_roles_and_no_lag_selection():
    from app.charts import ChartConfig
    from app.features.analytics.catalog import catalog
    from app.features.visualization.contracts import catalog as chart_catalog,selection_roles,validate
    entry=next(c for c in chart_catalog()['charts'] if c['kind']=='acf')
    assert entry['time_x'] and not entry['time_bucket']
    assert selection_roles(ChartConfig(kind='acf',x='t',y='y'),{'t':'BIGINT','y':'DOUBLE'})==[]
    roles=catalog()['feature_policies']['seasonal_decompose']
    assert roles['mode']=='ordered' and roles['minimum']==roles['maximum']==1
    with pytest.raises(HTTPException):validate(ChartConfig(kind='acf',x='t',y='y',group='g'),{'t':'BIGINT','y':'DOUBLE','g':'VARCHAR'})


def test_filtered_order_cohort_keeps_full_scope_semantics():
    from app.query_models import CrossFilter
    saved=storage.save('ordered-window',pd.DataFrame({'t':range(20),'y':[np.nan]*4+list(np.tile([7.,9.,11.,13.],4))}))
    request=spec(hyperparameters={'seasonal_period':4,'series_window_rows':12})
    before=check(saved['id'],request)
    assert before['valid'],before
    result=sql_analysis.run(saved['id'],request,[CrossFilter(column='t',operator='range',lower=8,upper=19)])
    assert result['source_rows']==result['used_rows']==12
    assert not result.get('sampled',False)


def test_preflight_does_not_decompose_and_million_source_is_bounded(monkeypatch):
    from app.features.analytics import seasonal_decomposition as module
    saved=storage.save('preflight-only',pd.DataFrame({'t':range(24),'y':np.tile([7.,9.,11.,13.],6)}))
    original=module._decompose_values
    monkeypatch.setattr(module,'_decompose_values',lambda *a,**k:pytest.fail('preflight must not calculate decomposition'))
    assert check(saved['id'],spec())['valid']
    monkeypatch.setattr(module,'_decompose_values',original)
    monkeypatch.setattr(sql_analysis,'run_frame',lambda *a,**k:pytest.fail('ordered SQL hook must not materialize the unbounded source'))
    source='SELECT i t,(10+sin(i*.2))::DOUBLE y FROM range(1000000) r(i)'
    profile={'rows':1000000,'columns':[{'name':'t','numeric':True,'dtype':'BIGINT'},{'name':'y','numeric':True,'dtype':'DOUBLE'}]}
    value=sql_analysis._run('unused',spec(),source_override=source,profile_override=profile)
    assert value['source_rows']==1000000 and value['used_rows']==100000
    cohort=value['decomposition']['scope']
    assert cohort['older_rows']==900000 and cohort['window_start']=='900000'
    assert not value['sampled'] and value['automatic_selection']['strategy']=='latest'
    assert 'eligible_rows' not in value['automatic_selection']
    assert len({point['x'] for point in value['plot']['data']})<=2000
    assert len(value['plot']['data'])<=4000  # observed and trend share one thinned coordinate cohort
    assert all('FROM range' not in str(v) for v in value['parameters'].values())
