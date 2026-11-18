"""Opt-in renewable preparation outputs over managed-source publication fences."""
import copy
from uuid import uuid4
from fastapi import HTTPException
from pydantic import BaseModel,Field
from ... import storage,accounts,managed_sources as managed,preparation
from ...cluster.context import identity


class Create(BaseModel):
    dataset_id:str=Field(min_length=1,max_length=200)
    refresh_interval_seconds:int=Field(default=60,ge=60,le=86400*30)


def parents(state):
    result={state['preparation_source']}
    result.update(n['dataset_id'] for n in state['recipe'].get('graph',[]) if n.get('mode')=='source')
    return sorted(result)


def authorize(state,manage=False,*,dataset_reader=None,conn=None):
    member=managed.refresh_member(conn)
    if manage and identity().subject!=state['owner'] and member['role']!='admin':raise HTTPException(403,'Only the owner or administrator can manage this preparation source.')
    reader=dataset_reader or storage.get
    for identifier in parents(state):reader(identifier)
    return {'kind':'preparation','resource_id':identity().workspace+':preparation:'+state['id']}


def input_versions(state):
    result={}
    for identifier in parents(state):
        _,parent=managed.resolve(identifier)
        if parent and parent.get('active_job'):raise HTTPException(409,'A preparation input is still rebuilding. Retry after it publishes.')
        storage.get(identifier);result[identifier]=storage.resolve_identifier(identifier)
    return result


def create(spec):
    accounts.ensure_member();profile=storage.get(spec.dataset_id)
    physical=storage.resolve_identifier(spec.dataset_id);definition=storage.definition(physical)
    info=definition.get('preparation')
    if not info or not info.get('recipe'):raise HTTPException(422,'Select a saved preparation output with a reusable recipe.')
    state={'id':uuid4().hex,'owner':identity().subject,'name':profile['name']+' · renewable','source_kind':'preparation',
           'connection':'','table':'','timezone':'UTC','timeout_seconds':60,'preparation_source':info['source_id'],
           'recipe':info['recipe'],'refresh_interval_seconds':spec.refresh_interval_seconds,'current_version_id':physical,'initial_snapshot_id':physical,
           'status':'succeeded','source_as_of':None,'freshness':'unknown','last_success_at':profile['created_at'],
           'next_due_at':managed.now(),'last_error':None,'generation':0,'active_job':None,'history':[],
           'versions':[{'version_id':physical,'rows':profile['rows'],'columns':[{'name':c['name'],'dtype':c['dtype']} for c in profile['columns']],
                        'schema_signature':managed.schema_signature(physical),'created_at':profile['created_at']}],
           'created_at':managed.now(),'last_input_versions':{d['dataset_id']:d['version_id'] for d in definition.get('pinned_dependencies',[])}}
    authorize(state,True)
    # Original immutable output stays registered and readable; this is a new
    # logical identity, never a silent replacement of the user's snapshot.
    with managed.connection() as conn:
        managed.execute(conn,'INSERT INTO prism_managed_sources VALUES (?,?,?)',(identity().workspace,state['id'],managed.pack(state)))
        managed.audit(conn,state,'renewable_preparation_created')
    return managed.summary(state, authorized=True)


def run(state,payload):
    pins=payload['input_versions']
    if pins==state.get('last_input_versions'):
        value=storage.get(state['current_version_id'])
        return {**value,'id':state['current_version_id'],'no_change':True,'input_versions':pins}
    recipe=copy.deepcopy(state['recipe']);root=state['preparation_source']
    recipe['expected_version']=pins[root]
    for node in recipe.get('graph',[]):
        if node.get('mode')=='source':node['source_version']=pins[node['dataset_id']]
    with storage.pin_scope(pins):result=preparation.run(root,recipe)
    return {**result,'input_versions':pins}
