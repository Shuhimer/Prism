"""Directed dataset lineage: inputs are dependencies, output IDs and labels are not."""
import json


def source_ids(definition):
    if isinstance(definition, str):
        try: definition = json.loads(definition)
        except ValueError: return set()
    if not isinstance(definition, dict): return set()
    result = set()
    def add(value):
        if isinstance(value, str) and value: result.add(value)
        elif isinstance(value, list):
            for item in value: add(item)
    if definition.get('kind') == 'join':
        add(definition.get('left_id')); add(definition.get('right_id'))
    lineage=definition.get('lineage') or {}
    if isinstance(lineage,dict):
        add(lineage.get('source_dataset_id'));add(lineage.get('source_snapshot_dataset_id'))
    add(definition.get('source_id')); add(definition.get('source_ids'))
    for dependency in definition.get('pinned_dependencies', []):
        if isinstance(dependency, dict):
            add(dependency.get('dataset_id')); add(dependency.get('version_id'))
    preparation = definition.get('preparation') or {}
    if isinstance(preparation, dict):
        for field in ['source_id', 'source_version', 'source_versions']: add(preparation.get(field))
        recipe = preparation.get('recipe') or {}
        if isinstance(recipe, dict):
            for node in recipe.get('nodes', []):
                if isinstance(node, dict) and node.get('mode') == 'source':
                    add(node.get('dataset_id')); add(node.get('source_version'))
    return result
