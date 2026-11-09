import type {ChartSelection} from '../../types';

/** Build selected-category sets once, rather than searching them for every point. */
export function selectionMatcher(selected:ChartSelection) {
  const rules=selected.conditions.map(condition=>({condition,values:new Set(condition.values||[])}));
  return (candidate:ChartSelection)=>rules.every(({condition,values})=>{
    const item=candidate.conditions.find(item=>item.column===condition.column&&item.operator===condition.operator);
    if(!item)return false;
    if(condition.operator==='in')return item.values?.every(value=>values.has(value));
    const lower=condition.lower??-Infinity,upper=condition.upper??Infinity;
    return item.lower!=null&&item.upper!=null&&item.lower>=lower&&item.upper<=upper&&!(condition.upper_inclusive===false&&item.upper_inclusive!==false&&item.upper===upper);
  });
}

/** One ECharts batch item per series, even when a brush selects 100,000 points. */
export function selectionHighlights(series:readonly ({data?:readonly unknown[]}|undefined)[],selected:ChartSelection) {
  const matches=selectionMatcher(selected),batch:{seriesIndex:number;dataIndex:number[]}[]=[];
  series.forEach((item,seriesIndex)=>{
    const dataIndex:number[]=[];
    item?.data?.forEach((value,index)=>{
      const choice=(value as {linkedSelection?:ChartSelection}|null)?.linkedSelection;
      if(choice&&matches(choice))dataIndex.push(index);
    });
    if(dataIndex.length)batch.push({seriesIndex,dataIndex});
  });
  return batch;
}
