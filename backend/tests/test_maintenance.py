from app.cluster.maintenance import object_keys,eligible,collect
from app.cluster.metrics import prometheus
import pytest


def test_reference_walker_protects_nested_artifacts_and_sessions():
    key='workspaces/'+'a'*64+'/models/a.json'
    assert list(object_keys({'artifact':[{'descriptor':{'key':key}},key]}))==[key,key]
    assert eligible(key)
    assert not eligible('workspaces/'+'a'*64+'/inbox/raw.csv')
    assert not eligible('workspaces/'+'a'*64+'/data/../raw.csv')
    with pytest.raises(ValueError): collect(grace_seconds=0)


def test_prometheus_has_aggregate_labels_only():
    result=prometheus({'jobs':{'queued':2},'oldest_queued_seconds':20,'alerts':[]})
    assert 'prism_jobs{status="queued"} 2' in result
    assert 'prism_alerts 0' in result
