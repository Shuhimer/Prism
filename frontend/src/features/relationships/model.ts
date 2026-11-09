import type {CrossFilter} from '../../types';
export type Relationship={id:string;source:string;target:string;keys:{source:string;target:string}[];direction:'forward'|'reverse'|'both';cardinality:'one_to_many'|'many_to_one'|'one_to_one'|'many_to_many'};
export type RelationshipGraph={revision:number;relationships:Relationship[];positions:Record<string,{x:number;y:number}>};
export type RelatedFilter={dataset_id:string;filters:CrossFilter[]};
export type RelationshipRoute={source:string;target:string};
export function relationshipRoutes(graph:RelationshipGraph):RelationshipRoute[]{
 const adjacency=new Map<string,Set<string>>();
 for(const edge of graph.relationships){for(const [a,b] of [...(edge.direction!=='reverse'?[[edge.source,edge.target]]:[]),...(edge.direction!=='forward'?[[edge.target,edge.source]]:[])]){if(!adjacency.has(a))adjacency.set(a,new Set());adjacency.get(a)!.add(b);}}
 const routes:RelationshipRoute[]=[];
 for(const source of adjacency.keys()){const visited=new Set([source]),queue=[source];for(const node of queue){for(const target of adjacency.get(node)||[]){if(!visited.has(target)){visited.add(target);queue.push(target);routes.push({source,target});}}}}
 return routes;
}

type Profile={columns:{name:string;dtype:string}[]};
export function scalarKeyType(dtype:string){
 const type=dtype.trim().toUpperCase();
 if(/\[\s*\d*\s*\]/.test(type)||/^(?:LIST|ARRAY|STRUCT|MAP|UNION)\b/.test(type))return false;
 return /^(?:U?INT(?:8|16|32|64|128)?|REAL|NUMBER|NUMERIC)(?:$|\(|\[)/.test(type)||/^(?:TINYINT|SMALLINT|INTEGER|BIGINT|HUGEINT|UTINYINT|USMALLINT|UINTEGER|UBIGINT|UHUGEINT|FLOAT|DOUBLE|DECIMAL|TIMESTAMP)/.test(type)||['DATE','VARCHAR','STRING','TEXT','BOOLEAN','BOOL'].includes(type);
}
/** Mirror the structural server contract without reading or coercing source values. */
export function relationshipProblem(graph:RelationshipGraph,draft:Relationship,profiles:Record<string,Profile>):string{
 if(draft.source===draft.target)return 'Choose different datasets.';
 const source=profiles[draft.source],target=profiles[draft.target];
 if(!source||!target)return 'Choose available datasets.';
 if(!draft.keys.length||draft.keys.length>8)return 'Choose between 1 and 8 key pairs.';
 if(draft.keys.some(key=>!key.source||!key.target))return 'Choose both columns for every key.';
 if(new Set(draft.keys.map(key=>key.source)).size!==draft.keys.length||new Set(draft.keys.map(key=>key.target)).size!==draft.keys.length)return 'Relationship keys must not repeat a column.';
 for(const key of draft.keys){
  const a=source.columns.find(c=>c.name===key.source),b=target.columns.find(c=>c.name===key.target);
  if(!a||!b)return 'A relationship column is unavailable. Check the dataset schema.';
  if(a.dtype.toUpperCase()!==b.dtype.toUpperCase())return 'Keys must have matching data types.';
  if(!scalarKeyType(a.dtype))return 'Use scalar relationship keys.';
 }
 const others=graph.relationships.filter(edge=>edge.id!==draft.id);
 if(others.length>=100)return 'A relationship model supports up to 100 relationships.';
 const adjacency=new Map<string,Set<string>>();
 for(const edge of [...others,draft]){
  const visited=new Set([edge.source]),queue=[edge.source];
  for(const node of queue)for(const next of adjacency.get(node)||[])if(!visited.has(next)){visited.add(next);queue.push(next);}
  if(visited.has(edge.target))return 'This link creates multiple paths or a cycle.';
  for(const [a,b] of [[edge.source,edge.target],[edge.target,edge.source]]){if(!adjacency.has(a))adjacency.set(a,new Set());adjacency.get(a)!.add(b);}
 }
 if(new Set([...Object.keys(graph.positions),...adjacency.keys()]).size>100)return 'A relationship model supports up to 100 datasets.';
 for(const start of adjacency.keys()){
  const visited=new Set([start]),queue:[string,number][]=[[start,0]];
  for(const [node,depth] of queue){if(depth>12)return 'Relationship paths support at most 12 links.';for(const next of adjacency.get(node)||[])if(!visited.has(next)){visited.add(next);queue.push([next,depth+1]);}}
 }
 return '';
}
export function relationshipPosition(position:{x:number;y:number}){
 const clamp=(value:number)=>Number.isFinite(value)?Math.min(100000,Math.max(-100000,value)):0;
 return {x:clamp(position.x),y:clamp(position.y)};
}

/** Conservative weak components include every possible intermediate filter source. */
export function relationshipVersionKeys(routes:readonly RelationshipRoute[],versions:Record<string,string>) {
 const neighbors=new Map<string,Set<string>>();
 for(const {source,target} of routes){if(!neighbors.has(source))neighbors.set(source,new Set());if(!neighbors.has(target))neighbors.set(target,new Set());neighbors.get(source)!.add(target);neighbors.get(target)!.add(source);}
 const keys=new Map<string,string>(),seen=new Set<string>();
 for(const start of neighbors.keys()){
  if(seen.has(start))continue;
  const members=[start];seen.add(start);
  for(const id of members)for(const next of neighbors.get(id)||[])if(!seen.has(next)){seen.add(next);members.push(next);}
  members.sort();const key=JSON.stringify(members.map(id=>[id,versions[id]??id]));
  for(const id of members)keys.set(id,key);
 }
 return keys;
}
