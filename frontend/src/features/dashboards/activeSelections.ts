import type {ChartSelection, Widget} from '../../types';
import {chartQueryKey} from '../charts/builderContract';

export type ActiveSelection = {widgetId:string;datasetId:string;signature:string;selection:ChartSelection;paused?:boolean};

/** Validate each source against the same board snapshot before displaying or editing filters. */
export function validDashboardSelections(widgets:Widget[],selections:ActiveSelection[]):ActiveSelection[]{
  if(!selections.length)return [];
  const sources=new Map(widgets.map(widget=>[widget.id,widget]));
  return selections.filter(item=>{
    if(item.signature==='agent')return true;
    const source=sources.get(item.widgetId);
    return !!source&&source.placed!==false&&source.datasetId===item.datasetId&&chartQueryKey(source.config)===item.signature;
  });
}
