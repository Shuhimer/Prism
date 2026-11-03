import { useEffect, useRef, useState } from 'react';
import { api } from './api';
import { t } from './i18n';
import { formatDate } from './preferences';
import { methods } from './catalog';
import { Table, SelectField } from './components';
import { DetailSection } from './DetailSection';
import type { AnalysisRunInfo } from './types';
type Comparison = { differences: { field: string; left: unknown; right: unknown }[]; evidence_complete: boolean; notes: string[] };
export function AnalysisCompare({ runId, history }: { runId: string; history: AnalysisRunInfo[] }) {
  const [other, setOther] = useState(''), [result, setResult] = useState<Comparison | null>(null), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const pending = useRef<AbortController | null>(null);
  useEffect(() => { pending.current?.abort(); setOther(''); setResult(null); setError(''); setBusy(false); return () => pending.current?.abort(); }, [runId]);
  const options = history.filter(r => r.id !== runId).map(r => ({ value: r.id, label: `${methods.find(m => m.method === r.method)?.label || r.method} · ${formatDate(r.created_at)} · ${r.id.slice(0, 8)}` }));
  async function compare() {
    pending.current?.abort(); const controller = new AbortController(); pending.current = controller;
    setBusy(true); setError(''); setResult(null);
    try { setResult(await api<Comparison>(`/analysis-runs/compare/pair?left=${encodeURIComponent(runId)}&right=${encodeURIComponent(other)}`, { signal: controller.signal })); }
    catch (e) { if (!controller.signal.aborted) setError((e as Error).message); }
    finally { if (!controller.signal.aborted) setBusy(false); }
  }
  const labels: Record<string, string> = { method: t("Analysis method"), parameters: t("Parameters"), filters: t("Filters"), source_rows: t("Source rows"), used_rows: t("Rows used"), dropped_rows: t("Excluded rows"), sampled: t("Sampled result"), input_token: t("Input version"), conditions_token: t("Conditions") };
  const value = (v: unknown) => v == null ? t("Unknown") : typeof v === 'string' ? v : JSON.stringify(v);
  return <DetailSection title={t("Compare analysis conditions")} description={t("Compare saved inputs and settings before interpreting differences in results.")}>
    {options.length ? <div className="comparison-controls"><SelectField searchable label={t("Compare with saved run")} value={other} empty={t("Select run")} options={options} disabled={busy} onChange={v => { setOther(v); setResult(null); setError(''); }} /><button className="button" disabled={!other || !runId || busy} onClick={() => void compare()}>{busy ? t("Comparing…") : t("Compare")}</button></div> : <p className="context-empty">{t("Save another analysis run to compare its conditions.")}</p>}
    {result && <div className="comparison-result"><p role="status" className={result.evidence_complete ? 'context-status' : 'context-status warning'}>{result.evidence_complete ? t("Recorded conditions compared") : t("Historical evidence is incomplete")}</p>
      {result.differences.length ? <Table translateHeaders columns={['Condition', 'Current run', 'Compared run']} rows={result.differences.map(d => ({ Condition: labels[d.field] || d.field, 'Current run': value(d.left), 'Compared run': value(d.right) }))} /> : <p className="context-empty">{t("No differences in the recorded conditions.")}</p>}
      {result.notes.map(n => <p className="small-note" key={n}>{t(n)}</p>)}
    </div>}
    {error && <p className="context-status error" role="alert">{error}</p>}
  </DetailSection>;
}
