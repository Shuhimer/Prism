"""Every builder kind, typed input contract and temporal bucket cross-filtering."""
import io
from datetime import datetime, timedelta, timezone
from typing import get_args
import polars as pl
import pytest
from fastapi.testclient import TestClient
from app import storage
from app.main import app
from app.charts import ChartKind
from app.features.visualization.contracts import TIME_X, POINTS

client=TestClient(app)

from ..support.charts import spec

@pytest.fixture
def dataset(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'charts.sqlite3')
    start=datetime(2025,3,8,5,tzinfo=timezone.utc)
    frame=pl.DataFrame({'time':[start+timedelta(hours=i) for i in range(72)],'date':[(start+timedelta(hours=i)).date() for i in range(72)],'category':['A' if i%2 else 'B' for i in range(72)],'region':['East' if i%3 else 'West' for i in range(72)],'value':[float(i%17+1) for i in range(72)],'other':[float(i%13+4) for i in range(72)],'low':[float(i%17) for i in range(72)],'high':[float(i%17+2) for i in range(72)],'longitude':[float(i-36) for i in range(72)],'latitude':[float(i%30) for i in range(72)]})
    buffer=io.BytesIO();frame.write_parquet(buffer)
    response=client.post('/api/datasets',files={'file':('charts.parquet',buffer.getvalue())})
    assert response.status_code==200,response.text
    return response.json()['id']

def request(dataset,config):return client.post(f'/api/datasets/{dataset}/chart',json=config)

@pytest.mark.parametrize('kind',get_args(ChartKind))
def test_every_chart(dataset,kind):
    response=request(dataset,spec(kind))
    assert response.status_code==200,response.text
    result=response.json()
    assert result['data'] and result['source_rows']==72
    from app.cluster.shared_boards import selectable_columns
    columns={c['name']:c['dtype'] for c in storage.get(dataset)['columns']}
    roles=selectable_columns([{'datasetId':dataset,'config':spec(kind)}],dataset,columns)
    def selections(data):
        for row in data:
            if isinstance(row,dict):
                if row.get('linkedSelection'):yield row['linkedSelection']
                yield from selections(row.get('children',[]))
    for choice in [*result['selections'],*selections(result['data'])]:
        for condition in choice['conditions']:assert condition['operator'] in roles.get(condition['column'],set())
    if result['selections']:
        filtered=request(dataset,{'kind':'bar','x':'category','y':'value','cross_filters':result['selections'][0]['conditions']})
        assert filtered.status_code==200,filtered.text
        assert 0<filtered.json()['source_rows']<=72

@pytest.mark.parametrize('kind',sorted(TIME_X))
def test_supported_time_roles(dataset,kind):
    config=spec(kind)|{'x':'time','x_type':'time','time_unit':'raw' if kind in POINTS or kind in {'candlestick','acf','pacf','gantt'} else 'month' if kind=='violin' else 'day','time_zone':'America/New_York'}
    response=request(dataset,config)
    assert response.status_code==200,response.text
    result=response.json()
    if kind in {'acf','pacf'}:assert result['x_axis_type']=='value' and result[kind]['cohort']['selected_rows']==72
    elif kind not in {'box','violin'}:assert result['x_axis_type']=='time'
    from app.cluster.shared_boards import selectable_columns
    roles=selectable_columns([{'datasetId':dataset,'config':config}],dataset,{c['name']:c['dtype'] for c in storage.get(dataset)['columns']})
    for choice in result['selections'][:3]:
        for condition in choice['conditions']:assert condition['operator'] in roles.get(condition['column'],set())
        filtered=request(dataset,{'kind':'bar','x':'category','y':'value','cross_filters':choice['conditions']})
        assert filtered.status_code==200,filtered.text
        assert filtered.json()['source_rows']>0


def test_dst_buckets_are_half_open(dataset):
    result=request(dataset,{'kind':'bar','x':'time','y':'value','time_unit':'day','time_zone':'America/New_York'}).json()
    durations=[(r['x_end']-r['x'])/3600000 for r in result['data']]
    assert durations==[24,23,24,24]
    total=0
    for choice in result['selections']:
        assert choice['conditions'][0]['upper_inclusive'] is False
        filtered=request(dataset,{'kind':'bar','x':'category','y':'value','cross_filters':choice['conditions']}).json()
        total+=filtered['source_rows']
    assert total==72


def test_date_does_not_shift_and_percentage_total(dataset):
    response=request(dataset,{'kind':'line','x':'date','y':'value','time_unit':'day','time_zone':'America/Los_Angeles'}).json()
    assert response['time_zone']=='UTC'
    result=request(dataset,spec('percent_stacked')).json()
    for x in {r['x'] for r in result['data']}:assert sum(r['value'] for r in result['data'] if r['x']==x)==pytest.approx(100)

@pytest.mark.parametrize('override',[
    {'kind':'bar','filter_column':'missing'},
    {'kind':'scatter','x':'category'}, {'kind':'line','x_type':'time'},
    {'kind':'line','x':'time','time_zone':'Invalid/Zone'},
    {'kind':'scatter','x':'time','time_unit':'day'},
    {'kind':'interval','lower':'high','upper':'low'},
    {'kind':'combo','secondary_y':'category'},
    {'kind':'sankey','group':'category'},
    {'kind':'parallel','dimensions':['category','value']},
    {'kind':'grouped','group':'region','measures':['other']},
])
def test_invalid_inputs_are_rejected(dataset,override):
    response=request(dataset,{'x':'category','y':'value',**override})
    assert response.status_code==422,response.text


def test_multiple_measures_and_time_y(dataset):
    result=request(dataset,{'kind':'multi_line','x':'time','y':'value','measures':['other'],'time_unit':'month'}).json()
    assert {r['group'] for r in result['data']}=={'value','other'}
    response=request(dataset,{'kind':'scatter','x':'longitude','y':'time'})
    assert response.status_code==200,response.text
    assert response.json()['y_axis_type']=='time'


def test_point_date_axes_keep_date_and_mixed_dimension_zones(dataset):
    result=request(dataset,{'kind':'scatter','x':'time','y':'date','time_zone':'America/New_York'}).json()
    assert result['time_zone']=='America/New_York'
    assert result['y_time_zone']=='UTC'
    result=request(dataset,{'kind':'parallel','dimensions':['date','time'],'time_zone':'Asia/Seoul'}).json()
    assert [d['time_zone'] for d in result['dimensions']]==['UTC','Asia/Seoul']


def test_new_charts_use_joined_sources(dataset):
    response=client.post('/api/datasets',files={'file':('region.csv',b'region,weight\nEast,2\nWest,3\n')})
    assert response.status_code==200,response.text
    joined=client.post('/api/datasets/join',json={'name':'joined charts','left_id':dataset,'right_id':response.json()['id'],'how':'left','keys':[{'left':'region','right':'region'}]})
    assert joined.status_code==200,joined.text
    result=request(joined.json()['id'],{'kind':'multi_line','x':'time','y':'value','measures':['weight'],'time_unit':'day'})
    assert result.status_code==200,result.text
    assert result.json()['source_rows']==72
    assert {r['group'] for r in result.json()['data']}=={'value','weight'}


def test_catalog_contract_is_complete():
    response=client.get('/api/chart-catalog')
    assert response.status_code==200
    kinds={item['kind']:item for item in response.json()['charts']}
    assert set(kinds)==set(get_args(ChartKind))
    assert kinds['scatter']['presentation_options']['scatter_line']['value']=='x_mean'
    assert kinds['combo']['presentation_options']['combo_points']['value'] is True
    from app.agent import TOOLS
    assert 'chart_catalog' in TOOLS

@pytest.mark.parametrize('instant,unit,expected_hours',[
    ('2025-11-02 12:00:00+00','day',25),
    ('2025-03-09 12:00:00+00','day',23),
    ('2025-03-15 12:00:00+00','month',743),
    ('2025-11-02 06:30:00+00','hour',1),
])
def test_calendar_bucket_boundaries(instant,unit,expected_hours):
    from app import engine
    from app.charts import ChartConfig
    from app.features.visualization.source import Source
    with engine.session() as conn:
        conn.execute("SET TimeZone='UTC'")
        source=Source(conn,f"SELECT TIMESTAMPTZ '{instant}' AS t",{'t':'TIMESTAMP WITH TIME ZONE'},ChartConfig(kind='line',x='t',y='v',time_unit=unit,time_zone='America/New_York'))
        row=source.rows(f'SELECT {source.x()} AS start,{source.x_end()} AS finish FROM ({source.sql})')[0]
        assert (row['finish']-row['start'])/3600000==expected_hours


def test_temporal_bubble_preserves_zero_size(dataset):
    # The temporal path must agree with the numeric path: zero is a real value.
    response=request(dataset,{'kind':'bubble','x':'time','y':'value','size':'low'})
    assert response.status_code==200,response.text
    result=response.json()
    assert result['data']
    assert any(row['size']==0 for row in result['data'])
    assert all(row['size']>=0 for row in result['data'])

@pytest.mark.parametrize('kind',get_args(ChartKind))
def test_all_47_schema_role_contracts_are_native_and_complete(kind):
    from app.charts import ChartConfig
    from app.features.visualization.contracts import validate, input_roles, NO_X, MULTI
    columns={'time':'TIMESTAMP','category':'VARCHAR','region':'VARCHAR','value':'DOUBLE','other':'DOUBLE','low':'DOUBLE','high':'DOUBLE','longitude':'DOUBLE','latitude':'DOUBLE'}
    config=ChartConfig(**spec(kind))
    validate(config,columns)
    contract=input_roles(kind)
    native=contract['native']
    assert ('x' in native)==(kind not in NO_X)
    assert ('measures' in native)==(kind in MULTI)
    for left,right in contract['distinct_roles']:
        assert getattr(config,left)!=getattr(config,right)
    for role,details in native.items():
        assert details['types']
        if details.get('required'):
            assert getattr(config,role) or role=='group' and config.measures
    assert 'full filtered joint/value preflight' in contract['availability']

@pytest.mark.parametrize('kind',['heatmap','acf','pacf','bump'])
def test_metadata_impossibility_rejects_before_source_collection(kind):
    from app.charts import ChartConfig
    from app.features.visualization.contracts import validate
    from fastapi import HTTPException
    config=ChartConfig(**({'kind':kind,'x':'value','y':'value','group':'value'} if kind=='bump' else {'kind':kind,'x':'value','y':'value'}))
    with pytest.raises(HTTPException) as error:
        validate(config,{'value':'DOUBLE'})
    assert error.value.status_code==422


def test_catalog_group_alternatives_and_derived_coordinates():
    from app.features.visualization.contracts import catalog
    charts={c['kind']:c for c in catalog()['charts']}
    for kind in ['grouped','percent_stacked','stacked_area']:
        assert charts[kind]['group_or_measures'] is True
        assert charts[kind]['group_required'] is False
        assert charts[kind]['input_roles']['native']['group']['alternative']=='measures'
    for kind,derived in [('qq','theoretical_quantile'),('acf','lag'),('pacf','lag'),('bland_altman','difference'),('bump','rank')]:
        assert derived in charts[kind]['input_roles']['derived_coordinates']
        assert derived not in charts[kind]['input_roles']['native']

@pytest.mark.parametrize('cohort',['single','constant','missing'])
def test_all_47_charts_handle_tiny_constant_and_missing_cohorts(tmp_path,monkeypatch,cohort):
    """Degenerate data either has an honest result or an actionable 422, never a 500."""
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'cohort.sqlite3')
    count=1 if cohort=='single' else 8
    frame=pl.DataFrame({
        'time':[datetime(2025,1,1)+timedelta(days=i) for i in range(count)],
        'category':['A' if i%2 else 'B' for i in range(count)],
        'region':['East' if i%3 else 'West' for i in range(count)],
        'value':[None if cohort=='missing' else 1.0 for _ in range(count)],
        'other':[2.0]*count,'low':[0.0]*count,'high':[3.0]*count,
        'longitude':[float(i) for i in range(count)],'latitude':[float(i) for i in range(count)],
    },schema_overrides={'value':pl.Float64})
    buffer=io.BytesIO();frame.write_parquet(buffer)
    uploaded=client.post('/api/datasets',files={'file':('cohort.parquet',buffer.getvalue())})
    assert uploaded.status_code==200,uploaded.text
    identifier=uploaded.json()['id']
    outcomes={}
    for kind in get_args(ChartKind):
        response=request(identifier,spec(kind));outcomes[kind]=response.status_code
        assert response.status_code in {200,422},(cohort,kind,response.text)
        if response.status_code==422:
            assert response.json().get('detail'),(cohort,kind,response.text)
        else:
            body=response.json()
            assert body['source_rows']==count,(cohort,kind)
            assert body['data'] or kind=='missingness',(cohort,kind)
    # These native roles remain meaningful even with one row or a missing measure.
    for kind in ['scatter','bubble','density2d','geo','network','mosaic','gantt','missingness']:
        assert outcomes[kind]==200,(cohort,kind,outcomes)
    if cohort=='single':
        assert outcomes['acf']==outcomes['pacf']==422
    if cohort=='missing':
        for kind in ['qq','ecdf','histogram','box','violin','kde','forest']:
            assert outcomes[kind]==422,(cohort,kind,outcomes)
