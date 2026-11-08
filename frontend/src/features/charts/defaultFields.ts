import type {Dataset} from '../../types';

/** Choose starting fields from data, never the row identity added for model snapshots. */
export function defaultChartFields(dataset:Pick<Dataset,'columns'>){
  const columns=dataset.columns.filter(column=>!/^_+prism_row_id$/.test(column.name)&&column.name!=='analysis_status');
  const numeric=columns.filter(column=>column.numeric);
  const output=['analysis_prediction','analysis_anomaly_score','analysis_PC1'].map(name=>numeric.find(column=>column.name===name)).find(Boolean);
  const x=columns.find(column=>!column.numeric&&column.unique>1&&column.unique<=30)?.name||columns.find(column=>!column.numeric&&column.unique<=30)?.name||columns.find(column=>column.name!==output?.name)?.name||columns[0]?.name||'';
  const y=output?.name||numeric.find(column=>column.name==='revenue')?.name||numeric[0]?.name||columns[0]?.name||'';
  return {x,y,aggregation:numeric.length?'sum' as const:'count' as const,group:columns.find(column=>!column.numeric&&column.name!==x&&column.unique<30)?.name||x,size:numeric.find(column=>column.name!==y)?.name||y};
}
