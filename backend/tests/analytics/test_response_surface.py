"""Two-predictor grids must preserve other inputs and saved result semantics."""
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from app.features.analytics.simulation import ScenarioRequest, simulate, predict
from app.analysis import AnalysisConfig


@pytest.fixture
def state():
    return dict(kind='linear',classification=False,features=['x','y','fixed'],target='output',
                mean=[0,0,0],scale=[1,1,1],baseline=[0,0,0],minimum=[0,0,0],maximum=[2,4,10],coef=[2,3,5],intercept=7)


def request(**changes):
    spec=dict(x='x',y='y',x_lower=0,x_upper=2,y_lower=0,y_upper=4,points=3)
    spec.update(changes)
    return ScenarioRequest(values={'x':1,'y':2,'fixed':6},surface=spec)


def test_grid_numeric_reference_and_fixed_covariate(state):
    result=simulate(state,request())
    surface=result['surface']
    assert surface['xs']==[0,1,2] and surface['ys']==[0,2,4]
    assert len(surface['cells'])==9
    for cell in surface['cells']:
        assert cell['value']==2*cell['x']+3*cell['y']+5*6+7
        assert not cell['extrapolated']
    assert surface['minimum']==37 and surface['maximum']==53
    assert result['curve']==[]


def test_extrapolation_includes_fixed_predictors(state):
    spec=request(x_lower=-1)
    result=simulate(state,spec)['surface']
    assert sum(c['extrapolated'] for c in result['cells'])==3
    spec.values['fixed']=11
    assert all(c['extrapolated'] for c in simulate(state,spec)['surface']['cells'])


@pytest.mark.parametrize('classes,coef,intercept', [(['no','yes'],[[1,2,3]],[0]),(['a','b','c'],[[1,2,3],[-1,2,0],[0,0,1]],[0,1,-1])])
def test_probability_grid_uses_selected_class(state,classes,coef,intercept):
    state.update(classification=True,classes=classes,coef=coef,intercept=intercept)
    surface=simulate(state,request(class_label=classes[-1]))['surface']
    assert (surface['minimum'],surface['maximum'])==(0,1)
    for cell in surface['cells']:
        assert cell['value']==pytest.approx(predict(state,[cell['x'],cell['y'],6])['probabilities'][classes[-1]])


@pytest.mark.parametrize('changes',[{'x':'unknown'},{'y':'x'},{'x_lower':2},{'y_lower':5},{'class_label':'not a classifier'},{'x_lower':-1e308,'x_upper':1e308}])
def test_invalid_semantics(state,changes):
    with pytest.raises(HTTPException) as exc:simulate(state,request(**changes))
    assert exc.value.status_code==422


@pytest.mark.parametrize('changes',[{'points':22},{'points':1},{'points':2.5},{'x_upper':float('inf')},{'y_lower':float('nan')},{'display':'unknown'},{'rotation':361},{'elevation':0}])
def test_bounded_schema(changes):
    with pytest.raises(ValidationError):request(**changes)


def test_classifier_requires_known_class(state):
    state.update(classification=True,classes=['no','yes'],coef=[[1,2,3]],intercept=[0])
    with pytest.raises(HTTPException):simulate(state,request())
    with pytest.raises(HTTPException):simulate(state,request(class_label='unknown'))


def test_constant_and_maximum_grid(state):
    state['coef']=[0,0,0]
    result=simulate(state,request(points=21))['surface']
    assert len(result['cells'])==441
    assert result['minimum']==result['maximum']==7


def test_saved_surface_preserves_grid_view_and_reference(monkeypatch,state):
    from app import analysis_runs
    from app.features.analytics.scenarios import saved_result
    source={'dataset_id':'dataset','method':'regression','simulation':state,'basis':{'input_token':'original'},'parameters':{}}
    monkeypatch.setattr(analysis_runs,'get',lambda run:{'result':source})
    scenario=request(display='surface',rotation=55,elevation=45)
    config=AnalysisConfig(method='regression',scenario_run_id='original-run',scenario=scenario)
    saved=saved_result('dataset',config)
    assert saved['plot']['surface']==simulate(state,scenario)['surface']
    assert saved['plot']['surface']['display']=='surface'
    assert saved['plot']['surface']['rotation']==55
    assert saved['plot']['surface']['elevation']==45
    assert saved['tables'][-1]['rows']==saved['plot']['surface']['cells']
    assert saved['basis']['input_token']=='original'
    assert saved['parameters']['scenario']['values']['fixed']==6
    with pytest.raises(HTTPException):saved_result('other-dataset',config)


def test_shared_plot_keeps_surface_but_not_model(monkeypatch,state):
    from contextlib import nullcontext
    from app.cluster import shared_boards as shared
    surface=simulate(state,request())['surface']
    plot={'kind':'heatmap','data':[],'surface':surface}
    monkeypatch.setattr(shared,'cluster_only',lambda:None)
    monkeypatch.setattr(shared.db,'connection',lambda:nullcontext(None))
    monkeypatch.setattr(shared,'access',lambda *args,**kwargs:{'owner_subject':'owner','workspace':'workspace'})
    monkeypatch.setattr(shared,'widget_from',lambda *args:{'runId':'run','datasetId':'dataset','view':'plot'})
    monkeypatch.setattr(shared,'scope',lambda *args:nullcontext())
    monkeypatch.setattr(shared.repository,'get',lambda *args,**kwargs:{'kind':'analysis','status':'succeeded','created_at':'now','result':{'analysis':{'dataset_id':'dataset','method':'regression','plot':plot,'simulation':state,'scenario_result':{'private':'inputs'}}}})
    result=shared.analysis('grant','widget')['result']
    assert result['plot']==plot
    assert 'simulation' not in result and 'scenario_result' not in result
