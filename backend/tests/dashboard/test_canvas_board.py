import pytest
from fastapi import HTTPException

from app.features.dashboards.policies import validate_canvas_layout, validate_canvas_widget
from app.cluster.shared_boards import sanitized


def test_canvas_content_and_layout_validation():
    valid = {'kind':'markdown','content':'# KPI\n**summary**','layout':{'x':-5000,'y':12000,'w':400,'h':220,'z':3}}
    assert validate_canvas_widget(valid)
    validate_canvas_layout(valid)
    for content in ('javascript:alert(1)', 'data:image/svg+xml;base64,PHN2Zz4='):
        with pytest.raises(HTTPException) as rejected:
            validate_canvas_widget({'kind':'image','content':content})
        assert rejected.value.status_code == 422
    for layout in ({'x':0,'y':0,'w':-1,'h':200,'z':1}, {'x':float('nan'),'y':0,'w':200,'h':200,'z':1}):
        with pytest.raises(HTTPException): validate_canvas_layout({'layout':layout})


def test_shared_canvas_presentation_contains_no_dataset_reference():
    board = {'grant_id':'grant-1','name':'shared','revision':2,'widgets':[
        {'id':'note','kind':'markdown','content':'# Public note','layout':{'x':10,'y':20,'w':300,'h':180,'z':2},'datasetId':'secret-dataset'}]}
    result = sanitized(board)
    assert result['widgets'] == [{'id':'note','kind':'markdown','layout':{'x':10,'y':20,'w':300,'h':180,'z':2},'content':'# Public note'}]


@pytest.mark.parametrize('kind',['image','background'])
def test_empty_image_is_only_valid_as_unplaced_draft(kind):
    assert validate_canvas_widget({'kind':kind,'content':'','placed':False})
    for placed in [True,None]:
        widget={'kind':kind,'content':''}
        if placed is not None:widget['placed']=placed
        with pytest.raises(HTTPException):validate_canvas_widget(widget)
    with pytest.raises(HTTPException):validate_canvas_widget({'kind':kind,'content':'javascript:bad','placed':False})


@pytest.mark.parametrize('config',[None,[],7,{'title':{'unexpected':'object'}}])
def test_invalid_content_config_is_rejected_before_persistence(tmp_path,monkeypatch,config):
    from fastapi.testclient import TestClient
    from app import storage
    from app.main import app
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'board-boundary.sqlite')
    with TestClient(app) as client:
        response=client.put('/api/dashboards/boundary',json={'name':'Boundary','widgets':[{'id':'note','kind':'text','content':'Safe text','config':config}]})
        assert response.status_code==422,response.text


def test_missing_static_config_gets_a_renderable_title(tmp_path,monkeypatch):
    from fastapi.testclient import TestClient
    from app import storage
    from app.main import app
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.setattr(storage,'DB_PATH',tmp_path/'board-static.sqlite')
    with TestClient(app) as client:
        response=client.put('/api/dashboards/static',json={'name':'Static','widgets':[{'id':'note','kind':'markdown','content':'# Report'}]})
        assert response.status_code==200,response.text
        assert response.json()['widgets'][0]['config']=={'title':'markdown'}


def test_dashboard_size_limit_counts_utf8_bytes(monkeypatch):
    from app.features.dashboards import service
    from app.features.dashboards.schemas import BoardBody
    # 1.4 million characters, but over 4 MiB after UTF-8 encoding.
    widgets=[{'id':str(i),'kind':'text','config':{'title':'Note'},'content':'가'*20000} for i in range(70)]
    saved=[]
    monkeypatch.setattr(service,'enabled',lambda:False)
    monkeypatch.setattr(service.assets,'save_local',lambda *args:saved.append(args))
    with pytest.raises(HTTPException) as error:service.put_dashboard('byte-limit',BoardBody(name='Bytes',widgets=widgets))
    assert error.value.status_code==413
    assert not saved


@pytest.mark.parametrize('value', [True, False])
def test_filter_reception_persists_and_is_projected_for_shared_boards(monkeypatch, value):
    from app.features.dashboards import service
    from app.features.dashboards.schemas import BoardBody
    widgets = [
        {'id': 'chart', 'datasetId': 'data', 'config': {'title': 'Chart'}, 'receiveLinkedFilters': value},
        {'id': 'table', 'kind': 'table', 'datasetId': 'data', 'config': {'title': 'Table'}, 'tableColumns': ['region'], 'receiveLinkedFilters': value},
    ]
    monkeypatch.setattr(service, 'enabled', lambda: False)
    monkeypatch.setattr(service.storage, 'get', lambda _: {'columns': [{'name': 'region'}]})
    monkeypatch.setattr(service.assets, 'save_local', lambda identifier, name, saved, revision: saved)
    saved = service.put_dashboard('board', BoardBody(name='Board', widgets=widgets))
    assert [widget['receiveLinkedFilters'] for widget in saved] == [value, value]
    board = {'grant_id': 'grant', 'name': 'Board', 'revision': 1, 'widgets': saved}
    assert [widget['receiveLinkedFilters'] for widget in sanitized(board)['widgets']] == [value, value]


@pytest.mark.parametrize('value', ['false', 0, None, []])
def test_filter_reception_rejects_non_boolean_values(value):
    from app.features.dashboards import service
    from app.features.dashboards.schemas import BoardBody
    widget = {'id': 'chart', 'datasetId': 'data', 'config': {'title': 'Chart'}, 'receiveLinkedFilters': value}
    with pytest.raises(HTTPException) as error:
        service.put_dashboard('board', BoardBody(name='Board', widgets=[widget]))
    assert error.value.status_code == 422
