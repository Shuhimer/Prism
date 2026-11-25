import type { AnalysisResult, Cell, ResultTable } from '../../types';
/** The persisted comparison is table 0; never remap stored dashboard indices. */
export function columnComparison(result: AnalysisResult): ResultTable {
  if (result.tables[0]?.title === 'Per-column results') return result.tables[0];
  // Tolerate older/incomplete response envelopes without changing server data.
  const rows = (result.column_results || []).map(entry => ({
    column: entry.column, status: entry.status,
    used_rows: entry.result?.used_rows ?? null, dropped_rows: entry.result?.dropped_rows ?? null,
    ...Object.fromEntries((entry.result?.metrics || []).map(metric=>[metric.label,metric.value])),
    error: entry.error ?? null,
  } as Record<string,Cell>));
  return {title:'Per-column results', columns:[...new Set(rows.flatMap(row=>Object.keys(row)))], rows};
}
export function selectedColumnIndex(result: AnalysisResult) {
  const index=(result.column_results || []).findIndex(entry=>entry.status==='succeeded' && entry.result);
  return Math.max(0,index);
}
export function comparisonPresentation(table:ResultTable,translate:(value:string)=>string):ResultTable {
  if (table.title!=='Per-column results') return table;
  const metadata=new Set(['column','status','used_rows','dropped_rows','error','selection_method','selected_rows']);
  // Keep failures visible beside the feature name, even in a narrow table.
  const columns=['column',...['status'].filter(key=>table.columns.includes(key)),...table.columns.filter(key=>!metadata.has(key)),...['used_rows','dropped_rows','selection_method','selected_rows','error'].filter(key=>table.columns.includes(key))];
  const rows=table.rows.map(row=>({...Object.fromEntries(columns.map(key=>[key,row[key]??null])),
    status:row.status==='failed'?translate('Failed'):row.status==='succeeded'?translate('Succeeded'):row.status??null,
    ...(row.selection_method?{selection_method:translate(({pairwise_uniform:'Pairwise correlation sample',pairwise_all:'All pairwise-valid observations',uniform:'Random observation sample',subject_uniform:'Uniform subject cohort sample',stratified:'Group/class-stratified sample',latest:'Latest ordered window',full:'Whole-data analysis',valid_only:'All complete observations'} as Record<string,string>)[String(row.selection_method)]||String(row.selection_method))}:{}),
    error:row.error?translate(String(row.error)):null}));
  return {...table,columns,rows};
}

/** Batch inference compares the requested family before drilling into one column.
 * Table-only batches also start with their aggregate; charts keep their direct view.
 */
export function initialColumnResultView(result:AnalysisResult):'comparison'|'column' {
  const entries=result.column_results||[];
  const inferenceMethods=new Set(['normality','onesample_t','ttest','paired_t','anova','welch_anova','binomial_test','chi_square','chi_square_gof','fisher_exact','levene','sign_test','mannwhitney','wilcoxon','kruskal','mcnemar','friedman','ks_2samp','bootstrap_mean_ci','bartlett','dagostino_normality','anderson_normality','bayesian_mean','hotelling']);
  return entries.length>1&&(inferenceMethods.has(result.method)||!entries.some(entry=>entry.result?.plot))?'comparison':'column';
}
