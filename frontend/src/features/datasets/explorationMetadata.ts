import {distributionColumnType} from './distribution';
import type {Dataset} from '../../types';
/** Cached ingestion metadata only: browsing these tables never scans source rows. */
export function explorationMetadata(dataset:Dataset,section:'schema'|'summary',query:string){
  const needle=query.trim().toLocaleLowerCase();
  if(section==='schema')return {
    columns:['Column','Data type','Column kind','Distinct values','Missing values','Missing (%)','Approximate statistics'],
    rows:dataset.columns.filter(column=>`${column.name} ${column.dtype}`.toLocaleLowerCase().includes(needle)).map(column=>({
      'Column':column.name,'Data type':column.dtype,'Column kind':({numeric:'Numeric',temporal:'Date / time',categorical:'Text / category',other:'Other types'} as const)[distributionColumnType(column)],'Distinct values':column.unique,
      'Missing values':column.missing,'Missing (%)':dataset.rows?100*column.missing/dataset.rows:null,
      'Approximate statistics':!!column.unique_approximate,
    })),
  };
  return {
    columns:['Column','Count','Mean','Median','Standard deviation','Minimum','Maximum','Approximate median'],
    rows:dataset.summary.filter(item=>item.column.toLocaleLowerCase().includes(needle)).map(item=>({
      'Column':item.column,'Count':item.count,'Mean':item.mean,'Median':item.median??null,
      'Standard deviation':item.std??null,'Minimum':item.min,'Maximum':item.max,
      'Approximate median':!!item.median_approximate,
    })),
  };
}
