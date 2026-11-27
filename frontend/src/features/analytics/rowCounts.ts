import type {AnalysisResult} from '../../types';
/** Independent tests may reuse the same rows; never sum their counts. */
export function analysisRowCounts(result:Pick<AnalysisResult,'used_rows'|'dropped_rows'|'column_results'>,format:(n:number)=>string,unknown:string){
 const entries=result.column_results;
 const perColumn=!!entries?.length;
 const successful=entries?.filter(entry=>entry.status==='succeeded');
 const valid=(value:unknown):value is number=>typeof value==='number'&&Number.isSafeInteger(value)&&value>=0;
 const display=(key:'used_rows'|'dropped_rows')=>{
  if(!perColumn)return valid(result[key])?format(result[key]):unknown;
  const counts=successful!.map(entry=>entry.result?.[key]);
  if(!counts.length||!counts.every(valid))return unknown;
  const min=Math.min(...counts),max=Math.max(...counts);
  return min===max?format(min):`${format(min)}–${format(max)}`;
 };
 return {perColumn,used:display('used_rows'),excluded:display('dropped_rows')};
}

/** Self-correlations use one column and are not part of the between-variable range. */
export function pairwiseRowRange(result:Pick<AnalysisResult,'tables'>, format:(n:number)=>string, unknown:string){
 const counts=result.tables.find(table=>table.title==='Pairwise observation counts');
 if(!counts)return unknown;
 let minimum=Infinity, maximum=-Infinity;
 for(const row of counts.rows){
  for(const column of counts.columns){
   if(column==='column'||column===row.column)continue;
   const count=row[column];
   if(typeof count!=='number'||!Number.isSafeInteger(count)||count<0)return unknown;
   minimum=Math.min(minimum,count);
   maximum=Math.max(maximum,count);
  }
 }
 if(maximum<0)return unknown;
 return minimum===maximum?format(minimum):`${format(minimum)}–${format(maximum)}`;
}
