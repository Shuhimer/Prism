import json
from contextlib import nullcontext

import pytest
from fastapi import HTTPException

from app.features.dashboards import service
from app.features.dashboards.schemas import BoardBody
from app.cluster import shared_boards


def test_table_widget_save_requires_existing_scoped_columns(monkeypatch):
    monkeypatch.setattr(service, 'enabled', lambda: True)
    monkeypatch.setattr(service.storage, 'get', lambda identifier: {'columns':[{'name':'category'},{'name':'value'}]})
    captured=[]
    monkeypatch.setattr(service.cluster_jobs, 'save_dashboard', lambda *args: captured.append(args) or {'id':args[0]})
    widget={'id':'table-1','kind':'table','datasetId':'source','config':{'title':'Facts'},'tableColumns':['category','value'],'placed':False,'showTitle':True}
    assert service.put_dashboard('board-1', BoardBody(name='Board',widgets=[widget]))['id']=='board-1'
    assert captured[0][2][0]['placed'] is False
    assert captured[0][2][0]['showTitle'] is True
    with pytest.raises(HTTPException):
        service.put_dashboard('board-1', BoardBody(name='Board',widgets=[{**widget,'showTitle':'false'}]))
    for columns in ([], ['secret'], ['category','category'], list(map(str, range(13)))):
        with pytest.raises(HTTPException) as error:
            service.put_dashboard('board-1', BoardBody(name='Board',widgets=[{**widget,'tableColumns':columns}]))
        assert error.value.status_code==422
    with pytest.raises(HTTPException):
        service.put_dashboard('board-1', BoardBody(name='Board',widgets=[{**widget,'placed':'false'}]))


def test_shared_table_exposes_only_persisted_columns_and_visible_widgets(monkeypatch):
    from app import storage
    monkeypatch.setattr(storage, 'get', lambda _: {'columns': []})
    widgets=[
        {'id':'table-1','kind':'table','datasetId':'real-dataset','config':{'title':'Facts'},'tableColumns':['category','value'],'placed':True,'showTitle':True},
        {'id':'hidden','kind':'table','datasetId':'real-dataset','config':{'title':'Hidden'},'tableColumns':['secret'],'placed':False},
    ]
    board={'id':'board-1','grant_id':'grant-1','name':'Board','revision':2,'workspace':'owner-space','owner_subject':'owner','widgets':widgets}
    visible=shared_boards.sanitized(board)
    assert len(visible['widgets'])==1
    assert visible['widgets'][0]['showTitle'] is True
    assert visible['widgets'][0]['tableColumns']==['category','value']
    assert 'real-dataset' not in json.dumps(visible)
    assert shared_boards.selectable_columns(widgets,'real-dataset')=={'category':{'in'},'value':{'in'}}
    class Connection:
        def execute(self,*args,**kwargs): return None
    monkeypatch.setattr(shared_boards,'cluster_only',lambda:None)
    monkeypatch.setattr(shared_boards.db,'connection',lambda:nullcontext(Connection()))
    monkeypatch.setattr(shared_boards,'access',lambda *args,**kwargs:board)
    monkeypatch.setattr(shared_boards,'scope',lambda *args:nullcontext())
    captured=[]
    def submit(kind,payload,conn):
        captured.append((kind,payload))
        return {'id':'job-1','kind':'query','status':'queued','created_at':'now','updated_at':'now','error':None,'result':None}
    monkeypatch.setattr(shared_boards.repository,'submit',submit)
    with pytest.raises(HTTPException) as blocked:
        shared_boards.table('grant-1','table-1',shared_boards.TableBody(filters=[{'column':'secret','operator':'in','values':['private']}]))
    assert blocked.value.status_code==422 and not captured
    with pytest.raises(HTTPException) as hidden:
        shared_boards.table('grant-1','hidden',shared_boards.TableBody())
    assert hidden.value.status_code==404
    response=shared_boards.table('grant-1','table-1',shared_boards.TableBody(filters=[{'column':'category','operator':'in','values':['A']}],offset=4,limit=20))
    assert response.status_code==202
    assert captured[0][0]=='query'
    assert captured[0][1]['spec']['columns']==['category','value']
    assert captured[0][1]['spec']['offset']==4
    assert captured[0][1]['spec']['filters'][0]['column']=='category'
