from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.cluster.context import scope
from app.features.agent_support import prompt_rollout as rollout
from app.features.agent_support.prompt_receipts import record


def test_cluster_pilot_is_workspace_scoped_and_can_be_disabled(monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'cluster')
    monkeypatch.delenv('PRISM_AI_NEXT_QUESTION_WORKSPACES', raising=False)
    assert not rollout.enabled_for_workspace()
    monkeypatch.setenv('PRISM_AI_NEXT_QUESTION_WORKSPACES', ' research, qa ')
    with scope('person', 'research'):
        assert rollout.enabled_for_workspace()
    with scope('person', 'another'):
        assert not rollout.enabled_for_workspace()
    monkeypatch.setenv('DATA_VIZ_MODE','local')
    monkeypatch.delenv('PRISM_AI_NEXT_QUESTION_WORKSPACES')
    assert rollout.enabled_for_workspace()
    monkeypatch.setenv('PRISM_AI_NEXT_QUESTION_WORKSPACES','')
    assert not rollout.enabled_for_workspace()


def test_optional_product_events_accept_no_content(monkeypatch):
    monkeypatch.setattr(rollout.accounts, 'ensure_member', lambda: {})
    monkeypatch.setenv('PRISM_AI_NEXT_QUESTION_WORKSPACES','*')
    monkeypatch.delenv('PRISM_AI_NEXT_QUESTION_METRICS', raising=False)
    event=rollout.PromptEvent(event='shown',stage='analysis_result',duration_ms=250)
    with pytest.raises(HTTPException) as error:rollout.record_event(event)
    assert error.value.status_code == 404
    with pytest.raises(ValidationError):
        rollout.PromptEvent(event='shown',stage='analysis_result',text='private')
    monkeypatch.setenv('PRISM_AI_NEXT_QUESTION_METRICS','true')
    logged=[]
    monkeypatch.setattr(rollout.activity,'safe_record',lambda *args:logged.append(args))
    rollout.record_event(event)
    assert logged == [('next_question','analysis_result','shown',250)]


def test_receipts_bind_metadata_and_failed_results_to_visible_target():
    receipts=[]
    context=SimpleNamespace(page='data',dataset_id='d',filters=[],visible_analysis=None)
    args=SimpleNamespace(dataset_id='other',filters=[])
    data={'columns':[{'name':'last','missing':0}]}
    record(receipts,'dataset_metadata',data,args,context)
    assert not receipts
    args.dataset_id='d'
    record(receipts,'dataset_metadata',data,args,context)
    assert {r['action_id'] for r in receipts}=={'inspect_missing_values','describe_column'}
    receipts.clear()
    context.visible_analysis=SimpleNamespace(job_id='j',column_index=0,diagnostic_key=None)
    value={'id':'j','column_index':1,'column_status':'failed','status':'succeeded'}
    record(receipts,'get_analysis_result',value,args,context)
    assert not receipts
    value['column_index']=0
    record(receipts,'get_analysis_result',value,args,context)
    assert receipts==[{'action_id':'explain_analysis_failure','job_id':'j','dataset_id':'d','column_index':0}]


def test_dataset_wide_missing_receipt_requires_complete_column_coverage():
    context = SimpleNamespace(page='data', dataset_id='orders', filters=[])
    args = SimpleNamespace(dataset_id='orders', filters=[])
    result = {'total_columns': 2, 'columns': [{'name': 'amount', 'missing': 1}]}
    target = {'action_id': 'inspect_missing_values', 'dataset_id': 'orders'}
    receipts = []
    record(receipts, 'dataset_metadata', result, args, context)
    assert target not in receipts
    result['columns'].append({'name': 'region', 'missing': 0})
    record(receipts, 'dataset_metadata', result, args, context)
    assert target in receipts
