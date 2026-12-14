"""Transport-independent execution for the agent and trusted API adapters."""
from ... import storage
from . import analysis_guidance, analysis_selection, analysis_validation, app_tools, chart_evidence, context
from ..analytics import agent_catalog
from ..visualization import contracts


def dataset_page(args):
    datasets = storage.list_datasets()
    end = args.offset + args.limit
    return {
        'datasets': [{k: d[k] for k in ('id', 'name', 'rows', 'column_count') if k in d}
                     for d in datasets[args.offset:end]],
        'total': len(datasets), 'offset': args.offset,
        'next_offset': end if end < len(datasets) else None,
    }


def _metadata(args, deadline):
    from ... import agent
    return agent.metadata(args.dataset_id, args.model_dump(exclude={'dataset_id'}), deadline=deadline)


def _submit(args, deadline):
    from ... import agent
    return agent.submit_analysis(args)


def _result(args, deadline):
    from ... import agent
    from .result_review import review
    result = agent.analysis_result(args)
    quality = review(result)
    if quality:
        result = {**result, 'quality_review': quality}
    return result


# Argument models and descriptions come from agent.TOOLS for both transports.
HANDLERS = {
    'list_datasets': lambda a, _: dataset_page(a),
    'workspace_metadata': lambda a, _: app_tools.workspace_metadata(a),
    'dataset_overview': lambda a, _: context.overview(a.dataset_id),
    'dataset_metadata': _metadata,
    'chart_catalog': lambda a, _: contracts.catalog(),
    'analysis_catalog': lambda a, _: agent_catalog.discover(a.methods),
    'analysis_guidance': lambda a, _: analysis_guidance.guidance(a),
    'recommend_analysis_features': lambda a, _: analysis_selection.recommendations(a),
    'validate_analysis': lambda a, _: analysis_validation.assess(a),
    'run_analysis': _submit,
    'get_analysis_result': _result,
}


def handles(name):
    return name == 'read_chart_aggregates' or name in HANDLERS


def execute(name, args, *, deadline, screen=None, filters=()):
    if name == 'read_chart_aggregates':
        if screen is None:
            from ...agent import ScreenContext
            screen = ScreenContext(page='data')
        return chart_evidence.read(args, screen)
    if screen is not None and name in {'validate_analysis', 'run_analysis'}:
        analysis_validation.require_screen_analysis_scope(screen, args, filters)
    return HANDLERS[name](args, deadline)
