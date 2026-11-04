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
