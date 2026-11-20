"""Use one filtered preflight contract for agent checks and job submission."""
from fastapi import HTTPException
from ... import storage, engine
from ..analytics.preflight import check


def _check(*args, **kwargs):
    try:
        return check(*args, **kwargs)
    except HTTPException as error:
        if error.status_code != 422:
            raise
        return {'valid': False, 'errors': [str(error.detail)], 'warnings': []}


@storage.pinned_entry
@storage.metadata_entry
def assess(args):
    from .analysis_selection import resolve_features
    args = resolve_features(args)
    profile = storage.metadata_profile(args.dataset_id)
    available = {column['name']: column['dtype'] for column in profile['columns']}
    if len(set(args.config.features)) != len(args.config.features) or any(name not in available for name in args.config.features):
        raise HTTPException(422, '선택한 열이 데이터셋에 없습니다.')
    if args.filters:
        filtered = f'SELECT * FROM ({engine.source(args.dataset_id)}) WHERE {engine.where(args.filters, available)}'
        with engine.session() as connection:
            count = engine.rows(connection, f'SELECT count(*) AS n FROM ({filtered})')[0]['n']
        result = _check(args.dataset_id, args.config, source_override=filtered,
                       profile_override={**profile, 'rows': count})
    else:
        result = _check(args.dataset_id, args.config, profile_override=profile)
    if args.config.method == 'bootstrap_mean_ci':
        from ..analytics.bootstrap_receipts import interval_preflight
        result = interval_preflight(result)
    from ..analytics.approved_evidence import CLASSIFIERS, bound_preflight_class_labels
    if args.config.method in CLASSIFIERS:
        result = bound_preflight_class_labels(result)
    result['scope_note'] = ('Input preflight within supplied typed source filters; use these same filters at execution.'
                            if args.filters else 'Whole-source input preflight; no source filters supplied.')
    return result


def require_chart_analysis_scope(context, args):
    """CrossFilter cannot encode legacy contains/strict-bound chart predicates exactly."""
    chart = context.chart
    if (args.dataset_id == context.dataset_id and chart is not None
            and chart.filter_column and chart.filter_value):
        raise HTTPException(422, 'Prepare the chart scalar filter as an explicit filtered dataset before analysing this scope.')


def require_screen_analysis_scope(context, args, effective_filters):
    """Validation and execution must describe the same currently filtered cohort."""
    require_chart_analysis_scope(context, args)
    from .chart_evidence import selected_display
    scope = selected_display(context)
    if args.dataset_id == context.dataset_id and scope and scope.related_filters:
        from .recovery import InputFailure
        raise InputFailure('chart_relation_scope_requires_preparation',
                           ['Use read_chart_aggregates for the current cross-filtered chart. To run a statistical test, prepare a dataset preserving its relationship filters first.'])
    if (args.dataset_id == context.dataset_id and effective_filters
            and [item.model_dump() for item in args.filters] != [item.model_dump() for item in effective_filters]):
        raise HTTPException(422, 'Current filters must be preserved')


def require_dataset_version(context):
    """Pin the displayed managed version before any overview or model invocation.

    A fresh chat cannot silently switch to a newer published snapshot. Existing
    job continuations retain their authorized execution pins. Older clients that
    do not send a version continue using the current version-pinning contract.
    """
    if context.dataset_id and context.dataset_version:
        actual = storage.resolve_identifier(context.dataset_id)
        if actual != context.dataset_version:
            raise HTTPException(409, 'The displayed dataset version has changed. Refresh the dataset before asking the agent to analyse it.')
