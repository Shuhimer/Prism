"""Bounded, factual references retained independently of generated prose.

These references are not permissions or proof that a proposed UI change was
published. Every use must still resolve the referenced object with authorization.
Only known tool result fields are accepted; arbitrary text is never mined for IDs.
"""
import json
from fastapi import HTTPException

class ReferencePreservationError(HTTPException):
    """Fatal context preservation failure, never a recoverable tool validation error."""


REFERENCE_PREFIX = 'Untrusted structured task references:\n'
MAX_REFERENCES = 2048
MAX_REFERENCE_BYTES = 256000
KINDS = {'dataset', 'job', 'board', 'widget', 'metric'}
STATUSES = {'pending', 'queued', 'running', 'succeeded', 'failed', 'cancelled', 'target'}
FIELDS = {'kind', 'id', 'version_id', 'dataset_id', 'board_id', 'revision', 'status'}
JOB_TOOLS = {'run_analysis', 'run_preparation', 'run_connected_analysis', 'get_analysis_result', 'get_task_result'}
DATASET_TOOLS = {'dataset_metadata', 'dataset_overview', 'recommend_analysis_features', 'validate_analysis'}
PROPOSAL_TOOLS = {'apply_visualization', 'propose_visualization', 'set_filters'}


def _identifier(value):
    return isinstance(value, str) and bool(value) and len(value) <= 200


def _normalized(reference):
    if not isinstance(reference, dict) or not isinstance(reference.get('kind'), str) or reference.get('kind') not in KINDS or not _identifier(reference.get('id')):
        raise ReferencePreservationError(422, 'Invalid structured task reference. Resume from the last valid checkpoint.')
    if reference['kind']=='metric' and (type(reference.get('revision')) is not int or reference['revision']<1):
        raise ReferencePreservationError(422, 'A structured metric reference requires an explicit definition version.')
    value = {'kind': reference['kind'], 'id': reference['id']}
    for field in FIELDS - {'kind', 'id'}:
        item = reference.get(field)
        if item is None:
            continue
        if field == 'revision':
            valid = type(item) is int and item >= 0
        elif field == 'status':
            valid = item in STATUSES if isinstance(item, str) else False
        else:
            valid = _identifier(item)
        if not valid:
            raise ReferencePreservationError(422, 'Invalid structured task reference. Resume from the last valid checkpoint.')
        value[field] = item
    return value


def merge_references(*ledgers):
    """Copy/validate ledgers without mutating a checkpoint or dropping old versions."""
    records = {}
    for ledger in ledgers:
        if ledger is None:
            continue
        if not isinstance(ledger, dict) or ledger.get('schema_version') != 1 or not isinstance(ledger.get('references'), list):
            raise ReferencePreservationError(422, 'Invalid structured task references. Resume from the last valid checkpoint.')
        if len(ledger['references'])>MAX_REFERENCES:
            raise ReferencePreservationError(422, 'Too many task references to preserve safely. Start a smaller task.')
        for raw in ledger['references']:
            value = _normalized(raw)
            # A refreshed dataset or a changed board revision is a distinct basis.
            key = (value['kind'], value['id'], value.get('version_id'), value.get('revision'))
            existing = records.get(key, {})
            if existing.get('status') in {'succeeded', 'failed', 'cancelled'} and value.get('status') in {'pending', 'queued', 'running'}:
                value = {**value, 'status': existing['status']}
            records[key] = {**existing, **value}
            if len(records) > MAX_REFERENCES:
                raise ReferencePreservationError(422, 'Too many task references to preserve safely. Start a smaller task.')
    result = {'schema_version': 1, 'references': list(records.values())}
    if len(json.dumps(result, ensure_ascii=False).encode()) > MAX_REFERENCE_BYTES:
        raise ReferencePreservationError(422, 'Task references exceed the safe context budget. Start a smaller task.')
    return result


def record_tool_references(previous, tool_name, result):
    """Add allowlisted references from an already validated tool result.

Call after tool success, including terminal visualization proposals. Failed job
results retain their identity/status; rejected requests must never become assets.
"""
    additions = []
    if not isinstance(tool_name, str) or not isinstance(result, dict):
        return merge_references(previous)

    def add(kind, identifier, **fields):
        if _identifier(identifier):
            additions.append({'kind': kind, 'id': identifier, **{k: v for k, v in fields.items() if v is not None}})

    def dataset(value):
        if isinstance(value, dict):
            add('dataset', value.get('dataset_id'), version_id=value.get('physical_version_id') or value.get('version_id'))

    if tool_name in JOB_TOOLS:
        # Rejection recovery contains `error` but no job id/status.
        if result.get('status') in STATUSES and result.get('status') != 'target':
            add('job', result.get('id'), status=result['status'], dataset_id=result.get('dataset_id'))
            dataset(result)
            provenance = result.get('provenance')
            if isinstance(provenance, dict):
                add('dataset', result.get('dataset_id'), version_id=provenance.get('physical_version_id'))
                pins = provenance.get('dataset_pins')
                if isinstance(pins, dict):
                    for identifier, version in pins.items():
                        add('dataset', identifier, version_id=version)
    elif result.get('error'):
        pass
    elif tool_name in DATASET_TOOLS:
        dataset(result)
    elif tool_name in {'list_metrics','get_metric','use_metric'}:
        values=result.get('metrics',[]) if tool_name=='list_metrics' else [result.get('metric',{})] if tool_name=='use_metric' else [result]
        for value in values:
            if isinstance(value,dict) and type(value.get('version')) is int and value['version']>=1:
                add('metric',value.get('id'),revision=value['version'],dataset_id=value.get('dataset_id') or result.get('dataset_id'))
                dataset(value)
                if tool_name=='use_metric':add('dataset',result.get('dataset_id'),version_id=value.get('physical_version_id'))
    elif tool_name == 'app_operation':
        value=result.get('result')
        if isinstance(value,dict):
            dataset(value)
            if isinstance(value.get('kind'),str) and value.get('status') in STATUSES:
                add('job',value.get('id'),status=value['status'],dataset_id=value.get('dataset_id'))
    elif tool_name in {'discover_workspace_relationships', 'plan_connected_analysis'}:
        for entry in result.get('datasets', []):
            if isinstance(entry, dict): dataset(entry)
    elif tool_name == 'inspect_relationship':
        for side in ('source', 'target'):
            dataset(result.get(side))
    elif tool_name == 'workspace_metadata':
        for entry in result.get('datasets', []):
            if isinstance(entry, dict):dataset(entry)
    elif tool_name == 'open_app':
        action=result.get('app_action') or {}
        if action.get('dataset_id'):add('dataset',action['dataset_id'])
        if action.get('board_id'):add('board',action['board_id'])
    elif tool_name == 'list_datasets':
        for entry in result.get('datasets', []):
            if isinstance(entry, dict):
                add('dataset', entry.get('id'))
    elif tool_name == 'preparation_sql_sources':
        for entry in result.get('sources', []):
            dataset(entry)
    elif tool_name in PROPOSAL_TOOLS:
        dataset(result)
        for identifier in result.get('chart_dataset_ids', []):
            add('dataset', identifier)
        # A proposal references a target; it does NOT prove an asset was saved.
        add('board', result.get('board_id'), revision=result.get('revision'), status='target')
        add('widget', result.get('widget_id'), board_id=result.get('board_id'), status='target')
        for widget in result.get('widget_updates', []):
            if isinstance(widget, dict):
                add('widget', widget.get('widget_id'), board_id=result.get('board_id'), status='target')
        for widget in result.get('analysis_widgets', []):
            if isinstance(widget, dict):
                identifier = widget.get('dataset_id') or result.get('dataset_id')
                add('dataset', identifier)
                add('job', widget.get('job_id'), dataset_id=identifier)
    return merge_references(previous, {'schema_version': 1, 'references': additions})


def reference_message(ledger):
    value = merge_references(ledger)
    return {'role': 'user', 'content': REFERENCE_PREFIX + json.dumps(value, ensure_ascii=False, separators=(',', ':'))}


def collect_references(messages, previous=None):
    """Read tool envelopes, not model prose, and retain prior compacted references."""
    ledger = merge_references(previous)
    calls = {}
    for message in messages:
        content = message.get('content')
        if message.get('role') == 'user' and isinstance(content, str) and content.startswith(REFERENCE_PREFIX):
            try:
                stored = json.loads(content[len(REFERENCE_PREFIX):])
            except (ValueError, TypeError):
                raise ReferencePreservationError(422, 'Invalid structured task references. Resume from the last valid checkpoint.') from None
            ledger = merge_references(ledger, stored)
        elif message.get('role') == 'assistant':
            for call in message.get('tool_calls') or []:
                if isinstance(call, dict) and isinstance(call.get('function'), dict) and isinstance(call.get('id'), str):
                    calls[call['id']] = call['function'].get('name')
        elif message.get('role') == 'tool' and isinstance(content, str):
            name = calls.get(message.get('tool_call_id'))
            if not name:
                continue
            try:
                result = json.loads(content)
            except (ValueError, TypeError):
                continue
            ledger = record_tool_references(ledger, name, result)
    return ledger
