"""Authenticated cross-workspace views. A grant exposes persisted widgets only.

Every request checks the recipient workspace AND subject. Source dataset IDs,
analysis IDs, artifacts, raw queries, exports and write access are never granted.
Expensive charts stay on workers; scoped polling rechecks revocation/revision.
"""
import copy
import hashlib
from typing import Any
from ..features.dashboards.chart_scope import combined_chart_filters
from ..query_models import TableOrdering, table_sorts
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from . import db, repository
from .context import identity, scope
from .sharing import cluster_only
from ..charts import ChartConfig
from ..query_models import RelatedFilter, CrossFilter, TableQuery, TableFilter, TableSort

router = APIRouter(prefix='/api/shared-dashboards', tags=['shared-dashboard-views'])


def access(conn, grant_id, lock=False):
    who = identity()
    row = conn.execute('''SELECT g.id AS grant_id,g.workspace,g.board_id,b.name,b.widgets,b.revision,a.owner_subject
        FROM prism_board_guests g JOIN prism_dashboards b ON b.workspace=g.workspace AND b.id=g.board_id
        JOIN prism_board_access a ON a.workspace=b.workspace AND a.board_id=b.id
        WHERE g.id=%s AND g.recipient_workspace=%s AND g.recipient_subject=%s
        AND NOT EXISTS (SELECT 1 FROM prism_asset_trash t WHERE t.workspace=b.workspace AND t.kind='dashboard' AND t.asset_id=b.id)''' + (' FOR SHARE OF b,g' if lock else ''),
        (grant_id, who.workspace, who.subject)).fetchone()
    if not row:
        raise HTTPException(404, '공유 대시보드가 없거나 초대가 회수되었습니다.')
    return row


def widget_from(board, widget_id, kind=None):
    widget = next((w for w in board['widgets'] if w.get('id') == widget_id), None)
    if not widget or widget.get('placed') is False or (kind is not None and widget.get('kind', 'chart') != kind):
        raise HTTPException(404, '공유 위젯이 없습니다.')
    return widget


def sanitized(board):
    widgets = []
    for original in board['widgets']:
        if original.get('placed') is False:
            continue
        # Only fields required for rendering; never copy arbitrary widget JSON.
        widget = {key: copy.deepcopy(original[key]) for key in ('id', 'kind', 'view', 'wide', 'layout', 'showTitle', 'receiveLinkedFilters') if key in original}
        if original.get('kind') in {'text', 'markdown', 'image', 'background'}:
            widget['content'] = original['content']
            title = original.get('config', {}).get('title') if isinstance(original.get('config'), dict) else None
            if original.get('showTitle') is True and isinstance(title, str): widget['config'] = {'title': title}
            widgets.append(widget)
            continue
        if original.get('kind') == 'agent':
            widget['config'] = {'title': original['config']['title']}
            widget['agentColumns'] = copy.deepcopy(original.get('agentColumns', []))
            widget['agentPrompt'] = original.get('agentPrompt', '')
            widget['insightSaved'] = bool(original.get('insightRunId'))
            widget['datasetId'] = hashlib.sha256((board['grant_id'] + ':' + original['datasetId']).encode()).hexdigest()
            widgets.append(widget)
            continue
        if original.get('kind') == 'table':
            widget['config'] = {'title': original['config']['title']}
            widget['tableColumns'] = copy.deepcopy(original['tableColumns'])
            widget['datasetId'] = hashlib.sha256((board['grant_id'] + ':' + original['datasetId']).encode()).hexdigest()
            widgets.append(widget)
            continue
        config = ChartConfig(**original.get('config', {})).model_dump()
        # The recipient may see presentation/axes but server-owned filters stay on
        # the server. This also prevents an implementation detail from looking editable.
        widget['config'] = {key: value for key, value in config.items() if key not in {'related_filters', 'relationship_revision', 'cross_filters', 'filter_column', 'filter_op', 'filter_value'}}
        widget['config'].update(filter_column='', filter_op='contains', filter_value='')
        widget['datasetId'] = hashlib.sha256((board['grant_id'] + ':' + original['datasetId']).encode()).hexdigest()
        if original.get('kind') == 'analysis':
            widget['tableIndex'] = 0  # The result endpoint includes only the selected table.
        widgets.append(widget)
    relationship_info = public_relationships(board) if board.get('workspace') and board.get('owner_subject') else {}
    return {**relationship_info, 'id': board['grant_id'], 'name': board['name'], 'widgets': widgets,
            'revision': board['revision'], 'role': 'viewer', 'visibility': 'restricted', 'shared': True}


def public_relationships(board):
    from ..features.relationships import service
    with scope(board['owner_subject'],board['workspace']): graph=service.read()
    visible={w.get('datasetId') for w in board['widgets'] if w.get('placed') is not False and w.get('kind','chart') in {'chart','table'}}
    opaque=lambda value: hashlib.sha256((board['grant_id']+':'+value).encode()).hexdigest()
    return {'relationshipRevision':graph.revision,'relationshipRoutes':[{'source':opaque(r['source']),'target':opaque(r['target'])} for r in service.routes(graph) if r['source'] in visible and r['target'] in visible]}


def related_conditions(board,body):
    identifiers={hashlib.sha256((board['grant_id']+':'+w['datasetId']).encode()).hexdigest():w['datasetId'] for w in board['widgets'] if w.get('datasetId') and w.get('placed') is not False and w.get('kind','chart') in {'chart','table'}}
    result=[]
    for selection in body.related_filters:
        identifier=identifiers.get(selection.dataset_id)
        if not identifier: raise HTTPException(422,'Select a dataset displayed on this shared dashboard.')
        permitted=board_selection_columns(board,identifier)
        if any(c.operator not in permitted.get(c.column,set()) for c in selection.filters): raise HTTPException(422,'Use only visible shared columns for relationship filters.')
        result.append(RelatedFilter(dataset_id=identifier,filters=selection.filters))
    return result


@router.get('')
def incoming():
    cluster_only()
    who = identity()
    with db.connection() as conn:
        grants = conn.execute('SELECT id FROM prism_board_guests WHERE recipient_workspace=%s AND recipient_subject=%s ORDER BY created_at DESC', (who.workspace, who.subject)).fetchall()
        boards = []
        for row in grants:
            try:
                boards.append(sanitized(access(conn, row['id'])))
            except HTTPException as exc:
                if exc.status_code != 404: raise
        return boards


@router.get('/{grant_id}')
def read_board(grant_id: str):
    cluster_only()
    with db.connection() as conn:
        return sanitized(access(conn, grant_id))


class ChartBody(BaseModel):
    related_filters: list[RelatedFilter] = Field(default_factory=list,max_length=20)
    relationship_revision: int | None = Field(default=None,ge=0)
    model_config = ConfigDict(extra='forbid')
    cross_filters: list[CrossFilter] = Field(default_factory=list, max_length=100)


class TableBody(TableOrdering):
    related_filters: list[RelatedFilter] = Field(default_factory=list,max_length=20)
    relationship_revision: int | None = Field(default=None,ge=0)
    table_filters: list[TableFilter] = Field(default_factory=list, max_length=100)
    model_config = ConfigDict(extra='forbid')
    filters: list[CrossFilter] = Field(default_factory=list, max_length=100)
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=100, ge=1, le=1000)



def selectable_columns(widgets, dataset_id, columns=None):
    from ..features.visualization.contracts import selection_roles
    permitted = {}
    for sibling in widgets:
        if sibling.get('placed') is False: continue
        if sibling.get('kind') == 'table' and sibling.get('datasetId') == dataset_id:
            for column in sibling.get('tableColumns', []): permitted.setdefault(column, set()).add('in')
            continue
        if sibling.get('kind', 'chart') != 'chart' or sibling.get('datasetId') != dataset_id:
            continue
        config = ChartConfig(**sibling.get('config', {}))
        selections = selection_roles(config, columns or {})
        for column, operator in selections:
            if column:
                permitted.setdefault(column, set()).add(operator)
    return permitted


def board_selection_columns(board, dataset_id):
    from .. import storage
    # Resolve schema under the persisted owner's scope. Never expose it to viewers.
    with scope(board['owner_subject'], board['workspace']):
        columns={column['name']:column['dtype'] for column in storage.get(dataset_id)['columns']}
    return selectable_columns(board['widgets'],dataset_id,columns)


def scoped_job(job, grant_id):
    # Result backend metadata/payload is never returned. Jobs may be coalesced but
    # each recipient reaches them only through this grant and persisted widget.
    allowed = {k: job[k] for k in ('id', 'kind', 'status', 'created_at', 'updated_at', 'error')}
    allowed['result'] = None
    if job.get('result') and 'value' in job['result']:
        value = job['result']['value']
        if job.get('kind') == 'agent_insight':
            value = public_insight(value)
        else:
            # Redaction only changes top-level fields. Reuse the result's large
            # point and row arrays while building the response.
            value = value.copy()
            value.pop('provenance', None)
            if job.get('kind')=='distribution':
                for key in ['dataset_id','version_id']:value.pop(key,None)
            from ..result_basis import public
            if 'basis' in value:
                value['basis'] = public(value['basis'])
        allowed['result'] = {'value': value}
    allowed['poll_url'] = f'/shared-dashboards/{grant_id}/jobs/{job["id"]}'
    allowed['cancel_url'] = f'/shared-dashboards/{grant_id}/jobs/{job["id"]}/cancel'
    return allowed


def public_correlation_plot(plot, tables):
    """Retain only pair counts attached to cells in the public correlation matrix."""
    if not isinstance(plot, dict) or plot.get('kind') != 'heatmap':
        return plot
    counts = next((table for table in tables if table.get('title') == 'Pairwise observation counts'), None)
    if not counts:
        return plot
    rows = {str(row.get('column')): row for row in counts.get('rows', [])}
    labels = plot.get('labels') or []
    data = []
    for cell in plot.get('data', []):
        if not isinstance(cell, (list, tuple)) or len(cell) < 3:
            data.append(cell)
            continue
        x, y, coefficient = cell[:3]
        n = cell[3] if len(cell) > 3 else None
        if n is None and isinstance(x, int) and isinstance(y, int) and 0 <= x < len(labels) and 0 <= y < len(labels):
            n = rows.get(str(labels[y]), {}).get(str(labels[x]))
        data.append([x, y, coefficient, n])
    return {**plot, 'correlation_matrix': True, 'data': data}


def public_correlation_pair_counts(coefficient_table, count_tables):
    """Bound shared pair-count evidence to the coefficient table's displayed dimensions."""
    counts = next((table for table in count_tables if table.get('title') == 'Pairwise observation counts'), None)
    if not counts:
        return None
    names = [name for name in coefficient_table.get('columns', []) if name != 'column']
    rows = {str(row.get('column')): row for row in counts.get('rows', [])}
    return {name: {other: rows.get(name, {}).get(other) for other in names} for name in names}


@router.post('/{grant_id}/widgets/{widget_id}/chart')
def chart(grant_id: str, widget_id: str, body: ChartBody):
    cluster_only()
    with db.connection() as conn:
        board = access(conn, grant_id, lock=True)
        widget = widget_from(board, widget_id, 'chart')
        # Cross-filtering may reference displayed axes on charts of this dataset,
        # not arbitrary hidden columns or a client-supplied replacement query.
        permitted = board_selection_columns(board, widget['datasetId'])
        if any(condition.operator not in permitted.get(condition.column, set()) for condition in body.cross_filters):
            raise HTTPException(422, '공유 차트에 표시된 열로만 연동 필터를 적용할 수 있습니다.')
        config = ChartConfig(**widget.get('config', {}))
        filters = combined_chart_filters(config, body.cross_filters, related_conditions(board, body), body.relationship_revision)
        config = config.model_copy(update=filters)
        with scope(board['owner_subject'], board['workspace']):
            job = repository.submit('chart', {'identifier': widget['datasetId'], 'spec': config.model_dump(),
                'shared_scope': f'{grant_id}:{widget_id}:{board["revision"]}'}, conn=conn)
        conn.execute('INSERT INTO prism_shared_jobs(grant_id,job_id,widget_id,revision) VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING', (grant_id, job['id'], widget_id, board['revision']))
        return JSONResponse(scoped_job(job, grant_id), status_code=202)


def validate_table_view(widget, body):
    columns = set(widget['tableColumns'])
    requested = [v.column for v in body.table_filters] + [item.column for item in table_sorts(body)]
    if any(column not in columns for column in requested):
        raise HTTPException(422, 'Only this shared table’s visible columns can be filtered or sorted.')


@router.post('/{grant_id}/widgets/{widget_id}/table')
def table(grant_id: str, widget_id: str, body: TableBody):
    cluster_only()
    with db.connection() as conn:
        board = access(conn, grant_id, lock=True)
        widget = widget_from(board, widget_id, 'table')
        permitted = board_selection_columns(board, widget['datasetId'])
        if any(condition.operator not in permitted.get(condition.column, set()) for condition in body.filters):
            raise HTTPException(422, '공유 대시보드에 표시된 열로만 연동 필터를 적용할 수 있습니다.')
        validate_table_view(widget, body)
        spec = TableQuery(related_filters=related_conditions(board,body), relationship_revision=body.relationship_revision, columns=widget['tableColumns'], filters=body.filters, table_filters=body.table_filters, sort=body.sort, offset=body.offset, limit=body.limit)
        with scope(board['owner_subject'], board['workspace']):
            job = repository.submit('query', {'identifier': widget['datasetId'], 'spec': spec.model_dump(),
                'shared_scope': f'{grant_id}:{widget_id}:{board["revision"]}'}, conn=conn)
        conn.execute('INSERT INTO prism_shared_jobs(grant_id,job_id,widget_id,revision) VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING', (grant_id, job['id'], widget_id, board['revision']))
        return JSONResponse(scoped_job(job, grant_id), status_code=202)


class TableDistributionBody(TableBody):
    category_offset:int=Field(default=0,ge=0,le=1000000)
    category_search:str=Field(default='',max_length=200)
    top_n:int=Field(default=10,ge=1,le=50)
    column: str = Field(min_length=1,max_length=10000)


def validate_table_distribution(widget,body):
    validate_table_view(widget,body)
    if body.column not in widget['tableColumns']:
        raise HTTPException(422,'Only this shared table’s visible columns can be summarized.')


@router.post('/{grant_id}/widgets/{widget_id}/distribution')
def table_distribution(grant_id:str,widget_id:str,body:TableDistributionBody):
    from ..features.datasets.distributions import DistributionRequest
    cluster_only()
    with db.connection() as conn:
        board=access(conn,grant_id,lock=True)
        widget=widget_from(board,widget_id,'table')
        validate_table_distribution(widget,body)
        permitted=board_selection_columns(board,widget['datasetId'])
        if any(condition.operator not in permitted.get(condition.column,set()) for condition in body.filters):
            raise HTTPException(422,'Only disclosed columns can be used for linked filters.')
        spec=DistributionRequest(column=body.column,category_offset=body.category_offset,category_search=body.category_search,top_n=body.top_n,table_filters=body.table_filters,filters=body.filters,
            related_filters=related_conditions(board,body),relationship_revision=body.relationship_revision)
        with scope(board['owner_subject'],board['workspace']):
            job=repository.submit('distribution',{'identifier':widget['datasetId'],'spec':spec.model_dump(),
                'shared_scope':f'{grant_id}:{widget_id}:{board["revision"]}'},conn=conn)
        conn.execute('INSERT INTO prism_shared_jobs(grant_id,job_id,widget_id,revision) VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING',(grant_id,job['id'],widget_id,board['revision']))
        return JSONResponse(scoped_job(job,grant_id),status_code=202)


def authorized_job(conn, grant_id, job_id):
    board = access(conn, grant_id, lock=True)
    link = conn.execute('SELECT widget_id,revision FROM prism_shared_jobs WHERE grant_id=%s AND job_id=%s', (grant_id, job_id)).fetchone()
    if not link or link['revision'] != board['revision']:
        raise HTTPException(404, '공유 차트가 변경되었습니다. 대시보드를 다시 열어 주세요.')
    widget = widget_from(board, link['widget_id'])
    if widget.get('kind', 'chart') not in {'chart', 'table', 'agent'}:
        raise HTTPException(404, '공유 조회 위젯이 없습니다.')
    return board


@router.get('/{grant_id}/jobs/{job_id}')
def get_job(grant_id: str, job_id: str) -> dict[str, Any]:
    cluster_only()
    with db.connection() as conn:
        board = authorized_job(conn, grant_id, job_id)
        with scope(board['owner_subject'], board['workspace']):
            return scoped_job(repository.get(job_id, conn=conn), grant_id)


@router.post('/{grant_id}/jobs/{job_id}/cancel')
def cancel_job(grant_id: str, job_id: str):
    cluster_only()
    with db.connection() as conn:
        board = authorized_job(conn, grant_id, job_id)
        with scope(board['owner_subject'], board['workspace']):
            return scoped_job(repository.cancel(job_id, conn=conn), grant_id)


@router.get('/{grant_id}/widgets/{widget_id}/analysis')
def analysis(grant_id: str, widget_id: str):
    cluster_only()
    with db.connection() as conn:
        board = access(conn, grant_id, lock=True)
        widget = widget_from(board, widget_id, 'analysis')
        with scope(board['owner_subject'], board['workspace']):
            job = repository.get(widget['runId'], conn=conn)
        source = (job.get('result') or {}).get('analysis')
        if job['kind'] != 'analysis' or job['status'] != 'succeeded' or not source:
            raise HTTPException(404, '공유 분석 결과가 없습니다.')
        if source.get('dataset_id') != widget['datasetId']:
            raise HTTPException(404, '공유 분석 결과가 없습니다.')
        from ..features.analytics.column_batches import select_result
        source=select_result(source,widget.get('columnIndex'))
        view = widget.get('view', 'summary')
        from ..features.analytics.diagnostic_contract import widget_diagnostic_key
        diagnostic_key=widget_diagnostic_key(widget)
        if diagnostic_key is not None:
            from ..features.analytics.diagnostic_contract import diagnostic_projection
            selected = diagnostic_projection(source,diagnostic_key,view=view,table_index=widget.get('tableIndex',0))
            from ..result_basis import public
            selected['basis'] = public(source.get('basis'))
            selected.update({key:source[key] for key in ('source_rows','used_rows','dropped_rows') if key in source})
            return {'id': widget_id, 'created_at': job['created_at'], 'result': selected}
        result = {k: copy.deepcopy(source[k]) for k in ('method', 'source_rows', 'used_rows', 'dropped_rows') if k in source}
        from ..result_basis import public
        result.update(metrics=[], tables=[], plot=None, notes=source.get('notes', []), basis=public(source.get('basis')))
        from ..features.analytics.approved_evidence import method_receipts
        result.update(method_receipts(source))
        from ..features.analytics.contrast_receipts import family_receipt
        contrast_family=family_receipt(source.get('welch_contrasts'))
        if contrast_family is not None:result['welch_contrasts']=contrast_family
        from ..features.analytics.approved_evidence import mean_receipt, hotelling_receipt
        mean = mean_receipt(source.get('mean_inference'))
        if mean is not None:result['mean_inference'] = mean
        hotelling = hotelling_receipt(source.get('hotelling'))
        if hotelling is not None:result['hotelling'] = hotelling
        if source.get('method') == 'hdbscan':
            from ..features.analytics.density_receipts import public_density_receipt
            receipt = public_density_receipt(source.get('density_model'),
                projection_features=(source.get('plot') or {}).get('projection_features', []) if view == 'plot' else [],
                selection=source.get('automatic_selection'))
            if receipt is not None:result['density_model'] = receipt
        if source.get('method') == 'bootstrap_mean_ci':
            from ..features.analytics.bootstrap_receipts import public_interval_diagnostics, interval_family
            receipt = public_interval_diagnostics(source.get('bootstrap_interval'), include_interval=view == 'summary')
            if receipt is not None:result['bootstrap_interval'] = receipt
            family = interval_family(source.get('interval_family'))
            if family is not None:result['interval_family'] = family
        if source.get('method') == 'fisher_exact':
            from ..features.analytics.inference_receipts import public_fisher_receipt
            inference = public_fisher_receipt(source.get('inference'))
            if inference is not None:
                result['inference'] = inference
        if source.get('method') == 'gaussian_mixture':
            from ..features.analytics.mixture_receipts import public_mixture_receipt
            mixture = public_mixture_receipt(source.get('mixture_model'),
                projection_features=(source.get('plot') or {}).get('projection_features', []) if view == 'plot' else [],
                selection=source.get('automatic_selection'))
            if mixture is not None:
                result['mixture_model'] = mixture
        if source.get('method') == 'ks_2samp':
            from ..features.analytics.ks_receipts import public_ks_receipt, public_ks_columns
            receipt = public_ks_receipt(source.get('ks_test'))
            if receipt is not None:
                result['ks_test'] = receipt
            if source.get('column_results'):
                result['column_results'] = public_ks_columns(source['column_results'])
        if source.get('method') == 'welch_anova':
            from ..features.analytics.welch_receipts import welch_receipt, welch_columns, correction
            receipt = welch_receipt(source.get('welch_test'))
            if receipt is not None:
                result['welch_test'] = receipt
            if source.get('column_results'):
                result['column_results'] = welch_columns(source['column_results'])
            family = correction(source.get('multiple_testing'))
            if family is not None:
                result['multiple_testing'] = family
        if source.get('method') == 'seasonal_decompose':
            from ..features.analytics.seasonal_receipts import public_decomposition_receipt
            receipt = public_decomposition_receipt(source.get('decomposition'))
            if receipt is not None:
                result['decomposition'] = receipt
        if source.get('method') == 'agglomerative_clustering':
            from ..features.analytics.agglomerative_receipts import public_hierarchy_receipt
            receipt = public_hierarchy_receipt(source.get('agglomerative_model'),
                projection_features=(source.get('plot') or {}).get('projection_features', []) if view == 'plot' else [],
                selection=source.get('automatic_selection'))
            if receipt is not None:
                result['agglomerative_model'] = receipt
        from ..features.analytics.evaluation import public_evaluation
        evidence = public_evaluation(source.get('evaluation'))
        if evidence is not None:
            result['evaluation'] = evidence
        from ..features.analytics.adaptive import public_receipt
        from ..features.analytics.estimators import public_parameters
        receipt=public_receipt(source.get('automatic_selection'))
        if source.get('method') == 'ks_2samp':
            from ..features.analytics.ks_receipts import public_ks_selection
            receipt = public_ks_selection(source.get('automatic_selection'))
        if receipt is not None:result['automatic_selection']=receipt
        applied=public_parameters(source.get('applied_parameters'))
        if applied is not None:result['applied_parameters']=applied
        if view == 'plot':
            result['plot'] = source.get('plot')
            if source.get('method') == 'correlation':
                result['plot'] = public_correlation_plot(result['plot'], source.get('tables', []))
            from ..features.analytics.scenario_receipts import is_scenario,public_plot
            from ..features.analytics.approved_evidence import CLASSIFIERS,public_confusion_plot
            if is_scenario(source):
                result['plot']=public_plot(source)
            elif source.get('method') in CLASSIFIERS:
                result['plot']=public_confusion_plot(source)
            elif source.get('method') in {'kaplan_meier','autoregression'}:
                from ..features.analytics.approved_evidence import public_method_plot
                result['plot']=public_method_plot(source)
        elif view == 'table':
            index = widget.get('tableIndex', 0)
            if not isinstance(index, int) or not 0 <= index < len(source.get('tables', [])):
                raise HTTPException(404, '공유 분석 테이블이 없습니다.')
            result['tables'] = [source['tables'][index]]
            if source.get('method') == 'correlation' and index == 0:
                pair_counts = public_correlation_pair_counts(result['tables'][0], source.get('tables', []))
                if pair_counts is not None:
                    result['tables'][0] = {**result['tables'][0], 'pairwise_counts': pair_counts}
            if source['tables'][index].get('title')=='Welch pairwise contrasts' and source.get('method')=='welch_anova':
                from ..features.analytics.contrast_receipts import contrast_table
                result['tables']=[contrast_table(source['tables'][index])]
            from ..features.analytics.approved_evidence import ARTIFACT_TABLES,public_method_table
            if source.get('method') in ARTIFACT_TABLES:
                projected=public_method_table(source,index)
                if projected is None:raise HTTPException(422,'No approved aggregate artifact table is available.')
                result['tables']=[projected]
            if source.get('method') in {'onesample_t','paired_t','ttest','hotelling'}:
                from ..features.analytics.approved_evidence import inference_table
                projected=inference_table(source['tables'][index])
                if projected is None:raise HTTPException(422,'No approved inference table projection is available.')
                result['tables']=[projected]
            if source.get('method') == 'bootstrap_mean_ci':
                from ..features.analytics.bootstrap_receipts import selected_interval_table
                result['tables'] = [selected_interval_table(source['tables'][index])]
            if source.get('method') == 'ks_2samp':
                from ..features.analytics.ks_receipts import public_ks_combined_table
                combined = public_ks_combined_table(result['tables'])
                if combined is not None:
                    result['tables'] = [combined]
        else:
            result['metrics'] = source.get('metrics', [])
            if source.get('method') in {'onesample_t','paired_t','ttest','hotelling'}:
                from ..features.analytics.diagnostic_contract import safe_metrics
                result['metrics']=safe_metrics(source.get('metrics'))
            result['notes'] = source.get('notes', [])
            if source.get('method') == 'bootstrap_mean_ci':
                # A selected CI summary is an interval artifact, including its
                # bounds/statuses even when numeric cards contain nulls.
                from ..features.analytics.bootstrap_receipts import interval_table, interval_metrics
                result['metrics'] = interval_metrics(source.get('bootstrap_interval'))
                table = interval_table(source)
                result['tables'] = [table] if table is not None else []
            if not result['metrics'] and source.get('tables'):
                result['tables'] = [source['tables'][0]]
                if source.get('method') in {'ecdf','qq'} and result.get('distribution_diagnostic') is not None:
                    from ..features.analytics.approved_evidence import distribution_scope_table
                    result['tables']=[distribution_scope_table(result['distribution_diagnostic'])]
                if source.get('method') == 'bootstrap_mean_ci':
                    from ..features.analytics.bootstrap_receipts import interval_table
                    table = interval_table(source)
                    result['tables'] = [table] if table is not None else []
                if source.get('method') == 'seasonal_decompose':
                    from ..features.analytics.seasonal_receipts import public_decomposition_table
                    result['tables'] = [public_decomposition_table(source.get('decomposition'))]
                if source.get('method') == 'ks_2samp':
                    from ..features.analytics.ks_receipts import public_ks_combined_table
                    combined = public_ks_combined_table(result['tables'])
                    if combined is not None:
                        result['tables'] = [combined]
        return {'id': widget_id, 'created_at': job['created_at'], 'result': result}


class InsightBody(BaseModel):
    model_config = ConfigDict(extra='forbid')
    filters: list[CrossFilter] = Field(default_factory=list, max_length=100)


@router.post('/{grant_id}/widgets/{widget_id}/agent-insight')
def agent_insight(grant_id: str, widget_id: str, body: InsightBody):
    from ..agent import InsightRequest, require_enabled
    cluster_only()
    with db.connection() as conn:
        board = access(conn, grant_id, lock=True)
        widget = widget_from(board, widget_id, 'agent')
        permitted = board_selection_columns(board, widget['datasetId'])
        if any(condition.operator not in permitted.get(condition.column, set()) for condition in body.filters):
            raise HTTPException(422, '공유 대시보드에 표시된 열로만 필터를 적용할 수 있습니다.')
        spec = InsightRequest(columns=widget['agentColumns'], prompt=widget.get('agentPrompt', 'Explain the selected statistics and current filters.'), filters=body.filters)
        with scope(board['owner_subject'], board['workspace']):
            config=require_enabled(task='insight', allow_personal=False)
            if config.get('id'):spec=spec.model_copy(update={'model_id':config['id']})
            job = repository.submit('agent_insight', {'identifier': widget['datasetId'], 'spec': spec.model_dump(),
                'shared_scope': f'{grant_id}:{widget_id}:{board["revision"]}'}, conn=conn)
        conn.execute('INSERT INTO prism_shared_jobs(grant_id,job_id,widget_id,revision) VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING', (grant_id, job['id'], widget_id, board['revision']))
        return JSONResponse(scoped_job(job, grant_id), status_code=202)


@router.get('/{grant_id}/widgets/{widget_id}/saved-insight')
def saved_insight(grant_id: str, widget_id: str):
    from .. import agent
    cluster_only()
    with db.connection() as conn:
        board=access(conn,grant_id,lock=True)
        widget=widget_from(board,widget_id,'agent')
        if not widget.get('insightRunId'): raise HTTPException(404,'No saved explanation.')
        with scope(board['owner_subject'],board['workspace']):
            value=agent.saved_insight(widget['insightRunId'])
        if value.get('scope',{}).get('dataset_id') != widget['datasetId']: raise HTTPException(404,'Explanation scope mismatch.')
        return public_insight(value)


def public_insight(value):
    from ..result_basis import public
    result={k:copy.deepcopy(value[k]) for k in ('text','model','generated_at') if k in value}
    result['basis']=public(value.get('basis'))
    result['metadata']={k:copy.deepcopy(v) for k,v in value.get('metadata',{}).items() if k in {'source_rows','rows','total_columns','matched_columns','offset','has_more','columns','approximation','scope'}}
    # Guests cannot see private dataset identifiers, filter values, or graph
    # revisions, so the client must present this as a saved snapshot.
    result['scope']={'redacted':True}
    return result
