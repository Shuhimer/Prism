import type {ChartResult,DistributionSummary} from '../../types';
export function distributionGroupLabel(group:DistributionSummary['groups'][number],t:(key:string)=>string){return group.group_value===null?t('(결측)'):group.label;}
/** Translate only native-null display identity; literal labels and original selections stay untouched. */
export function distributionPresentation(result:ChartResult,t:(key:string)=>string):ChartResult{
 const m=result.distribution_summary;if(!m)return result;
 const groups=m.groups.map(group=>({...group,label:distributionGroupLabel(group,t)})),labels=new Map(groups.map(group=>[group.group_key,group.label]));
 return {...result,distribution_summary:{...m,groups},data:(result.data as Record<string,unknown>[]).map(row=>{const label=labels.get(String(row.group_key));return label==null?row:{...row,label,...('group' in row?{group:label}:{})};})};
}

/** Zero must be exact decimal zero, not an underflowed Number conversion. */
export function hasZeroMeasurementOrigin(summary:DistributionSummary){return /^[+-]?(?:0+(?:\.0*)?|\.0+)(?:e[+-]?\d+)?$/i.test(summary.measurement_origin_text);}
