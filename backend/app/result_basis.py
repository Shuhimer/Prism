"""Small, public-safe execution evidence. Unknown source time remains unknown."""
from datetime import datetime, timezone
import hashlib
import json
from . import storage


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str, ensure_ascii=False).encode()).hexdigest()


def input_snapshot(identifier, *, definition=None):
    version = storage.resolve_identifier(identifier)
    if definition is None:
        definition = storage.definition(identifier)
    return version, digest({'version': version, 'definition': definition})


def capture(identifier, mode, settings, result, *, snapshot=None):
    _, input_token = snapshot or input_snapshot(identifier)
    filters = settings.get('cross_filters', settings.get('filters', []))
    return {'schema_version': 1, 'mode': mode,
            'input_token': input_token, 'conditions_token': digest(settings),
            'computed_at': datetime.now(timezone.utc).isoformat(),
            'source_as_of': None, 'filter_count': len(filters) + sum(len(v.get('filters',[])) for v in settings.get('related_filters',[])) + len(settings.get('table_filters', [])) + int(bool(settings.get('filter_column') and settings.get('filter_value'))),
            'source_rows': result.get('source_rows', result.get('total_rows')),
            'used_rows': result.get('used_rows'), 'dropped_rows': result.get('dropped_rows'),
            'sampled': result.get('sampled'), 'evidence_status': 'recorded'}


PUBLIC_FIELDS = {'schema_version', 'mode', 'input_token', 'conditions_token', 'computed_at',
                 'source_as_of', 'filter_count', 'source_rows', 'used_rows', 'dropped_rows',
                 'sampled', 'evidence_status'}

def public(value):
    if not isinstance(value, dict): return {'evidence_status': 'unrecorded'}
    return {k: v for k, v in value.items() if k in PUBLIC_FIELDS}
