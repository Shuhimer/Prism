import {useId,useState} from 'react';
import {ChevronDown,RefreshCw} from 'lucide-react';
import {api,post} from '../../api';
import {t} from '../../i18n';
import '../inputs/actionDisclosure.css';
export function RenewablePreparation({datasetId,onCreated}:{datasetId:string;onCreated:()=>Promise<void>}){
 const [open,setOpen]=useState(false),[seconds,setSeconds]=useState(60),[consent,setConsent]=useState(false),[busy,setBusy]=useState(false),[message,setMessage]=useState(''),[error,setError]=useState('');
 const hintId=useId();
 const valid=Number.isInteger(seconds)&&seconds>=60&&seconds<=2592000;
 async function save(){if(!valid||!consent||busy)return;setBusy(true);setMessage('');setError('');try{await api('/managed-sources/from-preparation',post({dataset_id:datasetId,refresh_interval_seconds:seconds}));await onCreated();setConsent(false);setOpen(false);setMessage(t('Renewable preparation dataset created. The original snapshot is unchanged.'));}catch(e){setError(e instanceof Error?e.message:t('Request failed.'));}finally{setBusy(false);}}
 return <><details className="action-disclosure" open={open} onToggle={e=>setOpen(e.currentTarget.open)}><summary><RefreshCw size={16} aria-hidden="true"/>{t('Automatically rebuild preparation')}<ChevronDown size={15} aria-hidden="true"/></summary><div className="action-disclosure-body"><p className="small-note">{t('Create a renewable copy. Failed builds keep the last successful result.')}</p><label className="field"><span>{t('Input check interval (seconds)')}</span><input aria-label={t('Input check interval (seconds)')} aria-describedby={hintId} type="number" min={60} max={2592000} required value={seconds} aria-invalid={!valid} onChange={e=>setSeconds(Number(e.target.value))}/><small id={hintId}>{t('60 seconds to 30 days. Inputs are checked for new versions.')}</small></label><label className="settings-check"><input type="checkbox" checked={consent} disabled={busy} onChange={e=>setConsent(e.target.checked)}/><span>{t('Repeat the saved recipe using updated inputs. Preserve the original snapshot.')}</span></label><button type="button" className="button" disabled={busy||!consent||!valid} onClick={()=>void save()}>{busy?t('Creating…'):t('Create renewable dataset')}</button>{error&&<p className="small-note" role="alert">{error}</p>}</div></details>{message&&<p className="small-note" role="status">{message}</p>}</>;
}
