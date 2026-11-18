import { useEffect, useRef, useState } from 'react';
import { ArrowRight, FolderOpen, LayoutDashboard, Plus, Search } from 'lucide-react';
import { api, post } from '../../api';
import { t, useLocale } from '../../i18n';
import {WidgetGlyph, widgetTitle} from '../dashboards/WidgetGlyph';
import { ThemeToggle } from '../../ThemeToggle';
import type { Board } from '../../types';
import { workspaceHref } from './workspaceUrl';
import './home.css';

type Workspace = { id: string; name: string; available: boolean };
type Directory = { workspaces: Workspace[]; current: string; can_create: boolean; mode: string };
export function Home() {
  useLocale();
  const [directory,setDirectory]=useState<Directory>();
  const [selected,setSelected]=useState('');
  const [boards,setBoards]=useState<Board[]>([]);
  const [loadedWorkspace,setLoadedWorkspace]=useState('');
  const [search,setSearch]=useState('');
  const [name,setName]=useState('');
  const [creating,setCreating]=useState(false);
  const [showCreate,setShowCreate]=useState(false);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState('');
  const [boardError,setBoardError]=useState('');
  const [retry,setRetry]=useState(0);
  useEffect(()=>{
    const controller=new AbortController();setError('');
    api<Directory>('/workspaces',{signal:controller.signal}).then(value=>{
      setDirectory(value);setSelected(previous=>value.workspaces.some(w=>w.id===previous&&w.available)?previous:value.workspaces.find(w=>w.id===value.current&&w.available)?.id||value.workspaces.find(w=>w.available)?.id||'');
    }).catch(e=>{if(!controller.signal.aborted)setError(e.message);});
    return()=>controller.abort();
  },[retry]);
  useEffect(()=>{
    const controller=new AbortController();setBoards([]);setBoardError('');
    if(!selected||!directory){setLoading(false);return;}
    setLoading(true);
    const suffix='?__workspace='+encodeURIComponent(selected);
    Promise.all([api<Board[]>('/dashboards'+suffix,{signal:controller.signal}),directory.mode==='cluster'?api<Board[]>('/shared-dashboards'+suffix,{signal:controller.signal}):Promise.resolve([] as Board[])]).then(([owned,incoming])=>{if(!controller.signal.aborted){setBoards([...owned,...incoming.map(b=>({...b,shared:true}))]);setLoadedWorkspace(selected);}}).catch(e=>{if(!controller.signal.aborted)setBoardError(e.message);}).finally(()=>{if(!controller.signal.aborted)setLoading(false);});
    return()=>controller.abort();
  },[selected,directory,retry]);
  const createPending=useRef(false);
  async function create(){
    if(createPending.current||!name.trim())return;
    createPending.current=true;
    setCreating(true);setError('');
    try{const workspace=await api<Workspace>('/workspaces',post({name:name.trim()}));setSelected(workspace.id);setName('');setShowCreate(false);setRetry(v=>v+1);}
    catch(e){setError(e instanceof Error?e.message:String(e));}
    finally{createPending.current=false;setCreating(false);}
  }
  const active=directory?.workspaces.find(w=>w.id===selected);
  const listed=(loadedWorkspace===selected?boards:[]).filter(b=>b.name.toLocaleLowerCase().includes(search.toLocaleLowerCase()));
  return <main className="home-page">
    <header className="home-header"><a href="/" className="home-brand">prism<span>.</span></a><ThemeToggle/></header>
    <section className="home-intro"><h1>{t('Home')}</h1><p>{t('Choose a workspace to analyze data, or open a dashboard to view it.')}</p></section>
    {error&&<div role="alert" className="error-banner">{error}<button className="button" onClick={()=>setRetry(v=>v+1)}>{t('다시 시도')}</button></div>}
    {!directory&&!error&&<p role="status">{t('불러오는 중')}</p>}
    {directory&&<>
      <section aria-labelledby="home-workspaces"><div className="home-section-heading"><h2 id="home-workspaces">{t('Workspaces')}</h2>{directory.can_create&&<button className="button" aria-expanded={showCreate} disabled={creating} onClick={()=>setShowCreate(v=>!v)}><Plus size={16}/>{t('New workspace')}</button>}</div>
        {showCreate&&<form className="home-create" onSubmit={e=>{e.preventDefault();void create();}}><label className="field"><span>{t('Workspace name')}</span><input autoFocus value={name} onChange={e=>setName(e.target.value)} maxLength={80} required disabled={creating}/></label><button type="submit" className="button primary" disabled={creating||!name.trim()}>{t('Create workspace')}</button><button type="button" className="button" disabled={creating} onClick={()=>setShowCreate(false)}>{t('취소')}</button></form>}
        <div className="home-workspaces">{directory.workspaces.map(workspace=><article key={workspace.id} className={selected===workspace.id?'selected':''}><button className="home-workspace-select" aria-pressed={selected===workspace.id} disabled={!workspace.available} onClick={()=>setSelected(workspace.id)}><FolderOpen size={22}/><span><strong>{workspace.name}</strong><small>{workspace.available?t('Select to browse dashboards'):t('Access suspended')}</small></span></button>{workspace.available&&<a className={selected===workspace.id ? "button primary" : "button"} href={workspaceHref(workspace.id)}>{t('Open workspace')}<ArrowRight size={15}/></a>}</article>)}</div>
      </section>
      <section aria-labelledby="home-dashboards"><div className="home-section-heading"><div><h2 id="home-dashboards">{t('Dashboards')}</h2><p>{active?.name} · {t('View and filter without editing.')}</p></div>{(boards.length>0||!!search)&&<label className="home-search"><Search size={17}/><input type="search" aria-label={t('Search dashboards')} placeholder={t('Search dashboards')} value={search} onChange={e=>setSearch(e.target.value)}/></label>}</div>
        {loading?<p role="status">{t('불러오는 중')}</p>:boardError?<div className="error-banner" role="alert">{boardError}<button className="button" onClick={()=>setRetry(v=>v+1)}>{t('다시 시도')}</button></div>:<div className="home-dashboards">{listed.map(board=><a key={(board.shared?'shared:':'')+board.id} className="home-board" href={workspaceHref(selected,board.id,board.shared)}><div className="home-board-preview" aria-hidden="true">{board.widgets.filter(w=>w.placed!==false).slice(0,6).map(w=><span key={w.id}><WidgetGlyph widget={w} size={16}/>{widgetTitle(w)}</span>)}</div><div className="home-board-title"><LayoutDashboard size={19}/><h3>{board.name}</h3><ArrowRight size={17}/></div><small>{t('View dashboard')} · {board.widgets.filter(widget=>widget.placed!==false).length} {t('widgets')}</small></a>)}</div>}
        {!loading&&!boardError&&!listed.length&&<p className="home-empty">{boards.length?t('No matching dashboards.'):t('No dashboards yet. Create one in the workspace.')}</p>}
      </section>
    </>}
  </main>;
}
