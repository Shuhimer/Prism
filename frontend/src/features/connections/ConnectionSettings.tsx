import {RestResourceFields} from './RestResourceFields';
import {useSettingsDraft} from '../settings/SettingsDraftContext';
import { useEffect, useRef, useState } from 'react';
import { Check, Plug, Plus, FlaskConical } from 'lucide-react';
import { api, post } from '../../api';
import {connectionProbe} from './connectionProbe';
import { t } from '../../i18n';
import { SelectField } from '../../components';
import { SourceTypeIcon } from './SourceTypeIcon';
import { IconAction } from '../inputs/IconAction';
import { connectionPayload, connectionPlaceholder, connectionTimeout, DEFAULT_CONNECTION_TIMEOUT, draftFor, draftWithKind, type Connection, type ConnectionType, type Draft } from './connectionForm';
import './connections.css';
type Catalog = { connections: Connection[]; types: ConnectionType[]; encryption_ready: boolean };
export function ConnectionSettings() {
  const [catalog, setCatalog] = useState<Catalog | null>(null), [query, setQuery] = useState(''),[loading,setLoading]=useState(false);
  const [draft, setDraft] = useState<Draft | null>(null), [baseline, setBaseline] = useState('');
  const [error, setError] = useState(''), [message, setMessage] = useState(''), [busy, setBusy] = useState(false);
  const container=useRef<HTMLElement|null>(null);
  const fileInput=useRef<HTMLInputElement|null>(null);
  const confirmationTrigger=useRef<HTMLElement|null>(null);
  function focusControl(selector:string) {
    requestAnimationFrame(()=>{
      const root=container.current;
      const target=root?.querySelector<HTMLElement>(selector)
        ??root?.querySelector<HTMLElement>('.connection-fields input:not(:disabled)')
        ??root?.querySelector<HTMLElement>('.section-heading .button');
      target?.focus();
    });
  }
  function restoreConfirmationFocus() {
    const trigger=confirmationTrigger.current;
    requestAnimationFrame(()=>{
      if(trigger?.isConnected&&trigger.getClientRects().length)trigger.focus();
      else focusControl('.connection-item.selected');
    });
  }
  const [databaseFile,setDatabaseFile]=useState<File|null>(null);
  const [remove, setRemove] = useState(false), [next, setNext] = useState<{row?: Connection} | null>(null);
  const controller = useRef<AbortController | null>(null),loadRevision=useRef(0);
  useEffect(() => { const abort = new AbortController(); controller.current = abort; void load(abort.signal); return () => abort.abort(); }, []);
  async function load(signal = controller.current?.signal) {const ticket=++loadRevision.current;setError('');setLoading(true); try { const value=await api<Catalog>('/admin/connections', { signal });if(ticket===loadRevision.current&&!signal?.aborted)setCatalog(value); } catch (e) { if (!signal?.aborted&&ticket===loadRevision.current) setError((e as Error).message); } finally{if(!signal?.aborted&&ticket===loadRevision.current)setLoading(false);} }
  const current = catalog?.connections.find(row => row.alias === draft?.alias && row.revision === draft?.revision);
  const type = catalog?.types.find(item => item.kind === draft?.kind);
  const matchingConnections=(catalog?.connections||[]).filter(row=>{
    const metadata=catalog?.types.find(item=>item.kind===row.kind);
    return `${row.alias} ${row.kind} ${metadata?.label||''} ${metadata?.group||''} ${metadata?t(metadata.group):''}`.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase());
  });
  const dirty = !!draft && (!!databaseFile || JSON.stringify(draft) !== baseline);
  useSettingsDraft({dirty,busy,discard:()=>select(catalog?.connections.find(row=>row.alias===draft?.alias))});
  let validation = ''; if (draft) try { connectionPayload(draft, type); } catch (e) { validation = (e as Error).message; }
  function select(row?: Connection) { if(fileInput.current)fileInput.current.value='';setDatabaseFile(null); const value = draftFor(row); setDraft(value); setBaseline(JSON.stringify(value)); setError(''); setMessage(''); setRemove(false); setNext(null); focusControl('.connection-item.selected'); }
  function choose(row?: Connection,trigger?:HTMLElement) { if (dirty) {confirmationTrigger.current=trigger||null;setNext({ row });} else select(row); }
  function change(patch: Partial<Draft>) { if(patch.kind)setDatabaseFile(null); if (draft) setDraft({ ...draft, ...patch }); setMessage(''); setRemove(false); }
  const actionLock=useRef(false);
  async function perform(action: () => Promise<void>) { if(actionLock.current)return;actionLock.current=true;setBusy(true); setError(''); setMessage(''); try { await action(); } catch (e) { if (!controller.current?.signal.aborted) setError((e as Error).message); } finally { actionLock.current=false;setBusy(false); } }
  async function save() {
    if(!draft)return;
    await perform(async()=>{
      let row:Connection;
      if(databaseFile){
        const body=new FormData();body.append('file',databaseFile);body.append('alias',draft.alias);body.append('kind',draft.kind);body.append('revision',String(draft.revision));body.append('timeout_seconds',String(connectionTimeout(draft.timeout)));body.append('enabled',String(draft.enabled));body.append('resource_id',draft.values.resource_id||'');
        row=await api<Connection>('/admin/connections/files',{method:'POST',body,signal:controller.current?.signal});
      } else row=await api<Connection>('/admin/connections',{...post(connectionPayload(draft,type)),signal:controller.current?.signal});
      select(row);await load();window.dispatchEvent(new Event('prism:connections-changed'));setMessage(t('Connection saved. It is now available in Data management.'));
    });
  }
  return <section ref={container} className="connection-settings" aria-label={t('Data connections')}>
    <div className="section-heading"><h3><Plug size={20} /> {t('Data connections')}</h3><div className="button-row"><IconAction icon="refresh" label={t('새로고침')} disabled={busy||loading} onClick={() => void load()} /><button className="button primary" disabled={busy || loading || !catalog} onClick={event => choose(undefined,event.currentTarget)}><Plus size={16} />{t('Add connection')}</button></div></div>
    <p className="small-note">{t('Register a connection, test access, then import data from Data management.')}</p>
    {error && <p role="alert" className="error-banner">{t(error)}</p>}{message && <p role="status" className="settings-success">{message}</p>}
    {!catalog ? loading&&<p role="status">{t('Loading registered connections…')}</p> : <>
      {!catalog.encryption_ready && <p className="settings-note">{t('Set PRISM_CONNECTOR_ENCRYPTION_KEY on the API and all workers to save credentials.')}</p>}
      <label className="field"><span>{t('Search connections')}</span><input type="search" value={query} onChange={e => setQuery(e.target.value)} /></label>
      <div className="connection-list" role="list" aria-label={t('Registered connections')}>
        {matchingConnections.map(row => <div role="listitem" key={row.alias}><button type="button" className={`connection-item ${current?.alias === row.alias ? 'selected' : ''}`} aria-pressed={current?.alias === row.alias} disabled={busy} onClick={event => choose(row,event.currentTarget)}><div className="connection-source-name"><SourceTypeIcon kind={row.kind}/><strong>{row.alias}</strong></div><span>{catalog.types.find(item => item.kind === row.kind)?.label || row.kind} · {t(row.enabled ? 'Enabled' : 'Disabled')}</span></button></div>)}
        {!catalog.connections.length && <p>{t('No data connections configured')}</p>}
        {!!catalog.connections.length && !matchingConnections.length && <p>{t('No matching connections.')}</p>}
      </div>
      {next && <div className="settings-confirm" role="alert"><p>{t('Discard unsaved connection changes?')}</p><button className="button" onClick={() => {setNext(null);restoreConfirmationFocus();}}>{t('취소')}</button><button className="button" onClick={() => select(next.row)}>{t('Discard changes')}</button></div>}
      {draft && <form onSubmit={e => { e.preventDefault(); void save(); }} autoComplete="off">
        <p className="small-note">{t(draft.kind==='rest'&&draft.restResources?'Add each API resource once with a name and a path. For example, orders and /orders. Select that name in Data management to import its rows.':'Save the connection, test access, then select it in Data management to register a dataset.')}</p><fieldset disabled={busy} className="connection-fields">
          <label className="field"><span>{t('Connection name')} *</span><input aria-label={t('Connection name')} value={draft.alias} disabled={!!draft.revision} onChange={e => change({ alias: e.target.value })} placeholder="sales_db" maxLength={64}/></label>
          <SelectField searchable required presentation="catalog" label={t('연결 유형')} value={draft.kind} disabled={!!draft.revision} options={catalog.types.map(item => ({ value: item.kind, label: item.label, group:t(item.group), searchText:item.group, leadingIcon: <SourceTypeIcon kind={item.kind}/> }))} onChange={kind => { const value = draftWithKind(draft,kind); if(value!==draft)change(value); }} />
          <label className="field"><span>{t('Timeout (seconds)')}</span><input type="number" min={1} max={3600} placeholder={String(DEFAULT_CONNECTION_TIMEOUT)} value={draft.timeout} onChange={e => change({ timeout: e.target.value })}/></label>
          <label className="settings-check"><input type="checkbox" checked={draft.enabled} onChange={e => change({ enabled: e.target.checked })}/>{t('Enabled')}</label>
          {type?.fields.filter(field=>!(draft.kind==='rest'&&draft.restResources&&field.key==='tables')&&!(field.key==='tables'&&['sqlite','duckdb'].includes(draft.kind)&&!draft.revision)).map(field => draft.kind==='rest' && field.key==='resources' && draft.restResources
            ? <RestResourceFields key={field.key} rows={draft.restResources} onChange={restResources => change({restResources})}/>
            : <label className={`field ${(['lines','json'].includes(field.type)||['dsn','jdbc_url','connection_string','base_url','endpoint_url'].includes(field.key)) ? 'connection-wide' : ''}`} key={field.key}><span>{t(field.label)}{field.required ? ' *' : ''}{field.type === 'secret' && draft.stored.includes(field.key) && <small> · {t('Saved; leave blank to keep')}</small>}</span>
            {field.type==='file'?<>{draft.revision&&draft.values.file_name&&<span>{draft.values.file_name}</span>}<input ref={fileInput} key={`${draft.kind}:${draft.revision}`} type="file" accept={draft.kind==='sqlite'?'.db,.sqlite,.sqlite3':'.db,.duckdb'} onChange={e=>{const file=e.target.files?.[0]||null;setDatabaseFile(file);change({values:{...draft.values,file_name:file?.name||current?.settings.file_name as string||''}});}}/><small>{t(draft.revision?'Upload a replacement file and save. Refreshable datasets update automatically; fixed snapshots stay unchanged.':'Upload a complete database snapshot. Tables are listed after saving; local paths are not used.')}</small></>:['lines','json'].includes(field.type) ? <textarea rows={field.type === 'json' ? 4 : 3} value={draft.values[field.key] || ''} placeholder={connectionPlaceholder(field)} spellCheck={false} onChange={e => change({ values: { ...draft.values, [field.key]: e.target.value } })}/> : <input min={field.type==='number'?1:undefined} max={field.key==='port'?65535:undefined} maxLength={field.type==='secret'?16384:4096} type={field.type === 'secret' ? 'password' : field.type === 'number' ? 'number' : 'text'} autoComplete={field.type === 'secret' ? 'new-password' : 'off'} value={draft.values[field.key] || ''} placeholder={connectionPlaceholder(field)} title={connectionPlaceholder(field) || undefined} onChange={e => change({ values: { ...draft.values, [field.key]: e.target.value } })}/>}
            {draft.kind==='rest'&&field.key==='tables'&&<small>{t('One resource name per line, matching a key in Resource paths. Example: orders')}</small>}
            {draft.kind==='rest'&&field.key==='resources'&&<small>{t('JSON object mapping every allowed resource name to a path starting with /. Do not include a full URL or query string.')}</small>}
          </label>)}
        </fieldset>
        <>
          <details className="connection-help"><summary>{t('Connection setup help')}</summary>{draft.kind!=='rest'&&<p>{t('Allowed tables: one schema.table per line. BigQuery uses project.dataset.table. Credentials are encrypted and never returned by the API.')}</p>}<p>{t('Cloud identities, optional drivers, JDBC JAR files and network access must be provisioned on the API and workers.')}</p>{type?.authentication === 'Deployment identity' && <p>{t('This connector uses the deployment cloud identity.')}</p>}<p>{t('Timeout applies to connection and read operations; SDK behavior and cancellation vary by driver.')}</p></details>
          {type?.driver_available === false && <p className="small-note" role="status">{t('Install the optional Trino driver on the API and workers.')}</p>}
          {validation && <p className="small-note" role="status">{t(validation)}</p>}
          <div className="connection-actions"><button className="button primary" disabled={busy || !!validation || (!dirty && !!draft.revision) || (!catalog.encryption_ready && Object.entries(draft.values).some(([key,value]) => !!value && type?.fields.some(f => f.key === key && f.type === 'secret')))}><Check size={16}/>{t('저장')}</button><button type="button" className="button" disabled={busy || type?.driver_available === false || dirty || !draft.revision || !draft.enabled} onClick={() => void perform(async () => { const scope = await connectionProbe(()=>api<unknown>('/admin/connections/' + encodeURIComponent(draft.alias) + '/test', { ...post({ revision:draft.revision }), signal:controller.current?.signal })); setMessage(`${t('Connection test passed')}: ${t(scope)}. ${t('Verify full extraction by importing the intended dataset.')}`); })}><FlaskConical size={16}/>{t('Test connection')}</button>{!!draft.revision && <IconAction className="connection-delete" icon="delete" label={t('Delete connection')} disabled={busy} onClick={event => {confirmationTrigger.current=event.currentTarget;setRemove(true);}}/>}</div>
          {draft.kind==='rest'&&<p className="small-note">{t('Test connection checks the first resource response headers. It does not preview JSON rows or verify full extraction. Import the intended resource in Data management to inspect its data.')}</p>}{busy && <p role="status">{t('Working…')}</p>}{dirty && <p className="small-note">{t('Save changes before testing.')}</p>}
          {remove && <div className="settings-confirm" role="alert"><p>{t('Delete this connection? Imported snapshots remain available. Connections used by online dataset registrations cannot be deleted; disable them instead.')}</p><button type="button" className="button" onClick={() => {setRemove(false);restoreConfirmationFocus();}}>{t('취소')}</button><button type="button" className="button danger" disabled={busy} onClick={() => void perform(async () => { await api('/admin/connections/' + encodeURIComponent(draft.alias), { ...post({revision:draft.revision}), method:'DELETE', signal:controller.current?.signal }); setDraft(null); setRemove(false); await load(); window.dispatchEvent(new Event('prism:connections-changed')); setMessage(t('Connection deleted.')); })}>{t('Delete connection')}</button></div>}
        </>
      </form>}
    </>}
  </section>;
}
