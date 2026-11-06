from contextlib import nullcontext
import pytest
from fastapi import HTTPException
from app.cluster import shared_boards as shared

@pytest.fixture
def chart(monkeypatch):
    saved={'dataset_id':'private-relationship-source','filters':[{'column':'region','operator':'in','values':['allowed']}]}
    widget={'id':'chart','datasetId':'data','config':{'kind':'bar','x':'label','y':'value','related_filters':[saved],'relationship_revision':7}}
    board={'grant_id':'grant','owner_subject':'owner','workspace':'source','revision':1,'widgets':[widget]}
    monkeypatch.setattr(shared,'cluster_only',lambda:None)
    monkeypatch.setattr(shared.db,'connection',lambda:nullcontext(object()))
    monkeypatch.setattr(shared,'access',lambda *a,**k:board)
    monkeypatch.setattr(shared,'board_selection_columns',lambda *a:{})
    submitted={}
    def submit(kind,payload,**kwargs):
        submitted.update(payload)
        raise RuntimeError('captured-job')
    monkeypatch.setattr(shared.repository,'submit',submit)
    return saved,submitted

def test_empty_guest_body_preserves_saved_relationship_filter(chart):
    saved,submitted=chart
    with pytest.raises(RuntimeError,match='captured-job'):shared.chart('grant','chart',shared.ChartBody())
    assert submitted['spec']['related_filters'][0]['dataset_id']==saved['dataset_id']
    assert submitted['spec']['related_filters'][0]['filters'][0]['values']==['allowed']
    assert submitted['spec']['relationship_revision']==7

def test_guest_cannot_replace_saved_relationship_revision(chart):
    _,submitted=chart
    with pytest.raises(HTTPException) as error:shared.chart('grant','chart',shared.ChartBody(relationship_revision=8))
    assert error.value.status_code==409 and not submitted
