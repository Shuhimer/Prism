"""Strict managed-source schema diagnostics and permission-filtered impact metadata."""
from fastapi import HTTPException
from ... import storage, assets
from ...cluster.context import enabled
from ...dataset_dependencies import source_ids


def schema_diff(expected, actual):
    before, after = dict(expected), dict(actual)
    common = before.keys() & after.keys()
    return {
        'added': [{'name': name, 'dtype': after[name]} for name in after if name not in before],
        'removed': [{'name': name, 'dtype': before[name]} for name in before if name not in after],
        'type_changed': [{'name': name, 'before': before[name], 'after': after[name]}
                         for name in before if name in common and before[name] != after[name]],
        'order_changed': [name for name in before if name in common] != [name for name in after if name in common],
    }


def impact(identifier, versions):
    """Current readable datasets/boards only; history/model/ERD coverage is explicit."""
    targets = {identifier, *versions}
    graph = {}
    for item in storage._list_datasets():
        if item['id'] in targets:
            continue
        try:
            assets.visible('dataset', item['id'])
            storage.authorize_payload({'identifier': item['id']})
        except HTTPException:
            continue
        graph[item['id']] = {'id': item['id'], 'name': item['name'],
                             'inputs': source_ids(item.get('_catalog_definition') or {})}
    affected = set(targets)
    while True:
        added = {key for key, item in graph.items() if key not in affected and item['inputs'] & affected}
        if not added:
            break
        affected.update(added)
    datasets = [{'id': key, 'name': graph[key]['name'], 'direct': bool(graph[key]['inputs'] & targets),
                 'behavior': 'pinned_version_preserved'} for key in sorted(affected - targets)]
    if enabled():
        from ...cluster.repository import dashboards
        readable_boards = dashboards()
    else:
        readable_boards = assets.local_boards()
    boards = []
    for board in readable_boards:
        widgets = [widget for widget in board.get('widgets', [])
                   if isinstance(widget, dict) and widget.get('datasetId') in affected]
        if widgets:
            boards.append({'id': board['id'], 'name': board['name'], 'widget_ids': [w['id'] for w in widgets if w.get('id')],
                           'widget_count': len(widgets), 'behavior': 'previous_published_version_preserved'})
    return {'datasets': datasets, 'dashboards': boards,
            'scope': 'current_readable_dataset_lineage_and_dashboard_widgets',
            'excluded': ['retained_history', 'trained_models', 'relationship_graph'],
            'permission_filtered': True}
