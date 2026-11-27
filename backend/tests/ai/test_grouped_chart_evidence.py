import json
import time

import pandas as pd
import pytest

from app import agent, jobs, storage
from app.features.agent_support.chart_evidence import EvidenceRequest, read
from app.features.agent_support.recovery import InputFailure
from ..support.agent import configured, request, tool


@pytest.fixture
def sales(tmp_path, monkeypatch):
    monkeypatch.setenv('DATA_VIZ_MODE', 'local')
    monkeypatch.setattr(storage, 'DB_PATH', tmp_path / 'sales.sqlite3')
    return storage.save('Regional sales', pd.DataFrame({
        'region': ['North'] * 8 + ['South'] * 8,
        'sales': [1, 2, 2, 3, 4, 5, 6, 9, 11, 12, 14, 15, 16, 17, 18, 19],
        'private_note': ['internal individual record'] * 16,
    }))['id']


def draft(dataset, aggregation='sum'):
    return {'draft': {'dataset_id': dataset, 'group_by': 'region', 'measure': 'sales', 'aggregation': aggregation},
            'order': 'highest', 'limit': 1}


def test_ranked_aggregate_is_reproducible_in_report_and_followup(sales, configured, monkeypatch):
    calls = []
    evidence = {}
    def provider(messages, *unused):
        def call(name, args):
            calls.append(name)
            return {'tool_calls': [tool(name, args)]}
        if not calls:
            return call('workspace_metadata', {})
        previous = json.loads(messages[-1]['content']) if messages[-1]['role'] == 'tool' else {}
        if calls[-1] == 'workspace_metadata':
            assert sales in str(previous)
            return call('read_chart_aggregates', draft(sales))
        if calls[-1] == 'read_chart_aggregates':
            evidence.update(previous)
            assert 'items' in previous, previous
            assert previous['items'][0]['label'] == 'South' and previous['items'][0]['value'] == 122
            assert previous['source_rows'] == 16 and previous['next_offset'] == 1
            assert 'internal individual record' not in json.dumps(previous)
            return call('run_analysis', {'dataset_id': sales, 'config': {'method': 'ttest', 'group':'region', 'features':['sales']}})
        if calls[-1] == 'run_analysis':
            return call('get_analysis_result', {'job_id': job})
        if calls[-1] == 'get_analysis_result':
            assert previous['status'] == 'succeeded'
            return call('apply_visualization', {'type': 'dashboard', 'title': 'Sales report', 'reason': 'Computed measures and group comparison',
                'dataset_id': sales, 'charts': [{'kind':'bar','x':'region','y':'sales','aggregation':'sum','title':'Regional total'}],
                'analysis_widgets': [{'job_id':job,'view':'summary','title':'Mean comparison'}],
                'report_notes': [f"{evidence['items'][0]['label']} has the highest total ({evidence['items'][0]['value']})."]})
        if calls[-1] == 'apply_visualization':
            return call('describe_screen', {})
        assert previous['board']['id'] == 'sales-report'
        widget = previous['board']['widgets'][0]
        return call('apply_visualization', {'type':'update_dashboard', 'board_id':previous['board']['id'],
            'revision':previous['board']['revision'], 'dataset_id':sales, 'title':'Sales report',
            'reason':'Reposition the original chart', 'widget_updates':[{'widget_id':widget['id'],'layout':{'x':10,'y':20,'w':500,'h':300,'z':1}}]})
    monkeypatch.setattr(agent,'provider',provider)
    body = {**request(sales), 'apply_changes':True, 'continue_analysis':True}
    first = agent.chat(body)
    job = first['continuation']['job_ids'][0]
    for _ in range(300):
        if jobs.get(job)['status'] == 'succeeded':
            break
        time.sleep(.02)
    report = agent.chat({**body, 'context':{**body['context'],'analysis_job_ids':[job]}, 'continuation_round':1})['proposals'][0]
    assert report['execution'] == 'apply' and report['analysis_widgets'][0]['job_id'] == job and '122' in report['report_notes'][0]
    board = {'id':'sales-report','name':'Sales report','revision':5,'widgets':[{'id':'total-sales','kind':'chart','datasetId':sales,'config':report['charts'][0]}]}
    revision = agent.chat({**body,'message':'Move the original chart down.',
                           'context':{'page':'dashboard','dataset_id':sales,'board_id':board['id'],'board':board}})['proposals'][0]
    assert revision['board_id'] == board['id'] and revision['widget_updates'][0]['widget_id'] == 'total-sales'
    assert revision['execution'] == 'apply' and not revision['charts']


def test_active_view_preserves_scalar_cross_filters_and_group_counts(sales):
    chart = {'kind':'bar', 'x':'region','y':'sales','aggregation':'mean','filter_column':'sales','filter_op':'gt','filter_value':'2'}
    screen = {'page':'dashboard','dataset_id':sales,'board_id':'board','widget_id':'w','scope':'chart','chart':chart,
              'board':{'id':'board','name':'Report','widgets':[{'id':'w','kind':'chart','datasetId':sales,'config':chart}]},
              'chart_display_scope':{'board_id':'board','widget_id':'w','dataset_id':sales,'cross_filters':[{'column':'region','operator':'in','values':['North']}],'related_filters':[]}}
    actual = read(EvidenceRequest(),agent.ScreenContext.model_validate(screen))
    assert actual['source_rows'] == 5
    assert actual['items'][0]['source_count'] == 5 and actual['items'][0]['value'] == pytest.approx(5.4)
    scope = screen.pop('chart_display_scope')
    with pytest.raises(InputFailure, match='chart_scope_unavailable'):
        read(EvidenceRequest(),agent.ScreenContext.model_validate(screen))
    screen['chart_display_scope'] = {**scope,'widget_id':'stale'}
    with pytest.raises(InputFailure, match='chart_scope_unavailable'):
        read(EvidenceRequest(),agent.ScreenContext.model_validate(screen))


def test_no_raw_point_views_and_unambiguous_pagination(sales):
    context = agent.ScreenContext(page='builder', dataset_id=sales,
        chart=agent.ChartConfig(kind='scatter',x='sales',y='sales'))
    with pytest.raises(InputFailure, match='grouped_chart_required'):
        read(EvidenceRequest(),context)
    page = read(EvidenceRequest.model_validate({**draft(sales),'offset':1}),context)
    assert page['next_offset'] is None and page['full_groups'] == 2
    assert page['items'][0]['label'] == 'North' and page['items'][0]['value'] == 32


def test_report_text_and_title_updates_preserve_scope_and_widget_identity(sales):
    context = agent.ScreenContext(page='dashboard',dataset_id=sales,board_id='current',board={
        'id':'current','name':'Sales report','revision':3,'widgets':[
            {'id':'regional','kind':'chart','datasetId':sales,'config':{'x':'region','y':'sales','aggregation':'sum'}},
            {'id':'insight','kind':'markdown','datasetId':''}]})
    patch={'type':'update_dashboard','title':'Sales report','reason':'Use the verified total',
           'dataset_id':sales,'board_id':'current','revision':3,
           'widget_updates':[{'widget_id':'regional','title':'Regional totals'},{'widget_id':'insight','text':'South: 122'}]}
    output=agent.validate_proposal(patch,context)
    assert output['widget_updates'][0]['config'] is None
    assert output['widget_updates'][1]['text']=='South: 122'
    with pytest.raises(ValueError,match='Stale revision'):
        agent.validate_proposal({**patch,'revision':2},context)
    with pytest.raises(ValueError,match='text or Markdown'):
        agent.validate_proposal({**patch,'widget_updates':[{'widget_id':'regional','text':'unsupported'}]},context)


def test_related_filter_reaches_renderer_and_analysis_cannot_silently_drop_it(sales):
    from app.features.relationships import service
    from app.features.relationships.schemas import Graph
    from app.features.agent_support.analysis_validation import require_screen_analysis_scope
    dim=storage.save('Regional definitions',pd.DataFrame({'region':['North','South'],'area':['A','B']}))['id']
    graph=service.save(Graph(relationships=[{'id':'region-link','source':dim,'target':sales,
        'keys':[{'source':'region','target':'region'}]}]))
    config={'kind':'bar','x':'region','y':'sales','aggregation':'sum'}
    scope=agent.ScreenContext(page='dashboard', dataset_id=sales, board_id='b',widget_id='w',chart=config,
        board={'id':'b','name':'Sales','widgets':[{'id':'w','datasetId':sales,'config':config}]},
        chart_display_scope={'board_id':'b','dataset_id':sales,'widget_id':'w','cross_filters':[],
            'related_filters':[{'dataset_id':dim,'filters':[{'column':'area','operator':'in','values':['B']}]}],
            'relationship_revision':graph.revision})
    result=read(EvidenceRequest(),scope)
    assert result['source_rows']==8 and [(i['label'],i['value']) for i in result['items']]==[('South',122)]
    assert result['filter_counts']['related_sources']==1
    with pytest.raises(InputFailure,match='chart_relation_scope_requires_preparation'):
        require_screen_analysis_scope(scope, agent.AnalysisTool(dataset_id=sales, config={'method':'descriptive','features':['sales']}), [])


def test_unavailable_and_excluded_groups_do_not_become_population_claims(sales):
    context=agent.ScreenContext(page='builder', dataset_id=sales)
    empty=read(EvidenceRequest.model_validate({**draft(sales),'draft':{
        **draft(sales)['draft'],'filters':[{'column':'region','operator':'in','values':['West']}]
    }}),context)
    assert empty['source_rows']==0 and empty['items']==[] and empty['next_offset'] is None


def test_large_counts_use_chart_precision_and_report_displayed_scope(sales, monkeypatch):
    from app import execution
    # Both integers project to the same float displayed by the renderer.
    values = ['9007199254740992', '9007199254740993', None]
    monkeypatch.setattr(execution, 'chart', lambda *_: {
        'source_rows': 15, 'data': [{'label': name, 'internal_metadata': 'private'} for name in ('Low', 'High', 'x' * 257)],
        'aggregation': {'full_groups': 5, 'omitted_groups': 2, 'groups': [
            {'index': i, 'value_text': v, 'value': float(v) if v else None, 'private_record': 'private'}
            for i, v in enumerate(values)]}})
    result = read(EvidenceRequest.model_validate({**draft(sales),'limit':3}), agent.ScreenContext(page='builder',dataset_id=sales))
    assert [item['label'] for item in result['items']] == ['High', 'Low', None]
    assert result['items'][-1]['label_omitted'] and 'private' not in json.dumps(result['items'])
    assert result['groups_omitted_by_chart'] == 2 and result['displayed_items'] == 3


def test_multi_measure_view_does_not_rank_incompatible_units(sales):
    dataset = storage.save('Regional costs', pd.DataFrame({
        'region':['North','South'], 'sales':[25, 30], 'orders':[1, 2]}))['id']
    context = agent.ScreenContext(page='builder',dataset_id=dataset,
        chart={'kind':'multi_line','x':'region','y':'sales','measures':['orders'],'aggregation':'sum'})
    with pytest.raises(InputFailure, match='single_measure_for_ranking'):
        read(EvidenceRequest(order='highest'),context)
    result = read(EvidenceRequest(),context)
    assert {item['measure'] for item in result['items']} == {'orders','sales'}


def test_chart_chat_uses_saved_and_live_filters_for_same_chart_and_draft(sales):
    region = {'column': 'region', 'operator': 'in', 'values': ['North']}
    high = {'column': 'sales', 'operator': 'range', 'lower': 5}
    chart = {'kind': 'bar', 'x': 'region', 'y': 'sales', 'aggregation': 'sum', 'cross_filters': [region]}
    context = agent.ScreenContext(page='dashboard', dataset_id=sales, board_id='board', widget_id='w', chart=chart,
        board={'id':'board','name':'Report','widgets':[{'id':'w','datasetId':sales,'config':chart}]},
        chart_display_scope={'board_id':'board','widget_id':'w','dataset_id':sales,'cross_filters':[high],'related_filters':[]})
    for query in (EvidenceRequest(), EvidenceRequest.model_validate(draft(sales))):
        result = read(query, context)
        assert result['source_rows'] == 3
        assert [(item['label'], item['value']) for item in result['items']] == [('North', 20)]
