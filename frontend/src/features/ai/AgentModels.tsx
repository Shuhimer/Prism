import {useSettingsDraft} from '../settings/SettingsDraftContext';
import {HelpTip} from '../inputs/HelpTip';
import { t, tr, tx } from '../../i18n';
import { formatDate } from '../../preferences';
import { useEffect, useId, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { api, ApiError } from '../../api';
import { useDialogFocus } from '../../useDialogFocus';
import '../../agentModels.css';
import { AgentPolicy } from './AgentPolicy';

// Only locally defined diagnostics are displayed; provider bodies never reach the UI.
const providerErrors: Record<string,string> = {
  "ai_token_reentry_required":"Changing an AI API address requires entering the API token again, or creating a model without a token.",
  "ai_personal_blocked":"Personal AI models are disabled by workspace policy.",
  "ai_destination_blocked":"This AI destination is not approved by workspace policy.",
"ai_encryption_unavailable":"To save an API token, an administrator must configure a valid PRISM_AI_ENCRYPTION_KEY on API and worker services. Model discovery can succeed without this key.","ai_encryption_mismatch":"The server encryption key cannot decrypt the saved API token. Restore the original PRISM_AI_ENCRYPTION_KEY or enter the token again after configuring the correct key on API and workers.",
  "ai_dns_busy": "AI address lookup is busy. Retry shortly.",
  "ai_host_blocked": "This AI address resolves to a private or reserved network. Ask the administrator to add the exact hostname or IP (without scheme, port or path) to PRISM_AI_ALLOWED_HOSTS on API and worker services.",
  "ai_url_invalid": "Use an HTTP/HTTPS API base URL without credentials, query parameters or fragments.",
  "ai_dns_timeout": "AI hostname lookup timed out. Check DNS from the API server.",
  "ai_dns_failed": "The API server cannot resolve the AI hostname. Check the hostname and server DNS.",
  "ai_provider_failed": "The AI provider rejected model discovery. Check provider availability or enter a model ID manually.",
  "ai_connect_timeout": "The AI provider connection timed out. Check the server network and timeout setting.",
  "ai_connect_failed": "The API server could not connect to the AI provider. Check the host, port, TLS certificate and server network.",
  "ai_auth_failed": "The AI provider rejected authentication. Check the token and model access permissions.",
  "ai_models_missing": "The model list endpoint was not found. Check the API base path (often /v1), or enter a model ID manually."
};
function providerError(error: unknown, fallback: string) { return error instanceof ApiError && error.code && providerErrors[error.code] ? t(providerErrors[error.code]) : t(fallback); }

type Scope = 'personal' | 'workspace';
type Tag = 'general' | 'analysis' | 'fast';
type ReasoningEffort = 'none' | 'minimal' | 'low' | 'medium' | 'high' | 'xhigh';
type Vision = 'supported' | 'unsupported' | 'unknown';
export type AgentModel = {
  id: string; name: string; scope: Scope; base_url: string; model: string;
  reasoning_effort?: ReasoningEffort | null; context_window?:number; timeout_seconds: number; tags: Tag[]; priority: number; text_only: boolean;
  vision_status: Vision; vision_evidence?: string; vision_checked_at?: string | null;
  has_api_key: boolean; can_edit: boolean;
};
type Registry = { models: AgentModel[]; is_admin?: boolean; can_manage_workspace?: boolean; can_manage_workspace_models?: boolean; can_edit_workspace_policy?: boolean; credential_storage_ready?: boolean };
type Draft = { name: string; scope: Scope; base_url: string; model: string; api_key: string; reasoning_effort: ReasoningEffort | ''; context_window:string; timeout_seconds: string; tags: Tag[]; priority: string; text_only: boolean };
const freshDraft = (): Draft => ({ name: '', scope: 'personal', base_url: '', model: '', api_key: '', reasoning_effort: '', context_window:'1048576', timeout_seconds: '60', tags: ['general'], priority: '0', text_only: false });
const tagNames: Record<Tag, string> = { get general(){return t("일반 대화");}, get analysis(){return t("데이터 분석");}, get fast(){return t("빠른 응답");} };
const visionNames: Record<Vision, string> = { get supported(){return t("이미지 지원 확인");}, get unsupported(){return t("이미지 미지원");}, get unknown(){return t("이미지 지원 확인 필요");} };
function checkedAt(value?: string | null) {
  if (!value) return t("아직 확인하지 않음");
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? t("확인 시각 없음") : formatDate(value);
}

/** Credentials stay in the current form and are never returned by the registry. */
export function AgentModels({ close, onChanged }: { close: () => void; onChanged?: () => void }) {
  const dialog = useDialogFocus(close);
  return <div className="modal-backdrop agent-models-backdrop"><div className="agent-models-dialog" role="dialog" aria-modal="true" aria-label={t("AI 모델 설정")} ref={dialog} tabIndex={-1}><AgentModelsContent close={close} onChanged={onChanged}/></div></div>;
}

/** Shared content: Settings owns navigation/focus; chat can use the quick dialog. */
export function AgentModelsContent({ close, onChanged }: { close?: () => void; onChanged?: () => void }) {
  const heading = useId();
  const formHeading = useId();
  const nameInput = useRef<HTMLInputElement>(null);
  const [registry, setRegistry] = useState<Registry | null>(null);
  const [draft, setDraft] = useState<Draft>(freshDraft);
  const baseline=useRef(JSON.stringify(freshDraft()));
  const [editing, setEditing] = useState<AgentModel | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [deleting, setDeleting] = useState('');
  const deleteTriggers=useRef(new Map<string,HTMLButtonElement>()),deleteCancel=useRef<HTMLButtonElement>(null),refreshButton=useRef<HTMLButtonElement>(null),previousDeleting=useRef('');
  useEffect(()=>{
    if(busy)return;
    if(deleting)deleteCancel.current?.focus();
    else if(previousDeleting.current)(deleteTriggers.current.get(previousDeleting.current)||refreshButton.current)?.focus();
    previousDeleting.current=deleting;
  },[deleting,busy]);
  const [reload, setReload] = useState(0);
  const [available,setAvailable]=useState<string[]>([]);
  const [discovering,setDiscovering]=useState(false);
  const discoveryVersion=useRef(0),discoveryRequest=useRef<AbortController|null>(null),mutationPending=useRef(false);
  useEffect(()=>()=>{discoveryVersion.current++;discoveryRequest.current?.abort();},[]);
  function invalidateDiscovery(){discoveryVersion.current++;discoveryRequest.current?.abort();discoveryRequest.current=null;setAvailable([]);setDiscovering(false);}
  async function discover(){
    if(discoveryRequest.current||mutationPending.current)return;
    const version=++discoveryVersion.current,controller=new AbortController();discoveryRequest.current=controller;setDiscovering(true);setError('');setNotice('');
    try{const result=await api<{models:string[]}>('/ai-models/discover',{signal:controller.signal,method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({scope:draft.scope,base_url:draft.base_url.trim(),api_key:draft.api_key||undefined,timeout_seconds:Number(draft.timeout_seconds),model_id:editing?.id})});if(version!==discoveryVersion.current||controller.signal.aborted)return;setAvailable(result.models);if(!result.models.length)setNotice(t('No models returned. Enter a model ID manually.'));}
    catch(error){if(version!==discoveryVersion.current||controller.signal.aborted)return;setAvailable([]);setError(providerError(error,'Model list could not be loaded. Check the URI/token or enter the model ID manually.'));}
    finally{if(discoveryRequest.current===controller){discoveryRequest.current=null;setDiscovering(false);}}
  }
  useSettingsDraft({dirty:JSON.stringify(draft)!==baseline.current,busy:!!busy,discard:()=>{invalidateDiscovery();setDraft(JSON.parse(baseline.current));setError('');setNotice('');}});
  const tokenStorageBlocked=registry?.credential_storage_ready===false && (!!draft.api_key || !!editing?.has_api_key);
  const endpointCredentialBlocked=!!editing?.has_api_key&&!draft.api_key&&draft.base_url.trim().replace(/\/+$/,'')!==editing.base_url.trim().replace(/\/+$/,'');
  const canManageWorkspace = !!(registry?.can_manage_workspace_models ?? registry?.can_manage_workspace ?? registry?.is_admin);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true); setError('');
    api<Registry>('/ai-models', { signal: controller.signal }).then(setRegistry)
      .catch(() => { if (!controller.signal.aborted) setError(t("모델 목록을 불러오지 못했습니다. 다시 시도해 주세요.")); })
      .finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [reload]);
  function update<K extends keyof Draft>(key: K, value: Draft[K]) { if(key==='base_url'||key==='api_key'||key==='scope')invalidateDiscovery(); setDraft(previous => ({ ...previous, [key]: value })); }
  function edit(model: AgentModel) {
    if(mutationPending.current)return;invalidateDiscovery();
    previousDeleting.current='';setEditing(model); setError(''); setNotice(''); setDeleting('');
    const next:Draft={ name: model.name, scope: model.scope, base_url: model.base_url, model: model.model, api_key: '', reasoning_effort: model.reasoning_effort || '', context_window:String(model.context_window??1048576), timeout_seconds: String(model.timeout_seconds), tags: model.tags, priority: String(model.priority), text_only: model.text_only };baseline.current=JSON.stringify(next);setDraft(next);
    nameInput.current?.focus();
  }
  function newModel() { if(mutationPending.current)return;invalidateDiscovery();setEditing(null); baseline.current=JSON.stringify(freshDraft());setDraft(freshDraft()); setError(''); setNotice(''); nameInput.current?.focus(); }
  function replace(model: AgentModel) {
    setRegistry(previous => previous && { ...previous, models: previous.models.some(item => item.id === model.id) ? previous.models.map(item => item.id === model.id ? model : item) : [...previous.models, model] });
    onChanged?.();
  }
  async function save(event: FormEvent) {
    event.preventDefault();
    if (mutationPending.current || !registry || tokenStorageBlocked || endpointCredentialBlocked) return;
    mutationPending.current=true;invalidateDiscovery();setBusy('save'); setError(''); setNotice('');
    const body = { ...draft, reasoning_effort: draft.reasoning_effort || null, name: draft.name.trim(), model: draft.model.trim(), base_url: draft.base_url.trim(), context_window:Number(draft.context_window), timeout_seconds: Number(draft.timeout_seconds), priority: Number(draft.priority), api_key: draft.api_key || undefined };
    try {
      const model = await api<AgentModel>(editing ? `/ai-models/${encodeURIComponent(editing.id)}` : '/ai-models', { method: editing ? 'PUT' : 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
      replace(model); setEditing(null); baseline.current=JSON.stringify(freshDraft());setDraft(freshDraft()); setNotice(t("모델을 저장했습니다. 이미지 지원 확인 결과를 목록에서 확인하세요."));
    } catch (error) {
      // A remote provider error could contain submitted credentials, so never echo it.
      setError(providerError(error,"모델을 저장하지 못했습니다. HTTP/HTTPS 주소, 모델 ID, 인증 키와 서버 연결을 확인한 뒤 다시 시도해 주세요. 입력한 설정은 유지됩니다."));
    } finally {mutationPending.current=false;setBusy('');}
  }
  async function probe(model: AgentModel) {
    if(mutationPending.current)return;mutationPending.current=true;invalidateDiscovery();setBusy(model.id); setError(''); setNotice('');
    try { replace(await api<AgentModel>(`/ai-models/${encodeURIComponent(model.id)}/probe`, { method: 'POST' })); setNotice(tr`${model.name}의 이미지 지원 확인을 완료했습니다.`); }
    catch { setError(t("이미지 지원을 다시 확인하지 못했습니다. 서버 연결과 모델 설정을 확인해 주세요.")); }
    finally {mutationPending.current=false;setBusy('');}
  }
  async function remove(model: AgentModel) {
    if(mutationPending.current)return;mutationPending.current=true;invalidateDiscovery();setBusy(model.id); setError(''); setNotice('');
    try {
      await api(`/ai-models/${encodeURIComponent(model.id)}`, { method: 'DELETE' });
      setRegistry(previous => previous && { ...previous, models: previous.models.filter(item => item.id !== model.id) });
      if (editing?.id === model.id) { setEditing(null); baseline.current=JSON.stringify(freshDraft());setDraft(freshDraft()); }
      setDeleting(''); setNotice(t("모델을 삭제했습니다.")); onChanged?.();
    } catch { setError(t("모델을 삭제하지 못했습니다. 다시 시도해 주세요.")); }
    finally {mutationPending.current=false;setBusy('');}
  }
  return <section className="agent-models-content" aria-labelledby={heading}>
      <header className="agent-models-heading"><div><h2 id={heading}>{t("AI 모델 설정")}<HelpTip label={t('AI 모델 설정')}>{t('OpenAI 호환 모델을 여러 개 등록하고 용도에 맞게 사용하세요. 개인 모델은 본인만, 워크스페이스 모델은 구성원이 함께 사용합니다.')}</HelpTip></h2></div>{close && <button className="button" onClick={close} aria-label={t("AI 모델 설정 닫기")}>{t("닫기")}</button>}</header>
      {error && <p className="agent-models-message" role="alert">{error}</p>}
      {notice && <p className="agent-models-message" role="status">{notice}</p>}
      <AgentPolicy onChanged={onChanged}/>
      <div className="agent-models-layout">
        <section aria-label={t("등록된 AI 모델")} aria-busy={loading}>
          <div className="agent-models-card-head"><h3>{t("등록된 모델")}</h3><button ref={refreshButton} type="button" className="button" disabled={loading || !!busy} onClick={() => setReload(value => value + 1)}>{t("새로고침")}</button></div>
          {loading && <p className="agent-models-note" role="status">{t("모델 목록을 불러오는 중…")}</p>}
          {!loading && !registry && <button className="button" onClick={() => setReload(value => value + 1)}>{t("목록 다시 불러오기")}</button>}
          {!loading && registry?.models.length === 0 && <p className="agent-models-note">{t("등록된 모델이 없습니다. 아래 설정에서 첫 모델을 추가하세요.")}</p>}
          <ul className="agent-models-list">{registry?.models.map(model => {
            const writable = model.can_edit && (model.scope !== 'workspace' || canManageWorkspace);
            const status = model.vision_status in visionNames ? model.vision_status : 'unknown';
            return <li key={model.id} className="agent-models-card">
              <div className="agent-models-card-head"><h3>{model.name}</h3><span className="agent-models-scope">{model.scope === 'workspace' ? t("워크스페이스") : t("개인")}</span></div>
              <p className="agent-models-note">{model.model}</p><p className="agent-models-note">{model.base_url}</p>
              <div className="agent-models-badges"><span className="agent-models-badge" data-status={status}>{visionNames[status]}</span>{model.text_only && <span className="agent-models-badge">{t("텍스트 전용으로 사용")}</span>}</div>
              <p className="agent-models-note">{tx("제한 시간 {0}초 · 우선순위 {1} · {2} · {3}",[model.timeout_seconds,model.priority,model.tags.map(tag => tagNames[tag] || tag).join(', ') || t("용도 태그 없음"),model.has_api_key ? t("인증 키 저장됨") : t("인증 키 없음")])}</p>
              <details className="agent-models-evidence"><summary>{t("이미지 지원 확인 근거")}</summary><p>{model.vision_evidence || t("확인 근거가 없습니다.")}</p><p>{tx("확인 시각: {0}",[checkedAt(model.vision_checked_at)])}</p></details>
              {writable && <div className="agent-models-actions"><button className="button" disabled={!!busy} onClick={() => edit(model)}>{t("수정")}<span className="visually-hidden"> {model.name}</span></button><button className="button" disabled={!!busy} onClick={() => void probe(model)}>{busy === model.id ? t("처리 중…") : t("이미지 지원 재확인")}<span className="visually-hidden"> {model.name}</span></button><button ref={node=>{if(node)deleteTriggers.current.set(model.id,node);else deleteTriggers.current.delete(model.id);}} type="button" className="text-button agent-models-danger" aria-expanded={deleting===model.id} disabled={!!busy} onClick={() => setDeleting(model.id)}>{t("삭제")}<span className="visually-hidden"> {model.name}</span></button></div>}
              {deleting === model.id && <div className="agent-models-delete" role="group" aria-labelledby={`${heading}-delete-${model.id}`}><p id={`${heading}-delete-${model.id}`}>{tx("“{0}” 모델 설정을 삭제할까요?",[model.name])}</p><div className="agent-models-actions"><button className="button agent-models-danger" disabled={!!busy} onClick={() => void remove(model)}>{t("삭제 확인")}</button><button ref={deleteCancel} type="button" className="text-button" disabled={!!busy} onClick={() => setDeleting('')}>{t("취소")}</button></div></div>}
            </li>;
          })}</ul>
        </section>
        <form className="agent-models-form" onSubmit={save} aria-labelledby={formHeading} aria-busy={busy === 'save'}>
          <div className="agent-models-card-head"><h3 id={formHeading}>{editing ? t("모델 설정 수정") : t("새 모델 등록")}</h3>{editing && <button className="text-button" type="button" disabled={!!busy} onClick={newModel}>{t("새 모델로 전환")}</button>}</div>
          <fieldset disabled={!!busy || !registry} style={{ border: 0, padding: 0, margin: 0, display: 'grid', gap: 13, minWidth: 0 }}>
            <div className="agent-models-form-row"><label className="field"><span>{t("이름")}</span><input ref={nameInput} required maxLength={120} value={draft.name} onChange={event => update('name', event.target.value)} placeholder={t("예: 팀 분석 모델")} /></label>
            <label className="field"><span>{t("사용 범위")}</span><select value={draft.scope} onChange={event => update('scope', event.target.value as Scope)}><option value="personal">{t("개인")}</option>{canManageWorkspace && <option value="workspace">{t("워크스페이스")}</option>}</select><small>{canManageWorkspace ? registry?.can_edit_workspace_policy === false ? t("You manage shared models as a delegated model manager.") : t("You can register and edit shared models in this workspace.") : t("Workspace administrators and AI delegates can register and edit shared models.")}</small></label>
            </div><label className="field"><span>{t("OpenAI 호환 API 기본 주소")}</span><input type="url" required maxLength={2048} pattern="https?://.*" value={draft.base_url} onChange={event => update('base_url', event.target.value)} placeholder="https://api.example.com/v1" autoCapitalize="none" spellCheck={false} /><small>{t("HTTP 또는 HTTPS 주소를 입력하세요. 주소에 인증 키를 넣지 마세요.")}</small></label>
            <label className="field"><span>{editing ? t("새 API 키 (선택)") : t("API 키 (필요한 경우)")}</span><input type="password" maxLength={8192} value={draft.api_key} onChange={event => update('api_key', event.target.value)} autoComplete="new-password" spellCheck={false} /><small>{editing ? t("비워 두면 저장된 인증 키를 그대로 사용합니다.") : t("인증 키는 저장 후 다시 표시하지 않습니다.")}</small></label>
            {endpointCredentialBlocked&&<p role="alert" className="agent-models-message">{t(providerErrors.ai_token_reentry_required)}</p>}
            {tokenStorageBlocked&&<p role="alert" className="agent-models-message">{t(providerErrors.ai_encryption_unavailable)}</p>}
            <div className="agent-models-actions"><button type="button" className="button" disabled={discovering||!draft.base_url} onClick={()=>void discover()}>{t(discovering?'Loading models…':'Load model list')}</button><HelpTip label={t('Load model list')}>{t('Select a returned model or enter the model ID directly.')}</HelpTip></div>
            {available.length>0&&<label className="field"><span>{t('Discovered models')}</span><select aria-label={t('Discovered models')} value={available.includes(draft.model)?draft.model:''} onChange={event=>update('model',event.target.value)}><option value="">{t('Select a model')}</option>{available.map(id=><option value={id} key={id}>{id}</option>)}</select></label>}
            <datalist id={formHeading+'-models'}>{available.map(id=><option value={id} key={id}/>)}</datalist>
            <label className="field"><span>{t("모델 ID")}</span><input list={formHeading+'-models'} required maxLength={200} value={draft.model} onChange={event => update('model', event.target.value)} placeholder={t("제공업체의 모델 ID")} autoCapitalize="none" spellCheck={false} /></label>
            <section className="agent-models-form-section" aria-label={t("Response settings")}><h4>{t("Response settings")}</h4>
            <div className="agent-models-form-row"><label className="field"><span>{t('Reasoning effort')}<HelpTip label={t('Reasoning effort')}>{t('Model-dependent. Higher effort may use more time and tokens.')}</HelpTip></span><select aria-label={t('Reasoning effort')} value={draft.reasoning_effort} onChange={event=>update('reasoning_effort',event.target.value as ReasoningEffort | '')}><option value="">{t('Provider default (omit parameter)')}</option>{(['none','minimal','low','medium','high','xhigh'] as const).map(effort=><option key={effort} value={effort}>{effort}</option>)}</select></label>

            <label className="field"><span>{t('Maximum context window')}<HelpTip label={t('Maximum context window')}>{t('Default: 1M (1,048,576 tokens). Automatically summarize conversation and tools at 80%. Token counts may be estimated.')}</HelpTip></span><input type="number" min={8192} max={2097152} step={1} required value={draft.context_window} onChange={event=>update('context_window',event.target.value)}/></label></div><div className="agent-models-form-row"><label className="field"><span>{t("Response inactivity timeout (seconds)")}<HelpTip label={t('Response inactivity timeout (seconds)')}>{t('Stops after 60 seconds without progress by default; resets while receiving a response.')}</HelpTip></span><input type="number" min={1} max={3600} step={1} required value={draft.timeout_seconds} onChange={event => update('timeout_seconds', event.target.value)} /></label><label className="field"><span>{t("선택 우선순위")}</span><input type="number" min={-1000} max={1000} step={1} required value={draft.priority} onChange={event => update('priority', event.target.value)} /><small>{t("높을수록 먼저 선택")}</small></label></div>
            <details className="agent-models-note"><summary>{t('Model compatibility details')}</summary><p>{t('Default omits reasoning_effort; none disables reasoning. Discovery does not verify effort levels. Discovery and validation use request timeouts.')}</p></details></section><fieldset style={{ border: 0, padding: 0, margin: 0 }}><legend className="agent-models-note">{t("용도 태그")}</legend>{(Object.keys(tagNames) as Tag[]).map(tag => <label className="agent-models-check" key={tag}><input type="checkbox" checked={draft.tags.includes(tag)} onChange={event => update('tags', event.target.checked ? [...draft.tags, tag] : draft.tags.filter(value => value !== tag))} />{tagNames[tag]}</label>)}</fieldset>
            <label className="agent-models-check"><input type="checkbox" checked={draft.text_only} onChange={event => update('text_only', event.target.checked)} /><span>{t("텍스트 전용으로 사용")}<br /><small>{t("Exclude this model from image requests.")}</small></span></label>
            <p className="agent-models-note">{t("Image support is checked on save. Only verified models receive attachments.")}</p>
            <div className="agent-models-actions"><button className="button primary" type="submit" disabled={tokenStorageBlocked||endpointCredentialBlocked}>{busy === 'save' ? t("저장 및 지원 확인 중…") : editing ? t("변경 저장") : t("모델 등록")}</button>{editing && <button type="button" className="text-button" onClick={newModel}>{t("수정 취소")}</button>}</div>
          </fieldset>
          {busy && <p className="agent-models-note" role="status">{t("서버가 요청을 처리하고 있습니다. 지원 확인에는 최대 60초가 걸릴 수 있습니다.")}</p>}
        </form>
      </div>
  </section>;
}
