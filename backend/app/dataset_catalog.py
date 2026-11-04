"""Bounded public lineage from catalog definitions, never from dataset contents."""
MAX_PARENTS = 100


def metadata(definition, visible, *, managed=False):
    """Resolve immediate logical parents only against an authorized inventory.

    Missing, hidden, or forbidden parents are deliberately indistinguishable.
    No paths, connection configuration, recipes, or pinned version IDs escape.
    """
    unknown = {'classification': 'unknown', 'lineage': {'operation': None, 'parents': [], 'status': 'unknown'}}
    if managed:
        return {'classification': 'source', 'lineage': {'operation': None, 'parents': [], 'status': 'complete'}}
    if not isinstance(definition, dict):
        return unknown
    kind = definition.get('kind')
    preparation = definition.get('preparation')
    operation = 'preparation' if preparation else kind if kind in {'join', 'pivot'} else None
    if operation is None:
        return {'classification': 'source', 'lineage': {'operation': None, 'parents': [], 'status': 'complete'}} if kind == 'file' else unknown
    pins = definition.get('pinned_dependencies') or []
    pins = pins if isinstance(pins, list) else []
    aliases = {p['version_id']: p['dataset_id'] for p in pins[:MAX_PARENTS]
               if isinstance(p, dict) and isinstance(p.get('version_id'), str) and isinstance(p.get('dataset_id'), str)}
    candidates = []
    if kind == 'join':
        candidates.extend([definition.get('left_id'), definition.get('right_id')])
    elif kind == 'pivot':
        candidates.append(definition.get('source_id'))
    if isinstance(preparation, dict):
        candidates.append(preparation.get('source_id') or preparation.get('source_version'))
    candidates.extend(p.get('dataset_id') for p in pins[:MAX_PARENTS] if isinstance(p, dict))
    ids = list(dict.fromkeys(aliases.get(value, value) for value in candidates if isinstance(value, str) and value))
    parents = [{'id': identifier, 'name': visible[identifier]['name']} for identifier in ids[:MAX_PARENTS] if identifier in visible]
    complete = bool(ids) and len(parents) == len(ids) and len(pins) <= MAX_PARENTS
    return {'classification': 'derived', 'lineage': {'operation': operation, 'parents': parents, 'status': 'complete' if complete else 'partial'}}


def enrich(values):
    """Strip private definitions and attach safe metadata in one catalog pass."""
    visible = {value['id']: value for value in values}
    return [{**{key: value for key, value in item.items() if key != '_catalog_definition'},
             **metadata(item.get('_catalog_definition'), visible, managed=bool(item.get('managed_source')))}
            for item in values]
