"""Workspace-wide, version-aware relationship discovery using persisted metadata."""
from collections import OrderedDict
from copy import deepcopy
from threading import RLock
from time import monotonic
from fastapi import HTTPException
from ... import storage
from ...cluster.context import identity
from . import service
from .recommendations import infer

_cache = OrderedDict()
_lock = RLock()
_flights = [RLock() for _ in range(16)]
TTL_SECONDS = 30


def build(catalog, graph):
    profiles, unavailable = {}, []
    for item in catalog:
        try:
            profiles[item['id']] = storage.metadata_profile(item['id'])
        except HTTPException as error:
            if error.status_code not in {403, 404, 409, 410}:
                raise
            unavailable.append(item['id'])
    neighbors = {identifier: set() for identifier in profiles}
    valid, issues = [], []
    for edge in graph.relationships:
        try:
            if edge.source not in profiles or edge.target not in profiles:
                raise HTTPException(422, 'Relationship dataset is unavailable.')
            service.validate_keys(edge, profiles)
        except HTTPException as error:
            # Do not disclose hidden dataset IDs through a stale saved graph.
            issues.append({'relationship_id': edge.id, 'message': str(error.detail)})
            continue
        neighbors[edge.source].add(edge.target)
        neighbors[edge.target].add(edge.source)
        valid.append(edge)
    active = graph.model_copy(update={'relationships': valid})
    candidates, candidate_count = infer(profiles, active)
    components, membership = [], {}
    for identifier in profiles:
        if identifier in membership:
            continue
        members = [identifier]
        membership[identifier] = len(components)
        for current in members:
            for neighbor in sorted(neighbors[current]):
                if neighbor not in membership:
                    membership[neighbor] = len(components)
                    members.append(neighbor)
        components.append(members)
    nodes = []
    for item in catalog:
        p = profiles.get(item['id'])
        if not p:
            continue
        nodes.append({'dataset_id': item['id'], 'version_id': p.get('version_id', p['id']),
                      'name': p['name'], 'rows': p['rows'], 'column_count': len(p['columns']),
                      'connections': len(neighbors[item['id']]), 'component': membership[item['id']],
                      'in_model': item['id'] in graph.positions or bool(neighbors[item['id']]),
                      'numeric_columns': sum(bool(c['numeric']) for c in p['columns'])})
    return {'revision': graph.revision, 'datasets': nodes, 'total': len(nodes),
            'connected_datasets': sum(bool(v) for v in neighbors.values()),
            'component_count': len(components), 'isolated_datasets': sum(not v for v in neighbors.values()),
            'relationship_count': len(valid), 'issues': issues, 'unavailable_count': len(unavailable),
            'recommendations': candidates, 'recommendation_count': candidate_count,
            'recommendations_truncated': candidate_count > len(candidates),
            'basis': 'persisted_metadata', 'value_overlap_verified': False}


@storage.metadata_entry
@storage.pinned_entry
def discover(request):
    # Re-check workspace visibility on every request, even a cache hit.
    catalog, graph = storage.list_datasets(), service.read()
    key = (str(storage.catalog_path()), repr(identity()), graph.revision,
           tuple((d['id'], d.get('name'), d.get('created_at'), d.get('rows'), d.get('column_count'),
                  d.get('version_id') or (d.get('managed_source') or {}).get('current_version_id')) for d in catalog))
    with _flights[hash(key) % len(_flights)]:
        with _lock:
            hit = _cache.get(key)
        if request.refresh or hit is None or monotonic() - hit[0] >= TTL_SECONDS:
            value = build(catalog, graph)
            with _lock:
                _cache[key] = (monotonic(), value)
                _cache.move_to_end(key)
                while len(_cache) > 16:
                    _cache.popitem(last=False)
        else:
            value = hit[1]
    # Bounded responses keep wide workspaces out of the model's context window.
    result = deepcopy({k: v for k, v in value.items() if k != 'datasets'})
    result['datasets'] = deepcopy(value['datasets'][request.offset:request.offset + request.limit])
    result['offset'] = request.offset
    result['next_offset'] = request.offset + request.limit if request.offset + request.limit < value['total'] else None
    end = request.recommendation_offset + request.recommendation_limit
    result['recommendations'] = result['recommendations'][request.recommendation_offset:end]
    result['next_recommendation_offset'] = end if end < len(value['recommendations']) else None
    return result
