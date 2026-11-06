import sqlite3
import pytest
from app import preparation,managed_sources as managed,storage
from app.features.datasets import renewable
from ..support.managed_sources import source,create,refresh


def make(source):
    parent=create();assert refresh(parent['id'])['status']=='succeeded'
    physical=storage.resolve_identifier(parent['id'])
    result=preparation.run(parent['id'],{'name':'prepared','expected_version':physical,'steps':[{'kind':'calculate','output':'double','expression':'col("value") * 2'}]})
    child=renewable.create(renewable.Create(dataset_id=result['id']))
    return parent,result,child


def test_source_to_renewable_preparation_publishes_once_and_keeps_snapshot(source):
    parent,snapshot,child=make(source)
    entry=next(item for item in storage.list_datasets() if item['id']==child['id'])
    assert entry['classification']=='derived'
    assert entry['lineage']['operation']=='preparation'
    assert [p['id'] for p in entry['lineage']['parents']]==[parent['id']]
    old=child['current_version_id']
    assert refresh(child['id'])['status']=='succeeded'
    assert storage.resolve_identifier(child['id'])==old
    assert any(row['id']==snapshot['id'] for row in storage.list_datasets())
    with sqlite3.connect(source) as conn:conn.execute("INSERT INTO facts VALUES (3,'a',7)")
    assert refresh(parent['id'])['status']=='succeeded'
    result=refresh(child['id']);assert result['status']=='succeeded',result
    current=storage.resolve_identifier(child['id']);assert current!=old
    assert storage.get(child['id'])['rows']==3
    assert storage.get(snapshot['id'])['rows']==2
    assert refresh(child['id'])['status']=='succeeded'
    assert storage.resolve_identifier(child['id'])==current


def test_failed_renewable_build_preserves_last_good_version(source,monkeypatch):
    parent,snapshot,child=make(source)
    with sqlite3.connect(source) as conn:conn.execute("INSERT INTO facts VALUES (3,'a',7)")
    assert refresh(parent['id'])['status']=='succeeded'
    monkeypatch.setattr(preparation,'run',lambda *a,**k:(_ for _ in ()).throw(ValueError('fixture build failure')))
    result=refresh(child['id']);assert result['status']=='failed'
    assert storage.resolve_identifier(child['id'])==snapshot['id']


def test_multi_source_dag_pins_every_input_and_rebuilds_concat(source):
    left=create();right=create('alias')
    assert refresh(left['id'])['status']==refresh(right['id'])['status']=='succeeded'
    recipe={'name':'concat output','mode':'dag','expected_version':storage.resolve_identifier(left['id']),
            'graph':[{'id':'other','mode':'source','dataset_id':right['id'],'source_version':storage.resolve_identifier(right['id'])},
                     {'id':'combined','mode':'concat','right_parent':'other'}],'target':'combined'}
    snapshot=preparation.run(left['id'],recipe)
    child=renewable.create(renewable.Create(dataset_id=snapshot['id']))
    assert storage.get(child['id'])['rows']==4
    with sqlite3.connect(source) as conn:conn.execute("INSERT INTO facts VALUES (3,'a',7)")
    assert refresh(left['id'])['status']==refresh(right['id'])['status']=='succeeded'
    result=refresh(child['id']);assert result['status']=='succeeded',result
    assert storage.get(child['id'])['rows']==6
    assert storage.get(snapshot['id'])['rows']==4
    state=managed.detail(child['id'])
    assert state['last_input_versions']=={p['id']:storage.resolve_identifier(p['id']) for p in [left,right]}
