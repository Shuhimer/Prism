from ..support.connectors import configure_connectors
import json
import pytest
from app import agent,preparation,preparation_agent as pa,storage
from ..support.managed_sources import source,create,refresh
from ..support.agent import dataset,configured


def context(identifier):
    recipe=preparation.Recipe(name='clean',mode='dag',expected_version=identifier,target='clean',graph=[{'id':'clean','steps':[{'kind':'fill_null','column':'x','value':0}]}])
    return agent.ScreenContext(page='preparation',dataset_id=identifier,preparation=pa.PreparationContext(recipe=recipe,selected_node='clean'))


def test_preparation_drafts_are_typed_and_never_execute(dataset,monkeypatch):
    screen=context(dataset)
    monkeypatch.setattr(preparation,'run',lambda *a:pytest.fail('A draft must not execute'))
    proposal=pa.PreparationProposal(type='preparation',title='결측값 정리',reason='평균 왜곡을 확인하세요.',dataset_id=dataset,recipe=screen.preparation.recipe)
    result=pa.validate_proposal(proposal,screen)
    assert result['recipe']['graph'][0]['steps'][0]['kind']=='fill_null'
    assert len(storage.list_datasets())==1 and result['charts']==[]
    proposal.recipe.expected_version='outdated'
    with pytest.raises(ValueError):pa.validate_proposal(proposal,screen.model_copy(update={'preparation':context(dataset).preparation}))


def test_python_generation_is_draft_only_and_rejects_secrets(dataset,configured,monkeypatch):
    screen=context(dataset)
    recipe=screen.preparation.recipe.model_copy(deep=True)
    recipe.graph[0].mode='python';recipe.graph[0].steps=[];recipe.graph[0].code='result = df.fill_null(0)'
    proposal=pa.PreparationProposal(type='preparation',title='Python 초안',reason='',dataset_id=dataset,recipe=recipe)
    assert pa.validate_proposal(proposal,screen)['recipe']['graph'][0]['code']=='result = df.fill_null(0)'
    recipe.graph[0].code='secret-key'
    with pytest.raises(ValueError):pa.validate_proposal(proposal,screen)
    assert len(storage.list_datasets())==1


def test_agent_calls_metadata_and_returns_actionable_preparation(dataset,configured,monkeypatch):
    screen=context(dataset);responses=iter([
        {'tool_calls':[{'id':'meta','type':'function','function':{'name':'dataset_metadata','arguments':json.dumps({'dataset_id':dataset,'columns':['x']})}}]},
        {'tool_calls':[{'id':'draft','type':'function','function':{'name':'propose_preparation','arguments':json.dumps({'type':'preparation','title':'결측값 정리','reason':'표본을 확인하세요.','dataset_id':dataset,'recipe':screen.preparation.recipe.model_dump()})}}]},
        {'content':'미리보기 후 적용하세요.'}])
    captured=[]
    def provider(messages,tools,deadline):
        captured.extend(messages)
        assert {'run_analysis','app_capabilities','app_operation','workspace_metadata'} <= {t['function']['name'] for t in tools}
        return next(responses)
    monkeypatch.setattr(agent,'provider',provider)
    result=agent.chat({'message':'GUI 정리 추천','context':screen.model_dump()})
    assert result['proposals'][0]['type']=='preparation'
    assert [t['name'] for t in result['tools']]==['dataset_metadata','propose_preparation']
    assert 'private row' not in json.dumps(captured)
    assert len(storage.list_datasets())==1


def test_sql_identity_and_advice_use_real_authorized_sources(source,monkeypatch):
    left=create('source');right=create('alias')
    assert refresh(left['id'])['status']=='succeeded' and refresh(right['id'])['status']=='succeeded'
    info=pa.sql_sources([left['id'],right['id']])
    assert info['same_database'] and info['sources'][0]['dialect']=='sqlite'
    serialized=json.dumps(info)
    assert 'PRISM_MANAGED_TEST_DSN' not in serialized and 'sqlite:///' not in serialized
    lversion=storage.resolve_identifier(left['id']);rversion=storage.resolve_identifier(right['id'])
    recipe=preparation.Recipe(name='join',mode='dag',expected_version=lversion,target='merge',graph=[
        {'id':'right','mode':'source','dataset_id':right['id'],'source_version':rversion},
        {'id':'merge','mode':'join','right_parent':'right','left_keys':['id'],'right_keys':['id']}])
    screen=agent.ScreenContext(page='preparation',dataset_id=left['id'],preparation=pa.PreparationContext(recipe=recipe))
    proposal=pa.PreparationProposal(type='sql_tuning',title='필터 pushdown',reason='조회 컬럼과 범위를 줄입니다.',dataset_id=left['id'],dataset_ids=[left['id'],right['id']],sql='SELECT id, value FROM main.facts WHERE value > 0')
    result=pa.validate_proposal(proposal,screen)
    assert result['sql_sources']['same_database'] and 'EXPLAIN' in result['validation']
    assert len(storage.list_datasets())==2
    for sql in ['DELETE FROM main.facts','WITH removed AS (DELETE FROM main.facts RETURNING *) SELECT * FROM removed','SELECT * INTO new_table FROM main.facts']:
        proposal.sql=sql
        with pytest.raises(ValueError):pa.validate_proposal(proposal,screen)
    config=__import__('app.connectors',fromlist=['config']).config();config['alias']['resource_id']='different-db'
    configure_connectors(monkeypatch, config)
    assert not pa.sql_sources([left['id'],right['id']])['same_database']
    config['alias']['tables']=[];configure_connectors(monkeypatch, config)
    from fastapi import HTTPException
    with pytest.raises(HTTPException):pa.sql_sources([right['id']])


def test_snapshot_sql_origin_not_invented(dataset):
    assert pa.sql_sources([dataset])['same_database'] is False
