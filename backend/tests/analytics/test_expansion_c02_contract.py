"""Central contracts for binary paired input and complete-pair chart means."""
import json
import pandas as pd
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from app import storage,sql_analysis
from app.analysis import AnalysisConfig,run
from app.charts import ChartConfig
from app.features.analytics.catalog import catalog
from app.features.analytics.feature_candidates import rank
from app.features.analytics.feature_policy import feature_policy
from app.features.analytics.preflight import check
from app.features.analytics.scope import policy
from app.features.visualization.contracts import validate,selection_roles
from app.main import app

@pytest.fixture(autouse=True)
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite')


def test_binary_policy_and_dumbbell_roles_are_explicit():
    config=AnalysisConfig(method='mcnemar')
    assert config.positive_category==''
    assert feature_policy('mcnemar')['mode']=='binary_paired'
    assert not policy(config)['sampling'] and policy(config)['sample_limit'] is None
    assert catalog()['parameter_controls']['methods']['mcnemar']['settings']==['positive_category']
    assert catalog()['input_roles']['mcnemar']['features']['ordered']==['before','after']
    cols={'group':'VARCHAR','a':'DOUBLE','b':'DOUBLE'}
    good=ChartConfig(kind='dumbbell',x='group',y='a',secondary_y='b',aggregation='mean')
    validate(good,cols)
    assert selection_roles(good,cols)==[('group','in')]
    for changes in [{'secondary_y':'a'},{'aggregation':'sum'},{'x_type':'value'},{'group':'group'}]:
        with pytest.raises(HTTPException):validate(good.model_copy(update=changes),cols)


def test_constant_binary_column_is_recommended_but_positive_not_inferred():
    cols=[{'name':'before','numeric':True,'dtype':'INTEGER','unique':1,'missing':0},{'name':'after','numeric':True,'dtype':'INTEGER','unique':2,'missing':0}]
    stats={'before':{'count':20,'unique_count':1,'min':0,'max':0},'after':{'count':20,'unique_count':2,'min':0,'max':1}}
    request=AnalysisConfig(method='mcnemar')
    result=rank(cols,stats,20,request)
    assert all(c['eligible'] for c in result['candidates'])
    assert set(result['selected'])=={'before','after'}
    assert request.positive_category==''


def test_discovery_public_preflight_and_both_execution_hooks():
    frame=pd.DataFrame({'before':[0]*5+[1]*15,'after':[0]*4+[1]+[0]*9+[1]*6})
    saved=storage.save('matched',frame)
    request=AnalysisConfig(method='mcnemar',features=['before','after'])
    with TestClient(app) as client:
        discovery=client.post(f"/api/datasets/{saved['id']}/analysis/validate",json=request.model_dump()).json()
    assert not discovery['valid'] and discovery['valid_rows']==20
    assert len(discovery['category_levels'])==2
    token=next(item['token'] for item in discovery['category_levels'] if json.loads(item['token'])==['number','1'])
    request=request.model_copy(update={'positive_category':token})
    assert check(saved['id'],request)['valid']
    sql=sql_analysis.run(saved['id'],request)
    direct=run(frame,request)
    assert sql['tables']==direct['tables']
    assert sql['used_rows']==20 and sql['automatic_selection']['eligible_rows']==20
    assert sql['provenance']['snapshot'] and not sql['sampled']


def test_mcnemar_full_aggregate_never_enters_generic_sampler(monkeypatch):
    def forbidden(*args,**kwargs):raise AssertionError('raw input/sampling forbidden')
    monkeypatch.setattr(sql_analysis,'run_frame',forbidden)
    import app.features.analytics.adaptive as adaptive
    monkeypatch.setattr(adaptive,'prepare_sql',forbidden)
    request=AnalysisConfig(method='mcnemar',features=['a','b'],positive_category='["number","1"]')
    source='SELECT (i%2)::INTEGER a, ((i//2)%2)::INTEGER b FROM range(120004) t(i)'
    profile={'rows':120004,'columns':[{'name':'a','numeric':True,'dtype':'INTEGER'},{'name':'b','numeric':True,'dtype':'INTEGER'}]}
    value=sql_analysis._run('unused',request,source_override=source,profile_override=profile)
    assert value['used_rows']==120004 and value['automatic_selection']['selected_rows']==120004
    assert sum(len(t['rows']) for t in value['tables'])<20
