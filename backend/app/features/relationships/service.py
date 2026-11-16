"""Metadata-only recommendations; saved relations never rewrite source datasets."""
import json
import re
from collections import defaultdict
from fastapi import HTTPException
from ... import accounts, storage, engine
from ...cluster.context import identity
from .schemas import Graph

SCHEMA = '''CREATE TABLE IF NOT EXISTS prism_relationship_models (
 workspace TEXT PRIMARY KEY, revision INTEGER NOT NULL, content TEXT NOT NULL,
 updated_at TEXT NOT NULL, updated_by TEXT NOT NULL);'''
def migrate(conn): conn.execute(SCHEMA)

def read():
    with accounts.connection() as conn:
        row=accounts.execute(conn,'SELECT revision,content FROM prism_relationship_models WHERE workspace=?',(identity().workspace,)).fetchone()
    return Graph(**{**json.loads(row['content']), 'revision':row['revision']}) if row else Graph()

def family(dtype):
    value=dtype.upper()
    if re.search(r'\[\s*\d*\s*\]',value) or re.match(r'^(LIST|ARRAY|STRUCT|MAP|UNION)\b',value):return value
    if engine.numeric(value): return 'number'
    if engine.temporal(value): return 'time'
    if value in {'VARCHAR','STRING','TEXT'}: return 'text'
    if value in {'BOOLEAN','BOOL'}: return 'boolean'
    return value

def validate_keys(edge, profiles):
    left={c['name']:c for c in profiles[edge.source]['columns']}
    right={c['name']:c for c in profiles[edge.target]['columns']}
    if len({k.source for k in edge.keys})!=len(edge.keys) or len({k.target for k in edge.keys})!=len(edge.keys):
        raise HTTPException(422,'Relationship keys must not repeat a column.')
    for key in edge.keys:
        if key.source not in left or key.target not in right: raise HTTPException(422,'A relationship column is unavailable. Check the dataset schema.')
        a,b=left[key.source]['dtype'],right[key.target]['dtype']
        # Avoid lossy coercions (e.g. BIGINT to float, date to timestamp).
        if a.upper()!=b.upper(): raise HTTPException(422,'Relationship keys must use the same data type. Prepare matching types first.')
        if family(a) not in {'number','time','text','boolean'}: raise HTTPException(422,'Use scalar relationship keys.')

def validate(graph):
    if len({e.id for e in graph.relationships})!=len(graph.relationships): raise HTTPException(422,'Relationship IDs must be unique.')
    identifiers={v for e in graph.relationships for v in [e.source,e.target]} | set(graph.positions)
    if len(identifiers)>100: raise HTTPException(422,'A relationship model supports up to 100 datasets.')
    profiles={identifier:storage.get(identifier) for identifier in identifiers}
    parent={}
    def root(v):
        while v in parent: v=parent[v]
        return v
    for edge in graph.relationships:
        a,b=root(edge.source),root(edge.target)
        if a==b: raise HTTPException(422,'This link creates multiple paths or a cycle. Keep one unambiguous path between datasets.')
        parent[a]=b
        validate_keys(edge,profiles)
    links=defaultdict(set)
    for edge in graph.relationships:
        links[edge.source].add(edge.target);links[edge.target].add(edge.source)
    for start in links:
        queue=[(start,0)];seen={start}
        for current,depth in queue:
            if depth>12: raise HTTPException(422,'Relationship paths support at most 12 links.')
            for nxt in links[current]:
                if nxt not in seen: seen.add(nxt);queue.append((nxt,depth+1))
    return graph

def save(graph):
    validate(graph)
    with accounts.connection(write=True,resource='relationships') as conn:
        accounts.assert_active(conn)
        row=accounts.execute(conn,'SELECT revision FROM prism_relationship_models WHERE workspace=?',(identity().workspace,)).fetchone()
        if (row['revision'] if row else 0)!=graph.revision: raise HTTPException(409,'Relationships changed. Reload before saving.')
        value=graph.model_dump(exclude={'revision'})
        accounts.execute(conn,'''INSERT INTO prism_relationship_models VALUES (?,?,?,?,?) ON CONFLICT(workspace)
          DO UPDATE SET revision=excluded.revision,content=excluded.content,updated_at=excluded.updated_at,updated_by=excluded.updated_by''',
          (identity().workspace,graph.revision+1,json.dumps(value),accounts.now(),identity().subject))
    return graph.model_copy(update={'revision':graph.revision+1})

def adjacency(graph):
    result=defaultdict(list)
    for edge in graph.relationships:
        if edge.direction in {'forward','both'}: result[edge.source].append((edge.target,[(k.source,k.target) for k in edge.keys]))
        if edge.direction in {'reverse','both'}: result[edge.target].append((edge.source,[(k.target,k.source) for k in edge.keys]))
    return result

def path(graph,source,target):
    if source==target: return []
    links=adjacency(graph);queue=[(source,[])];visited={source}
    for current,steps in queue:
        for nxt,keys in links[current]:
            if nxt in visited: continue
            route=[*steps,(current,nxt,keys)]
            if nxt==target: return route
            visited.add(nxt);queue.append((nxt,route))
    return None

def routes(graph):
    ids={v for e in graph.relationships for v in [e.source,e.target]}
    return [{'source':a,'target':b} for a in sorted(ids) for b in sorted(ids) if a!=b and path(graph,a,b) is not None]

@storage.metadata_entry
@storage.pinned_entry
def recommend(ids):
    if len(set(ids))!=len(ids): raise HTTPException(422,'Choose distinct datasets.')
    from .recommendations import infer
    return infer({v:storage.metadata_profile(v) for v in ids},read())[0]
