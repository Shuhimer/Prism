"""Point reuse never changes the population that a filter selects."""
import polars as pl
import pytest
from app import storage,execution
from app.charts import ChartConfig, ChartPresentation, ChartRequest
from app.query_models import CrossFilter
from app.features.datasets import point_samples


@pytest.fixture
def source(tmp_path,monkeypatch):
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'catalog.sqlite3')
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setenv('PRISM_POINT_CACHE_BYTES','1048576')
    path=tmp_path/'points.parquet'
    pl.DataFrame({'x':range(1000),'y':range(1000),'g':['a']*500+['b']*500}).write_parquet(path)
    return storage.register('points',{'kind':'file','path':'points.parquet'})['id']


@pytest.mark.parametrize('backend',['polars','duckdb'])
@pytest.mark.parametrize('extended',[False,True])
def test_reuses_sample_but_filters_and_full_mode_keep_population(source,monkeypatch,backend,extended):
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE',backend)
    module=__import__('app.features.visualization.points',fromlist=['run']) if extended else __import__('app.'+('polars_charts' if backend=='polars' else 'sql_charts'),fromlist=['prepare'])
    if extended:
        original=module.run;calls=[]
        def counted(*args,**kwargs):calls.append(1);return original(*args,**kwargs)
        monkeypatch.setattr(module,'run',counted)
    else:
        # Count the backend's filtered frame/SQL construction, before any scans.
        original=module.context;calls=[]
        def counted(*args,**kwargs):calls.append(1);return original(*args,**kwargs)
        monkeypatch.setattr(module,'context',counted)
    config=ChartConfig(kind='scatter',x='x',y='y',max_points=10,x_type='value' if extended else 'auto')
    first=execution.chart(source,config)
    assert first['truncated'] and first['source_rows']==1000 and len(first['data'])==10
    recolored=execution.chart(source,config.model_copy(update={'presentation':ChartPresentation(hide_legend=True,axis_limits={'y':{'min':0,'max':10}},scatter_line='x_mean'),'title':'Changed','color':'#123456'}))
    assert recolored['data']==first['data'] and len(calls)==1
    selected=execution.chart(source,config.model_copy(update={'cross_filters':[CrossFilter(column='x',operator='range',lower=900,upper=999)]}))
    assert selected['source_rows']==100 and all(row['x']>=900 for row in selected['data']) and len(calls)==2
    complete=execution.chart(source,config.model_copy(update={'point_mode':'full'}))
    assert len(complete['data'])==1000 and not complete['truncated'] and len(calls)==3
    oversized=execution.chart(source,config.model_copy(update={'max_points':2000}))
    assert len(oversized['data'])==1000 and not oversized['truncated']
    empty_config=config.model_copy(update={'cross_filters':[CrossFilter(column='x',operator='range',lower=2000,upper=2001)]})
    empty=execution.chart(source,empty_config)
    assert empty['source_rows']==0 and empty['data']==[]
    assert execution.chart(source,empty_config)['data']==[]


def test_new_physical_version_and_authorization_are_checked(source,monkeypatch):
    from app import polars_charts
    monkeypatch.setenv('DATA_VIZ_EXECUTION_ENGINE','polars')
    config=ChartConfig(kind='scatter',x='x',y='y',max_points=10)
    execution.chart(source,config)
    new=storage.register('new physical version',{'kind':'file','path':'points.parquet'})['id']
    assert point_samples.location(source,config,'polars')!=point_samples.location(new,config,'polars')
    original=storage.get
    from fastapi import HTTPException
    def denied(identifier):
        if identifier==source:raise HTTPException(403,'Access revoked')
        return original(identifier)
    monkeypatch.setattr(storage,'get',denied)
    with pytest.raises(HTTPException) as exc:polars_charts.prepare(source,config)
    assert exc.value.status_code==403


def test_cache_budget_and_item_budget(source,monkeypatch):
    folder=storage.catalog_path().parent/'budget';folder.mkdir()
    (folder/'.pending-crashed').write_bytes(b'x'*700)
    for i in range(8):
        point_samples.publish(folder,folder/f'{i}.json',{'data':'x'*300},1000,500)
    assert sum(p.stat().st_size for p in folder.glob('*.json'))<=1000
    assert not list(folder.glob('.pending-*'))
    point_samples.publish(folder,folder/'oversized.json',{'data':'x'*900},1000,500)
    assert not (folder/'oversized.json').exists()


def test_concurrent_processes_share_one_sample_computation(source,tmp_path):
    import subprocess,sys
    script='''
import sys,time
from pathlib import Path
from app import storage,execution,polars_charts
from app.charts import ChartConfig
storage.DB_PATH=Path(sys.argv[1])
original=polars_charts.context
def counted(*args,**kwargs):
    with open(sys.argv[3],'a') as marker:marker.write('compute\\n')
    time.sleep(.2)
    return original(*args,**kwargs)
polars_charts.context=counted
result=execution.chart(sys.argv[2],ChartConfig(kind='scatter',x='x',y='y',max_points=10))
assert result['source_rows']==1000 and len(result['data'])==10
'''
    marker=tmp_path/'computations'
    import os
    env={**os.environ,'DATA_VIZ_EXECUTION_ENGINE':'polars'}
    children=[subprocess.Popen([sys.executable,'-c',script,str(storage.catalog_path()),source,str(marker)],env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True) for _ in range(2)]
    try:
        for child in children:
            stdout,stderr=child.communicate(timeout=30)
            assert child.returncode==0,stdout+stderr
    finally:
        for child in children:
            if child.poll() is None:child.kill();child.wait()
    assert marker.read_text().splitlines()==['compute']


def test_visual_choices_are_saved_on_assets_but_do_not_change_query_evidence(monkeypatch):
    from app.features.agent_support import prompt_chart_receipts
    from pydantic import ValidationError

    monkeypatch.setattr(prompt_chart_receipts, '_mac', lambda purpose, value: value)
    for kind in ['stacked', 'qq', 'network']:
        base={'kind':kind,'x':'category','y':'value'}
        chart=ChartConfig(**base,presentation={'category_label_angle':45,'hide_legend':True,'axis_limits':{'y':{'min':0,'max':10}},'reference_line':{'axis':'y','value':7.5,'label':'Target'}})
        assert chart.model_dump()['presentation']['category_label_angle']==45
        assert chart.presentation.reference_line.value==7.5
        assert 'presentation' not in ChartRequest(**chart.model_dump()).model_dump()
        assert prompt_chart_receipts.query_key(chart)==prompt_chart_receipts.query_key(ChartConfig(**base))
    with pytest.raises(ValidationError):
        ChartConfig(kind='bar',presentation={'category_label_angle':10})


@pytest.mark.parametrize('limits',[{'min':2,'max':1},{'min':0,'max':0},{'min':float('nan')},{'max':float('inf')},{'min':-1e308,'max':1e308}])
def test_chart_axis_range_rejects_invalid_manual_limits(limits):
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        ChartConfig(kind='bar',presentation={'axis_limits':{'y':limits}})

@pytest.mark.parametrize('line',[{'axis':'z','value':3},{'axis':'x','value':float('nan')},{'axis':'y','value':float('inf')},{'axis':'y','value':0,'label':'x'*81}])
def test_reference_line_requires_finite_coordinates_known_axis_and_short_label(line):
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        ChartConfig(kind='scatter',presentation={'reference_line':line})


def test_bar_value_position_rejects_unknown_placement():
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        ChartConfig(kind='bar',presentation={'bar_value_position':'above'})


@pytest.mark.parametrize(('kind','presentation'),[
    ('bar',{'show_bar_values':True,'bar_value_position':'outside'}),
    ('horizontal',{'show_bar_values':True,'bar_value_position':'inside'}),
    ('scatter',{'scatter_line':'x_mean'}),
    ('combo',{'combo_points':True}),
    ('combo',{'combo_points':False}),
])
def test_composite_marks_survive_saved_configs_without_affecting_query_identity(kind,presentation):
    from app.features.agent_support import prompt_chart_receipts
    base={'kind':kind,'x':'x','y':'y'}
    config=ChartConfig(**base,presentation=presentation)
    saved=ChartConfig.model_validate(config.model_dump())
    assert saved.presentation.model_dump(include=set(presentation))==presentation
    assert 'presentation' not in ChartRequest(**saved.model_dump()).model_dump()
    assert prompt_chart_receipts.query_key(saved)==prompt_chart_receipts.query_key(ChartConfig(**base))


@pytest.mark.parametrize('presentation',[{'scatter_line':'loess'},{'combo_points':'true'},{'combo_points':1}])
def test_composite_marks_require_supported_values(presentation):
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        ChartConfig(kind='scatter',presentation=presentation)


def test_density_reuses_full_grid_and_recomputes_changed_population(source,monkeypatch):
    from app.features.visualization import distributions
    original=distributions.density2d
    scans=[]
    def counted(*args):
        scans.append(1)
        return original(*args)
    monkeypatch.setattr(distributions,'density2d',counted)
    grid=ChartConfig(kind='density2d',x='x',y='y',bins=10)
    first=execution.chart(source,grid)
    second=execution.chart(source,grid.model_copy(update={'title':'Same grid'}))
    assert first['data']==second['data'] and first['selections']==second['selections'] and len(scans)==1
    assert sum(row['value'] for row in second['data'])==1000
    filtered=execution.chart(source,grid.model_copy(update={'cross_filters':[CrossFilter(column='x',operator='range',lower=990)]}))
    assert sum(row['value'] for row in filtered['data'])==10 and len(scans)==2
    finer=execution.chart(source,grid.model_copy(update={'bins':20}))
    assert len(finer['data'])==20 and len(scans)==3
