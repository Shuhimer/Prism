import type {CrossFilter} from '../../types';
import type {RelatedFilter} from '../relationships/model';

export type InsightScope = {
  columns:string[];
  prompt:string;
  filters:CrossFilter[];
  related_filters?:RelatedFilter[];
  relationship_revision?:number|null;
  redacted?:false;
};

function canonicalFilters(filters:CrossFilter[]) {
  // Compare effective predicates, ignoring default fields supplied by the API.
  return filters.map(filter=>{
    if(filter.operator==='in'){
      const values=[...new Set((filter.values??[]).map(value=>JSON.stringify(value)))].sort();
      return JSON.stringify([filter.column,'in',values]);
    }
    return JSON.stringify([filter.column,'range',filter.lower??null,filter.upper??null,filter.upper_inclusive??true]);
  }).sort();
}

function comparableScope(scope:InsightScope){
  const related=(scope.related_filters??[]).map(item=>
    JSON.stringify([item.dataset_id,canonicalFilters(item.filters)])
  ).sort();
  return JSON.stringify([scope.columns,scope.prompt,canonicalFilters(scope.filters),related,
    related.length?scope.relationship_revision??null:null]);
}

export function sameInsightScope(saved:InsightScope, columns:string[], prompt:string,
  filters:CrossFilter[], relatedFilters:RelatedFilter[], revision?:number){
  return comparableScope(saved)===comparableScope({
    columns,prompt,filters,related_filters:relatedFilters,relationship_revision:revision
  });
}
