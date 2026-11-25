"""Return actionable diagnostics without serializing arbitrary exception messages."""
from fastapi import HTTPException


class InputFailure(HTTPException):
    def __init__(self, code, issues):
        super().__init__(422, code)
        self.code = code
        self.issues = issues


HINTS = {
    'analysis_guidance': 'Start with answers:{} to read the purpose question. Use returned node IDs and option values, preserving only the active path; remove later answers when an earlier choice changes. Ask the user about unknown study design instead of inferring it from column types.',
    'discover_workspace_relationships': 'Paginate next_offset to discover all visible datasets. Inferred key links require review; never treat them as saved relationships.',
    'inspect_relationship': 'Use authorized datasets and exact scalar key columns with matching types. Sample evidence cannot establish population uniqueness.',
    'plan_connected_analysis': 'Read saved dataset_relationships and use its current revision. Choose a detail-grain base with many-to-one or one-to-one paths. A fanout path requires changing the base or aggregating the many-side first; never change cardinality labels just to bypass this rule.',
    'run_connected_analysis': 'Use the exact execution.arguments returned by plan_connected_analysis, including versions. Re-plan after source/revision conflicts. Inspect the submitted preparation job before using its output dataset.',
    'app_operation':'Read app_capabilities with the exact operation to get its input schema. Read current settings/revision before changing them; never overwrite a revision conflict or invent credentials. open_app opens credential forms.',
    'open_app':'Use exact pages/settings/dialog values from app_capabilities. Administrative sections require current administrator permission; dataset and board IDs must be authorized. Copy the open_app arguments from analysis_guidance to restore its active path. If the setup method is unavailable, open the guide path so the user can review the candidates.',
    'workspace_metadata':'Follow next_offset until exhausted. Use dataset_metadata to search and page full columns of relevant sources; cached summaries are not raw rows.',
    'read_chart_aggregates': 'For an active grouped chart omit draft. Otherwise provide an authorized dataset_id, group_by, numeric measure and aggregation in draft. Retrieve individual rows through neither this tool nor point charts. Check omitted groups before ranking the population.',
    'run_analysis': 'Use analysis_catalog.input_roles and validate_analysis to check method-specific numeric, categorical or paired roles, row requirements and parameters. For paired binary methods, discover category_levels and select the positive_category token matching the requested state before submission. Do not persist a model.',
    'validate_analysis': 'Use exact column names and method IDs from dataset_metadata and analysis_catalog.input_roles. When category_levels are returned, choose an actual positive_category token matching the requested state and validate again.',
    'dataset_metadata': 'Select at most 32 exact column names, or use search and offset/limit to page the full schema. Preserve current filters when inspecting the current population.',
    'get_analysis_result': 'Use actual analysis job IDs from run_analysis or context.analysis_job_ids. Inspect failed jobs and choose a valid alternative; do not invent results.',
    'apply_visualization': 'Read chart_catalog and describe_screen. Use charts as a list of chart configurations (not widgets). New dashboards use type=dashboard; updates require the current board_id/revision. Attach only completed analysis jobs and available views. Correct the failed chart without abandoning valid charts.',
}
KNOWN = {
    'Charts are required': 'Include at least one chart, or a completed analysis_widget, to create a dashboard.',
    'Stale revision': 'Read describe_screen and use the exact current board revision. Never overwrite a changed dashboard.',
    'Completed analysis for the selected dataset required': 'Read get_analysis_result. Only successful jobs for this dataset can be attached. Failed analyses do not prevent creating charts or attaching successful jobs.',
    'Analysis plot unavailable': 'Use summary or an existing table view; this analysis has no plot.',
    'Analysis table unavailable': 'Use summary or a valid table_index from get_analysis_result.',
    'Wait for analysis continuation before composing the dashboard': 'Stop tool calls for this turn. The client will resume with completed/failed job IDs, then compose the dashboard.',
    'Numeric features required': 'Choose numeric columns from dataset_metadata. Descriptive statistics can include other types.',
    'Analysis limit': 'At most three analyses may be submitted per turn. Continue with existing jobs.',
    'Unknown tool': 'Use only function names listed in the tool schemas, not names from other applications.',
}

def recovery(name, error):
    result = {'error': 'Tool request rejected; no action was applied. Correct the request and retry.',
              'recovery': HINTS.get(name, 'Read describe_screen and dataset_metadata. Use exact authorized dataset, widget and column IDs.')}
    if str(error) in KNOWN:
        result['recovery'] = KNOWN[str(error)]
    if isinstance(error, InputFailure):
        result.update(code=error.code, issues=error.issues[:12])
        if error.code == 'analysis_input_invalid' and hasattr(error, 'validation'):
            result['validation'] = error.validation
    return result
