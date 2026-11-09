import {startVisiblePolling} from './lib/async/visiblePolling';
import {retainSnapshot} from './lib/async/retainSnapshot';
import { useEffect, useState } from 'react';
import { api, post } from './api';
import { t } from './i18n';
import { SelectField } from './components';
import { DetailSection } from './DetailSection';
import type { Dataset } from './types';
export function InputStatus({ datasetId, version }: { datasetId: string; version?: string }) {
  const [inputs, setInputs] = useState<{ dataset_id?: string; status: string }[]>([]), [error, setError] = useState('');
  useEffect(() => {
    if (!datasetId) return;
    setInputs([]); setError('');
    const poll=startVisiblePolling(async signal=>{
      const value=await api<{inputs:typeof inputs}>(`/datasets/${datasetId}/input-status`,{signal});
      if(!signal.aborted){setInputs(previous=>retainSnapshot(previous,value.inputs));setError('');}
    },10000,error=>setError(error instanceof Error?error.message:String(error)));
    return poll.stop;
  }, [datasetId, version]);
  return error ? <p className="context-status error" role="alert">{error}</p> : inputs.length > 0 ? <div className="input-context">
    {inputs.some(v => v.status !== 'unchanged') && <p className="context-status warning" role="status">{t("Preparation inputs need review.")}</p>}
    <DetailSection title={t("Preparation inputs")} description={t("Reuse the preparation recipe to create a new output. Existing results are preserved.")}>
      <ul className="context-list">{inputs.map((v, i) => <li key={i}><code>{v.dataset_id || t("Unavailable input")}</code><span className={v.status === 'unchanged' ? 'context-tag' : 'context-tag warning'}>{v.status === 'changed' ? t("New input version available") : v.status === 'unchanged' ? t("Input unchanged") : t("Input unavailable")}</span></li>)}</ul>
    </DetailSection>
  </div> : null;
}
type Semantics = { stale?: boolean; declared_version?: string; revision: number; expected_version: string; observation_unit: string; description: string; units: Record<string, string>; declared_by?: string | null };
export function DatasetSemantics({ dataset }: { dataset: Dataset }) {
  const [draft, setDraft] = useState<Semantics | null>(null), [column, setColumn] = useState(''), [error, setError] = useState(''), [status, setStatus] = useState(''), [busy, setBusy] = useState(false), [reload, setReload] = useState(0);
  useEffect(() => {
    const controller = new AbortController(); setDraft(null); setColumn(''); setError(''); setStatus('');
    api<Semantics>(`/datasets/${dataset.id}/semantics`, { signal: controller.signal }).then(setDraft).catch(e => { if (!controller.signal.aborted) setError(e.message); });
    return () => controller.abort();
  }, [dataset, reload]);
  async function save() {
    if (!draft) return;
    setBusy(true); setError(''); setStatus('');
    try {
      const value = await api<Semantics>(`/datasets/${dataset.id}/semantics`, { ...post({ revision: draft.revision, expected_version: draft.expected_version, observation_unit: draft.observation_unit, description: draft.description, units: draft.units }), method: 'PUT' });
      setDraft(value); setStatus(t("Saved"));
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  const unitLabels: Record<string, string> = { unknown: t("Not specified"), independent: t("Independent observations"), time: t("Time-ordered observations"), grouped: t("Grouped observations") };
  return <DetailSection className="dataset-semantics" title={t("Data meaning and units")} description={t("User-declared meaning; not an automatic statistical guarantee.")}>
    {!draft && !error && <p role="status">{t("Loading data meaning…")}</p>}
    {draft && <form onSubmit={e => { e.preventDefault(); void save(); }}>
      {draft.stale && <p className="context-status warning">{t("Meaning was declared for an earlier input version. Review before saving.")}</p>}
      <fieldset disabled={busy} className="context-form"><div className="context-form-grid">
        <div><SelectField label={t("Observation unit")} value={draft.observation_unit} options={Object.entries(unitLabels).map(([value, label]) => ({ value, label }))} onChange={observation_unit => { setStatus(''); setDraft({ ...draft, observation_unit: observation_unit || 'unknown' }); }} />
          <label className="field"><span>{t("Business context")}</span><textarea rows={3} maxLength={2000} value={draft.description} onChange={e => { setStatus(''); setDraft({ ...draft, description: e.target.value }); }} /></label></div>
        <div><SelectField searchable label={t("Column")} empty={t("Select column")} value={column} options={dataset.columns.map(c => ({ value: c.name, label: c.name }))} onChange={setColumn} />
          <label className="field"><span>{t("Unit")}</span><input disabled={!column} maxLength={120} value={draft.units[column] || ''} onChange={e => { setStatus(''); setDraft({ ...draft, units: { ...draft.units, [column]: e.target.value } }); }} /></label></div>
      </div><div className="context-actions"><button className="button primary" type="submit">{busy ? t("Saving…") : t("Save meaning")}</button><span className="small-note">{t("Revision")}: {draft.revision} · {draft.declared_by || t("Unknown")}</span></div></fieldset>
    </form>}
    {status && <p className="context-status success" role="status">{status}</p>}
    {error && <div className="context-status error"><p role="alert">{error}</p><button className="button" disabled={busy} onClick={() => setReload(v => v + 1)}>{t("Reload saved meaning")}</button><p className="small-note">{t("Reloading replaces unsaved changes.")}</p></div>}
  </DetailSection>;
}
