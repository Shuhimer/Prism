import { useEffect, useState } from 'react';
import { applyProfile, withPendingTheme, type Profile } from '../../preferences';
import { api } from '../../api';
import { applyTheme } from '../../ThemeToggle';
import { Dashboard } from '../../Dashboard';
import { DatasetVersions } from '../../DatasetVersions';
import { datasetVersionKey } from '../../managedSources';
import { t, useLocale } from '../../i18n';
import type { Board, DatasetInfo } from '../../types';
import { homeHref } from './workspaceUrl';
import './home.css';

/** Viewing a report never mounts the editor or its autosave/agent state. */
export function ReportHome(){
  useLocale();
  const [board,setBoard]=useState<Board>();
  const [datasets,setDatasets]=useState<DatasetInfo[]>([]);
  const [error,setError]=useState('');
  const [retry,setRetry]=useState(0);
  const [cluster,setCluster]=useState(false);
  const [scope,setScope]=useState('');
  const [returnHref,setReturnHref]=useState('/');
  useEffect(()=>{
    const controller=new AbortController();const signal=controller.signal;
    const params=new URLSearchParams(location.search);const grant=params.get('shared');const id=grant||params.get('board');
    let inFlight=false;
    async function load(){
      if(inFlight||signal.aborted)return;inFlight=true;
      let verifiedWorkspace='';
      try{
        const profile=withPendingTheme(await api<Profile>('/me',{signal}));
        if(signal.aborted)return;
        verifiedWorkspace=profile.workspace;
        applyProfile(profile);
        applyTheme(profile.preferences.theme==='system'?null:profile.preferences.theme);
        const capability=await api<{mode:string}>('/capabilities',{signal});
        const value=grant?await api<Board>('/shared-dashboards/'+encodeURIComponent(grant),{signal}):(await api<Board[]>('/dashboards',{signal})).find(b=>b.id===id);
        if(!value)throw new Error(t('Dashboard unavailable. Return home to choose another.'));
        const rows=grant?[]:await api<DatasetInfo[]>('/datasets',{signal});
        if(signal.aborted)return;
        setScope(JSON.stringify([profile.workspace,profile.subject]));
        setBoard({...value,role:'viewer',widgets:value.widgets.map(w=>grant?{...w,sharedBoardId:grant}:w)});setDatasets(rows);setCluster(capability.mode==='cluster');setError('');
      }catch(e){if(!signal.aborted){setBoard(undefined);setError(e instanceof Error?e.message:String(e));}}
      finally{if(!signal.aborted)setReturnHref(homeHref(verifiedWorkspace));inFlight=false;}
    }
    void load();const timer=setInterval(()=>{if(!document.hidden)void load();},30000);
    return()=>{controller.abort();clearInterval(timer);};
  },[retry]);
  return <main className="home-report presenting">
    {error?<div role="alert" className="error-banner">{error}<button className="button" onClick={()=>setRetry(v=>v+1)}>{t('다시 시도')}</button><a className="button" href={returnHref}>{t('Home')}</a></div>:!board?<p role="status">{t('불러오는 중')}</p>:<DatasetVersions.Provider value={Object.fromEntries(datasets.map(d=>[d.id,datasetVersionKey(d)]))}><Dashboard key={scope} board={board} datasets={datasets} shared={cluster} presenting returnLabel={t('Back to home')} onPresentingChange={()=>location.assign(returnHref)} update={()=>{}} add={()=>{}} create={()=>{}}/></DatasetVersions.Provider>}
  </main>;
}
