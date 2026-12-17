"""Explicit external exposure policy over Prism's shared typed tools."""
from functools import lru_cache
import time

from ... import agent, storage
from ..agent_support import shared_tools
from ..agent_support.chart_evidence import EvidenceRequest, GroupedMeasure

# New internal handlers must never become remotely callable by default.
READ_TOOLS = (
    'list_datasets', 'workspace_metadata', 'dataset_overview', 'dataset_metadata',
    'chart_catalog', 'read_chart_aggregates', 'analysis_catalog', 'analysis_guidance',
    'recommend_analysis_features', 'validate_analysis', 'get_analysis_result',
)
ANALYSIS_TOOL = 'run_analysis'


class DraftEvidence(EvidenceRequest):
    # An external client has no browser selection to inherit.
    draft: GroupedMeasure


def _contract(name):
    if name == 'read_chart_aggregates':
        return DraftEvidence, 'Supply a grouped draft. Read bounded values, counts and coverage. Rankings apply to displayed groups only.'
    return agent.TOOLS[name]


def allowed_names(allow_analysis):
    return READ_TOOLS + ((ANALYSIS_TOOL,) if allow_analysis else ())


@lru_cache(maxsize=2)
def list_tools(*, allow_analysis):
    tools = []
    for name in allowed_names(allow_analysis):
        model, description = _contract(name)
        if name == 'analysis_guidance':
            description = ('Choose a method by study design. Start with answers:{} and ask the user '
                           'about missing design choices. Use analysis_catalog for candidate methods.')
        elif name == ANALYSIS_TOOL:
            description += ' Poll get_analysis_result with the returned id as job_id.'
        tools.append({
            'name': name, 'description': description, 'inputSchema': model.model_json_schema(),
            'annotations': {'readOnlyHint': name in READ_TOOLS, 'destructiveHint': False,
                            'openWorldHint': False, 'idempotentHint': name in READ_TOOLS},
        })
    return tools


@storage.pinned_entry
def call_tool(name, arguments, *, allow_analysis):
    if name not in allowed_names(allow_analysis):
        raise ValueError('Unavailable MCP tool')
    model, _ = _contract(name)
    args = model.model_validate(arguments)
    result = shared_tools.execute(name, args, deadline=time.monotonic() + 60)
    if name == 'analysis_guidance':
        result.pop('open_app', None)
        result.pop('handoff', None)
        result['next_action'] = result['next_action'].replace('ask_user', 'ask the user')
    if name == 'analysis_catalog':
        result['guidance'].pop('handoff', None)
    if name == 'dataset_overview':
        result['next_steps'] = 'Use dataset_metadata to search and page columns, then analysis_catalog or chart_catalog.'
    if name == 'get_analysis_result' and result.get('error'):
        # A job failure can include a provider-specific diagnostic.
        result = {**result, 'error': 'Analysis failed. Review the job in Prism.'}
    return result
