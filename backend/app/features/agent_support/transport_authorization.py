"""Revalidate private AI job memories at the transport API boundary.

Never call agent_runs.get here: a run may itself reference this transport job.
The bounded stack rejects malformed cyclic job references without recursion leaks.
"""
from contextvars import ContextVar
from fastapi import HTTPException
from ... import accounts,storage,jobs
from ...cluster.context import identity
from .references import merge_references

_STACK=ContextVar('agent_transport_authorization_stack',default=())


def authorize_transport(kind,payload,result,identifier):
    if kind not in {'agent_chat','agent_prompts'}:return
    stack=_STACK.get()
    if identifier in stack or len(stack)>=32:
        raise HTTPException(422,'Cyclic or excessive AI job references cannot be authorized.')
    token=_STACK.set((*stack,identifier))
    try:
        with accounts.connection() as conn:accounts.assert_active(conn)
        payload=payload if isinstance(payload,dict) else {}
        result=result if isinstance(result,dict) else {}
        spec=payload.get('spec') or {}
        reply=result.get('value') or {}
        if not isinstance(spec,dict) or not isinstance(reply,dict):raise HTTPException(422,'Invalid AI job checkpoint.')
        if kind == 'agent_prompts' and spec.get('contract_version') == 2:
            from ...agent import PromptRequest, authorize_prompt_model, require_prompt_rollout
            from .prompt_evidence import authorize_prompt_scope

            who = identity()
            if payload.get('_prompt_actor') != who.subject or payload.get('_prompt_workspace') != who.workspace:
                raise HTTPException(404, '작업이 없습니다.')
            require_prompt_rollout()
            if not reply:
                return
            request = PromptRequest.model_validate(spec)
            items = reply.get('items') or []
            if not isinstance(items, list) or any(
                not isinstance(item, dict) or not isinstance(item.get('target'), dict) for item in items
            ):
                raise HTTPException(422, 'Invalid AI job checkpoint.')
            target = items[0]['target'] if items else None
            if any(item['target'] != target for item in items):
                raise HTTPException(422, 'Invalid AI job checkpoint.')
            authorize_prompt_scope(request, expected_target=target)
            authorize_prompt_model(request)
            return
        specs=[spec];replies=[reply]
        if payload.get('_agent_run') and not payload.get('_history_redacted'):
            # Read the latest durable memories without invoking run.get/authorize,
            # which could recursively read this same transport job.
            from ... import agent_runs
            with agent_runs.connection() as conn:checkpoint=agent_runs.read(conn,payload['_agent_run'])
            specs.append({key:value for key,value in checkpoint['request'].items() if key!='_continuation_checkpoint'})
            replies.append(checkpoint['reply'])
        ledger=merge_references(*(value.get('task_references') for value in [*specs,*replies]))
        storage.authorize_payload({'specs':specs,'replies':replies,'_dataset_pins':payload.get('_dataset_pins',{})})
        board_ids=set()
        job_ids=set()
        for request in specs:
            context=request.get('context') or {}
            if isinstance(context,dict):
                if context.get('board_id'):board_ids.add(context['board_id'])
                if isinstance(context.get('board'),dict) and context['board'].get('id'):board_ids.add(context['board']['id'])
                job_ids.update(context.get('analysis_job_ids') or [])
                if context.get('visible_analysis'):
                    job_ids.add(context['visible_analysis']['job_id'])
        for value in replies:
            for child in value.get('analysis_jobs') or []:
                if isinstance(child,dict) and child.get('id'):job_ids.add(child['id'])
        for ref in ledger['references']:
            if ref['kind']=='dataset':
                storage.authorize_payload({'dataset_id':ref['id'],**({'identifier':ref['version_id']} if ref.get('version_id') else {})})
            elif ref['kind']=='metric':
                from ..metrics.service import get as get_metric
                get_metric(ref['id'],ref.get('revision'))
            elif ref['kind']=='job':job_ids.add(ref['id'])
            elif ref['kind'] in {'board','widget'}:
                board_id=ref['id'] if ref['kind']=='board' else ref.get('board_id')
                if board_id:board_ids.add(board_id)
        for job_id in job_ids:jobs.get(job_id)
        if board_ids:
            from ..dashboards import service
            available={board['id'] for board in service.get_dashboards()}
            if not board_ids<=available:raise HTTPException(404,'Referenced dashboard is no longer accessible.')
    finally:_STACK.reset(token)
