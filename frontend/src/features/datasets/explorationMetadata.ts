import {distributionColumnType} from './distribution';
import type {Dataset} from '../../types';
/** Cached ingestion metadata only: browsing these tables never scans source rows. */
export function explorationMetadata(dataset:Dataset,section:'schema'|'summary',query:string,missingOnly=false){
  const needle=query.trim().toLocaleLowerCase();
  if(section==='schema')return {
    columns:missingOnly
      ? ['Column','Missing values','Missing (%)','Data type','Column kind','Distinct values','Approximate statistics']
      : ['Column','Data type','Column kind','Distinct values','Missing values','Missing (%)','Approximate statistics'],
    rows:dataset.columns.filter(column=>(!missingOnly||column.missing>0)&&`${column.name} ${column.dtype}`.toLocaleLowerCase().includes(needle)).map(column=>({
      'Column':column.name,'Data type':column.dtype,'Column kind':({numeric:'Numeric',temporal:'Date / time',categorical:'Text / category',other:'Other types'} as const)[distributionColumnType(column)],'Distinct values':column.unique,
      'Missing values':column.missing,'Missing (%)':dataset.rows&&Number.isInteger(column.missing)&&column.missing>=0?100*column.missing/dataset.rows:null,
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

/** Summarize cached per-column counts only when every column has a usable count. */
export function missingCellSummary(dataset: Pick<Dataset,'rows'|'columns'>) {
  if (!dataset.rows || !dataset.columns.length) return null;
  let cells = 0, affectedColumns = 0;
  for (const {missing} of dataset.columns) {
    if (!Number.isInteger(missing) || missing < 0 || missing > dataset.rows) return null;
    cells += missing;
    if (missing > 0) affectedColumns++;
  }
  const total = dataset.rows * dataset.columns.length;
  return {cells, affectedColumns, total};
}
