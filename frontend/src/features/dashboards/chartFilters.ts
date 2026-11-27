import type {ChartConfig,CrossFilter} from '../../types';
import type {RelatedFilter} from '../relationships/model';

export function interactiveChartFilters(filters:CrossFilter[],related:RelatedFilter[],revision?:number){
  return {cross_filters:filters,related_filters:related,relationship_revision:related.length?revision:undefined};
}

/** Shared boards keep their saved filters on the server and accept only interactive selections. */
export function dashboardChartQuery(config:ChartConfig,interactive:ReturnType<typeof interactiveChartFilters>){
  const savedRelated=config.related_filters||[];
  const cross_filters=[...(config.cross_filters||[]),...interactive.cross_filters];
  const related_filters=[...savedRelated,...interactive.related_filters];
  const relationship_revision=savedRelated.length?config.relationship_revision:interactive.relationship_revision;
  const query={...config,cross_filters,related_filters,relationship_revision};
  let issue:string|undefined;
  if(cross_filters.length>100)issue='연동 필터는 저장된 조건을 포함해 100개 이하여야 합니다.';
  else if(related_filters.length>20)issue='Relationship filters including saved conditions must not exceed 20.';
  else if(savedRelated.length&&interactive.related_filters.length&&interactive.relationship_revision!==relationship_revision)
    issue='Relationships changed. Reload the dashboard.';
  return {query,issue};
}
