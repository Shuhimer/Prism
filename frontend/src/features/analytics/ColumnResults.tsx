import {useMemo} from 'react';
import {ChartView} from '../charts/ChartView';
import {chartOption} from '../charts/localizedChartOptions';
import {Table} from '../../components';
import {number} from '../../api';
import {t,tx,translateMessage,useLocale} from '../../i18n';
import type {AnalysisResult} from '../../types';

function ColumnResult({entry,index,onSave,canSave}:{entry:NonNullable<AnalysisResult['column_results']>[number];index:number;onSave:(index:number,view:'summary'|'plot'|'table')=>void;canSave:boolean}){
 const result=entry.result;const language=useLocale();
 const option=useMemo(()=>result?.plot?chartOption({kind:result.plot.kind,color:'#6c5ce7',x:entry.column,y:''},result.plot):null,[result,language,entry.column]);
 return <section className="panel column-analysis-result"><div className="section-heading"><h2>{entry.column}</h2>{result&&<button type="button" className="text-button" disabled={!canSave} onClick={()=>onSave(index,result.plot?'plot':result.metrics.length?'summary':'table')}>{t('대시보드로 보내기')}</button>}</div>
  {!result?<p className="small-note" role="status">{translateMessage(entry.error||'Analysis failed.')}</p>:<>
   <p className="small-note">{tx('Used {0} rows · excluded {1}',[number(result.used_rows),number(result.dropped_rows)])}</p>
   <div className="analysis-metrics">{result.metrics.map(metric=><div key={metric.label}><span>{t(metric.label)}</span><strong>{number(metric.value)}</strong></div>)}</div>
   {option&&<ChartView option={option}/>}
   {result.tables.map((table,i)=><details key={i}><summary>{table.title}</summary><Table columns={table.columns} rows={table.rows}/></details>)}
   <details><summary>{t('분석 참고')}</summary>{result.notes.map((note,i)=><p className="small-note" key={i}>{translateMessage(note)}</p>)}</details>
  </>}
 </section>;
}
export function ColumnResults({result,onSave,canSave}:{result:AnalysisResult;onSave:(index:number,view:'summary'|'plot'|'table')=>void;canSave:boolean}){
 return <div className="column-analysis-results">{result.column_results?.map((entry,index)=><ColumnResult key={entry.column} entry={entry} index={index} onSave={onSave} canSave={canSave}/>)}</div>;
}
