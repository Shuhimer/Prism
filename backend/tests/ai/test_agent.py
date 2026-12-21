from ..support.agent import dataset, configured, request, tool
import json
import time
import pandas as pd
import pytest
from fastapi import HTTPException
from app import agent, storage
from app.cluster import operations, repository, shared_boards






def test_metadata_exact_filtered_and_no_rows(dataset):
    result = agent.metadata(dataset, {'columns': ['x']})
    col = result['columns'][0]
    assert (col['mean'], col['median'], col['std'], col['missing'], col['unique']) == (2, 2, 1, 1, 3)
    assert col['median_approximate'] is False
    assert 'private row' not in json.dumps(result)
    filtered = agent.metadata(dataset, {'columns': ['x'], 'filters': [{'column': 'group', 'operator': 'in', 'values': ['a']}]})
    assert filtered['rows'] == 2
    assert filtered['columns'][0]['mean'] == 1.5
    empty = agent.metadata(dataset, {'columns': ['x'], 'filters': [{'column': 'group', 'operator': 'in', 'values': ['no']}]})
    assert empty['rows'] == 0 and empty['columns'][0]['median'] is None


def test_metadata_resolves_public_validation_and_timeout_hooks(dataset, monkeypatch):
    calls = []
    validate = agent.validate_columns
    session = agent.engine.session

    def checked(identifier, columns):
        calls.append((identifier, columns))
        return validate(identifier, columns)

    def timed_session(*args, **kwargs):
        assert kwargs['timeout_seconds'] == 7
        return session(*args, **kwargs)

    monkeypatch.setattr(agent, 'validate_columns', checked)
    monkeypatch.setattr(agent, 'settings', lambda: {'timeout_seconds': 7})
    monkeypatch.setattr(agent.engine, 'session', timed_session)
    result = agent.metadata(dataset, {'columns': ['x'], 'filters': [
        {'column': 'group', 'operator': 'in', 'values': ['a']}
    ]})
    assert result['rows'] == 2
    assert calls == [(dataset, ['x'])]


def test_metadata_uses_dashboard_relationship_filters_and_revision(dataset):
    from app.features.relationships import service
    from app.features.relationships.schemas import Graph
    dimension = storage.save('regions', pd.DataFrame({'area': ['a', 'b']}))['id']
    graph = service.save(Graph(relationships=[{'id': 'area-target', 'source': dimension, 'target': dataset,
        'keys': [{'source': 'area', 'target': 'group'}]}]))
    result = agent.metadata(dataset, {'columns': ['x'], 'related_filters': [
        {'dataset_id': dimension, 'filters': [{'column': 'area', 'operator': 'in', 'values': ['b']}]}
    ], 'relationship_revision': graph.revision})
    assert result['rows'] == 2
    assert result['columns'][0]['mean'] == 3
    assert result['related_filter_count'] == 1
    assert result['filters'] == [] and 'related_filters' not in result
    with pytest.raises(HTTPException) as error:
        agent.metadata(dataset, {'columns': ['x'], 'related_filters': [
            {'dataset_id': dimension, 'filters': [{'column': 'area', 'operator': 'in', 'values': ['b']}]}
        ], 'relationship_revision': graph.revision - 1})
    assert error.value.status_code == 409


def test_builder_batch_context_is_bounded_and_active_index_is_valid(dataset):
    chart={'kind':'bar','x':'group','y':'x'}
    context=agent.BuilderBatchContext(charts=[chart]*100,active_index=99)
    assert len(context.charts)==100 and context.active_index==99
    with pytest.raises(Exception):agent.BuilderBatchContext(charts=[chart]*101)
    with pytest.raises(Exception):agent.BuilderBatchContext(charts=[chart],active_index=1)


def test_builder_multi_chart_proposal_is_validated_as_a_collection(dataset,monkeypatch):
    chart={'kind':'bar','x':'group','y':'x'}
    calls=[]
    original=agent.validate_columns
    def counted(identifier,columns):
        calls.append(identifier)
        return original(identifier,columns)
    monkeypatch.setattr(agent,'validate_columns',counted)
    context=agent.ScreenContext(page='builder',dataset_id=dataset,chart=chart,builder_batch={'charts':[chart,{'kind':'line','x':'group','y':'x'}],'active_index':1})
    result=agent.validate_proposal({'type':'chart','title':'Collection','reason':'Requested','dataset_id':dataset,'charts':[chart,{'kind':'line','x':'group','y':'x'}]},context)
    assert len(result['charts'])==2
    assert calls==[dataset]


def test_builder_collection_limits_and_update_chart_remains_single(dataset):
    chart={'kind':'bar','x':'group','y':'x'}
    context=agent.ScreenContext(page='builder',dataset_id=dataset,chart=chart,builder_batch={'charts':[chart],'active_index':0})
    with pytest.raises(ValueError):
        agent.validate_proposal({'type':'chart','title':'Too many','reason':'Requested','dataset_id':dataset,'charts':[chart]*101},context)
    with pytest.raises(ValueError,match='one chart'):
        agent.validate_proposal({'type':'update_chart','title':'Update','reason':'Requested','dataset_id':dataset,'charts':[chart,chart]},context)


@pytest.mark.parametrize('charts,analysis_widgets',[
    ([{'kind':'bar','x':'group','y':'x'}],[{'job_id':'unverified','title':'Analysis'}]),
    ([{'kind':'bar','x':'group','y':'x','metric':{'id':'metric-a','version':1}},
      {'kind':'bar','x':'group','y':'x','metric':{'id':'metric-b','version':1}}],[]),
])
def test_builder_chart_proposals_with_dashboard_only_artifacts_are_rejected(dataset,charts,analysis_widgets):
    context=agent.ScreenContext(page='builder',dataset_id=dataset,chart={'kind':'bar','x':'group','y':'x'})
    with pytest.raises(ValueError,match='dashboard'):
        agent.validate_proposal({'type':'chart','title':'Not a builder collection','reason':'Requested','dataset_id':dataset,'charts':charts,'analysis_widgets':analysis_widgets},context)


def test_dashboard_additions_respect_existing_widget_count(dataset):
    chart={'kind':'bar','x':'group','y':'x'}
    board={'id':'board','name':'Board','revision':1,'widgets':[{'id':f'w{i}','datasetId':dataset,'config':chart} for i in range(100)]}
    context=agent.ScreenContext(page='dashboard',dataset_id=dataset,board_id='board',board=board)
    with pytest.raises(ValueError,match='up to 100 widgets'):
        agent.validate_proposal({'type':'chart','title':'One too many','reason':'Requested','dataset_id':dataset,'charts':[chart]},context)


def test_metadata_wide_pagination_and_validation(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'workspace.sqlite3')
    identifier = storage.save('wide', pd.DataFrame({f'c{i}': [i] for i in range(305)}))['id']
    result = agent.metadata(identifier, {'offset': 300, 'limit': 10})
    assert len(result['columns']) == 5 and result['total_columns'] == 305
    assert agent.metadata(identifier, {'search': 'c304'})['columns'][0]['name'] == 'c304'
    with pytest.raises(HTTPException): agent.metadata(identifier, {'columns': ['invented']})
    with pytest.raises(HTTPException): agent.metadata(identifier, {'filters': [{'column': 'invented', 'operator': 'in', 'values': ['a']}]})


def test_metadata_preserves_persisted_estimator_scope(dataset, monkeypatch):
    real = storage.get
    def fake(identifier):
        value = real(identifier); value['rows'] = 100001; return value
    monkeypatch.setattr(storage, 'get', fake)
    result = agent.metadata(dataset, {'columns': ['x']})
    # A cached exact median must not be relabeled as an estimate by response logic.
    assert not result['columns'][0]['median_approximate']
    assert result['statistics_source']=='persisted_dataset_version'
    assert 't-digest' in result['approximation']['median']


def test_workspace_authorization_before_source(dataset, monkeypatch):
    from app.cluster.context import scope
    with storage.use_catalog(storage.catalog_path().parent / 'other' / 'workspace.sqlite3'), scope('other', 'other'):
        with pytest.raises(HTTPException) as error: agent.metadata(dataset, {})
        assert error.value.status_code == 404


def test_typed_loop_proposal_and_rejected_tools(dataset, configured, monkeypatch):
    replies = iter([
        {'tool_calls': [tool('dataset_metadata', {'dataset_id': dataset, 'columns': ['x']}), tool('execute_sql', {'sql': 'select *'}), tool('dataset_metadata', {'dataset_id': dataset, 'columns': ['invented']})]},
        {'tool_calls': [tool('propose_visualization', {'type': 'chart', 'title': 'Average', 'reason': 'Compare groups', 'dataset_id': dataset, 'charts': [{'x': 'group', 'y': 'x', 'aggregation': 'mean'}]})]},
        {'content': 'The average is 2.'}])
    captured = []
    def fake(messages, tools, deadline):
        captured.append(json.dumps(messages)); return next(replies)
    monkeypatch.setattr(agent, 'provider', fake)
    value = agent.chat(request(dataset))
    assert len(value['proposals']) == 1
    assert len([t for t in value['tools'] if t['summary'].startswith('Rejected')]) == 2
    assert 'private row' not in ''.join(captured)


def test_proposal_rejects_hallucinated_columns(dataset):
    with pytest.raises(HTTPException):
        agent.validate_proposal({'type': 'chart', 'title': 'bad', 'reason': '', 'dataset_id': dataset, 'charts': [{'x': 'invented', 'y': 'x'}]})


def test_provider_wire_and_no_secret_response(configured, monkeypatch):
    seen = {}
    class Response:
        status_code = 200
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def iter_content(self, chunk_size): yield b'{"choices":[{"message":{"role":"assistant","content":"ok"}}]}'
    def post(url, **kwargs): seen.update(url=url, **kwargs); return Response()
    monkeypatch.setattr(agent.requests, 'post', post)
    assert agent.provider([{'role': 'user', 'content': 'Hello'}], [], time.monotonic() + 20)['content'] == 'ok'
    assert seen['url'] == 'https://provider.invalid/v1/chat/completions'
    assert seen['headers']['Authorization'] == 'Bearer secret-key'
    assert seen['json']['messages'][0]['role'] == 'user'
    assert agent.safe_text('secret-key https://provider.invalid/v1') == '[redacted] [redacted]'
    assert set(agent.settings()) == {'enabled', 'model', 'timeout_seconds'}


@pytest.mark.parametrize('mode', ['timeout', 'invalid', 'status'])
def test_provider_errors_sanitized(configured, monkeypatch, mode):
    class Response:
        status_code = 500 if mode == 'status' else 200
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def iter_content(self, size): yield b'invalid secret-key'
    def post(*args, **kwargs):
        if mode == 'timeout': raise agent.requests.Timeout('secret-key')
        return Response()
    monkeypatch.setattr(agent.requests, 'post', post)
    with pytest.raises(HTTPException) as error: agent.provider([], [], time.monotonic() + 1)
    assert 'secret-key' not in str(error.value.detail)
    assert error.value.status_code == (504 if mode == 'timeout' else 502)


def test_malformed_tool_response_and_loop_limit(dataset, configured, monkeypatch):
    monkeypatch.setattr(agent, 'provider', lambda *args: {'tool_calls': [None]})
    with pytest.raises(HTTPException) as error: agent.chat(request(dataset))
    assert error.value.status_code == 502
    monkeypatch.setattr(agent, 'provider', lambda *args: {'tool_calls': [tool('describe_screen', {})]})
    result = agent.chat(request(dataset))
    assert len(result['tools']) == agent.MAX_ROUNDS and '한도' in result['message']


def test_insight_filters_and_dispatch(dataset, configured, monkeypatch):
    seen = []
    def fake(messages, tools, deadline): seen.append(messages); return {'content': 'Filtered mean 1.5'}
    monkeypatch.setattr(agent, 'provider', fake)
    value = operations.execute('agent_insight', {'identifier': dataset, 'spec': {'columns': ['x'], 'prompt': 'Explain', 'filters': [{'column': 'group', 'operator': 'in', 'values': ['a']}]}})['value']
    assert value['metadata']['rows'] == 2
    assert value['metadata']['columns'][0]['mean'] == 1.5
    assert 'private row' not in json.dumps(seen)
    assert 'agent_insight' in repository.KINDS


def test_shared_sanitizer_and_job_redaction():
    board = {'grant_id': 'grant', 'id': 'owner', 'name': 'board', 'revision': 3, 'widgets': [{'id': 'a', 'kind': 'agent', 'datasetId': 'secret-dataset', 'config': {'title': 'Insight'}, 'agentColumns': ['x'], 'agentPrompt': 'Explain'}]}
    sanitized = shared_boards.sanitized(board)
    assert 'secret-dataset' not in json.dumps(sanitized)
    private = {'dataset_id':'secret-dataset','rows':4,'filters':[{'column':'region','operator':'in','values':['private-direct']}],
        'related_filter_count':1,'columns':[{'name':'amount','mean':4}]}
    scope={'dataset_id':'secret-dataset','filters':[{'column':'region','operator':'in','values':['private-direct']}],
        'related_filters':[{'dataset_id':'secret-dimension','filters':[{'column':'area','operator':'in','values':['private-related']}]}]}
    job = dict(id='job', kind='agent_insight', status='succeeded', created_at='', updated_at='', error=None, result={'value': {'metadata': private, 'scope':scope,'text': 'ok'}})
    result = shared_boards.scoped_job(job, 'grant')
    assert 'dataset_id' not in result['result']['value']['metadata']
    assert result['result']['value']['metadata']['rows']==4
    assert result['result']['value']['metadata']['columns']==[{'name':'amount','mean':4}]
    assert result['result']['value']['scope']=={'redacted':True}
    assert 'private-direct' not in json.dumps(result) and 'private-related' not in json.dumps(result) and 'secret-dimension' not in json.dumps(result)
    assert job['result']['value']['metadata']['dataset_id'] == 'secret-dataset'
    assert result['poll_url'] == '/shared-dashboards/grant/jobs/job'


def test_disabled_and_local_job(dataset, monkeypatch):
    monkeypatch.delenv('PRISM_AI_API_KEY', raising=False)
    assert not agent.settings()['enabled']
    with pytest.raises(HTTPException) as error: agent.chat(request(dataset))
    assert error.value.status_code == 503
    response = agent.post_metadata(dataset, agent.MetadataRequest(columns=['x']))
    job = json.loads(response.body)
    for _ in range(100):
        value = agent.jobs.get(job['id'])
        if value['status'] in {'succeeded', 'failed'}: break
        time.sleep(.01)
    assert value['status'] == 'succeeded'
    assert value['result']['value']['rows'] == 4


def test_category_counts_and_filter_proposals(dataset):
    result = agent.category_counts(agent.CategoryTool(dataset_id=dataset, column='group'))
    assert result['counts'] == [{'value': 'a', 'count': 2}, {'value': 'b', 'count': 2}]
    context = agent.ScreenContext(page='dashboard', dataset_id=dataset, board_id='board', board={'id':'board','name':'Board','revision':1})
    proposal = {'board_id':'board','revision':1,'type': 'set_filters', 'title': 'Only a', 'reason': 'Requested', 'dataset_id': dataset,
                'filters': [{'column': 'group', 'operator': 'in', 'values': ['a']}], 'charts': []}
    assert agent.validate_proposal(proposal, context)['filters'][0]['column'] == 'group'
    proposal['filters'][0]['column'] = 'missing'
    with pytest.raises(HTTPException): agent.validate_proposal(proposal, context)


def test_analysis_tool_dispatch_is_async_and_preserves_filters(dataset, configured, monkeypatch):
    seen = []
    monkeypatch.setattr(agent.jobs, 'submit', lambda kind, fn, *args: seen.append((kind, args)) or {'id': 'child', 'kind': kind, 'status': 'queued'})
    filters = [{'column': 'group', 'operator': 'in', 'values': ['a']}]
    replies = iter([{'tool_calls': [tool('run_analysis', {'dataset_id': dataset, 'config': {'method': 'descriptive', 'features': ['x']}, 'filters': filters})]}, {'content': 'Analysis queued.'}])
    monkeypatch.setattr(agent, 'provider', lambda *args: next(replies))
    value = request(dataset); value['context']['filters'] = filters
    result = agent.chat(value)
    assert result['analysis_jobs'][0]['id'] == 'child'
    assert seen[0][0] == 'analysis'
    assert seen[0][1][-1][0].column == 'group'


def test_update_proposal_target_and_revision(dataset):
    context = agent.ScreenContext(page='dashboard', dataset_id=dataset, board_id='board', board={'id': 'board', 'name': 'Board', 'revision': 2, 'widgets': [{'id': 'widget', 'datasetId': dataset, 'kind': 'chart'}]})
    proposal = {'type': 'update_chart', 'title': 'New', 'reason': '', 'dataset_id': dataset, 'board_id': 'board', 'widget_id': 'widget', 'revision': 2, 'charts': [{'x': 'group', 'y': 'x'}]}
    assert agent.validate_proposal(proposal, context)['widget_id'] == 'widget'
    proposal['revision'] = 1
    with pytest.raises(ValueError): agent.validate_proposal(proposal, context)


def test_shared_insight_restricted_columns_and_revision(monkeypatch, configured):
    monkeypatch.setattr(storage, "get", lambda _: {"columns": [{"name": "category", "dtype": "VARCHAR"}, {"name": "x", "dtype": "DOUBLE"}, {"name": "hidden", "dtype": "DOUBLE"}]})
    from contextlib import contextmanager
    board = {'grant_id': 'grant', 'workspace': 'owner-space', 'owner_subject': 'owner', 'revision': 2, 'widgets': [
        {'id': 'ai', 'kind': 'agent', 'datasetId': 'dataset', 'agentColumns': ['x'], 'agentPrompt': 'Persisted prompt'},
        {'id': 'chart', 'datasetId': 'dataset', 'config': {'kind': 'bar', 'x': 'category', 'y': 'hidden'}}]}
    class Connection:
        def execute(self, sql, args=()): return self
        def fetchone(self): return {'widget_id': 'ai', 'revision': 1}
    @contextmanager
    def connection(): yield Connection()
    monkeypatch.setattr(shared_boards, 'cluster_only', lambda: None)
    monkeypatch.setattr(shared_boards.db, 'connection', connection)
    monkeypatch.setattr(shared_boards, 'access', lambda *args, **kwargs: board)
    with pytest.raises(HTTPException) as error:
        shared_boards.agent_insight('grant', 'ai', shared_boards.InsightBody(filters=[{'column': 'hidden', 'operator': 'range', 'lower': 0}]))
    assert error.value.status_code == 422
    with pytest.raises(HTTPException) as error: shared_boards.authorized_job(Connection(), 'grant', 'job')
    assert error.value.status_code == 404
    with pytest.raises(Exception): shared_boards.InsightBody.model_validate({'columns': ['hidden'], 'prompt': 'Override'})


def test_metadata_join_and_pivot(dataset):
    from app import relational
    from app.query_models import JoinSpec, PivotSpec
    right = storage.save('labels', pd.DataFrame({'group': ['a', 'b'], 'rank': [10, 20]}))['id']
    joined = relational.create_join(JoinSpec(left_id=dataset, right_id=right, keys=[{'left': 'group', 'right': 'group'}]))['id']
    assert agent.metadata(joined, {'columns': ['x']})['columns'][0]['median'] == 2
    pivot = relational.create_pivot(dataset, PivotSpec(rows=['secret'], column='group', value='x', values=['a', 'b']))['id']
    value = agent.metadata(pivot, {'columns': ['a']})
    assert value['rows'] == 1
    assert value['columns'][0]['max'] == 3


def test_older_provider_token_parameter(configured, monkeypatch):
    seen = []
    class Response:
        status_code = 200
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def iter_content(self, size): yield b'{"choices":[{"message":{"content":"ok"}}]}'
    monkeypatch.setenv('PRISM_AI_TOKEN_PARAMETER', 'max_tokens')
    monkeypatch.setattr(agent.requests, 'post', lambda *args, **kwargs: seen.append(kwargs['json']) or Response())
    agent.provider([], [], time.monotonic() + 2)
    assert 'max_tokens' not in seen[0] and 'max_completion_tokens' not in seen[0]


def test_builder_update_and_image_validation(dataset):
    context = agent.ScreenContext(page='builder', dataset_id=dataset, chart={'x': 'group', 'y': 'x'})
    assert agent.validate_proposal({'type': 'update_chart', 'title': 'Mean', 'reason': '', 'dataset_id': dataset, 'charts': [{'x': 'group', 'y': 'x', 'aggregation': 'mean'}]}, context)['type'] == 'update_chart'
    from pydantic import ValidationError
    for images in [['https://private.invalid/x.png'], ['data:image/png;base64,bm90LXBuZw=='], ['data:image/png;base64,!!!!']]:
        with pytest.raises(ValidationError): agent.ChatRequest.model_validate({**request(dataset), 'images': images})


def test_verified_image_payload_and_model_rationale(dataset, configured, monkeypatch):
    from app import ai_models
    import base64
    image = 'data:image/png;base64,' + base64.b64encode(b'\x89PNG\r\n\x1a\nimage').decode()
    selected = {'id': 'vision', 'model': 'vision-model', 'api_key': 'private-registry-key', 'base_url': 'https://vision.invalid/v1', 'timeout_seconds': 60, 'rationale': 'Verified vision routing'}
    seen = []
    monkeypatch.setattr(ai_models, 'resolve_model', lambda **kwargs: seen.append(kwargs) or selected)
    def fake(config, payload, deadline):
        assert config['api_key'] == 'private-registry-key'
        seen.append(payload)
        return {'choices': [{'message': {'content': 'private-registry-key answer'}}]}
    monkeypatch.setattr(ai_models, 'provider_post', fake)
    reply = agent.chat({**request(dataset), 'model_id': 'vision', 'images': [image]})
    assert seen[0]['has_images'] is True
    assert seen[1]['messages'][-1]['content'][1]['image_url']['url'] == image
    assert all(image not in m['content'] for m in seen[1]['messages'][:-1])
    assert reply['model_id'] == 'vision' and reply['model_rationale'] == 'Verified vision routing'
    assert 'private-registry-key' not in reply['message']
    assert agent._ACTIVE_MODEL.get() is None


def test_text_model_does_not_silently_drop_images(dataset, configured, monkeypatch):
    from app import ai_models
    import base64
    monkeypatch.setattr(ai_models, 'resolve_model', lambda **kwargs: None)
    image = 'data:image/png;base64,' + base64.b64encode(b'\x89PNG\r\n\x1a\nimage').decode()
    with pytest.raises(HTTPException) as error: agent.chat({**request(dataset), 'images': [image]})
    assert error.value.status_code == 422


def test_shared_insight_resolves_model_in_owner_scope(monkeypatch):
    monkeypatch.setattr(storage, "get", lambda _: {"columns": [{"name": "category", "dtype": "VARCHAR"}, {"name": "x", "dtype": "DOUBLE"}, {"name": "hidden", "dtype": "DOUBLE"}]})
    from contextlib import contextmanager
    from app.cluster.context import identity, scope
    board = {'grant_id': 'grant', 'workspace': 'owner-space', 'owner_subject': 'owner', 'revision': 2, 'widgets': [
        {'id': 'ai', 'kind': 'agent', 'datasetId': 'dataset', 'agentColumns': ['x'], 'agentPrompt': 'Persisted prompt'}]}
    class Connection:
        def execute(self, *args): pass
    @contextmanager
    def connection(): yield Connection()
    seen = []
    monkeypatch.setattr(shared_boards, 'cluster_only', lambda: None)
    monkeypatch.setattr(shared_boards.db, 'connection', connection)
    monkeypatch.setattr(shared_boards, 'access', lambda *args, **kwargs: board)
    monkeypatch.setattr(agent, 'require_enabled', lambda **kwargs: seen.append((identity().workspace, identity().subject, kwargs)) or {'id':'shared-model'})
    monkeypatch.setattr(shared_boards.repository, 'submit', lambda *args, **kwargs: dict(id='job', kind='agent_insight', status='queued', created_at='', updated_at='', error=None, result=None))
    with scope('guest', 'recipient-space'):
        response = shared_boards.agent_insight('grant', 'ai', shared_boards.InsightBody())
        assert identity().workspace == 'recipient-space'
    assert response.status_code == 202
    assert seen == [('owner-space', 'owner', {'task': 'insight', 'allow_personal': False})]


def test_private_and_shared_insight_model_policy(dataset, configured, monkeypatch):
    from app import ai_models
    policies = []
    monkeypatch.setattr(ai_models, 'resolve_model', lambda **kwargs: policies.append(kwargs['allow_personal']) or None)
    monkeypatch.setattr(agent, 'provider', lambda *args: {'content': 'Computed insight'})
    payload = {'identifier': dataset, 'spec': {'columns': ['x'], 'prompt': 'Explain'}}
    assert agent.dispatch('agent_insight', payload)['text'] == 'Computed insight'
    assert agent.dispatch('agent_insight', {**payload, 'shared_scope': 'grant:widget:revision'})['text'] == 'Computed insight'
    assert policies == [True, False]


def test_dashboard_widget_updates_validate_existing_dataset_layout(dataset):
    from pydantic import ValidationError
    other = storage.save('other', pd.DataFrame({'axis': ['one'], 'measure': [10]}))['id']
    context = agent.ScreenContext(page='dashboard', dataset_id=dataset, board_id='board', board={'id': 'board', 'name': 'Board', 'revision': 2, 'widgets': [
        {'id': 'first', 'kind': 'chart', 'datasetId': dataset}, {'id': 'second', 'kind': 'chart', 'datasetId': other}, {'id': 'note', 'kind': 'text'}]})
    proposal = {'type': 'update_dashboard', 'title': 'Layout update', 'reason': '', 'dataset_id': dataset, 'board_id': 'board', 'revision': 2, 'charts': [], 'widget_updates': [
        {'widget_id': 'second', 'config': {'x': 'axis', 'y': 'measure'}, 'layout': {'x': 20, 'y': 40, 'w': 640, 'h': 410, 'z': 1}}, {'widget_id': 'note', 'placed': False}]}
    value = agent.validate_proposal(proposal, context)
    assert value['widget_updates'][0]['config']['y'] == 'measure'
    assert value['widget_updates'][1]['placed'] is False
    proposal['widget_updates'][0]['config']['y'] = 'x'
    with pytest.raises(HTTPException): agent.validate_proposal(proposal, context)
    proposal['widget_updates'] = [{'widget_id': 'missing'}]
    with pytest.raises(ValueError): agent.validate_proposal(proposal, context)
    proposal['widget_updates'] = [{'widget_id': 'note', 'config': {'x': 'group', 'y': 'x'}}]
    with pytest.raises(ValueError): agent.validate_proposal(proposal, context)
    proposal['widget_updates'] = [{'widget_id': 'note', 'layout': {'x': 0, 'y': 0, 'w': 1, 'h': 100, 'z': 0}}]
    with pytest.raises(ValidationError): agent.validate_proposal(proposal, context)


def test_dashboard_validates_partial_widget_layouts_in_proposal_order(dataset):
    from pydantic import ValidationError
    context = agent.ScreenContext(page='dashboard', dataset_id=dataset, board_id='board', board={
        'id': 'board', 'name': 'Board', 'revision': 2, 'widgets': [{'id': 'first', 'datasetId': dataset}]})
    proposal = {'type': 'update_dashboard', 'title': 'Board', 'reason': '', 'dataset_id': dataset,
                'board_id': 'board', 'revision': 2, 'charts': [{'x': 'group', 'y': 'x'}],
                'report_notes': ['A note'], 'widget_layouts': [{'w': 800}, None],
                'widget_updates': [{'widget_id': 'first', 'layout': {'x': 0, 'h': 500}}]}
    output = agent.validate_proposal(proposal, context)
    assert output['widget_updates'][0]['layout'] == {'x': 0, 'h': 500}
    assert output['widget_layouts'] == [{'w': 800}, None]
    with pytest.raises(ValueError, match='match the new dashboard widgets'):
        agent.validate_proposal({**proposal, 'widget_layouts': [{'w': 800}]}, context)
    with pytest.raises(ValidationError, match='at least one layout field'):
        agent.validate_proposal({**proposal, 'widget_layouts': [{'w': None}, None]}, context)
    with pytest.raises(ValidationError):
        agent.validate_proposal({**proposal, 'widget_layouts': [{'x': float('inf')}, None]}, context)


def test_analysis_result_only_returns_aggregates_and_authorizes(dataset, monkeypatch):
    base = {'id': 'analysis', 'kind': 'analysis', 'status': 'succeeded', 'error': None, 'result': {'analysis': {'method': 'regression', 'dataset_id': dataset, 'metrics': [{'label': 'R2', 'value': .8}], 'notes': ['Aggregate result'], 'plot': {'data': [{'raw': 'secret-individual'}]}, 'tables': [{'title': 'Coefficients', 'columns': ['feature', 'coefficient'], 'rows': [{'feature': 'x', 'coefficient': 2}]}]}}}
    monkeypatch.setattr(agent.jobs, 'get', lambda identifier: base)
    value = agent.analysis_result(agent.AnalysisResultTool(job_id='analysis'))
    assert value['tables'][0]['rows'][0]['coefficient'] == 2
    assert 'secret-individual' not in json.dumps(value)
    base['result']['analysis']['method'] = 'qq'
    base['result']['analysis']['tables'][0]['rows'] = [{'raw': 'individual observation'}]
    assert agent.analysis_result(agent.AnalysisResultTool(job_id='analysis'))['tables'] == []
    def denied(identifier): raise HTTPException(404, 'Missing scoped job')
    monkeypatch.setattr(agent.jobs, 'get', denied)
    with pytest.raises(HTTPException): agent.analysis_result(agent.AnalysisResultTool(job_id='other-workspace'))


def test_cluster_child_analysis_idempotency_survives_parent_retry(dataset, monkeypatch):
    from app.cluster.context import Attempt, scope
    seen = []
    real_validate = agent.validate_columns
    profile, columns = real_validate(dataset, ['x'])
    monkeypatch.setattr(agent, 'enabled', lambda: True)
    monkeypatch.setattr(agent, 'validate_columns', lambda *args: (profile, columns))
    def submit(kind, payload, key=None):
        seen.append((kind, payload, key))
        return {'id': key or 'direct', 'kind': kind, 'status': 'queued'}
    monkeypatch.setattr(repository, 'submit', submit)
    args = agent.AnalysisTool(dataset_id=dataset, config={'method': 'descriptive', 'features': ['x']})
    with scope('owner', 'workspace', Attempt('parent-job', 1, 'result-one')):
        first = agent.submit_analysis(args)
    with scope('owner', 'workspace', Attempt('parent-job', 2, 'result-two')):
        second = agent.submit_analysis(args)
        different = agent.submit_analysis(args.model_copy(update={'config': args.config.model_copy(update={'method': 'normality'})}))
    with scope('owner', 'workspace'):
        agent.submit_analysis(args)
    assert first['id'] == second['id']
    assert different['id'] != first['id']
    assert seen[0][2].startswith('agent-analysis:parent-job:')
    assert seen[-1][2] is None


def test_provider_secret_error_context_is_suppressed_in_logs(configured, monkeypatch, caplog):
    import logging
    import traceback
    def fail(*args, **kwargs): raise agent.requests.Timeout('secret-key https://provider.invalid/v1')
    monkeypatch.setattr(agent.requests, 'post', fail)
    with caplog.at_level(logging.ERROR):
        try:
            agent.provider([], [], time.monotonic() + 2)
        except HTTPException as error:
            assert error.__suppress_context__
            formatted = ''.join(traceback.format_exception(error))
            logging.getLogger('provider-test').exception('Job attempt failed')
    assert 'secret-key' not in formatted
    assert 'provider.invalid' not in formatted
    assert 'secret-key' not in caplog.text
    assert 'provider.invalid' not in caplog.text


def test_agent_catalog_and_screen_use_same_navigation(dataset, configured, monkeypatch):
    from app.features.analytics.catalog import catalog
    replies=iter([{'tool_calls':[tool('analysis_catalog',{}),tool('describe_screen',{},'screen')]},{'content':'Choose a regression method.'}])
    captured=[]
    def fake(messages, tools, deadline):
        captured.extend(json.loads(m['content']) for m in messages if m.get('role')=='tool')
        return next(replies)
    monkeypatch.setattr(agent,'provider',fake)
    body=request(dataset)
    body['context'].update(page='statistics',analysis_category='prediction',navigation_path=['Analysis','Regression models'])
    reply=agent.chat(body)
    assert all(t['summary']=='Completed validated tool' for t in reply['tools'])
    shared = catalog()
    discovery = next(value for value in captured if 'categories' in value)
    for field in ('categories', 'methodology', 'navigation'):
        assert discovery[field] == shared[field]
    assert discovery['method_count'] == sum(len(category['methods']) for category in shared['categories'])
    assert any(item.get('analysis_category')=='prediction' for item in captured)
    assert 'private row' not in json.dumps(captured)


@pytest.mark.parametrize('allowed',[False,True])
def test_explicit_ui_action_tool_is_opt_in_and_validated(dataset,configured,monkeypatch,allowed):
    seen=[]
    proposal={'type':'chart','dataset_id':dataset,'title':'Requested chart','reason':'Explicit creation request','charts':[{'kind':'bar','x':'group','y':'x','aggregation':'sum','title':'Requested chart'}]}
    def fake(messages,tools,deadline):
        seen.append([tool['function']['name'] for tool in tools])
        if messages[-1]['role']=='tool':return {'content':'Validated UI action ready.'}
        return {'tool_calls':[{'id':'apply-1','type':'function','function':{'name':'apply_visualization','arguments':json.dumps(proposal)}}]}
    monkeypatch.setattr(agent,'provider',fake)
    result=agent.chat({**request(dataset),'apply_changes':allowed})
    assert ('apply_visualization' in seen[0]) is allowed
    assert bool(result['proposals']) is allowed
    if allowed:assert result['proposals'][0]['execution']=='apply'


def test_only_one_ui_application_per_reply(dataset,configured,monkeypatch):
    proposal={'type':'chart','dataset_id':dataset,'title':'Chart','reason':'Requested','charts':[{'kind':'bar','x':'group','y':'x','aggregation':'sum','title':'Chart'}]}
    replies=iter([{'tool_calls':[{'id':str(i),'type':'function','function':{'name':'apply_visualization','arguments':json.dumps(proposal)}} for i in range(2)]},{'content':'Ready'}])
    monkeypatch.setattr(agent,'provider',lambda *a:next(replies))
    result=agent.chat({**request(dataset),'apply_changes':True})
    assert len(result['proposals'])==1


def test_ui_action_does_not_depend_on_provider_followup(dataset,configured,monkeypatch):
    calls=[]
    def fake(*args):
        calls.append(1)
        if len(calls)>1:raise HTTPException(504,'Follow-up unavailable')
        return {'tool_calls':[tool('apply_visualization',{'type':'chart','dataset_id':dataset,'title':'Chart','reason':'Requested','charts':[{'kind':'bar','x':'group','y':'x','title':'Chart'}]})]}
    monkeypatch.setattr(agent,'provider',fake)
    result=agent.chat({**request(dataset),'apply_changes':True})
    assert result['proposals'][0]['execution']=='apply'
    assert len(calls)==1


def test_rejected_tool_receives_safe_field_recovery(dataset,configured,monkeypatch):
    captured=[]
    def fake(messages,*args):
        if messages[-1]['role']=='tool':
            captured.append(json.loads(messages[-1]['content']))
            return {'content':'Please specify chart settings.'}
        return {'tool_calls':[tool('apply_visualization',{'type':'chart','dataset_id':dataset,'api_key':'private-secret'})]}
    monkeypatch.setattr(agent,'provider',fake)
    result=agent.chat({**request(dataset),'apply_changes':True})
    assert not result['proposals']
    assert any(item['path']=='title' for item in captured[0]['fields'])
    assert 'private-secret' not in json.dumps(captured)
    assert 'recovery' in captured[0]


def test_builder_filter_command_is_rejected_instead_of_false_success(dataset):
    with pytest.raises(ValueError,match='chart.cross_filters'):
        agent.validate_proposal({'type':'set_filters','title':'Filter','reason':'Requested','dataset_id':dataset},agent.ScreenContext(page='builder',dataset_id=dataset))


def test_chart_update_cannot_change_widget_dataset(dataset):
    chart={'kind':'bar','x':'group','y':'x','title':'Chart'}
    context=agent.ScreenContext(page='dashboard',dataset_id=dataset,board_id='board',board={'id':'board','name':'Board','revision':1,'widgets':[{'id':'widget','datasetId':'another','config':chart}]})
    with pytest.raises(ValueError,match='Chart target required'):
        agent.validate_proposal({'type':'update_chart','board_id':'board','widget_id':'widget','revision':1,'title':'Chart','reason':'Requested','dataset_id':dataset,'charts':[chart]},context)



def test_cluster_autosave_revision_rebases_only_identical_snapshot(dataset,monkeypatch):
    from contextlib import contextmanager
    from app.cluster import db,sharing
    from app.cluster.context import scope
    profile,columns=agent.validate_columns(dataset,[])
    monkeypatch.setattr(agent,'validate_columns',lambda *args:(profile,columns))
    monkeypatch.setattr(agent,'enabled',lambda:True)
    monkeypatch.setattr(sharing,'require',lambda *args:None)
    chart={'kind':'bar','x':'group','y':'x','title':'Chart'}
    row={'name':'Board','revision':2,'widgets':[{'id':'widget','datasetId':dataset,'kind':'chart','config':chart,'wide':False}]}
    class Connection:
        def execute(self,*args):return self
        def fetchone(self):return row
    @contextmanager
    def connection():yield Connection()
    monkeypatch.setattr(db,'connection',connection)
    context=agent.ScreenContext(page='dashboard',dataset_id=dataset,board_id='board',board={'id':'board','name':'Board','revision':1,'widgets':[{'id':'widget','datasetId':dataset,'kind':'chart','config':chart}]})
    proposal={'type':'update_chart','board_id':'board','widget_id':'widget','revision':1,'title':'Updated','reason':'Requested','dataset_id':dataset,'charts':[chart]}
    with scope('owner','workspace'):
        assert agent.validate_proposal(proposal,context)['widget_id']=='widget'
        row['name']='Another edit'
        with pytest.raises(ValueError,match='Stale revision'):agent.validate_proposal(proposal,context)


def test_text_only_claim_is_retried_into_actual_ui_action(dataset,configured,monkeypatch):
    proposal={'type':'chart','dataset_id':dataset,'title':'Actual chart','reason':'Requested','charts':[{'kind':'bar','x':'group','y':'x','title':'Actual chart'}]}
    seen=[]
    def fake(messages,*args):
        seen.append(messages[-1])
        if len(seen)==1:return {'content':'I have created your chart.'}
        return {'tool_calls':[tool('apply_visualization',proposal)]}
    monkeypatch.setattr(agent,'provider',fake)
    result=agent.chat({**request(dataset),'message':'차트 구현해줘','apply_changes':True})
    assert len(seen)==2 and seen[1]['role']=='system'
    assert result['proposals'][0]['execution']=='apply'
    assert result['application_reason'] is None


def test_execution_check_is_bounded_and_does_not_invent_actions(dataset,configured,monkeypatch):
    seen=[]
    def fake(*args):seen.append(1);return {'content':'A scatter chart shows the relation between two variables.'}
    monkeypatch.setattr(agent,'provider',fake)
    result=agent.chat({**request(dataset),'message':'What is a scatter chart?','apply_changes':True})
    assert len(seen)==2 and not result['proposals']
    assert result['application_reason']=='no_action_tool'


def test_truncated_model_response_is_not_treated_as_completed_ui_work(dataset,configured,monkeypatch):
    monkeypatch.setattr(agent,'provider',lambda *args:{'content':None,'_finish_reason':'length'})
    result=agent.chat({**request(dataset),'message':'차트 구현해줘','apply_changes':True})
    assert result['application_reason']=='output_limit' and not result['proposals']


@pytest.mark.parametrize('prompts',[[],['차트 구현해줘'],['A','B','C']])
def test_prompt_recommendations_are_model_generated_without_execution(dataset,configured,monkeypatch,prompts):
    seen=[]
    def fake(messages,tools,deadline):
        seen.append((messages,tools))
        return {'content':json.dumps({'prompts':prompts})}
    monkeypatch.setattr(agent,'provider',fake)
    result=agent.recommend_prompts({'context':request(dataset)['context'],'history':[{'role':'user','content':'차트 구현해줘'}]})
    assert result['prompts']==prompts
    assert seen[0][1]==[] and '차트 구현해줘' in seen[0][0][-1]['content']


@pytest.mark.parametrize('reply',[{'content':'not json'},{'content':'{"prompts":["1","2","3","4"]}'},{'content':'{"prompts":[]}','tool_calls':[{'function':{'name':'apply_visualization'}}]}])
def test_prompt_recommendations_reject_invalid_output_and_tool_calls(dataset,configured,monkeypatch,reply):
    monkeypatch.setattr(agent,'provider',lambda *args:reply)
    with pytest.raises(HTTPException):agent.recommend_prompts({'context':request(dataset)['context']})


def test_prompt_recommendations_use_cluster_dispatch_contract(dataset,configured,monkeypatch):
    monkeypatch.setattr(agent,'provider',lambda *args:{'content':'{"prompts":["차트 구현해줘"]}'})
    assert 'agent_prompts' in repository.KINDS
    value=operations.execute('agent_prompts',{'spec':{'context':request(dataset)['context']}})['value']
    assert value['prompts']==['차트 구현해줘']




def test_reasoning_provider_tool_continuation_preserves_protocol_not_ui_trace(dataset,configured,monkeypatch):
    calls=[]
    def fake(messages,*args):
        calls.append(1)
        if len(calls)==1:return {'content':None,'reasoning_content':'provider-owned-continuation','tool_calls':[tool('describe_screen',{})]}
        assistant=next(m for m in messages if m['role']=='assistant')
        assert assistant['reasoning_content']=='provider-owned-continuation'
        return {'content':'Explanation'}
    monkeypatch.setattr(agent,'provider',fake)
    result=agent.chat(request(dataset))
    assert 'provider-owned-continuation' not in json.dumps(result)


def test_agent_navigation_matches_split_data_workflows(dataset,configured,monkeypatch):
    replies=iter([{'tool_calls':[tool('supported_features',{})]},{'content':'Use Data management to register sources.'}])
    captured=[]
    def fake(messages,tools,deadline):
        captured.extend(message for message in messages if message.get('role')=='tool')
        return next(replies)
    monkeypatch.setattr(agent,'provider',fake)
    agent.chat({**request(dataset),'context':{'page':'management','dataset_id':dataset,'navigation_path':['Data','Data management'],'text':'Source management'}})
    result=json.loads(captured[-1]['content'])
    assert set(result['navigation']['data_pages'])=={'management','data','modeler','relationships'}
    assert result['navigation']['reporting_page']=='dashboard'
    assert 'top OR left' in result['navigation']['placement']


def test_column_result_tool_exposes_indices_without_raw_plots(monkeypatch):
    source={'method':'qq','column_results':[{'column':'x','status':'succeeded','result':{'metrics':[{'label':'p-value','value':.2}],'plot':{'data':[{'raw':'private-observation'}]}}}]}
    monkeypatch.setattr(agent.jobs,'get',lambda _: {'id':'run','kind':'analysis','status':'succeeded','error':None,'result':{'analysis':source}})
    result=agent.analysis_result(agent.AnalysisResultTool(job_id='run'))
    assert result['column_results'][0]['column_index']==0
    assert result['column_results'][0]['has_plot']
    assert 'private-observation' not in json.dumps(result)


def test_output_limit_recovers_without_executing_truncated_calls(dataset,configured,monkeypatch):
    seen=[]
    def fake(messages,*args):
        seen.append(json.loads(json.dumps(messages)))
        if len(seen)==1:
            return {'_finish_reason':'length','content':'DISCARDED_PARTIAL_TEXT',
                    'tool_calls':[tool('dataset_metadata',{'dataset_id':dataset,'columns':['x']})]}
        assert not any('DISCARDED_PARTIAL_TEXT' in str(m) for m in messages)
        assert 'ONE small complete tool call' in messages[-1]['content']
        return {'content':'A short complete answer.'}
    monkeypatch.setattr(agent,'provider',fake)
    result=agent.chat(request(dataset))
    assert len(seen)==2 and result['message']=='A short complete answer.'
    assert not result['tools'] and not result['proposals']
    assert result['application_reason'] is None


def test_output_limit_recovery_is_bounded(dataset,configured,monkeypatch):
    seen=[]
    def fake(*args):
        seen.append(1)
        return {'_finish_reason':'length','tool_calls':[tool('dataset_metadata',{'dataset_id':dataset,'columns':['x']})]}
    monkeypatch.setattr(agent,'provider',fake)
    result=agent.chat(request(dataset))
    assert len(seen)==3
    assert result['application_reason']=='output_limit'
    assert not result['tools'] and not result['proposals']


def test_output_limit_recovers_to_complete_ui_action(dataset,configured,monkeypatch):
    proposal={'type':'chart','title':'Recovered chart','dataset_id':dataset,'charts':[{'kind':'bar','x':'group','y':'x'}],'reason':'Verified columns'}
    responses=iter([{'_finish_reason':'length','tool_calls':[tool('apply_visualization',proposal)]},
                    {'tool_calls':[tool('apply_visualization',proposal)]}])
    monkeypatch.setattr(agent,'provider',lambda *args:next(responses))
    result=agent.chat({**request(dataset),'apply_changes':True})
    assert len(result['proposals'])==1
    assert result['proposals'][0]['execution']=='apply'
    assert len([t for t in result['tools'] if t['name']=='apply_visualization'])==1
