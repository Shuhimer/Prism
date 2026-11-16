import type {Relationship,RelationshipGraph} from './model';
import type {RelationshipCandidate} from './RelationshipSuggestions';
export type WorkspaceDiscovery={revision:number;total:number;connected_datasets:number;isolated_datasets:number;component_count:number;relationship_count:number;unavailable_count:number;issues:{relationship_id:string;message:string}[];recommendations:RelationshipCandidate[];recommendation_count:number;recommendations_truncated:boolean;datasets:{dataset_id:string;name:string;rows:number;column_count:number;connections:number;component:number;in_model:boolean}[];offset:number;next_offset:number|null};
export type ConnectionPlan={dataset_id:string;revision:number;recipe:Record<string,unknown>;base_rows:number;steps:{source:string;target:string;left_keys:string[];right_keys:string[]}[];datasets:{dataset_id:string;version_id:string;name:string}[];column_map:{dataset_id:string;column:string;output:string}[];warnings:string[]};
export type KeyEvidenceSide={dataset_id:string;total_rows:number;examined_rows:number;null_key_rows:number;distinct_keys:number;duplicate_key_rows:number;matched_rows:number;unmatched_rows:number;match_fraction:number|null};
export type KeyEvidence={source:KeyEvidenceSide;target:KeyEvidenceSide;scope:'full'|'first_rows';max_rows:number;cardinality:Relationship['cardinality']|null;warning:string};
/** Join paths are undirected; dashboard filter direction is a separate contract. */
export function connectedDatasets(graph:RelationshipGraph,base:string):Set<string>{
 const links=new Map<string,Set<string>>();
 for(const edge of graph.relationships)for(const [a,b] of [[edge.source,edge.target],[edge.target,edge.source]]){if(!links.has(a))links.set(a,new Set());links.get(a)!.add(b);}
 const seen=new Set([base]),queue=[base];for(const id of queue)for(const next of links.get(id)||[])if(!seen.has(next)){seen.add(next);queue.push(next);}seen.delete(base);return seen;
}
