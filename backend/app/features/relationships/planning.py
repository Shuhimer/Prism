"""Compile a saved relation tree into a grain-preserving, version-pinned GUI DAG."""
from collections import defaultdict
from fastapi import HTTPException
from ... import storage, preparation
from . import service


@storage.metadata_entry
@storage.pinned_entry
def plan(request):
    graph = service.read()
    if request.revision != graph.revision:
        raise HTTPException(409, 'Relationships changed. Reload before planning.')
    targets = set(request.dataset_ids)
    if request.base_id in targets or len(targets) != len(request.dataset_ids):
        raise HTTPException(422, 'Choose distinct additional datasets, excluding the base dataset.')
    links = defaultdict(list)
    for edge in graph.relationships:
        links[edge.source].append((edge.target, edge, False))
        links[edge.target].append((edge.source, edge, True))
    parents = {request.base_id: None}
    queue = [request.base_id]
    for current in queue:
        for nxt, edge, reverse in links[current]:
            if nxt not in parents:
                parents[nxt] = (current, edge, reverse)
                queue.append(nxt)
    if any(identifier not in parents for identifier in targets):
        raise HTTPException(422, 'Save a relationship path to every selected dataset first.')
    needed = set()
    for target in targets:
        while target != request.base_id:
            needed.add(target)
            target = parents[target][0]
    if len(needed) > 8:
        raise HTTPException(422, 'A connected analysis supports up to 8 joins including intermediate datasets.')
    ids = [request.base_id] + [identifier for identifier in queue if identifier in needed]
    profiles = {identifier: storage.metadata_profile(identifier) for identifier in ids}
    columns = {request.base_id: {c['name']: c['name'] for c in profiles[request.base_id]['columns']}}
    used = set(columns[request.base_id].values())
    nodes, steps, column_map = [], [], []
    current_node = 'source'
    for index, identifier in enumerate(ids[1:], 1):
        parent, edge, reverse = parents[identifier]
        service.validate_keys(edge, profiles)
        relationship = {'one_to_many': 'many_to_one', 'many_to_one': 'one_to_many'}.get(edge.cardinality, edge.cardinality) if reverse else edge.cardinality
        if relationship not in {'many_to_one', 'one_to_one'}:
            raise HTTPException(422, 'This path can multiply base rows. Choose the detail dataset as the base, or aggregate the many-side in preprocessing first.')
        if len(edge.keys) == 1:
            right_key = edge.keys[0].source if reverse else edge.keys[0].target
            key_meta = next(c for c in profiles[identifier]['columns'] if c['name'] == right_key)
            distinct, missing = key_meta.get('unique'), key_meta.get('missing')
            if (not key_meta.get('unique_approximate') and isinstance(distinct, int) and isinstance(missing, int)
                    and distinct < profiles[identifier]['rows'] - missing):
                raise HTTPException(422, 'Connected keys are not unique in stored metadata. Aggregate the connected dataset before analysis.')
        source_id, rename_id, join_id = f'source_{index}', f'columns_{index}', f'join_{index}'
        mapping, renames = {}, []
        original_names = {c['name'] for c in profiles[identifier]['columns']}
        for col in profiles[identifier]['columns']:
            alias = col['name']
            while alias in used or (alias != col['name'] and alias in original_names):
                alias = f'd{index}__' + alias
            # Preparation rename inputs have explicit limits; do not produce a partial plan.
            if len(alias) > 512 or len(col['name']) > 512:
                raise HTTPException(422, 'Prepare shorter column names before creating a connected analysis.')
            used.add(alias)
            mapping[col['name']] = alias
            if alias != col['name']:
                renames.append({'kind': 'rename', 'column': col['name'], 'output': alias})
        columns[identifier] = mapping
        nodes.append({'id': source_id, 'name': profiles[identifier]['name'][:120], 'mode': 'source', 'dataset_id': identifier, 'source_version': storage.resolve_identifier(identifier)})
        right_parent = source_id
        # Chunk wide schemas into existing bounded GUI nodes; aliases never overwrite data.
        for part in range(0, len(renames), 50):
            node_id = f'{rename_id}_{part // 50}'
            nodes.append({'id': node_id, 'name': 'Disambiguate columns', 'mode': 'gui', 'parent': right_parent, 'steps': renames[part:part + 50]})
            right_parent = node_id
        left_keys = [columns[parent][k.target if reverse else k.source] for k in edge.keys]
        right_keys = [mapping[k.source if reverse else k.target] for k in edge.keys]
        nodes.append({'id': join_id, 'name': f'Connect {index}', 'mode': 'join', 'parent': current_node, 'right_parent': right_parent,
                      'left_keys': left_keys, 'right_keys': right_keys, 'join_how': 'left', 'join_validation': 'm:1'})
        current_node = join_id
        steps.append({'relationship_id': edge.id, 'source': parent, 'target': identifier, 'left_keys': left_keys, 'right_keys': right_keys, 'join': 'left', 'validation': 'm:1'})
    if len(nodes) > 40:
        raise HTTPException(422, 'This wide plan exceeds 40 workflow nodes. Prepare fewer datasets at a time.')
    for identifier in ids:
        column_map.extend({'dataset_id': identifier, 'column': name, 'output': alias} for name, alias in columns[identifier].items())
    recipe = preparation.Recipe(name=request.name, mode='dag', graph=nodes, target=current_node,
                                expected_version=storage.resolve_identifier(request.base_id))
    return {'dataset_id': request.base_id, 'revision': graph.revision, 'recipe': recipe.model_dump(exclude_defaults=True), 'steps': steps,
            'datasets': [{'dataset_id': identifier, 'version_id': storage.resolve_identifier(identifier), 'name': profiles[identifier]['name']} for identifier in ids],
            'column_map': column_map, 'base_rows': profiles[request.base_id]['rows'], 'preserves_base_rows': True,
            'materializes_new_dataset': True, 'source_datasets_unchanged': True,
            'warnings': ['Unmatched keys retain base rows with null values.', 'Full-data uniqueness is checked during execution; source versions are pinned.', 'Relationships identify matching entities, not causal effects.']}


def agent_plan(request):
    """Do not round-trip hundreds of rename steps through a text model."""
    value = plan(request)
    mapping = value.pop('column_map')
    value.pop('recipe')
    value['column_map'] = mapping[:40]
    value['column_map_total'] = len(mapping)
    value['column_map_truncated'] = len(mapping) > 40
    value['execution'] = {'tool': 'run_connected_analysis', 'arguments': {
        **request.model_dump(), 'versions': {item['dataset_id']: item['version_id'] for item in value['datasets']}}}
    return value


def submit(request):
    from ..agent_support.preparation import PreparationTool, submit as prepare
    value = plan(request)
    expected = {item['dataset_id']: item['version_id'] for item in value['datasets']}
    if request.versions != expected:
        raise HTTPException(409, 'Source versions changed. Plan the connected analysis again.')
    return prepare(PreparationTool(dataset_id=value['dataset_id'], recipe=value['recipe']))
