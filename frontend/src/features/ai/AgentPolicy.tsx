import {useSettingsDraft} from '../settings/SettingsDraftContext';
import { useEffect, useRef, useState } from 'react';
import { api } from '../../api';
import { t } from '../../i18n';

type Policy = { allow_personal_models:boolean; restrict_destinations:boolean; approved_origins:string[]; revision:number; run_retention_days:number; run_max_calls:number|null; run_max_tokens:number|null; can_manage:boolean };

export function AgentPolicy({onChanged}:{onChanged?:()=>void}) {
  const [policy,setPolicy]=useState<Policy|null>(null);
  const [origins,setOrigins]=useState('');
  const [busy,setBusy]=useState(false),[loading,setLoading]=useState(true);
  const saving=useRef(false),baseline=useRef<{policy:Policy;origins:string}|null>(null);
  const dirty=!!policy&&!!baseline.current&&JSON.stringify([policy,origins])!==JSON.stringify([baseline.current.policy,baseline.current.origins]);
  function discard(){if(baseline.current){setPolicy(baseline.current.policy);setOrigins(baseline.current.origins);}setMessage('');setFailed(false);}
  useSettingsDraft({dirty,busy,discard});
  const validNumber=(value:number,min:number,max:number)=>Number.isInteger(value)&&value>=min&&value<=max;
  const valid=!!policy&&validNumber(policy.run_retention_days,1,3650)&&(policy.run_max_calls===null||validNumber(policy.run_max_calls,1,1000))&&(policy.run_max_tokens===null||validNumber(policy.run_max_tokens,10000,100000000));
  const [message,setMessage]=useState('');
  const [failed,setFailed]=useState(false);
  const [reload,setReload]=useState(0);
  useEffect(()=>{
    const controller=new AbortController();setLoading(true);
    api<Policy>('/ai-models/policy',{signal:controller.signal}).then(value=>{if(controller.signal.aborted)return;baseline.current={policy:value,origins:value.approved_origins.join('\n')};setPolicy(value);setOrigins(baseline.current.origins);setFailed(false);})
      .catch(()=>{if(!controller.signal.aborted){setFailed(true);setMessage(t('AI policy could not be loaded.'));}}).finally(()=>{if(!controller.signal.aborted)setLoading(false);});
    return ()=>controller.abort();
  },[reload]);
  async function save(){
    if(!policy||saving.current||loading||!valid)return;
    saving.current=true;setBusy(true);setMessage('');setFailed(false);
    try {
      const {can_manage,...body}=policy;
      const updated=await api<Policy>('/ai-models/policy',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({...body,approved_origins:origins.split(/[\n,]/).map(value=>value.trim()).filter(Boolean)})});
      baseline.current={policy:updated,origins:updated.approved_origins.join('\n')};setPolicy(updated);setOrigins(baseline.current.origins);setMessage(t('AI policy saved. New calls use this policy.'));onChanged?.();
    }catch{setFailed(true);setMessage(t('AI policy could not be saved. Check the origins and reload if another administrator changed the policy.'));}
    finally{saving.current=false;setBusy(false);}
  }
  if(!policy)return failed?<p className="agent-models-note" role="alert">{message} <button className="text-button" onClick={()=>setReload(value=>value+1)}>{t('새로고침')}</button></p>:null;
  return <details className="agent-models-evidence"><summary>{t('Workspace AI access policy')}</summary>
    <p className="agent-models-note">{t('Controls personal models and destinations for model discovery, checks and AI requests. Existing models are preserved. Private network access still requires the server host allowlist.')}</p>
    <p className="agent-models-note">{t(policy.can_manage?'You can edit AI policy as a workspace administrator.':'Only workspace administrators can edit AI policy. AI delegates can manage shared models.')}</p>
    <fieldset disabled={!policy.can_manage||busy||loading} style={{border:0,padding:0,minWidth:0}}>
      <label className="agent-models-check"><input type="checkbox" checked={policy.allow_personal_models} onChange={event=>setPolicy({...policy,allow_personal_models:event.target.checked})}/>{t('Allow personal AI models')}</label>
      <label className="agent-models-check"><input type="checkbox" checked={policy.restrict_destinations} onChange={event=>setPolicy({...policy,restrict_destinations:event.target.checked})}/>{t('Only allow approved destinations')}</label>
      {policy.restrict_destinations&&<label className="field"><span>{t('Approved origins')}</span><textarea rows={3} value={origins} maxLength={205000} placeholder={'https://models.example.com\nhttp://inference.internal:8000'} onChange={event=>setOrigins(event.target.value)}/><small>{t('One exact HTTP/HTTPS origin per line, including a custom port. No API path or wildcard. An empty list blocks all AI destinations.')}</small></label>}
      <div className="agent-models-form-row">
        <label className="field"><span>{t('Agent history retention (days)')}</span><input type="number" min={1} max={3650} aria-invalid={!validNumber(policy.run_retention_days,1,3650)||undefined} required value={policy.run_retention_days} onChange={event=>setPolicy({...policy,run_retention_days:Number(event.target.value)})}/></label>
        <label className="field"><span>{t('Maximum model calls per run')}</span><input type="number" min={1} max={1000} aria-invalid={!(policy.run_max_calls===null||validNumber(policy.run_max_calls,1,1000))||undefined} placeholder={t('Unlimited')} value={policy.run_max_calls??''} onChange={event=>setPolicy({...policy,run_max_calls:event.target.value===''?null:Number(event.target.value)})}/></label>
        <label className="field"><span>{t('Maximum tokens per run')}</span><input type="number" min={10000} max={100000000} aria-invalid={!(policy.run_max_tokens===null||validNumber(policy.run_max_tokens,10000,100000000))||undefined} placeholder={t('Unlimited')} value={policy.run_max_tokens??''} onChange={event=>setPolicy({...policy,run_max_tokens:event.target.value===''?null:Number(event.target.value)})}/></label>
      </div><p className="agent-models-note">{t('Run budgets include summarization. History retention applies to inactive runs; active runs are excluded.')}</p>
      {policy.can_manage&&<button type="button" className="button" onClick={()=>void save()} disabled={busy||loading||!valid}>{t('Save AI policy')}</button>}
    </fieldset>
    {policy.can_manage&&<button type="button" className="text-button" disabled={busy||loading||dirty} onClick={()=>setReload(value=>value+1)}>{t('새로고침')}</button>}
    {policy.can_manage&&dirty&&<button type="button" className="text-button" disabled={busy||loading} onClick={discard}>{t('Discard changes')}</button>}
    {!valid&&<p className="agent-models-note" role="status">{t('Enter a valid number.')}</p>}
    {message&&<p className="agent-models-note" role={failed?'alert':'status'}>{message}</p>}
  </details>;
}
