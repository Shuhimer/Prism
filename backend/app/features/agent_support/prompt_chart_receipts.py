"""Authenticate compact facts from a chart computation for later prompt requests."""
import base64
import binascii
import hashlib
import hmac
import json

from fastapi import HTTPException

from ... import storage
from ...charts import ChartConfig
from ...cluster.cache import canonical_filters
from ...cluster.context import identity
from ...result_basis import digest
from .chart_evidence import GROUPED


def _mac(purpose, data):
    from ...models import signing_key

    workspace = identity().workspace.encode()
    key = hmac.digest(signing_key(), b'prism/prompt-chart/v1/' + workspace, 'sha256')
    return hmac.new(key, purpose + b'\0' + data, hashlib.sha256).hexdigest()


def query_key(config):
    # Round-trip through the chart schema so omitted defaults and explicit values
    # serialized through the queue have the same type (such as 0 and 0.0).
    normalized = ChartConfig.model_validate(config.model_dump())
    values = normalized.model_dump(exclude={'title', 'color', 'presentation'})
    values['cross_filters'] = canonical_filters(values['cross_filters'])
    if config.kind != 'gantt':
        values.pop('resource', None)
    if config.kind != 'forest':
        values.pop('forest_reference', None)
    return _mac(b'query', digest(values).encode())


def relation_key(identifiers):
    return digest({identifier: storage.resolve_identifier(identifier) for identifier in identifiers})


def issue(identifier, requested, effective, result, relation_inputs):
    source_rows = result.get('source_rows')
    if type(source_rows) is not int or source_rows < 0:
        return None
    aggregate = result.get('aggregation') or {}
    valid_groups = len({row['index'] for row in aggregate.get('groups', [])
                        if type(row.get('index')) is int
                        and (row.get('value') is not None or row.get('value_text') is not None)})
    if source_rows and (effective.kind not in GROUPED or not valid_groups):
        return None
    facts = {
        'source_rows': source_rows,
        'comparable_groups': valid_groups if len({effective.y, *effective.measures}) == 1 else 0,
        'filtered': bool(effective.cross_filters or effective.related_filters or
                         (effective.filter_column and effective.filter_value)),
    }
    try:
        payload = {
            'dataset_id': identifier, 'version_id': result['provenance']['version_id'],
            'query': query_key(requested), 'relations': relation_key(relation_inputs), 'facts': facts,
        }
        data = json.dumps(payload, ensure_ascii=False, separators=(',', ':')).encode()
        return base64.urlsafe_b64encode(data).decode() + '.' + _mac(b'receipt', data)
    except (HTTPException, OSError):
        # Chart rendering remains available when receipt signing is unavailable.
        return None


def verify(receipt):
    if not receipt:
        return None
    try:
        encoded, signature = receipt.split('.')
        data = base64.b64decode(encoded, altchars=b'-_', validate=True)
        if hmac.compare_digest(signature, _mac(b'receipt', data)):
            return json.loads(data)
    except (ValueError, binascii.Error, HTTPException, OSError):
        pass
    return None
