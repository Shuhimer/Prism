import pytest
from fastapi.testclient import TestClient
from app.main import app
from app import storage
from app.features.relationships import service
from app.cluster.context import scope
client=TestClient(app)

@pytest.fixture
def data(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'workspace.sqlite3')
    ids=[]
    for name,content in [('customers','customer_id,region\n1,East\n2,West\n3,East\n'),('orders','client_key,amount,product_id\n1,10,100\n1,20,200\n2,30,100\n3,40,300\n,50,400\n'),('products','product_id,family\n100,A\n200,B\n300,C\n400,D\n')]:
        response=client.post('/api/datasets',files={'file':(name+'.csv',content.encode())});assert response.status_code==200,response.text
        ids.append(response.json()['id'])
    return ids

def edge(a,b,left,right,**kwargs):
    return {'id':a+b,'source':a,'target':b,'keys':[{'source':left,'target':right}],**kwargs}
def save(edges,revision=0):
    r=client.put('/api/relationships',json={'revision':revision,'relationships':edges});assert r.status_code==200,r.text
    return r.json()['revision']
def query(target,source,column='region',values=None,revision=1,**extra):
    return client.post(f'/api/datasets/{target}/query',json={'relationship_revision':revision,'related_filters':[{'dataset_id':source,'filters':[{'column':column,'operator':'in','values':values or ['East']}]}],**extra})

@pytest.mark.parametrize('backend',['polars','duckdb'])
def test_different_names_chart_table_and_duplicate_keys(data,monkeypatch,backend):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',backend)
    c,o,p=data;save([edge(c,o,'customer_id','client_key',direction='both')])
    r=query(o,c);assert r.status_code==200,r.text
    assert r.json()['total_rows']==3
    assert [x['amount'] for x in r.json()['rows']]==[10,20,40]
    r=client.post(f'/api/datasets/{o}/chart',json={'kind':'bar','x':'client_key','y':'amount','aggregation':'sum','relationship_revision':1,'related_filters':[{'dataset_id':c,'filters':[{'column':'region','operator':'in','values':['East']}]}]})
    assert r.status_code==200,r.text
    assert r.json()['source_rows']==3
    assert sum(x['value'] for x in r.json()['data'])==70
    reverse=query(c,o,'amount',['10','20']);assert reverse.status_code==200,reverse.text
    assert reverse.json()['total_rows']==1 # two selected orders do not multiply customers
    assert client.get(f'/api/datasets/{o}').json()['rows']==5
    assert client.post(f'/api/datasets/{o}/query',json={}).json()['total_rows']==5

@pytest.mark.parametrize('backend',['polars','duckdb'])
def test_multihop_empty_and_range(data,monkeypatch,backend):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',backend)
    c,o,p=data;save([edge(c,o,'customer_id','client_key'),edge(o,p,'product_id','product_id')])
    r=query(p,c);assert r.status_code==200,r.text
    assert {row['family'] for row in r.json()['rows']}=={'A','B','C'}
    assert query(p,c,values=['Unknown']).json()['total_rows']==0
    response=client.post(f'/api/datasets/{p}/chart',json={'kind':'bar','x':'family','y':'product_id','relationship_revision':1,'related_filters':[{'dataset_id':c,'filters':[{'column':'region','operator':'in','values':['Unknown']}]}]})
    assert response.status_code==200,response.text
    assert response.json()['empty']
    r=client.post(f'/api/datasets/{o}/query',json={'relationship_revision':1,'related_filters':[{'dataset_id':c,'filters':[{'column':'customer_id','operator':'range','lower':2,'upper':3}]}]})
    assert r.status_code==200,r.text
    assert r.json()['total_rows']==2
    assert query(c,o,'amount',['10']).status_code==422

def test_conflicts_types_cycles_and_authorization(data):
    c,o,p=data;edges=[edge(c,o,'customer_id','client_key'),edge(o,p,'product_id','product_id')];save(edges)
    assert client.put('/api/relationships',json={'revision':0,'relationships':edges}).status_code==409
    assert client.put('/api/relationships',json={'revision':1,'relationships':edges+[edge(p,c,'product_id','customer_id')]}).status_code==422
    assert client.put('/api/relationships',json={'revision':1,'relationships':[edge(c,o,'region','client_key')]}).status_code==422
    assert query(o,c,revision=0).status_code==409
    assert query(o,'foreign-dataset').status_code==422
    assert query(o,c,column='hidden').status_code==422
    with scope('tester','another-workspace'):assert service.read().relationships==[]

def test_recommendations_are_advisory(data):
    c,o,p=data
    r=client.post('/api/relationships/recommendations',json={'dataset_ids':[o,p]});assert r.status_code==200,r.text
    recommendation=r.json()['recommendations'][0]
    assert recommendation['source']==p
    assert recommendation['keys']==[{'source':'product_id','target':'product_id'}]
    assert client.get('/api/relationships').json()['relationships']==[]

@pytest.mark.parametrize('backend',['polars','duckdb'])
def test_composite_keys_and_nulls(data,monkeypatch,backend):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',backend)
    ids=[]
    for content in ['a,b,choice\n1,x,yes\n1,y,no\n2,x,yes\n,z,yes\n','c,d,value\n1,x,10\n1,y,20\n2,x,30\n,z,40\n']:
        r=client.post('/api/datasets',files={'file':('keys.csv',content.encode())});assert r.status_code==200,r.text;ids.append(r.json()['id'])
    a,b=ids;link=edge(a,b,'a','c');link['keys'].append({'source':'b','target':'d'});save([link])
    r=query(b,a,'choice',['yes']);assert r.status_code==200,r.text
    assert [row['value'] for row in r.json()['rows']]==[10,30]

@pytest.mark.parametrize('backend',['polars','duckdb'])
def test_two_sources_combine_and_and_table_view(data,monkeypatch,backend):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',backend)
    c,o,p=data;save([edge(c,o,'customer_id','client_key'),edge(p,o,'product_id','product_id')])
    r=client.post(f'/api/datasets/{o}/query',json={'relationship_revision':1,'related_filters':[{'dataset_id':c,'filters':[{'column':'region','operator':'in','values':['East']}]},{'dataset_id':p,'filters':[{'column':'family','operator':'in','values':['B','C']}]}],'sort':{'column':'amount','direction':'desc'},'limit':1,'offset':1})
    assert r.status_code==200,r.text
    assert r.json()['total_rows']==2
    assert r.json()['rows'][0]['amount']==20


def test_shared_relationships_accept_only_visible_columns(data):
    from app.cluster import shared_boards
    import hashlib
    c,o,p=data;save([edge(c,o,'customer_id','client_key')])
    board={'grant_id':'grant','workspace':'local','owner_subject':'local','name':'Report','revision':1,'widgets':[
        {'id':'customers','kind':'chart','datasetId':c,'config':{'kind':'bar','x':'region','y':'customer_id'}},
        {'id':'orders','kind':'table','datasetId':o,'config':{'title':'Orders'},'tableColumns':['amount']}]}
    public=shared_boards.sanitized(board)
    opaque=hashlib.sha256(('grant:'+c).encode()).hexdigest()
    assert public['relationshipRevision']==1
    assert public['relationshipRoutes'][0]['source']==opaque
    body=shared_boards.ChartBody(relationship_revision=1,related_filters=[{'dataset_id':opaque,'filters':[{'column':'region','operator':'in','values':['East']}]}])
    assert shared_boards.related_conditions(board,body)[0].dataset_id==c
    from fastapi import HTTPException
    body.related_filters[0].filters[0].column='hidden'
    with pytest.raises(HTTPException): shared_boards.related_conditions(board,body)
    body.related_filters[0].dataset_id=c
    with pytest.raises(HTTPException): shared_boards.related_conditions(board,body)


def test_queue_inputs_and_cache_are_relationship_aware(data):
    from app.features.relationships.execution import prepare_payload
    from app.cluster import cache
    c,o,p=data;save([edge(c,o,'customer_id','client_key'),edge(o,p,'product_id','product_id')])
    payload={'identifier':p,'spec':{'relationship_revision':1,'related_filters':[{'dataset_id':c,'filters':[{'column':'region','operator':'in','values':['East']}]}]}}
    prepared=prepare_payload('query',payload)
    assert {item['dataset_id'] for item in prepared['_relationship_inputs']}=={c,o,p}
    assert cache.fingerprint(None,'query',prepared) is None

@pytest.mark.parametrize('backend',['polars','duckdb'])
def test_same_source_conditions_apply_to_same_row(data,monkeypatch,backend):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',backend)
    source=client.post('/api/datasets',files={'file':('dup.csv',b'key,a,b\n1,yes,no\n1,no,yes\n')}).json()['id']
    target=client.post('/api/datasets',files={'file':('target.csv',b'key,value\n1,10\n')}).json()['id']
    save([edge(source,target,'key','key')])
    result=client.post(f'/api/datasets/{target}/query',json={'relationship_revision':1,'related_filters':[{'dataset_id':source,'filters':[{'column':col,'operator':'in','values':['yes']}]} for col in ['a','b']]})
    assert result.status_code==200,result.text
    assert result.json()['total_rows']==0


def test_large_relationship_build_side_uses_spill(data,monkeypatch):
    c,o,p=data;save([edge(c,o,'customer_id','client_key')])
    original=storage.get
    def profile(identifier):
        value=original(identifier)
        return {**value,'rows':2_000_000} if identifier==c else value
    monkeypatch.setattr(storage,'get',profile)
    response=query(o,c)
    assert response.status_code==200,response.text
    assert response.json()['engine']=='duckdb'
    assert response.json()['total_rows']==3

@pytest.mark.parametrize('backend',['polars','duckdb'])
def test_conditions_meeting_on_intermediate_dataset_match_same_row(data,monkeypatch,backend):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',backend)
    ids=[]
    for content in ['a,selected\n1,yes\n2,no\n','a,c,flag\n1,10,no\n2,10,yes\n','c,value\n10,99\n']:
        response=client.post('/api/datasets',files={'file':('path.csv',content.encode())});assert response.status_code==200,response.text;ids.append(response.json()['id'])
    a,b,c=ids;save([edge(a,b,'a','a'),edge(b,c,'c','c')])
    r=client.post(f'/api/datasets/{c}/query',json={'relationship_revision':1,'related_filters':[
        {'dataset_id':a,'filters':[{'column':'selected','operator':'in','values':['yes']}]},
        {'dataset_id':b,'filters':[{'column':'flag','operator':'in','values':['yes']}]}]})
    assert r.status_code==200,r.text
    assert r.json()['total_rows']==0 # no intermediate row satisfies both conditions


def test_recommendation_top_hundred_includes_late_high_score(monkeypatch):
    from app.features.relationships.schemas import Graph
    columns=[{'name':f'low_{i}_id','dtype':'BIGINT','unique':2,'missing':0} for i in range(120)]
    columns.append({'name':'best_key','dtype':'BIGINT','unique':10,'missing':0})
    monkeypatch.setattr(storage,'get',lambda identifier:{'rows':10,'columns':columns})
    monkeypatch.setattr(service,'read',lambda:Graph())
    suggestions=service.recommend(['a','b'])
    assert len(suggestions)==100
    assert suggestions[0]['keys'][0]['source']=='best_key'
    assert suggestions[0]['score']==90
    assert [item['score'] for item in suggestions]==sorted([item['score'] for item in suggestions],reverse=True)


@pytest.mark.parametrize('dtype',['BIGINT[]','INTEGER[3]','STRUCT(a BIGINT)','MAP(VARCHAR, BIGINT)'])
def test_array_and_nested_keys_are_not_scalar(dtype):
    from app.features.relationships.schemas import Relationship
    from fastapi import HTTPException
    profiles={key:{'columns':[{'name':'id','dtype':dtype}]} for key in ['a','b']}
    with pytest.raises(HTTPException) as failure:
        service.validate_keys(Relationship(**edge('a','b','id','id')),profiles)
    assert failure.value.status_code==422 and 'scalar' in failure.value.detail


def test_empty_datasets_do_not_claim_unique_recommendations(monkeypatch):
    from app.features.relationships.schemas import Graph
    monkeypatch.setattr(storage,'get',lambda identifier:{'rows':0,'columns':[{'name':'id','dtype':'BIGINT','unique':0,'missing':0}]})
    monkeypatch.setattr(service,'read',lambda:Graph())
    assert service.recommend(['a','b'])==[]


def test_transitive_relationships_suppress_ambiguous_recommendations(monkeypatch):
    from app.features.relationships.schemas import Graph
    monkeypatch.setattr(storage,'get',lambda identifier:{'rows':10,'columns':[{'name':'id','dtype':'BIGINT','unique':10,'missing':0}]})
    monkeypatch.setattr(service,'read',lambda:Graph(relationships=[edge('a','middle','id','id'),edge('b','middle','id','id')]))
    assert service.recommend(['a','b'])==[]


def test_schema_response_contains_metadata_without_row_samples(data):
    c,_,_=data
    response=client.get(f'/api/datasets/{c}/schema')
    assert response.status_code==200,response.text
    schema=response.json()
    assert set(schema)=={'id','name','rows','columns'}
    assert schema['rows']==3
    assert [column['name'] for column in schema['columns']]==['customer_id','region']
    assert 'East' not in response.text and 'preview' not in schema and 'summary' not in schema
    assert client.get(f'/api/datasets/{c}').json()['preview']
    assert client.get('/api/datasets/missing-schema-source/schema').status_code==404
