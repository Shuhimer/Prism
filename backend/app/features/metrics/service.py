"""Immutable metric versions reuse safe chart aggregates, never evaluate SQL/code."""
from contextlib import contextmanager
import json
from uuid import uuid4
from fastapi import HTTPException
from ... import accounts, storage, engine
from ...cluster.context import enabled, identity
from ...infrastructure.persistence.sqlite import ensure_schema
from .schemas import Definition

SCHEMA = '''CREATE TABLE IF NOT EXISTS prism_metrics (
 workspace TEXT NOT NULL,id TEXT NOT NULL,owner TEXT NOT NULL,latest_version INTEGER NOT NULL,
 archived INTEGER NOT NULL DEFAULT 0,PRIMARY KEY(workspace,id));
 CREATE TABLE IF NOT EXISTS prism_metric_versions (
 workspace TEXT NOT NULL,id TEXT NOT NULL,version INTEGER NOT NULL,definition TEXT NOT NULL,
 created_by TEXT NOT NULL,created_at TEXT NOT NULL,PRIMARY KEY(workspace,id,version));
 CREATE INDEX IF NOT EXISTS prism_metric_versions_scope ON prism_metric_versions(workspace,id);'''
SUPPORTED_CHARTS = {'line','area','bar','horizontal','stacked','pie','donut','radar','funnel','treemap',
                   'waterfall','grouped','percent_stacked','stacked_area','multi_line','matrix_heatmap','pareto','calendar','sankey'}


def migrate(conn):
    conn.execute(SCHEMA)


@contextmanager
def connection(write=False):
    with accounts.connection() as conn:
        if not enabled():
            ensure_schema(conn, 'workspace-metrics-v1', SCHEMA)
        if not write:
            yield conn
            return
    with accounts.connection(write=True,resource='metrics') as conn:
        yield conn


def _row(conn, identifier, version=None):
    head = accounts.execute(conn, 'SELECT * FROM prism_metrics WHERE workspace=? AND id=?', (identity().workspace, identifier)).fetchone()
    if not head:
        raise HTTPException(404, 'Metric definition not found in this workspace.')
    number = head['latest_version'] if version is None else version
    row = accounts.execute(conn, 'SELECT * FROM prism_metric_versions WHERE workspace=? AND id=? AND version=?',
                           (identity().workspace, identifier, number)).fetchone()
    if not row:
        raise HTTPException(404, 'The pinned metric version is unavailable. Select an existing version explicitly.')
    definition = json.loads(row['definition'])
    return {**definition, 'scope_note': _scope_note(definition), 'id': identifier, 'version': number,
            'latest_version': head['latest_version'], 'archived': bool(head['archived']),
            'owner': head['owner'], 'created_by': row['created_by'], 'created_at': row['created_at']}


def _scope_note(definition):
    calculation = definition.get('calculation', 'aggregate')
    aggregation = definition['aggregation']
    if calculation == 'distinct_count':
        operation = 'Distinct non-null measure values.'
    elif calculation == 'ratio':
        operation = 'Ratio of aggregate numerator to aggregate denominator; zero denominator is missing.'
    else:
        operation = {
            'count': 'Count counts non-null measure values.',
            'sum': 'Adds measure values within each group.',
            'mean': 'Calculates the arithmetic mean within each group.',
            'median': 'Finds the middle measure value within each group.',
            'min': 'Selects the smallest measure value within each group.',
            'max': 'Selects the largest measure value within each group.',
        }[aggregation]
    grain = ('Declared row grain keys were checked within the fixed metric population.' if definition.get('grain_columns')
             else 'Source-row grain; business entity uniqueness has not been verified.')
    return f'Fixed source version. {operation} Relationships describe filter paths and never join rows. {grain}'


def _authorized(value):
    # Both logical source access and every immutable dependency are checked. A
    # missing/deleted physical version is an error, never a request for latest.
    related = {edge[key] for edge in value.get('relationship_snapshot', []) for key in ('source', 'target')}
    storage.authorize_payload({'dataset_id': value['dataset_id'], 'identifier': value['physical_version_id'],
                               '_dataset_pins': value['dataset_pins'],
                               'relationship_sources': [{'dataset_id': identifier} for identifier in related]})
    return value


def get(identifier, version=None, *, columns=False):
    member = accounts.ensure_member()
    with connection() as conn:
        value = _row(conn, identifier, version)
    _authorized(value)
    value['can_edit'] = value['owner'] == identity().subject or member['role'] == 'admin'
    if columns:
        with storage.pin_scope({**(storage._pins.get() or {}), **value['dataset_pins']}):
            profile=storage.get(value['dataset_id'])
            value['columns'] = profile['columns']
            value['rows'] = profile['rows']
    return value


def catalog(dataset_id=None, limit=200, offset=0):
    accounts.ensure_member()
    if dataset_id:
        storage.get(dataset_id)
    limit=max(1,min(500,int(limit)))
    offset=max(0,int(offset))
    where='m.workspace=? AND m.archived=0'
    parameters=[identity().workspace]
    if dataset_id:
        field="v.definition::jsonb->>'dataset_id'" if enabled() else "json_extract(v.definition,'$.dataset_id')"
        where+=' AND '+field+'=?'
        parameters.append(dataset_id)
    with connection() as conn:
        rows=accounts.execute(conn,'SELECT m.id FROM prism_metrics m JOIN prism_metric_versions v ON v.workspace=m.workspace AND v.id=m.id AND v.version=m.latest_version WHERE '+where+' ORDER BY m.id LIMIT ? OFFSET ?',
                              (*parameters,limit+1,offset)).fetchall()
    result=[]
    for row in rows[:limit]:
        try:result.append(get(row['id']))
        except HTTPException as exc:
            if exc.status_code not in {403,404,410}:raise
    more=len(rows)>limit
    return {'metrics':result,'total':len(result),'total_is_page':True,'has_more':more,
            'next_offset':offset+limit if more else None,'supported_chart_kinds':sorted(SUPPORTED_CHARTS)}


def _prepare(spec):
    from ...charts import ChartConfig
    from ..visualization.context import context
    with storage.pin_scope():
        profile = storage.get(spec.dataset_id)
        physical = storage.resolve_identifier(spec.dataset_id)
        if spec.physical_version_id is not None and spec.physical_version_id != physical:
            raise HTTPException(409, 'The source version changed. Review the current dataset before creating this metric version.')
        columns = {c['name']: c['dtype'] for c in profile['columns']}
        if spec.measure not in columns or (spec.calculation!='distinct_count' and spec.aggregation != 'count' and not engine.numeric(columns[spec.measure])):
            raise HTTPException(422, 'Select an existing numeric measure, or any existing column for count.')
        if spec.calculation=='ratio':
            if spec.aggregation not in {'sum','count'} or spec.denominator not in columns:
                raise HTTPException(422,'Ratios require SUM/COUNT numerator and an existing denominator.')
            if spec.denominator_aggregation=='sum' and not engine.numeric(columns[spec.denominator]):
                raise HTTPException(422,'Ratio SUM denominator must be numeric.')
        if any(name not in columns for name in spec.grain_columns):
            raise HTTPException(422, 'A declared row grain key is not in this dataset.')
        definition = storage.definition(spec.dataset_id)
        if definition['kind'] == 'join' and not spec.grain_columns:
            raise HTTPException(422, 'Joined metrics require row grain keys to check duplicated measures before saving.')
        config = ChartConfig(y=spec.measure, aggregation='count' if spec.calculation=='distinct_count' else spec.aggregation, cross_filters=spec.filters,
                             filter_column=spec.filter_column, filter_op=spec.filter_op, filter_value=spec.filter_value)
        # SQL is constructed only from existing identifiers and typed filters.
        _, _, sql = context(spec.dataset_id, config)
        if spec.grain_columns:
            keys = ','.join(engine.ident(name) for name in spec.grain_columns)
            nulls = ' OR '.join(engine.ident(name)+' IS NULL' for name in spec.grain_columns)
            with engine.session() as conn:
                invalid = conn.execute(f'SELECT 1 FROM ({sql}) WHERE {nulls} LIMIT 1').fetchone()
                duplicate = conn.execute(f'SELECT 1 FROM ({sql}) GROUP BY {keys} HAVING count(*)>1 LIMIT 1').fetchone()
            if invalid or duplicate:
                raise HTTPException(422, 'Row grain keys must be non-null and unique within the metric population. Prepare the correct grain before summing joined data.')
        pins = {**(storage._pins.get() or {}), spec.dataset_id: physical}
        relationships = []
        relation_revision = None
        if spec.relationship_ids:
            from ..relationships import service
            graph = service.read()
            chosen = {edge.id: edge for edge in graph.relationships}
            for selected in spec.relationship_ids:
                edge = chosen.get(selected)
                if edge is None or spec.dataset_id not in {edge.source, edge.target}:
                    raise HTTPException(422, 'Select existing relationships connected to this metric dataset.')
                storage.get(edge.source); storage.get(edge.target)
                relationships.append(edge.model_dump())
            relation_revision = graph.revision
        return {**spec.model_dump(), 'physical_version_id': physical, 'dataset_pins': pins,
                'relationship_snapshot': relationships, 'relationship_revision': relation_revision,
                'grain_verified': bool(spec.grain_columns)}


def save(spec, identifier=None, expected_version=None):
    member = accounts.ensure_member()
    if identifier:
        with connection() as conn:old=_row(conn,identifier)
        if old['owner']!=identity().subject and member['role']!='admin':
            raise HTTPException(403, 'Only the metric owner or workspace administrator can revise it.')
        if old['archived']:
            raise HTTPException(409, 'Archived metrics cannot be revised.')
    value = _prepare(spec)
    identifier = identifier or uuid4().hex
    with connection(write=True) as conn:
        accounts.assert_active(conn)
        if expected_version is None:
            accounts.execute(conn, 'INSERT INTO prism_metrics VALUES (?,?,?,?,0)', (identity().workspace, identifier, identity().subject, 1))
            version = 1
        else:
            current = _row(conn, identifier)
            current_member=accounts.row(conn)
            if current['owner'] != identity().subject and (not current_member or current_member['role'] != 'admin'):
                raise HTTPException(403, 'Only the metric owner or workspace administrator can revise it.')
            if current['latest_version'] != expected_version or current['archived']:
                raise HTTPException(409, 'Metric definition changed. Reload before creating a version.')
            version = expected_version + 1
            accounts.execute(conn, 'UPDATE prism_metrics SET latest_version=? WHERE workspace=? AND id=?', (version, identity().workspace, identifier))
        accounts.execute(conn, 'INSERT INTO prism_metric_versions VALUES (?,?,?,?,?,?)',
                         (identity().workspace, identifier, version, json.dumps(value, ensure_ascii=False), identity().subject, accounts.now()))
        accounts.audit(conn, identifier, 'metric.create' if version==1 else 'metric.revise', {'version': version, 'dataset_id': value['dataset_id']})
    return get(identifier, version, columns=True)


def impact(identifier):
    get(identifier)
    from ..dashboards import service
    boards = service.get_dashboards()
    assets = []
    for board in boards:
        for widget in board.get('widgets', []):
            metric = widget.get('config', {}).get('metric')
            if isinstance(metric, dict) and metric.get('id') == identifier:
                assets.append({'board_id': board['id'], 'name': board['name'], 'widget_id': widget['id'], 'metric_version': metric.get('version')})
    return {'assets': assets, 'total': len(assets), 'scope': 'Currently visible saved dashboards only; open unsaved charts and retained historical revisions are not counted.'}


def chart_config(value, config):
    if config.kind not in SUPPORTED_CHARTS or config.measures:
        raise HTTPException(422, 'Saved metrics support a single measure on aggregate charts. Detach the metric for distributions, points, or multiple measures.')
    filters = [*value['filters'], *[x.model_dump() for x in config.cross_filters]]
    if len(filters)>100:
        raise HTTPException(422, 'Metric and interactive filters together must not exceed 100 conditions.')
    return type(config)(**{**config.model_dump(), 'y': value['measure'], 'aggregation': 'count' if value.get('calculation')=='distinct_count' else value['aggregation'],
        'cross_filters': filters, 'filter_column': value['filter_column'], 'filter_op': value['filter_op'], 'filter_value': value['filter_value']})


@contextmanager
def bound(identifier, config):
    if config.metric is None:
        yield config, None
        return
    value = get(config.metric.id, config.metric.version)
    if value['dataset_id'] != identifier:
        raise HTTPException(422, 'The saved metric belongs to a different dataset.')
    # Explicit metric versions own their immutable input pins, even if a queued
    # chart was admitted when the logical source had a newer current version.
    with storage.pin_scope({**(storage._pins.get() or {}), **value['dataset_pins']}):
        effective = chart_config(value, config)
        from .expressions import bind
        with bind(value):yield effective, value


def prepare_payload(kind, payload):
    if kind != 'chart' or not isinstance(payload.get('spec'), dict) or not payload['spec'].get('metric'):
        return payload
    from ...charts import ChartConfig
    config = ChartConfig(**payload['spec'])
    with bound(payload['identifier'], config) as (_, value):
        return {**payload, '_metric_pins': value['dataset_pins']}


def referencing(conn, targets):
    """Deletion/GC metadata lookup: no source reads inside the deletion transaction."""
    if enabled():
        exists=conn.execute("SELECT to_regclass('prism_metric_versions') AS present").fetchone()['present']
    else:
        exists=conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='prism_metric_versions'").fetchone()
    if not exists:
        return []
    identifiers=set(targets)
    found=[]
    for row in accounts.execute(conn,'SELECT id,version,definition FROM prism_metric_versions WHERE workspace=? ORDER BY id,version',(identity().workspace,)).fetchall():
        value=json.loads(row['definition'])
        used={value['dataset_id'],value['physical_version_id'],*value.get('dataset_pins',{}).values()}
        if identifiers & used:
            found.append({'id':row['id'],'version':row['version'],'name':value['name']})
    return found
