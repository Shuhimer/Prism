"""Authorized version metadata without generating statistics or reading source data.

Legacy profiles may be absent or incomplete. Callers must treat that evidence as
unknown; this read path deliberately never upgrades it or repairs a preview.
"""
import json
from copy import deepcopy

from fastapi import HTTPException

from ... import assets, storage
from ...cluster.context import enabled
from ...infrastructure.persistence.metadata_cache import profile_copy
from .statistics import complete


def _dependencies(definition):
    """Match execution's required-parent ACL, not optional historical lineage."""
    values = []
    if definition.get('kind') == 'join':
        values.extend([definition['left_id'], definition['right_id']])
    if definition.get('kind') == 'pivot':
        values.append(definition['source_id'])
    if definition.get('preparation'):
        preparation = definition['preparation']
        values.append(preparation['source_version'])
        values.extend(preparation.get('source_versions', []))
    return dict.fromkeys(values)


@storage.pinned_entry
@storage.metadata_entry
def read(identifier):
    """Return stored rows/schema/statistics with explicit completeness indicators.

    Visibility, managed-source authorization, cluster workspace/publication and
    frozen required parents are still checked. One catalog profile is read per
    physical ID; shared parents are reused only inside this synchronous call.
    """
    profiles = {}
    resolving = set()
    seen = set()

    def visit(requested):
        if requested in profiles:
            return profiles[requested]
        if requested in resolving:
            raise HTTPException(422, 'Cyclic managed dataset dependencies are unsupported.')
        seen.add(requested)
        if len(seen) > 100:
            raise HTTPException(422, '데이터 의존성이 너무 깊습니다.')
        resolving.add(requested)
        try:
            assets.visible('dataset', requested)
            physical = storage.resolve_identifier(requested, dataset_reader=visit)
            if physical != requested:
                result = {**visit(physical), 'id': requested, 'version_id': physical}
                profiles[requested] = result
                return result
            if enabled():
                from ...cluster.repository import dataset_row
                row = dataset_row(physical, dataset_reader=visit)
                definition = row.get('definition') or {'kind': 'file'}
                profile = deepcopy(row.get('profile') or {})
                fallback_rows = None
                name = row['name']
                created_at = row['created_at'].isoformat()
            else:
                with storage.connect() as connection:
                    row = connection.execute(
                        'SELECT name,created_at,profile_json,definition,rows FROM datasets WHERE id=?',
                        (physical,),
                    ).fetchone()
                if row is None:
                    raise HTTPException(404, '데이터셋이 없습니다.')
                name, created_at, encoded, definition, fallback_rows = row
                profile = profile_copy(encoded) if encoded else {}
                definition = json.loads(definition) if definition else {'kind': 'file'}
                if 'external_files' in definition:
                    from ...imports import checked_paths
                    checked_paths(definition)
            normalized = storage.numeric_profile(profile)
            result = {
                **normalized,
                'id': requested, 'version_id': physical, 'name': name,
                'created_at': created_at, 'kind': definition.get('kind', 'file'),
                'rows': profile.get('rows', fallback_rows),
                'columns': normalized.get('columns', []),
                'summary': profile.get('summary', []),
                'profile_available': bool(profile),
                'schema_available': bool(profile.get('columns')),
                'statistics_available': complete(normalized),
                'statistics_source': 'persisted_dataset_version',
            }
            # Cache before following frozen physical edges, as execution's ACL
            # traversal does, so shared parents and cyclic definitions terminate.
            profiles[requested] = result
            for parent in _dependencies(definition):
                visit(parent)
            return result
        finally:
            resolving.remove(requested)

    return visit(identifier)
