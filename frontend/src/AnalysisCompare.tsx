import { useState } from 'react';
import { api } from './api';
import { t } from './i18n';
import { Table, SelectField } from './components';
import type { AnalysisRunInfo } from './types';
export function AnalysisCompare({runId,history}:{runId:string;history:AnalysisRunInfo[]}) {
 const [other,setOther]=useState(''),[result,setResult]=useState<{differences:{field:string;left:unknown;right:unknown}[];evidence_complete:boolean;notes:string[]}|null>(null),[error,setError]=useState(''),[busy,setBusy]=useState(false);
 return <details className="settings-note"><summary>{t("Compare analysis conditions")}</summary><SelectField searchable label={t("Compare with saved run")} value={other} empty={t("Select run")} options={history.filter(r=>r.id!==runId).map(r=>({value:r.id,label:`${r.method} · ${r.created_at}`}))} onChange={v=>{setOther(v);setResult(null);}}/><button className="button" disabled={!other||!runId||busy} onClick={async()=>{setBusy(true);setError('');try{setResult(await api(`/analysis-runs/compare/pair?left=${encodeURIComponent(runId)}&right=${encodeURIComponent(other)}`));}catch(e){setError((e as Error).message);}finally{setBusy(false);}}}>{t("Compare")}</button>{result&&<><p>{result.evidence_complete?t("Recorded conditions compared"):t("Historical evidence is incomplete")}</p><Table columns={['field','left','right']} rows={result.differences.map(d=>({field:d.field,left:JSON.stringify(d.left)??'Unknown',right:JSON.stringify(d.right)??'Unknown'}))}/>{result.notes.map(n=><p key={n}>{t(n)}</p>)}</>}{error&&<p role="alert">{error}</p>}</details>;
}
