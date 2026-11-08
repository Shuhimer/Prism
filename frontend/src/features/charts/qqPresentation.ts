import type {ChartResult} from '../../types';
/** Only the server's native-null identity is translated. Literal category labels stay intact. */
export function qqPresentation(result:ChartResult,t:(key:string)=>string):ChartResult {
 if(!result.qq)return result;
 const groups=result.qq.groups.map(group=>({...group,label:group.group===null?t('(결측)'):group.label})),labels=new Map(groups.map(group=>[group.group_key,group.label]));
 return {...result,qq:{...result.qq,groups,reference_segments:result.qq.reference_segments.map(segment=>({...segment,label:labels.get(segment.group_key)??segment.label}))},data:(result.data as {group_key:string;label:string}[]).map(row=>({...row,label:labels.get(row.group_key)??row.label}))};
}
