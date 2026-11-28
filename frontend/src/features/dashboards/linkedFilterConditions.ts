import type {ChartConfig,ChartResult,ChartSelection,CrossFilter} from '../../types';

export function conditionLabel(condition:CrossFilter,config:ChartConfig,data?:ChartResult):string {
  const temporal=!!data?.dimensions?.some(dimension=>dimension.name===condition.column&&dimension.type==='time')||condition.column===config.x&&data?.x_axis_type==='time'||condition.column===config.y&&data?.y_axis_type==='time';
  const format=(value:number|null|undefined)=>{
    if(value==null)return '';
    if(temporal){const date=new Date(value);if(Number.isFinite(date.getTime()))return date.toISOString();}
    return Number.isFinite(value)?String(value):'';
  };
  return `${condition.column}: ${condition.operator==='in'?condition.values?.map(value=>value??'∅').join(', '):`${format(condition.lower)}–${format(condition.upper)}`}`;
}

/** Remove one predicate while keeping the remaining linked conditions intact. */
export function removeSelectionCondition(selection:ChartSelection,index:number,label:(condition:CrossFilter)=>string):ChartSelection|null {
  const conditions=selection.conditions.filter((_,conditionIndex)=>conditionIndex!==index);
  if(!conditions.length)return null;
  const condition_labels=selection.condition_labels?.filter((_,conditionIndex)=>conditionIndex!==index);
  const labels=condition_labels?.length===conditions.length?condition_labels:conditions.map(label);
  return {conditions,label:labels.join(' · '),...(condition_labels?.length===conditions.length?{condition_labels}: {})};
}
