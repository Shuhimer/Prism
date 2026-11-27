import copy
import sqlite3
import pandas as pd
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from app import storage, execution, managed_sources, relational
from app.main import app
from app.charts import ChartConfig
from app.cluster.context import scope
from app.features.metrics import service
from app.features.metrics.schemas import Definition
from app.query_models import JoinSpec
from ..support.managed_sources import source, create, refresh

client=TestClient(app)

@pytest.fixture
def data(tmp_path,monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'metrics.sqlite')
    return storage.save('Revenue',pd.DataFrame({'id':[1,2,3,4],'region':['East','West','East','West'],
        'revenue':[10.,20.,30.,40.],'cost':[1.,2.,3.,4.]}))['id']

def definition(data,**extra):
    return {'data_policy':'snapshot','name':'Revenue','dataset_id':data,'measure':'revenue','aggregation':'sum','unit':'USD','grain_columns':['id'],**extra}

def save(data,**extra):
    response=client.post('/api/metrics',json=definition(data,**extra))
    assert response.status_code==200,response.text
    return response.json()

@pytest.mark.parametrize('engine',['polars','duckdb'])
def test_real_chart_uses_pinned_definition_filters_and_interactive_filters(data,monkeypatch,engine):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',engine)
    metric=save(data,filters=[{'column':'region','operator':'in','values':['East']}])
    config={'kind':'bar','x':'region','y':'cost','aggregation':'max','metric':{'id':metric['id'],'version':1}}
    result=client.post(f'/api/datasets/{data}/chart',json=config)
    assert result.status_code==200,result.text
    body=result.json()
    assert sum(row['value'] for row in body['data'])==40
    assert body['metric']['measure']=='revenue' and body['metric']['unit']=='USD'
    assert body['metric']['version']==1 and body['metric']['grain_verified']
    config['cross_filters']=[{'column':'revenue','operator':'range','lower':20}]
    body=client.post(f'/api/datasets/{data}/chart',json=config).json()
    assert sum(row['value'] for row in body['data'])==30
    assert metric['rows']==4 and len(metric['columns'])==4


def test_definition_revisions_never_change_existing_chart_and_impact_is_visible(data):
    metric=save(data)
    config={'kind':'bar','x':'region','metric':{'id':metric['id'],'version':1}}
    response=client.put('/api/dashboards/metric-board',json={'name':'Report','widgets':[{'id':'chart','datasetId':data,'config':config}]})
    assert response.status_code==200,response.text
    changed=client.post(f"/api/metrics/{metric['id']}/versions",json=definition(data,aggregation='mean',expected_version=1))
    assert changed.status_code==200,changed.text
    assert changed.json()['version']==2
    assert client.post(f"/api/metrics/{metric['id']}/versions",json=definition(data,expected_version=1)).status_code==409
    old=client.get(f"/api/metrics/{metric['id']}/versions/1").json()
    assert old['aggregation']=='sum' and old['latest_version']==2
    result=client.post(f'/api/datasets/{data}/chart',json=config).json()
    assert sum(x['value'] for x in result['data'])==100
    impact=client.get(f"/api/metrics/{metric['id']}/impact").json()
    assert impact['assets']==[{'board_id':'metric-board','name':'Report','widget_id':'chart','metric_version':1}]
    config['metric']['version']=2
    assert sum(x['value'] for x in client.post(f'/api/datasets/{data}/chart',json=config).json()['data'])==50
    config['metric']['version']=99
    assert client.post(f'/api/datasets/{data}/chart',json=config).status_code==404


@pytest.mark.parametrize(('calculation','aggregation','operation'), [
    ('aggregate','sum','Adds measure values'), ('aggregate','count','Count counts non-null'),
    ('distinct_count','count','Distinct non-null'), ('ratio','sum','zero denominator is missing'),
])
def test_pinned_metric_receipt_matches_its_operation(data,calculation,aggregation,operation):
    metric=save(data,calculation=calculation,aggregation=aggregation,denominator='revenue' if calculation=='ratio' else '')
    assert operation in metric['scope_note']
    chart=client.post(f'/api/datasets/{data}/chart',json={'kind':'bar','x':'region','metric':{'id':metric['id'],'version':1}})
    assert chart.is_success,chart.text
    assert operation in chart.json()['metric']['scope_note']
    assert ('zero denominator is missing' in chart.json()['note']) == (calculation=='ratio')


def test_workspace_owner_and_missing_source_boundaries(data):
    metric=save(data)
    with scope('reader','local'):
        value=service.get(metric['id'],1)
        assert not value['can_edit']
        with pytest.raises(HTTPException) as error:
            service.save(Definition(**definition(data)),metric['id'],1)
        assert error.value.status_code==403
    with scope('local','foreign'):
        with pytest.raises(HTTPException) as error:service.get(metric['id'],1)
        assert error.value.status_code==404
    other=storage.save('Other',pd.DataFrame({'id':[1],'revenue':[9.],'region':['X']}))['id']
    mismatch=client.post(f'/api/datasets/{other}/chart',json={'kind':'bar','x':'region','metric':{'id':metric['id'],'version':1}})
    assert mismatch.status_code==422
    with storage.connect() as conn:conn.execute('DELETE FROM datasets WHERE id=?',(data,))
    with pytest.raises(HTTPException) as error:service.get(metric['id'],1)
    assert error.value.status_code==404


def test_count_mean_and_base_filter_are_typed_not_eval(data):
    metric=save(data,aggregation='count',measure='region',filter_column='region',filter_op='contains',filter_value='east')
    result=client.post(f'/api/datasets/{data}/chart',json={'kind':'bar','x':'region','metric':{'id':metric['id'],'version':1}})
    assert result.status_code==200,result.text
    assert sum(x['value'] for x in result.json()['data'])==2
    assert client.post('/api/metrics',json=definition(data,measure='sum(revenue); DROP TABLE datasets')).status_code==422
    assert client.post('/api/metrics',json=definition(data,sql='SELECT * FROM datasets')).status_code==422
    assert client.post('/api/metrics',json=definition(data,grain_columns=['region'])).status_code==422
    assert client.post(f'/api/datasets/{data}/chart',json={'kind':'scatter','x':'id','metric':{'id':metric['id'],'version':1}}).status_code==422


def test_join_fanout_requires_actual_unique_row_grain(data):
    dimensions=storage.save('Tags',pd.DataFrame({'id':[1,1,2],'tag':['A','B','C']}))['id']
    joined=relational.create_join(JoinSpec(left_id=data,right_id=dimensions,keys=[{'left':'id','right':'id'}],relationship='many_to_many'))['id']
    assert client.post('/api/metrics',json=definition(joined,grain_columns=[])).status_code==422
    result=client.post('/api/metrics',json=definition(joined,grain_columns=['id']))
    assert result.status_code==422 and 'unique' in result.json()['detail']


def test_managed_refresh_keeps_metric_old_physical_version(source):
    managed=create();assert refresh(managed['id'])['status']=='succeeded'
    metric=service.save(Definition(data_policy='snapshot',name='Value',dataset_id=managed['id'],measure='value',grain_columns=['id']))
    with sqlite3.connect(source) as conn:conn.execute('UPDATE facts SET value=value*10')
    assert refresh(managed['id'])['status']=='succeeded'
    config=ChartConfig(kind='bar',x='category',metric={'id':metric['id'],'version':1})
    result=execution.chart(managed['id'],config)
    assert sum(x['value'] for x in result['data'])==5
    assert result['provenance']['version_id']==metric['physical_version_id']
    current=execution.chart(managed['id'],ChartConfig(kind='bar',x='category',y='value'))
    assert sum(x['value'] for x in current['data'])==50
    changed=service.save(Definition(data_policy='snapshot',name='Value',dataset_id=managed['id'],measure='value',grain_columns=['id']),metric['id'],1)
    assert changed['physical_version_id']!=metric['physical_version_id']
    config.metric.version=2
    assert sum(x['value'] for x in execution.chart(managed['id'],config)['data'])==50


def test_metric_snapshot_requires_explicit_policy(data):
    body=definition(data)
    body.pop('data_policy')
    assert client.post('/api/metrics',json=body).status_code==422
    body['data_policy']='live'
    assert client.post('/api/metrics',json=body).status_code==422


def test_catalog_pagination_does_not_read_profiles_beyond_page(data,monkeypatch):
    one=save(data,name='One');two=save(data,name='Two');three=save(data,name='Three')
    original=service.get
    seen=[]
    def tracked(identifier,*args,**kwargs):
        seen.append(identifier)
        return original(identifier,*args,**kwargs)
    monkeypatch.setattr(service,'get',tracked)
    first=service.catalog(data,limit=1)
    assert len(seen)==1 and first['has_more'] and first['next_offset']==1
    second=service.catalog(data,limit=1,offset=first['next_offset'])
    assert len(seen)==2 and second['metrics'][0]['id']!=first['metrics'][0]['id']
    assert second['total_is_page']


def test_retained_metric_protects_data_but_explicit_cascade_can_detach(data):
    from app import accounts,assets
    save(data)
    with accounts.connection() as conn:
        assert assets.reference_reason(conn,data)=='metric_reference'
        assert assets.reference_reason(conn,data,ignore_inputs=True) is None


def test_agent_discovers_uses_exact_metric_and_creates_real_chart(data,monkeypatch):
    from app import agent
    from ..support.agent import tool
    monkeypatch.setenv('PRISM_AI_BASE_URL','https://provider.invalid/v1')
    monkeypatch.setenv('PRISM_AI_API_KEY','secret-key')
    monkeypatch.setenv('PRISM_AI_MODEL','test-model')
    metric=save(data,filters=[{'column':'region','operator':'in','values':['East']}])
    stages=[]
    def provider(messages,tools,*_):
        stages.append(1)
        names={item['function']['name'] for item in tools}
        assert {'list_metrics','get_metric','use_metric'}<=names
        if len(stages)==1:return {'tool_calls':[tool('list_metrics',{'dataset_id':data})]}
        if len(stages)==2:return {'tool_calls':[tool('get_metric',{'metric_id':metric['id'],'version':1})]}
        if len(stages)==3:return {'tool_calls':[tool('use_metric',{'metric_id':metric['id'],'version':1,'chart':{'kind':'bar','x':'region'}})]}
        result=__import__('json').loads(next(m['content'] for m in reversed(messages) if m['role']=='tool'))
        assert result['chart']['metric']=={'id':metric['id'],'version':1}
        return {'tool_calls':[tool('apply_visualization',{'type':'chart','dataset_id':data,'title':'Saved revenue',
            'reason':'Use the requested saved metric','charts':[result['chart']]})]}
    monkeypatch.setattr(agent,'provider',provider)
    reply=agent.chat({'message':'Create a revenue chart with the saved metric','context':{'page':'builder','dataset_id':data,'text':'Current source'},'apply_changes':True})
    chart=reply['proposals'][0]['charts'][0]
    result=execution.chart(data,ChartConfig(**chart))
    assert sum(x['value'] for x in result['data'])==40
    assert any(x['kind']=='metric' and x['id']==metric['id'] and x['revision']==1 for x in reply['task_references']['references'])
    assert len(stages)==4


def test_cascade_preview_warns_metric_impact_and_deletes_without_latest_substitution(data):
    metric=save(data)
    preview=client.get(f'/api/assets/dataset/{data}/deletion-preview?cascade=true')
    assert preview.status_code==200,preview.text
    value=preview.json()
    assert not value['blocked']
    assert value['metrics']==[{'id':metric['id'],'version':1,'name':'Revenue'}]
    removed=client.request('DELETE',f'/api/assets/dataset/{data}',json={'cascade_descendants':True,'reference_token':value['token']})
    assert removed.status_code==200,removed.text
    assert client.get(f"/api/metrics/{metric['id']}/versions/1").status_code==410
    assert client.get('/api/metrics').status_code==200
    from app import accounts,assets
    with accounts.connection() as conn:assert assets.reference_reason(conn,data) is None


def test_relationship_snapshot_is_descriptive_and_reauthorized(data):
    from app.features.relationships import service as relationships
    from app.features.relationships.schemas import Graph
    other=storage.save('Descriptions',pd.DataFrame({'key':[1,2,3,4],'label':['A','B','C','D']}))['id']
    graph=relationships.save(Graph(relationships=[{'id':'link','source':data,'target':other,
        'keys':[{'source':'id','target':'key'}],'direction':'forward','cardinality':'one_to_one'}]))
    metric=save(data,relationship_ids=['link'])
    assert metric['dataset_pins']=={data:data}
    assert metric['relationship_snapshot'][0]['direction']=='forward'
    changed=graph.model_copy(deep=True)
    changed.relationships[0].direction='reverse'
    relationships.save(changed)
    assert service.get(metric['id'],1)['relationship_snapshot'][0]['direction']=='forward'
    with storage.connect() as conn:conn.execute('DELETE FROM datasets WHERE id=?',(other,))
    with pytest.raises(HTTPException) as error:service.get(metric['id'],1)
    assert error.value.status_code==404

@pytest.mark.parametrize('backend',['polars','duckdb'])
def test_ratio_is_ratio_of_aggregates_and_distinct_is_exact(data,monkeypatch,backend):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',backend)
    ratio=save(data,calculation='ratio',denominator='cost')
    result=client.post(f'/api/datasets/{data}/chart',json={'kind':'bar','x':'region','y':'revenue','metric':{'id':ratio['id'],'version':1}})
    assert result.status_code==200,result.text
    assert [r['value'] for r in result.json()['data']]==[10,10]
    distinct=save(data,calculation='distinct_count',measure='region',grain_columns=[])
    result=client.post(f'/api/datasets/{data}/chart',json={'kind':'bar','x':'region','y':'region','aggregation':'count','metric':{'id':distinct['id'],'version':1}})
    assert result.status_code==200,result.text
    assert [r['value'] for r in result.json()['data']]==[1,1]


def test_zero_denominator_is_missing_and_ratio_regroups_correctly(data):
    dataset=storage.save('ratios',pd.DataFrame({'g':['a','a','b'],'n':[1.,9.,5.],'d':[1.,99.,0.]}))['id']
    metric=save(dataset,calculation='ratio',measure='n',denominator='d',grain_columns=[])
    result=execution.chart(dataset,ChartConfig(kind='bar',x='g',y='n',metric={'id':metric['id'],'version':1}))
    values={r['label']:r['value'] for r in result['data']}
    assert values['a']==pytest.approx(.1) and values['b'] is None
