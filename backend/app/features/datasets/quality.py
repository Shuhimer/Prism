"""Preparation quality summaries from persisted profiles; never scan data here."""
import json
from ... import storage
from ...cluster.context import enabled


def cached_profile(identifier):
    if enabled():
        from ...cluster.repository import dataset_row
        return dataset_row(identifier).get('profile')
    with storage.connect() as conn:
        row = conn.execute('SELECT profile_json FROM datasets WHERE id=?', (identifier,)).fetchone()
    return json.loads(row[0]) if row and row[0] else None


def summarize(profile):
    return {'rows': profile['rows'], 'columns': [
        {key: col.get(key) for key in ('name', 'dtype', 'missing', 'unique', 'unique_approximate')}
        for col in profile.get('columns', [])]}


def enrich(profile, definition, identifier=None):
    """Called before publication, alongside the normal output profile write."""
    if not definition.get('preparation'):
        return profile
    inputs = []
    for dependency in definition.get('pinned_dependencies', []):
        source = cached_profile(dependency['version_id'])
        inputs.append({**dependency, 'status': 'available' if source else 'unavailable',
                       **(summarize(source) if source else {})})
    output = {"version_id": identifier, **summarize(profile)}
    comparisons = []
    for source in inputs:
        if source['status'] != 'available':
            continue
        before = {col['name']: col for col in source['columns']}
        after = {col['name']: col for col in output['columns']}
        comparisons.append({
            'dataset_id': source['dataset_id'], 'version_id': source['version_id'],
            'row_delta': output['rows'] - source['rows'],
            'row_ratio': output['rows'] / source['rows'] if source['rows'] else None,
            'added_columns': sorted(after.keys() - before.keys()),
            'removed_columns': sorted(before.keys() - after.keys()),
            'columns': [{'name': name, 'before_type': before[name]['dtype'], 'after_type': after[name]['dtype'],
                         'missing_delta': after[name]['missing'] - before[name]['missing']
                         if isinstance(after[name]['missing'], int) and isinstance(before[name]['missing'], int) else None}
                        for name in sorted(before.keys() & after.keys())]})
    return {**profile, 'quality': {
        'version': 1, 'scope': 'full_output', 'status': 'measured',
        'method': 'cached_version_statistics', 'inputs': inputs, 'output': output,
        'comparisons': comparisons, 'node_level_validation': False,
        'rules_evaluated': False,
        'note': 'Input/output comparisons are descriptive, not quality pass/fail. Multi-source outputs are compared separately to each input; row changes do not imply loss.'}}
