import {HelpTip} from '../inputs/HelpTip';
import {useEffect,useLayoutEffect,useMemo,useRef,useState} from 'react';
import {ReactFlow,useReactFlow,useNodesInitialized,useStore,Background,Controls,MarkerType,applyNodeChanges} from '@xyflow/react';
import {Plus,Save,Sparkles,Trash2,RotateCcw,Network,GitMerge,Workflow} from 'lucide-react';
import {api,post} from '../../api';
import {SelectField} from '../../components';
import {t} from '../../i18n';
import {uuid,type Dataset,type DatasetInfo} from '../../types';
import {relationshipProblem,relationshipPosition,type Relationship,type RelationshipGraph} from './model';
import '@xyflow/react/dist/style.css';
import './relationships.css';
import {DatasetNode,type DatasetCard as Card} from './DatasetNode';
import {RelationshipSuggestions,type RelationshipCandidate as Candidate} from './RelationshipSuggestions';
import {WorkspaceConnections} from './WorkspaceConnections';
import {ConnectedAnalysis} from './ConnectedAnalysis';
import {KeyEvidence} from './KeyEvidence';
function FitNodes({count,active,ready}:{count:number;active:boolean;ready:boolean}){
 const {fitView}=useReactFlow();
 const initialized=useNodesInitialized();
 const width=useStore(state=>state.width),height=useStore(state=>state.height);
 // Observe layout and readiness only. Panning, dragging and unrelated renders
 // must not snap the user's viewport back to the initial overview.
 useEffect(()=>{
  if(!active||!ready||!initialized||!count||width<=0||height<=0)return;
  const timer=setTimeout(()=>void fitView({padding:.12,minZoom:.05,maxZoom:1}),80);
  return()=>clearTimeout(timer);
 },[count,active,ready,initialized,width,height,fitView]);
 return null;
}
const nodeTypes={dataset:DatasetNode};
type DatasetSchema=Pick<Dataset,'id'|'name'|'rows'|'columns'>;
const empty:RelationshipGraph={revision:0,relationships:[],positions:{}};
export function RelationshipModel({datasets,active=true,onCreated,onManage}:{datasets:DatasetInfo[];active?:boolean;onCreated:(value:Dataset)=>Promise<void>;onManage:()=>void}){
 const [view,setView]=useState<'model'|'discovery'|'analysis'>('model');
 const [graph,setGraph]=useState<RelationshipGraph>(empty),[loaded,setLoaded]=useState(false),[dirty,setDirty]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState('');
 const [profiles,setProfiles]=useState<Record<string,DatasetSchema>>({}),[nodes,setNodes]=useState<Card[]>([]),[addId,setAddId]=useState(''),[draft,setDraft]=useState<Relationship|null>(null),[suggestions,setSuggestions]=useState<Candidate[]>([]);
 const action=useRef<AbortController|null>(null),locked=useRef(false),inspector=useRef<HTMLElement>(null);
 useLayoutEffect(()=>{if(inspector.current){inspector.current.scrollTop=0;if(draft&&window.matchMedia('(max-width:1050px)').matches)inspector.current.scrollIntoView({block:'start',behavior:'smooth'});}},[draft?.id]);
 const [discard,setDiscard]=useState(false),[pendingDraft,setPendingDraft]=useState<Relationship|null>(null);
 const draftBaseline=useRef('');
 const [profileErrors,setProfileErrors]=useState<Record<string,string>>({}),[profileRetry,setProfileRetry]=useState(0);
 const profileVersions=useRef<Record<string,string>>({});
 function change(value:RelationshipGraph){if(locked.current)return;setGraph(value);setDirty(true);setNotice('');const retained=new Set([...Object.keys(value.positions),...value.relationships.flatMap(edge=>[edge.source,edge.target])]);setSuggestions(items=>items.filter(item=>retained.has(item.source)&&retained.has(item.target)&&!relationshipProblem(value,item,profiles)));}
 async function perform(task:(signal:AbortSignal)=>Promise<void>){
  if(locked.current)return;locked.current=true;const controller=new AbortController();action.current=controller;setBusy(true);setError('');
  try{await task(controller.signal);}catch(reason){if(!controller.signal.aborted)setError(reason instanceof Error?reason.message:String(reason));}
  finally{if(action.current===controller){locked.current=false;if(!controller.signal.aborted)setBusy(false);}}
 }
 async function load(refreshProfiles=true){await perform(async signal=>{const value=await api<RelationshipGraph>('/relationships',{signal});if(signal.aborted)return;setGraph(value);setDirty(false);setDraft(null);setSuggestions([]);setDiscard(false);setPendingDraft(null);setLoaded(true);if(refreshProfiles){profileVersions.current={};setProfileRetry(value=>value+1);}setNotice('');});}
 useEffect(()=>{locked.current=false;void load();return()=>{action.current?.abort();locked.current=false;};},[]);
 const previousActive=useRef(active);
 useEffect(()=>{const returning=active&&!previousActive.current;previousActive.current=active;if(returning&&loaded&&!dirty&&!draft)void load(false);},[active]);
 useEffect(()=>{if(!dirty&&!draft)return;const warn=(event:BeforeUnloadEvent)=>event.preventDefault();window.addEventListener('beforeunload',warn);return()=>window.removeEventListener('beforeunload',warn);},[dirty,draft]);
 function openDraft(value:Relationship){if(locked.current)return;if(draft&&JSON.stringify(draft)!==draftBaseline.current){setPendingDraft(value);return;}draftBaseline.current=JSON.stringify(value);setDraft(value);}
 function acceptDraft(value:Relationship){if(locked.current)return;draftBaseline.current=JSON.stringify(value);setDraft(value);setPendingDraft(null);}
 const ids=useMemo(()=>[...new Set([...Object.keys(graph.positions),...graph.relationships.flatMap(e=>[e.source,e.target])])], [graph.positions,graph.relationships]);
 const profileKey=JSON.stringify(ids.map(id=>{const item=datasets.find(value=>value.id===id);return [id,item?.created_at,item?.rows,item?.managed_source?.current_version_id];}));
 useEffect(()=>{
  const controller=new AbortController();
  const available=ids.filter(id=>datasets.some(item=>item.id===id));
  const versions=Object.fromEntries(available.map(id=>{const item=datasets.find(value=>value.id===id)!;return [id,JSON.stringify([item.created_at,item.rows,item.managed_source?.current_version_id])];}));
  const pending=available.filter(id=>!profiles[id]||profileVersions.current[id]!==versions[id]);
  setProfiles(previous=>Object.fromEntries(Object.entries(previous).filter(([id])=>available.includes(id)&&!pending.includes(id))));
  setProfileErrors(previous=>Object.fromEntries(Object.entries(previous).filter(([id])=>available.includes(id)&&!pending.includes(id))));
  // Publish each schema independently: a slow source must not hide ready neighbors.
  for(const id of pending)void (async()=>{
   try{
    const value=await api<DatasetSchema>(`/datasets/${id}/schema`,{signal:controller.signal});
    if(controller.signal.aborted)return;
    profileVersions.current[id]=versions[id];
    setProfiles(previous=>({...previous,[id]:value}));
   }catch(reason){
    if(!controller.signal.aborted)setProfileErrors(previous=>({...previous,[id]:String(reason)}));
   }
  })();
  return()=>controller.abort();
 },[profileKey,profileRetry]);
 useEffect(()=>{setNodes(previous=>ids.map((id,index)=>({...(previous.find(node=>node.id===id)||{}),id,type:'dataset',position:graph.positions[id]||{x:(index%3)*400,y:Math.floor(index/3)*290},data:{name:datasets.find(item=>item.id===id)?.name||id,columns:profiles[id]?.columns||[],unavailable:!datasets.some(item=>item.id===id),loading:!profiles[id]&&!profileErrors[id],error:profileErrors[id]||'',retry:()=>{delete profileVersions.current[id];setProfileRetry(value=>value+1);}}})));
 },[ids,graph.positions,profiles,profileErrors,datasets]);
 const options=ids.filter(id=>profiles[id]).map(id=>({value:id,label:profiles[id].name}));
 const startSource=datasets.find(item=>item.id===addId)||datasets[0];
 const startTarget=datasets.find(item=>item.id!==startSource?.id);
 function startModel(){
  if(locked.current||!loaded)return;
  const first=startSource,second=startTarget;
  if(!first||!second)return;
  change({...graph,positions:{...graph.positions,[first.id]:{x:0,y:0},[second.id]:{x:400,y:0}}});setAddId('');
 }
 function begin(source=options[0]?.value||'',target=options[1]?.value||''){openDraft({id:uuid(),source,target,keys:[{source:'',target:''}],direction:'forward',cardinality:'one_to_many'});}
 const invalid=draft?relationshipProblem(graph,draft,profiles):'';
 function apply(){if(locked.current||!draft||invalid)return;change({...graph,relationships:[...graph.relationships.filter(e=>e.id!==draft.id),draft]});setDraft(null);setSuggestions(items=>items.filter(e=>e.id!==draft.id));}
 async function save(){if(!loaded||!dirty||draft)return;await perform(async signal=>{const value=await api<RelationshipGraph>('/relationships',{...post(graph),method:'PUT',signal});if(signal.aborted)return;setGraph(value);setDirty(false);setNotice(t('Relationships saved. Dashboard linking is ready.'));window.dispatchEvent(new Event('prism-relationships-change'));});}
 async function recommend(){await perform(async signal=>{const value=await api<{recommendations:Candidate[]}>('/relationships/recommendations',{...post({dataset_ids:ids}),signal});if(signal.aborted)return;const recommendations=value.recommendations.filter(candidate=>!relationshipProblem(graph,candidate,profiles));setSuggestions(recommendations);setNotice(recommendations.length?'':t('No matching key candidates. Add a relationship manually.'));});}
 function reviewCandidate(candidate:Relationship){
  if(locked.current||draft)return;
  const positions={...graph.positions};let count=ids.length;
  for(const id of [candidate.source,candidate.target])if(!ids.includes(id)){positions[id]={x:(count%3)*400,y:Math.floor(count/3)*290};count++;}
  if(count>100){setError(t('A relationship model supports up to 100 datasets.'));return;}
  change({...graph,positions});openDraft(candidate);setView('model');
 }
 const edges=graph.relationships.map(e=>({id:e.id,source:e.source,target:e.target,sourceHandle:`source-${(graph.positions[e.source]?.x||0)<=(graph.positions[e.target]?.x||0)?"right":"left"}`,targetHandle:`target-${(graph.positions[e.source]?.x||0)<=(graph.positions[e.target]?.x||0)?"left":"right"}`,markerEnd:e.direction!=='reverse'?{type:MarkerType.ArrowClosed}:undefined,markerStart:e.direction!=='forward'?{type:MarkerType.ArrowClosed}:undefined,label:e.keys.map(k=>k.source===k.target?k.source:`${k.source} = ${k.target}`).join(' · '),style:{stroke:'var(--accent)',strokeWidth:2},labelStyle:{fill:'var(--text)'},labelBgStyle:{fill:'var(--surface)'}}));
 return <section className="relationship-model">
 <div className="relationship-views segmented" role="group" aria-label={t('Relationship views')}><button type="button" aria-pressed={view==='model'} className={view==='model'?'active':''} disabled={busy||!!draft} onClick={()=>setView('model')}><Workflow size={15}/>{t('관계 모델')}</button><button type="button" aria-pressed={view==='discovery'} className={view==='discovery'?'active':''} disabled={busy||!!draft||datasets.length<2} title={datasets.length<2?t('Add at least two datasets to create a relationship.'):undefined} onClick={()=>setView('discovery')}><Network size={15}/>{t('Workspace connections')}</button><button type="button" aria-pressed={view==='analysis'} className={view==='analysis'?'active':''} disabled={busy||!!draft||datasets.length<2} title={datasets.length<2?t('Add at least two datasets to create a relationship.'):undefined} onClick={()=>setView('analysis')}><GitMerge size={15}/>{t('Connected analysis')}</button></div>
 <WorkspaceConnections datasets={datasets} revision={graph.revision} active={active&&loaded} visible={view==='discovery'} disabled={busy||!!draft} onReview={reviewCandidate}/>
 {view==='analysis'&&<ConnectedAnalysis datasets={datasets} graph={graph} dirty={dirty||!!draft||!loaded} onCreated={onCreated}/>}
 <div hidden={view!=='model'}>
 {(ids.length>0||datasets.length>1)&&<div className="relationship-toolbar">{datasets.some(d=>!ids.includes(d.id))&&<div className="relationship-add-dataset"><SelectField label={t('데이터셋 추가')} searchable value={addId} onChange={setAddId} options={datasets.filter(d=>!ids.includes(d.id)).map(d=>({value:d.id,label:d.name}))}/><button className="button" disabled={!loaded||!addId||ids.length>=100||busy} onClick={()=>{change({...graph,positions:{...graph.positions,[addId]:{x:(ids.length%3)*400,y:Math.floor(ids.length/3)*290}}});setAddId('');}}><Plus size={15}/>{t('추가')}</button></div>}<div className="relationship-model-actions"><button className="button" disabled={!loaded||options.length<2||busy} onClick={()=>begin()}>{t('관계 추가')}</button><button className="button" disabled={!loaded||ids.length<2||ids.length>30||options.length!==ids.length||busy||!!draft} onClick={()=>void recommend()}><Sparkles size={15}/>{t('관계 추천')}</button><button className="button primary" disabled={!loaded||!dirty||busy||!!draft} onClick={()=>void save()}><Save size={15}/>{t('저장')}</button><button className="icon-button" aria-label={t('다시 불러오기')} title={t('다시 불러오기')} disabled={busy} onClick={()=>{if(dirty||draft)setDiscard(true);else void load();}}><RotateCcw size={16}/></button>{dirty&&<span role="status">{t('저장되지 않은 변경')}</span>}</div></div>}
 {busy&&<p role="status">{t('Working…')}</p>}
 {discard&&<div className="relation-confirm" role="alert"><p>{t('Discard unsaved relationship changes and reload?')}</p><button type="button" className="button" disabled={busy} onClick={()=>setDiscard(false)}>{t('계속 편집')}</button><button type="button" className="button danger" disabled={busy} onClick={()=>void load()}>{t('Discard changes')}</button></div>}
 {pendingDraft&&<div className="relation-confirm" role="alert"><p>{t('Discard current mapping changes?')}</p><button type="button" className="button" onClick={()=>setPendingDraft(null)}>{t('계속 편집')}</button><button type="button" className="button" onClick={()=>acceptDraft(pendingDraft)}>{t('Discard changes')}</button></div>}
 {draft&&<p className="small-note" role="status">{t('Apply or cancel the mapping before saving the model.')}</p>}
 {error&&<p className="relationship-error" role="alert">{t(error)}{!loaded&&ids.length===0&&datasets.length<2&&<button type="button" className="text-button" disabled={busy} onClick={()=>void load()}>{t('다시 불러오기')}</button>}</p>}{notice&&<p role="status">{notice}</p>}
 {loaded&&!ids.length?<section className="relationship-get-started" aria-labelledby="relationship-start-title"><Network size={30} aria-hidden="true"/><h2 id="relationship-start-title">{t('Connect datasets through shared columns')}</h2><p>{t('Relationships let dashboard filters work across datasets without merging their rows.')}</p>
 {datasets.length<2?<><p className="relationship-start-step">{datasets.length===0?t('Add at least two datasets to create a relationship.'):t('You have one dataset. Add another with a shared column, such as a customer or product ID.')}</p><button type="button" className="button primary" onClick={onManage}><Plus size={16}/>{datasets.length===0?t('Add your first dataset'):t('Add another dataset')}</button></>:<><p className="relationship-start-step">{t('Start by adding two datasets to the canvas. Then choose the columns that connect them.')}</p><div className="relationship-start-sources">{[startSource,startTarget].filter((item):item is DatasetInfo=>!!item).map(item=><span key={item.id}>{item.name}</span>)}</div><div className="button-row"><button type="button" className="button primary" disabled={busy} onClick={startModel}><Plus size={16}/>{t('Add these datasets to canvas')}</button><button type="button" className="text-button" disabled={busy} onClick={onManage}>{t('데이터셋 관리')}</button></div></>}
 </section>:<>{loaded&&ids.length===1&&<p className="relationship-next-step">{t('Add a second dataset to connect shared columns.')}{datasets.length<2&&<button type="button" className="text-button" disabled={busy} onClick={onManage}>{t('Add another dataset')}</button>}</p>}<div className="relationship-workbench"><div className="relationship-canvas" aria-label={t('데이터 관계 다이어그램')}>
 <ReactFlow nodesDraggable={!busy} nodesConnectable={!busy} elementsSelectable={!busy} connectionRadius={36} connectOnClick nodes={nodes} edges={edges} nodeTypes={nodeTypes} onNodesChange={changes=>setNodes(current=>applyNodeChanges(changes,current))} onNodeDragStop={(_,node)=>change({...graph,positions:{...graph.positions,[node.id]:relationshipPosition(node.position)}})} onConnect={connection=>begin(connection.source,connection.target)} onEdgeClick={(_,edge)=>{const value=graph.relationships.find(item=>item.id===edge.id);if(value)openDraft(value);}} fitView minZoom={.05} maxZoom={1.5} deleteKeyCode={null}><FitNodes count={nodes.length} active={active&&view==='model'} ready={ids.every(id=>!!profiles[id]||!!profileErrors[id]||!datasets.some(item=>item.id===id))}/><Background/><Controls/></ReactFlow></div>
 <aside ref={inspector} className="relationship-inspector"><fieldset className="relationship-inspector-fields" disabled={busy}>{draft?<><h2>{t('연결 컬럼 매핑')}</h2><SelectField searchable label={t('원본 데이터셋')} value={draft.source} options={options} onChange={source=>setDraft({...draft,source,keys:[{source:'',target:''}]})}/><SelectField searchable label={t('대상 데이터셋')} value={draft.target} options={options} onChange={target=>setDraft({...draft,target,keys:[{source:'',target:''}]})}/>{draft.keys.map((key,i)=><div className="relation-key" key={i}><SelectField searchable label={`${t('원본 컬럼')} ${i+1}`} value={key.source} options={(profiles[draft.source]?.columns||[]).map(c=>({value:c.name,label:`${c.name} · ${c.dtype}`}))} onChange={source=>setDraft({...draft,keys:draft.keys.map((k,n)=>n===i?{...k,source}:k)})}/><SelectField searchable label={`${t('대상 컬럼')} ${i+1}`} value={key.target} options={(profiles[draft.target]?.columns||[]).map(c=>({value:c.name,label:`${c.name} · ${c.dtype}`}))} onChange={target=>setDraft({...draft,keys:draft.keys.map((k,n)=>n===i?{...k,target}:k)})}/>{draft.keys.length>1&&<button className="icon-button" aria-label={`${t('키 삭제')} ${i+1}`} onClick={()=>setDraft({...draft,keys:draft.keys.filter((_,n)=>n!==i)})}><Trash2 size={14}/></button>}</div>)}<button className="text-button" disabled={draft.keys.length>=8} onClick={()=>setDraft({...draft,keys:[...draft.keys,{source:'',target:''}]})}>{t('복합 키 추가')}</button><SelectField label={t('필터 전달 방향')} value={draft.direction} options={[{value:'forward',label:t('원본 → 대상')},{value:'reverse',label:t('대상 → 원본')},{value:'both',label:t('양방향')}]} onChange={direction=>setDraft({...draft,direction:direction as Relationship['direction']})}/><SelectField label={t('관계 유형')} value={draft.cardinality} options={[{value:'one_to_many',label:'1 : N'},{value:'many_to_one',label:'N : 1'},{value:'one_to_one',label:'1 : 1'},{value:'many_to_many',label:'N : M'}]} onChange={cardinality=>setDraft({...draft,cardinality:cardinality as Relationship['cardinality']})}/><HelpTip label={t('관계 유형')}>{t('Cardinality is a declaration, not a uniqueness constraint. Matching keys filter rows without multiplying them.')}</HelpTip><KeyEvidence key={JSON.stringify([draft.source,draft.target,draft.keys,profileKey])} relationship={draft} disabled={!!invalid||busy} onCardinality={cardinality=>setDraft({...draft,cardinality})}/><div className="relation-mapping-actions">{invalid&&<p role="status" className="small-note">{t(invalid)}</p>}<div className="button-row"><button className="button primary" disabled={!!invalid} onClick={apply}>{t('적용')}</button><button className="button" onClick={()=>{setDraft(null);setPendingDraft(null);}}>{t('취소')}</button></div></div></>:<><h2>{t('저장할 관계')}<HelpTip label={t('저장할 관계')}>{t('Connect datasets without merging them. Save to enable cross-dataset dashboard filters.')}</HelpTip></h2>{graph.relationships.length===0&&<p className="relationship-empty-guidance">{t('Add datasets, then connect their handles or choose Add relationship.')}</p>}{graph.relationships.map(e=><div className="relationship-row" key={e.id}><button className="text-button" onClick={()=>openDraft(e)}><strong>{datasets.find(d=>d.id===e.source)?.name||e.source} {e.direction==='both'?'↔':e.direction==='reverse'?'←':'→'} {datasets.find(d=>d.id===e.target)?.name||e.target}</strong><small>{e.keys.map(k=>`${k.source} = ${k.target}`).join(', ')}</small></button><button className="icon-button danger" aria-label={t('관계 삭제')} onClick={()=>change({...graph,relationships:graph.relationships.filter(v=>v.id!==e.id)})}><Trash2 size={15}/></button></div>)}<details><summary>{t('데이터셋 관리')}</summary>{ids.map(id=><div className="relationship-row" key={id}><span>{datasets.find(d=>d.id===id)?.name||id}</span><button className="icon-button" aria-label={`${t('모델에서 제거')} ${datasets.find(d=>d.id===id)?.name||id}`} onClick={()=>{const positions={...graph.positions};delete positions[id];change({...graph,positions,relationships:graph.relationships.filter(e=>e.source!==id&&e.target!==id)});}}><Trash2 size={14}/></button></div>)}</details></>}
 {suggestions.length>0&&!draft&&<RelationshipSuggestions items={suggestions} datasets={datasets} disabled={busy} onOpen={openDraft}/>}
 </fieldset></aside></div></>}
 </div></section>;
}
