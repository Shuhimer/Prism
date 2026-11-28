import type {Widget,CrossFilter,ChartSelection} from '../../types';
import type {RelatedFilter,RelationshipRoute} from '../relationships/model';

type Source={widgetId:string;datasetId:string;selection:ChartSelection};
export type TargetReason='selection'|'fixed'|'saved'|'manual'|'unrelated'|'direct'|'related'|'mixed';
type Target={widget:Widget;reason:TargetReason;direct:CrossFilter[];related:RelatedFilter[];sources:Set<string>};

export function indexFilterRoutes(routes:RelationshipRoute[]){
  const targets=new Map<string,Set<string>>();
  for(const {source,target} of routes){
    if(!targets.has(source))targets.set(source,new Set());
    targets.get(source)!.add(target);
  }
  return targets;
}

export function dashboardFilterTargets(widgets:Widget[],active:Source[],routes:Map<string,Set<string>>){
  const targets=new Map<string,Target>();
  for(const widget of widgets){
    if(widget.placed===false||['text','markdown','image','background'].includes(widget.kind||''))continue;
    const direct:CrossFilter[]=[], groups=new Map<string,CrossFilter[]>(),sources=new Set<string>();
    const saved=widget.kind==='analysis';
    const fixed=!saved && widget.kind!=='agent' && widget.receiveLinkedFilters===false;
    if(!fixed&&!saved)for(const item of active){
      if(item.widgetId===widget.id)continue;
      if(item.datasetId===widget.datasetId)direct.push(...item.selection.conditions);
      else if(routes.get(item.datasetId)?.has(widget.datasetId)){
        if(!groups.has(item.datasetId))groups.set(item.datasetId,[]);
        groups.get(item.datasetId)!.push(...item.selection.conditions);
      }else continue;
      sources.add(item.widgetId);
    }
    const related=Array.from(groups,([dataset_id,filters])=>({dataset_id,filters}));
    let reason:TargetReason='unrelated';
    if(saved)reason='saved';
    else if(fixed)reason='fixed';
    else if(sources.size)reason=widget.kind==='agent'?'manual':related.length&&direct.length?'mixed':related.length?'related':'direct';
    else if(active.some(item=>item.widgetId===widget.id))reason='selection';
    targets.set(widget.id,{widget,reason,direct,related,sources});
  }
  return targets;
}
