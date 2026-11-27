"""Resolve the active prompt target and read only its authorized evidence."""
from fastapi import HTTPException

from ... import accounts, assets, jobs, storage
from ...charts import ChartConfig
from ...cluster.cache import canonical_filters
from ...cluster.context import enabled
from ...result_basis import digest
from ..datasets import persisted_profile
from . import prompt_chart_receipts
from .chart_evidence import selected_display


def _evidence(state, target, facts=None, label=None):
    return {'state': state, 'target': target, 'facts': facts or {}, 'label': label}


def _dataset(request):
    context = request.context
    if context.page not in {'data', 'management', 'builder'} or not context.dataset_id:
        return None
    profile = persisted_profile.read(context.dataset_id)
    version = profile['version_id']
    if context.dataset_version and context.dataset_version != version:
        raise HTTPException(409, 'The selected dataset version has changed.')
    view_scope = request.exploration_scope
    limited_view = view_scope is not None and view_scope.mode != 'all'
    target = {'dataset_id': context.dataset_id, 'version_id': version,
              'scope_key': digest({'filters': canonical_filters([item.model_dump() for item in context.filters]),
                                   'view_scope': view_scope.model_dump() if limited_view else None})}
    whole_dataset = not context.filters and not limited_view
    facts = {'filtered': bool(context.filters), 'schema_available': profile['schema_available'],
             'statistics_available': profile['statistics_available'] and whole_dataset}
    if request.exploration_tab:
        facts['exploration_tab'] = request.exploration_tab
    if view_scope:
        facts['view_mode'] = view_scope.mode
    column = None
    if request.selection != 'none' and request.column is not None:
        column = next((item for item in profile['columns'] if item['name'] == request.column), None)
        if not column:
            return _evidence('unconfirmed', target, facts)
        target['column'] = column['name']
        facts.update(dtype=column['dtype'], numeric=column['numeric'])
    if whole_dataset:
        rows = profile['rows']
        if type(rows) is int and rows >= 0:
            facts['source_rows'] = rows
            if column and type(column.get('missing')) is int and 0 <= column['missing'] <= rows:
                facts.update(missing_count=column['missing'], non_null_count=rows - column['missing'])
        if column and facts['statistics_available']:
            summary = next((item for item in profile['summary'] if item['column'] == column['name']), {})
            if type(summary.get('count')) is int and summary['count'] >= 0:
                facts['finite_count'] = summary['count']
    state = 'empty' if facts.get('source_rows') == 0 else 'ready' if facts['schema_available'] else 'unconfirmed'
    return _evidence(state, target, facts, target.get('column'))


_FAILURE_REASONS = {
    'Descriptive distributions require at least one finite observation; empty/invalid columns are not silently plotted.':
        'no_finite_observations',
    'Choose an original numeric distribution measurement.': 'numeric_measurement_required',
    'Each descriptive distribution child requires exactly one original numeric feature.': 'single_measurement_required',
}


def _analysis(request):
    context = request.context
    ref = context.visible_analysis
    if context.page not in {'statistics', 'mining'} or not ref or not context.dataset_id:
        return None
    storage.authorize_payload({'dataset_id': context.dataset_id})
    job = jobs.get(ref.job_id)
    if job['kind'] != 'analysis':
        raise HTTPException(422, 'An analysis job is required.')
    target = {'dataset_id': context.dataset_id, 'job_id': ref.job_id}
    if job['status'] in {'queued', 'running'}:
        return _evidence('pending', target)
    source = (job.get('result') or {}).get('analysis') or {}
    if job['status'] != 'succeeded' or source.get('dataset_id') != context.dataset_id:
        return _evidence('unconfirmed', target)
    version = (source.get('provenance') or {}).get('physical_version_id')
    if not isinstance(version, str) or not version:
        return _evidence('unconfirmed', target)
    storage.authorize_payload({'dataset_id': context.dataset_id, 'identifier': version,
                               '_dataset_pins': (source.get('provenance') or {}).get('dataset_pins', {})})
    basis = source.get('basis') or {}
    target.update(version_id=version, scope_key=basis.get('conditions_token') or digest(ref.job_id))
    facts = {'method': source.get('method'), 'filtered': bool(basis.get('filter_count'))}
    label = None
    entries = source.get('column_results') or []
    if ref.column_index is not None:
        if not 0 <= ref.column_index < len(entries):
            return _evidence('unconfirmed', target, facts)
        entry = entries[ref.column_index]
        label = entry.get('column')
        target.update(column_index=ref.column_index, column=label)
        if entry.get('status') == 'failed':
            reason = _FAILURE_REASONS.get(entry.get('error'))
            if reason:
                facts['failure_reason'] = reason
            return _evidence('failed', target, facts, label)
        if entry.get('status') != 'succeeded':
            return _evidence('unconfirmed', target, facts, label)
        source = entry.get('result') or {}
    elif entries:
        return _evidence('unconfirmed', target, facts)
    if ref.diagnostic_key is not None:
        if not (source.get('diagnostics') or {}).get(ref.diagnostic_key):
            return _evidence('unconfirmed', target, facts, label)
        target['diagnostic_key'] = ref.diagnostic_key
        return _evidence('ready', target, facts, label)
    for name in ('source_rows', 'used_rows', 'dropped_rows'):
        count = source.get(name)
        if type(count) is int and count >= 0:
            facts[name] = count
    return _evidence('ready', target, facts, label)


def _relation_inputs(identifier, scope):
    if not scope.related_filters:
        return set()
    from ..relationships import service

    graph = service.read()
    if graph.revision != scope.relationship_revision:
        raise HTTPException(409, 'Relationships changed. Reload the dashboard.')
    inputs = {identifier}
    for selection in scope.related_filters:
        route = service.path(graph, selection.dataset_id, identifier)
        if not route or len(route) > 12:
            raise HTTPException(422, 'This relationship filter scope is unavailable.')
        inputs.add(selection.dataset_id)
        inputs.update(step[1] for step in route)
    storage.authorize_payload({'inputs': [{'dataset_id': key} for key in inputs]})
    return inputs


def _dashboard(request):
    context = request.context
    if (context.page != 'dashboard' or request.selection == 'none' or not context.board_id
            or not context.widget_id or not request.board_revision):
        return None
    with accounts.connection() as conn:
        if enabled():
            from ...cluster.sharing import require

            board = require(conn, context.board_id)
        else:
            board = assets.board(conn, context.board_id)
    if board['revision'] != request.board_revision:
        raise HTTPException(409, 'The selected dashboard revision has changed.')
    widget = next((item for item in board['widgets'] if item.get('id') == context.widget_id), None)
    if not widget or widget.get('kind', 'chart') != 'chart' or widget.get('placed', True) is not True:
        return None
    identifier = widget.get('datasetId')
    if not identifier or identifier != context.dataset_id:
        return None
    storage.authorize_payload({'dataset_id': identifier})
    target = {'dataset_id': identifier, 'board_id': context.board_id, 'widget_id': context.widget_id,
              'board_revision': board['revision']}
    saved = ChartConfig.model_validate(widget['config'])
    scope = selected_display(context, saved)
    if not scope:
        return _evidence('unconfirmed', target)
    chart = saved.model_copy(update={
        'cross_filters': scope.cross_filters, 'related_filters': scope.related_filters,
        'relationship_revision': scope.relationship_revision,
    })
    from ..metrics.service import bound

    with bound(identifier, chart):
        version = storage.resolve_identifier(identifier)
        storage.authorize_payload({'identifier': version})
        inputs = _relation_inputs(identifier, scope)
        target['version_id'] = version
        if context.dataset_version and not chart.metric and context.dataset_version != version:
            raise HTTPException(409, 'The selected dataset version has changed.')
        if request.chart_state != 'ready':
            return _evidence('pending' if request.chart_state == 'pending' else 'unconfirmed', target)
        receipt = prompt_chart_receipts.verify(request.chart_receipt)
        if not receipt or receipt['dataset_id'] != identifier:
            return _evidence('unconfirmed', target)
        query_key = prompt_chart_receipts.query_key(chart)
        if (receipt['query'] != query_key or receipt['version_id'] != version
                or receipt['relations'] != prompt_chart_receipts.relation_key(inputs)):
            return _evidence('unconfirmed', target)
        target['scope_key'] = digest([query_key, receipt['relations']])
    facts = {**receipt['facts'], 'kind': chart.kind}
    return _evidence('empty' if facts['source_rows'] == 0 else 'ready', target, facts, chart.title)


def resolve_prompt_evidence(request):
    accounts.assert_active()
    # Read current assets independently of the queue's frozen execution pins.
    # Saved analysis provenance and explicit metric versions carry their own pins.
    with storage.pin_scope():
        if request.stage == 'dataset_exploration':
            return _dataset(request)
        if request.stage == 'analysis_result':
            return _analysis(request)
        if request.stage == 'dashboard_chart':
            return _dashboard(request)
    return None


def authorize_prompt_scope(request, expected_target=None):
    evidence = resolve_prompt_evidence(request)
    if expected_target is not None and (not evidence or evidence['target'] != expected_target):
        raise HTTPException(409, 'The recommendation scope has changed.')
