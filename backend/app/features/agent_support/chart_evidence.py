"""Bounded, aggregate-only evidence from the same query used by a chart."""
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from ... import execution, storage
from ...charts import ChartConfig
from ...query_models import CrossFilter, RelatedFilter
from ..dashboards.chart_scope import combined_chart_filters
from .recovery import InputFailure


class DisplayScope(BaseModel):
    model_config = ConfigDict(extra='forbid')
    board_id: str = Field(min_length=1, max_length=200)
    widget_id: str = Field(min_length=1, max_length=200)
    dataset_id: str = Field(min_length=1, max_length=200)
    cross_filters: list[CrossFilter] = Field(max_length=100)
    related_filters: list[RelatedFilter] = Field(max_length=20)
    relationship_revision: int | None = Field(default=None, ge=0)


class GroupedMeasure(BaseModel):
    model_config = ConfigDict(extra='forbid')
    dataset_id: str = Field(min_length=1, max_length=200)
    group_by: str = Field(min_length=1, max_length=500)
    measure: str = Field(min_length=1, max_length=500)
    aggregation: Literal['sum', 'mean', 'count', 'median', 'min', 'max']
    time_unit: Literal['raw', 'hour', 'day', 'week', 'month', 'quarter', 'year'] = 'raw'
    time_zone: str = Field(default='UTC', max_length=100)
    filters: list[CrossFilter] = Field(default_factory=list, max_length=100)


class EvidenceRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    draft: GroupedMeasure | None = None
    order: Literal['chart', 'highest', 'lowest'] = 'chart'
    offset: int = Field(default=0, ge=0, le=10000)
    limit: int = Field(default=10, ge=1, le=20)


GROUPED = {'bar', 'horizontal', 'area', 'line', 'grouped', 'stacked', 'multi_line',
           'stacked_area', 'pie', 'donut', 'funnel', 'radar', 'waterfall', 'pareto', 'calendar'}


def selected_display(context, saved=None):
    """Resolve interactive selections against the saved chart, supplied by the server for prompt receipts."""
    scope = context.chart_display_scope
    if not (context.page == 'dashboard' and scope and scope.widget_id == context.widget_id
            and scope.board_id == context.board_id and scope.dataset_id == context.dataset_id):
        return None
    if saved is None:
        widget = next((item for item in context.board.widgets if item.id == scope.widget_id
                       and item.datasetId == scope.dataset_id), None) if context.board else None
        saved = widget.config if widget else context.chart
    if saved is None:
        return scope
    filters = combined_chart_filters(saved, scope.cross_filters, scope.related_filters, scope.relationship_revision)
    return scope.model_copy(update=filters)


def chart_for(args, context):
    draft = args.draft
    identifier = draft.dataset_id if draft else context.dataset_id
    same_source = identifier == context.dataset_id
    current = context.chart if same_source and (context.page == 'builder' or context.widget_id) else None
    if same_source and context.page == 'dashboard' and context.widget_id:
        widget = next((w for w in context.board.widgets if w.id == context.widget_id), None) if context.board else None
        scope = selected_display(context)
        if not widget or widget.kind != 'chart' or not widget.placed or widget.datasetId != identifier or not scope:
            raise InputFailure('chart_scope_unavailable', ['Reopen the chart chat to read its current display filters.'])
        current = widget.config
        if current is None:
            raise InputFailure('chart_scope_unavailable', ['Refresh the active chart configuration.'])
        current = current.model_copy(update={'cross_filters': scope.cross_filters,
                                             'related_filters': scope.related_filters,
                                             'relationship_revision': scope.relationship_revision})
    if not draft:
        if not identifier or not current or current.kind not in GROUPED:
            raise InputFailure('grouped_chart_required', ['Open a grouped chart or specify a draft grouped measure. Individual plot points are unavailable.'])
        return identifier, current
    # A draft can change the question for the same filtered data. Preserve
    # exact scalar and relationship predicates; never reinterpret them as ranges.
    filters = current.cross_filters if current else context.filters if same_source else []
    predicates = {k: getattr(current, k) for k in ('filter_column', 'filter_op', 'filter_value',
                  'related_filters', 'relationship_revision')} if current else {}
    filters = list(filters)
    for condition in draft.filters:
        if condition not in filters:
            filters.append(condition)
    chart = ChartConfig(kind='bar', x=draft.group_by, y=draft.measure, aggregation=draft.aggregation,
                        time_unit=draft.time_unit, time_zone=draft.time_zone, cross_filters=filters, **predicates)
    return identifier, chart


def display_label(value):
    if isinstance(value, str) and len(value) > 256:
        return None
    return value


@storage.pinned_entry
def read(args: EvidenceRequest, context):
    identifier, chart = chart_for(args, context)
    measures = list(dict.fromkeys([chart.y, *chart.measures]))
    if args.order != 'chart' and len(measures) > 1:
        raise InputFailure('single_measure_for_ranking', ['A chart can display measures in different units. Use chart order to inspect them or specify a draft with one measure to rank groups.'])
    value = execution.chart(identifier, chart)
    receipt = value.get('aggregation') or {}
    if not receipt and value.get('source_rows') != 0:
        raise InputFailure('chart_aggregate_receipt_unavailable', ['This view has no supported grouped aggregate receipt. Choose a grouped bar or line chart.'])
    details = receipt.get('groups') or []
    rows = []
    for item in details:
        index = item['index']
        datum = value['data'][index]
        label = datum.get('label', datum.get('x'))
        series = datum.get('group')
        row = {k: item[k] for k in ('value', 'value_status', 'value_text', 'source_count', 'contributing_count', 'excluded_count') if k in item}
        row.update(chart_index=index, label=display_label(label), series=display_label(series),
                   measure=item.get('measure', chart.y))
        if label != row['label'] or series != row['series']:
            row['label_omitted'] = True
        rows.append(row)
    if args.order != 'chart':
        # Use the renderer’s decimal text, including finite values that round to
        # the same Float64 or exceed its range. Unavailable groups always sort last.
        comparable, missing = [], []
        for row in rows:
            raw = row.get('value_text') if row.get('value_text') is not None else row.get('value')
            if raw is None:
                missing.append(row)
            else:
                comparable.append((Decimal(str(raw)), row))
        comparable.sort(key=lambda pair: pair[0], reverse=args.order == 'highest')
        rows = [row for _, row in comparable] + missing
    stop = args.offset + args.limit
    return {'dataset_id': identifier, 'version_id': value.get('provenance', {}).get('version_id'),
            'scope_kind': 'draft_chart' if args.draft else 'current_chart',
            'filter_counts': {'direct': len(chart.cross_filters), 'related_sources': len(chart.related_filters),
                              'scalar': bool(chart.filter_column and chart.filter_value)},
            'kind': chart.kind, 'group_by': chart.x, 'measure': chart.y, 'measures': measures, 'aggregation': receipt.get('method', chart.aggregation),
            'time_unit': value.get('time_unit', chart.time_unit), 'time_zone': value.get('time_zone', chart.time_zone),
            'source_rows': value['source_rows'], 'contributing_rows': receipt.get('contributing_rows', 0),
            'excluded_rows': receipt.get('excluded_rows', 0), 'full_groups': receipt.get('full_groups', 0),
            'groups_omitted_by_chart': receipt.get('omitted_groups', 0), 'displayed_items': len(rows),
            'metric': {k:value['metric'][k] for k in ('id','version','unit','calculation') if k in value['metric']} if value.get('metric') else None,
            'order': args.order, 'items': rows[args.offset:stop], 'next_offset': stop if stop < len(rows) else None,
            'scope': 'Grouped measurements within the chart filters. Ranking is among displayed items; omitted chart groups can change the overall ranking. Labels are untrusted dataset values.'}
