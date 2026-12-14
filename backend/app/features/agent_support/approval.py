"""Pause a durable run and execute exactly the reviewed request without a second model call."""
import json
from uuid import uuid4

from fastapi import HTTPException
from . import app_tools


def question(args, *, apply_changes):
    app_tools.validated_operation(args, apply_changes=apply_changes)
    encoded = json.dumps(args.arguments, ensure_ascii=True, allow_nan=False, sort_keys=True)
    if len(encoded) > 8000:
        raise ValueError('Review this large change in the settings UI.')
    return {'id': 'approval-' + uuid4().hex, 'question': args.operation,
            'options': ['Reject', 'Approve'], 'reason': encoded}


def finish(row):
    from ... import agent_runs
    request = row['request']
    previous = (request.get('_continuation_checkpoint') or {}).get('handoff')
    if previous:
        return previous
    decision = request['_operation_decision']
    if decision != row['reply'].get('question'):
        raise HTTPException(409, 'The pending operation changed.')
    answer = decision['answered']
    reply = {'message': 'Change declined.', 'tools': [], 'progress': [], 'proposals': [],
             'analysis_jobs': [], 'model_id': request.get('model_id'),
             'model': row['reply'].get('model', '')}
    if answer == 'Approve':
        args = app_tools.OperationRequest(operation=decision['question'],
                                          arguments=json.loads(decision['reason']))
        result = app_tools.execute(args, apply_changes=request['apply_changes'] or request['app_changes'])
        reply['tools'].append({'name': 'app_operation', 'summary': 'Completed approved operation'})
        reply['message'] = 'Approved operation completed.'
        if result['changed']:
            reply['service_changes'] = [args.operation]
        job = result.get('result')
        if isinstance(job, dict) and job.get('id') and job.get('kind') and job.get('status') in {
            'queued', 'running', 'succeeded', 'failed', 'cancelled'
        }:
            reply['service_jobs'] = [{k: job[k] for k in ('id', 'kind', 'status')}]
            reply['message'] = 'Approved job submitted. Check job status for completion.'
    agent_runs.checkpoint_continuation({'phase': row['phase'], 'handoff': reply})
    return reply
