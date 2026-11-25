"""Collect bounded evidence that a selected suggestion was actually investigated."""
from .chart_evidence import selected_display


def record(receipts, name, result, args, context):
    if not isinstance(result, dict) or len(receipts) >= 100:
        return

    def add(action, **fields):
        item = {'action_id': action, **fields}
        version = result.get('physical_version_id') or result.get('version_id')
        if version:
            item['version_id'] = version
        if item not in receipts and len(receipts) < 100:
            receipts.append(item)

    if context.page in {'data', 'management', 'builder'} and name in {'dataset_metadata', 'category_counts'}:
        if args.dataset_id != context.dataset_id or args.filters != context.filters:
            return
        if name == 'category_counts':
            if result.get('column') == args.column and result.get('counts') and not args.search:
                add('inspect_column_distribution', dataset_id=args.dataset_id, column=args.column)
            return
        columns = result.get('columns') or []
        if columns and len(columns) == result.get('total_columns') and all(
            isinstance(item, dict) and item.get('missing') is not None for item in columns
        ):
            add('inspect_missing_values', dataset_id=args.dataset_id)
        for item in columns:
            if not isinstance(item, dict) or not isinstance(item.get('name'), str):
                continue
            fields = {'dataset_id': args.dataset_id, 'column': item['name']}
            add('describe_column', **fields)
            if item.get('missing') is not None:
                add('inspect_missing_values', **fields)
    elif name in {'get_analysis_result', 'get_task_result'}:
        visible = context.visible_analysis
        if not visible or result.get('id') != visible.job_id or visible.column_index != result.get('column_index'):
            return
        if visible.diagnostic_key != getattr(args, 'diagnostic_key', None):
            return
        fields = {'job_id': visible.job_id, 'dataset_id': context.dataset_id}
        if visible.diagnostic_key is not None:
            if result.get('diagnostic_status') != 'available':
                return
            fields['diagnostic_key'] = visible.diagnostic_key
        if visible.column_index is not None:
            fields['column_index'] = visible.column_index
            if result.get('column'):
                fields['column'] = result['column']
        if result.get('column_status') == 'failed' or result.get('status') == 'failed':
            add('explain_analysis_failure', **fields)
        elif result.get('status') == 'succeeded':
            add('interpret_analysis_result', **fields)
    elif name == 'read_chart_aggregates' and result.get('scope_kind') == 'current_chart':
        scope = selected_display(context)
        if scope and scope.dataset_id == result.get('dataset_id'):
            fields = {'dataset_id': scope.dataset_id, 'widget_id': scope.widget_id, 'board_id': scope.board_id}
            if result.get('items'):
                add('interpret_chart', **fields)
                if len(result['items']) >= 2:
                    add('compare_chart_groups', **fields)
            if any((result.get('filter_counts') or {}).values()):
                add('explain_chart_filters', **fields)
