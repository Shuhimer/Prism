"""Semijoins keep target multiplicity and execute on the server, without key lists."""
from contextlib import contextmanager
from contextvars import ContextVar
from fastapi import HTTPException
from ... import storage, engine
from . import service
_context=ContextVar('relationship_query',default=None)

def plan(target, filters, revision):
    graph=service.read()
    if revision is None or graph.revision!=revision: raise HTTPException(409,'Relationships changed. Reload the dashboard.')
    from ...query_models import RelatedFilter
    combined={}
    for selection in filters: combined.setdefault(selection.dataset_id,[]).extend(selection.filters)
    if any(len(values)>100 for values in combined.values()): raise HTTPException(422,'At most 100 conditions per source dataset are supported.')
    filters=[RelatedFilter(dataset_id=identifier,filters=values) for identifier,values in combined.items()]
    plans=[];profiles={}
    for selection in filters:
        route=service.path(graph,selection.dataset_id,target)
        if route is None: raise HTTPException(422,'No relationship path allows this filter direction.')
        if len(route)>12: raise HTTPException(422,'Relationship paths support at most 12 links.')
        for identifier in {target,selection.dataset_id,*[step[1] for step in route]}:
            if identifier not in profiles: profiles[identifier]=storage.metadata_profile(identifier)
        # Revalidate every schema at execution, including refreshed online sources.
        for left,right,keys in route:
            from .schemas import Relationship,Key
            service.validate_keys(Relationship(id='query',source=left,target=right,keys=[Key(source=a,target=b) for a,b in keys]),profiles)
        columns={c['name']:c['dtype'] for c in profiles[selection.dataset_id]['columns']}
        engine.where(selection.filters,columns)
        plans.append((selection,route,columns))
    return plans,profiles

@contextmanager
def scope(target,filters,revision):
    prepared=plan(target,filters,revision) if filters else None
    token=_context.set((target,*prepared) if prepared else None)
    try: yield prepared[1] if prepared else {}
    finally: _context.reset(token)

def tree(context):
    # Merge shared path segments before joining the root, so conditions meeting
    # at an intermediate dataset must match the same intermediate row.
    children={};conditions={}
    for selection,route,_ in context[1]:
        conditions.setdefault(selection.dataset_id,[]).extend(selection.filters)
        for source,target,keys in route: children.setdefault(target,{})[source]=keys
    return children,conditions


def sql(identifier,base):
    context=_context.get()
    if not context or context[0]!=identifier:return base
    children,conditions=tree(context)
    token=_context.set(None)
    try:
        def build(node):
            result=base if node==identifier else engine.source(node)
            if node in conditions:
                columns={c['name']:c['dtype'] for c in context[2][node]['columns']}
                result=f'SELECT * FROM ({result}) WHERE {engine.where(conditions[node],columns)}'
            for child,keys in sorted(children.get(node,{}).items()):
                filtered=build(child)
                join=' AND '.join(f't.{engine.ident(b)}=s.{engine.ident(a)}' for a,b in keys)
                result=f'SELECT t.* FROM ({result}) t SEMI JOIN ({filtered}) s ON {join}'
            return result
        return build(identifier)
    finally: _context.reset(token)


def polars(identifier,base):
    from ... import polars_engine as p
    context=_context.get()
    if not context or context[0]!=identifier:return base
    children,conditions=tree(context)
    token=_context.set(None)
    try:
        def build(node):
            result=base if node==identifier else p.source(node)
            if node in conditions:
                columns={c['name']:c['dtype'] for c in context[2][node]['columns']}
                result=p.apply_filters(result,conditions[node],columns)
            for child,keys in sorted(children.get(node,{}).items()):
                left=[a for a,_ in keys];right=[b for _,b in keys]
                # Read only keys from the already filtered child plan.
                result=result.join(build(child).select(left),left_on=right,right_on=left,how='semi',nulls_equal=False)
            return result
        return build(identifier)
    finally: _context.reset(token)


def prepare_payload(kind,payload):
    if kind not in {'chart','query','agent_insight'} or not payload.get('spec',{}).get('related_filters'):return payload
    from ...query_models import RelatedFilter
    plans,profiles=plan(payload['identifier'],[RelatedFilter(**v) for v in payload['spec']['related_filters']],payload['spec'].get('relationship_revision'))
    return {**payload,'_relationship_inputs':[{'dataset_id':v} for v in profiles]}


def spill_reason():
    context=_context.get()
    if not context: return None
    from ... import polars_engine as p
    sources={left for _,route,_ in context[1] for left,_,_ in route}
    for source in sources:
        if context[2][source]['rows']>1_000_000: return 'Large relationship build-side uses bounded disk spill'
        reason=p.unsafe_reason(source)
        if reason:return reason
    return None
