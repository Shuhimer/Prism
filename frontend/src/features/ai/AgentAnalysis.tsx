import {AnalysisRows} from '../analytics/AnalysisRows';
import { ResponseSurface } from '../analytics/ResponseSurface';
import { useLocale, locale, t, tr, tx, translateMessage } from '../../i18n';
import { methods } from '../../catalog';
import { useEffect, useMemo, useState } from 'react';
import { api, waitJob } from '../../api';
import { ChartView } from '../charts/ChartView';
import { chartOption } from '../charts/localizedChartOptions';
import { Table } from '../../components';
import { initialChart, uuid, type AnalysisResult, type Job, type Widget } from '../../types';
export function AgentAnalysis({job,readonly,save,open}:{open?:(run:{id:string;dataset_id:string;method:string})=>void;job:{id:string;dataset_id:string;method:string};readonly:boolean;save:(w:Widget)=>void}) {
  const [result,setResult] = useState<AnalysisResult|null>(null),[error,setError] = useState(''),[retry,setRetry] = useState(0),[view,setView] = useState<'summary'|'plot'|'table'>('summary');
  useEffect(() => {const c = new AbortController();setError('');api<Job>(`/jobs/${job.id}`,{signal:c.signal}).then(j => waitJob(j,undefined,c.signal)).then(j => {if(!c.signal.aborted){if(!j.result?.analysis)throw new Error(t("분석 결과가 없습니다."));setResult(j.result.analysis);}}).catch(e => {if(!c.signal.aborted)setError(e.message);});return () => c.abort();},[job.id,retry]);
  const language=useLocale();
  const option = useMemo(() => result?.plot ? chartOption({...initialChart,kind:result.plot.kind},result.plot) : null,[result,language]);
  return <section className="agent-proposal"><small>{tx("실제 분석 작업 · {0}",[methods.find(m=>m.method===job.method)?.label||t("분석")])}</small>{error ? <div role="alert"><p>{error}</p><button className="button" onClick={() => setRetry(n => n+1)}>{t("다시 조회")}</button></div> : !result ? <p role="status">{tx("분석 실행 중… · {0}",[job.id.slice(0,8)])}</p> : <><AnalysisRows result={result}/><select aria-label={t("AI 분석 결과 표시")} value={view} onChange={e => setView(e.target.value as typeof view)}><option value="summary">{t("요약")}</option>{option && <option value="plot">{t("결과 그림")}</option>}{result.tables.length > 0 && <option value="table">{t("결과 테이블")}</option>}</select>{view === 'plot' && result.plot?.surface ? <ResponseSurface data={result.plot.surface}/> : view === 'plot' && option ? <ChartView option={option}/> : view === 'table' && result.tables[0] ? <Table columns={result.tables[0].columns} rows={result.tables[0].rows}/> : <>{result.metrics.map(m => <p key={m.label}><strong>{t(m.label)}</strong> {m.value?.toLocaleString(locale()) ?? '—'}</p>)}{result.notes.map((n,i) => <p key={i}>{translateMessage(n)}</p>)}{!result.metrics.length && result.tables[0] && <Table columns={result.tables[0].columns} rows={result.tables[0].rows.slice(0,5)}/>}</>}<>{open&&<button className="button" onClick={()=>open(job)}>{t("Open analysis")}</button>}</><button className="button primary" disabled={readonly} onClick={() => save({id:uuid(),kind:'analysis',datasetId:job.dataset_id,config:{...initialChart,title:tr`AI 분석 · ${methods.find(m=>m.method===job.method)?.label||t("분석")}`},runId:job.id,view,tableIndex:0,wide:false,placed:false})}>{t("대시보드로 보내기")}</button></>}</section>;
}
