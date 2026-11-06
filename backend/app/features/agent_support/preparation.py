"""Non-destructive, authorized preparation jobs for report workflows."""
import hashlib
import json
from pydantic import BaseModel, ConfigDict, Field
from ... import preparation, storage, jobs
from ...cluster.context import enabled


class PreparationTool(BaseModel):
    model_config=ConfigDict(extra='forbid')
    dataset_id:str=Field(min_length=1,max_length=200)
    recipe:preparation.Recipe


def submit(args):
    spec=args.recipe
    preparation.validate_source(args.dataset_id,spec)
    preparation.validate_graph_sources(spec)
    if spec.mode=='python' or any(n.mode=='python' for n in preparation.execution_nodes(spec)):
        raise ValueError('Automatic report preparation supports GUI operations only; Python requires the preparation workflow')
    payload={'identifier':args.dataset_id,'spec':spec.model_dump()}
    from ... import agent_runs
    stable_key=agent_runs.tool_key('prepare',payload)
    if stable_key:job=agent_runs.submit_once('prepare',payload,stable_key,preparation.run,(args.dataset_id,spec.model_dump(),False))
    elif enabled():
        from ...cluster import repository
        from ...cluster.context import attempt
        parent=attempt()
        digest=hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
        job=repository.submit('prepare',payload,f'agent-prepare:{parent.job_id}:{digest}' if parent else None)
    else:job=jobs.submit('prepare',preparation.run,args.dataset_id,spec.model_dump(),False)
    return {k:job[k] for k in ('id','kind','status')}|{'dataset_id':args.dataset_id,'method':'preparation'}


def result(identifier):
    job=jobs.get(identifier)
    if job['kind']!='prepare':raise ValueError('Preparation job required')
    value={'id':identifier,'kind':'prepare','status':job['status']}
    if job['status']=='succeeded':
        dataset_id=job.get('result',{}).get('dataset_id')
        profile=storage.get(dataset_id)
        value.update(dataset_id=dataset_id,name=profile['name'],rows=profile['rows'])
    elif job['status'] in {'failed','cancelled'}:
        value['error']='Preparation failed or was cancelled. Inspect the job in the UI; do not use an invented output.'
    return value
