import {PreparationByColumn} from './features/preparation/PreparationByColumn';
import {PreparationImpact,ResultPreview,type PreviewRows} from './features/preparation/ResultPreview';
import {OutlierFields,type OutlierOptions} from './features/preparation/OutlierFields';
import {applyStepColumns,stepIssue as validationStepIssue,nodeIssue,boundedNodePosition} from './features/preparation/validation';
import {HelpTip} from './features/inputs/HelpTip';
import {NodeIcon} from './features/preparation/nodeAppearance';
import { PreparationNodeDialog } from './PreparationNodeDialog';
import { IconAction } from './features/inputs/IconAction';
import { live, t, tr, tx } from './i18n';
import {createPortal} from 'react-dom';
import {PreparationChatHost} from './features/ai/preparationChatHost';
import { useContext, useEffect, useId, useRef, useState } from 'react';
import { ArrowDown, ArrowUp, Code2, Trash2, Sparkles, Settings2, Eye, Play } from 'lucide-react';
import { api, download, number, post, waitJob } from './api';
import { SelectField, Table } from './components';
import { DatasetTable } from './features/tables/DatasetTable';
import { FeatureSelector } from './FeatureSelector';
import { useDatasetVersion } from './DatasetVersions';
import type { Cell, Dataset, DatasetInfo, Job } from './types';
import { uuid } from './types';
import type { AgentTurn } from './features/ai/AgentPanel';
import { PreparationAgent } from './features/ai/PreparationAgent';
import type { AgentProposal } from './features/ai/agentContext';
import { PreparationGraph, type OutputState } from './PreparationGraph';
import { InputStatus } from './DatasetContext';
import { pathTo, canConnect, nextPosition } from './preparationGraph';
import './preparation.css';

const kinds = live([['drop_missing',t("Drop rows missing the selected column")],['treat_outliers',t('Detect and treat outliers')],['fill_missing',t('Fill missing values with a constant')],['fill_mean',t('Fill missing values with mean')],['fill_median',t('Fill missing values with median')],['sort_asc',t('Sort ascending')],['sort_desc',t('Sort descending')],['outliers_to_null',t("Set IQR outliers to missing")],['infer_all',t("Auto-correct all text columns")],['infer',t("Infer column type")],['calculate',t("계산 컬럼")],['replace',t("문자열 치환")],['trim',t("양쪽 공백 제거")],['lower',t("소문자 변환")],['upper',t("대문자 변환")],['fill_null',t("결측값 채우기")],['cast',t("자료형 변환")],['rename',t("컬럼 이름 변경")],['drop',t("컬럼 삭제")],['filter',t("행 필터")],['unique',t("컬럼 기준 중복 제거")]]);
type Step = OutlierOptions & { id:string; kind:string; column:string; output:string; expression:string; find:string; replacement:string; value:string; dtype:string; date_format?:string; overwrite:boolean };
type Mode='gui'|'python'|'source'|'join'|'concat';
const modeName:Record<Mode,string>={get gui(){return t("GUI 전처리");},get python(){return t("Python 전처리");},get source(){return t("데이터셋 소스");},join:'Join',concat:'Concat'};
const graphDefaults={right_parent:'source',dataset_id:'',source_version:'',left_keys:[] as string[],right_keys:[] as string[],join_how:'left',join_validation:'m:1',concat_how:'matching'};
type Node = { right_parent:string;dataset_id:string;source_version:string;left_keys:string[];right_keys:string[];join_how:string;join_validation:string;concat_how:string; parent:string;output_name:string;x:number;y:number; id:string; name:string; mode:Mode; steps:Step[]; code:string; timeout_seconds:number };
type Preview = PreviewRows & { source_version:string };
const freshStep = ():Step => ({id:uuid(),kind:'calculate',column:'',output:'',expression:'',find:'',replacement:'',value:'',dtype:'string',overwrite:false});
const literal = (value:string):unknown => { try { const parsed=JSON.parse(value); return parsed===null||['string','number','boolean'].includes(typeof parsed)?parsed:value; } catch { return value; } };
const pythonLiteral = (value:string) => { const parsed=literal(value); return parsed===null?'None':parsed===true?'True':parsed===false?'False':JSON.stringify(parsed); };
const payloadSteps = (steps:Step[]) => steps.map(({id: _id,outlier_method,outlier_action,outlier_limit,...step}) => ({...step,value:literal(step.value),...(step.kind==='treat_outliers'?{outlier_method,outlier_action,outlier_limit}:{})}));

export function DataPreparation({initialColumn,recipeToEdit,clearRecipeToEdit,datasets,selectedId,onCreated,onAnalyze,refreshDatasets,onSource}:{initialColumn?:string;onAnalyze?:(d:Dataset)=>void;recipeToEdit?:string;clearRecipeToEdit?:()=>void;datasets:DatasetInfo[];selectedId:string;onCreated:(d:Dataset)=>Promise<void>;refreshDatasets:()=>Promise<void>;onSource?:(id:string)=>void}) {
  const [agentTurns,setAgentTurns]=useState<AgentTurn[]>([]);
  const chatHost=useContext(PreparationChatHost);
  const closeChat=chatHost?.close;
  useEffect(()=>closeChat,[closeChat]);
  const [sqlAdvice,setSqlAdvice]=useState<AgentProposal|null>(null);
  const [sourceId,setSourceId]=useState(selectedId || datasets[0]?.id || '');
  const version=useDatasetVersion(sourceId);
  const [source,setSource]=useState<Dataset|null>(null),[mode,setMode]=useState<Mode>('gui');
  const [steps,setSteps]=useState<Step[]>([]),[code,setCode]=useState('');
  const [nodes,setNodes]=useState<Node[]>([]);
  const [graphRevision,setGraphRevision]=useState(0);
  const [active,setActive]=useState('source');
  const [editing,setEditing]=useState(false);
  const quickPanelId=useId();
  const quickColumn=sourceId===selectedId?initialColumn:undefined;
  const [quickChoice,setQuickChoice]=useState<{sourceId:string;initialColumn?:string;open:boolean}>();
  const quickOpen=quickChoice?.sourceId===sourceId&&quickChoice.initialColumn===initialColumn?quickChoice.open:!!quickColumn;
  const outputInput=useRef<HTMLInputElement>(null);
  const editBackup=useRef<{nodes:Node[];active:string;preview:Preview|null;result:Dataset|null;previewColumns:string[];error:string;status:string;identity:string}|null>(null);
  const [timeout,setTimeoutValue]=useState(60);
  const [outputs,setOutputs]=useState<Dataset[]>([]),[outputStates,setOutputStates]=useState<Record<string,OutputState>>({});
  const [python,setPython]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState(''),[status,setStatus]=useState('');
  const [preview,setPreview]=useState<Preview|null>(null),[result,setResult]=useState<Dataset|null>(null);
  const comparisonRef=useRef<HTMLDivElement>(null);
  const scrollToComparison=useRef(false);
  useEffect(()=>{
    if(preview&&editing&&scrollToComparison.current){
      comparisonRef.current?.scrollIntoView({block:'start'});
      scrollToComparison.current=false;
    }
  },[preview,editing]);
  const [previewColumns,setPreviewColumns]=useState<string[]>([]);
  const [sourceProfiles,setSourceProfiles]=useState<Record<string,Pick<Dataset,'columns'>>>({});
  const [nodeSchemas,setNodeSchemas]=useState<Record<string,string[]>>({});
  const pending=useRef<AbortController|null>(null),running=useRef(false);
  const [metadataRetry,setMetadataRetry]=useState(0),[sourceError,setSourceError]=useState(''),[listRefreshFailed,setListRefreshFailed]=useState(false);
  useEffect(()=>{if(selectedId&&selectedId!==sourceId){if(busy)onSource?.(sourceId);else setSourceId(selectedId);}},[selectedId]);
  useEffect(()=>{if(sourceId)onSource?.(sourceId);},[sourceId,onSource]);
  useEffect(()=>{const controller=new AbortController();api<{python:boolean}>('/preparation/capabilities',{signal:controller.signal}).then(v=>setPython(v.python)).catch(()=>{});return()=>controller.abort();},[]);
  useEffect(()=>{
    const controller=new AbortController();pending.current?.abort();running.current=false;setBusy(false);setListRefreshFailed(false);setSource(null);setPreview(null);setResult(null);setError('');setSourceError('');setStatus('');setPreviewColumns([]);
    if(sourceId) api<Dataset>(`/datasets/${sourceId}`,{signal:controller.signal}).then(value=>{if(!controller.signal.aborted)setSource(value);}).catch(e=>{if(!controller.signal.aborted)setSourceError(e.message);});
    return()=>controller.abort();
  },[sourceId,version,metadataRetry]);
  useEffect(()=>()=>pending.current?.abort(),[]);
  const sourceVersions=JSON.stringify([...new Set(nodes.filter(n=>n.mode==='source'&&n.source_version).map(n=>n.source_version))]);
  useEffect(()=>{
    const controller=new AbortController();
    for(const id of JSON.parse(sourceVersions) as string[])if(!sourceProfiles[id])api<Pick<Dataset,'columns'>>(`/datasets/${id}/schema`,{signal:controller.signal}).then(dataset=>{if(!controller.signal.aborted)setSourceProfiles(current=>({...current,[id]:dataset}));}).catch(()=>{});
    return()=>controller.abort();
  },[sourceVersions]);
  const changeSteps=(value:Step[])=>{setSteps(value);setPreview(null);setResult(null);};
  function stepIssue(step:Step,index:number){return t(validationStepIssue(step,columnsBefore(index).map(column=>column.value)));}
  function changeStep(index:number,patch:Partial<Step>){changeSteps(steps.map((s,i)=>i===index?{...s,...patch}:s));}
  const compiled=nodes.map(n=>n.id===active?{...n,mode,steps,code,timeout_seconds:timeout}:n);
  function selectNode(node:Node, all=compiled){
    if(node.id!==active){setPreview(null);setResult(null);setPreviewColumns([]);setError('');setStatus('');}
    setNodes(all);setActive(node.id);setMode(node.mode);setSteps(node.steps);setCode(node.code);setTimeoutValue(node.timeout_seconds);
  }
  function openEditor(id:string){
    const node=compiled.find(n=>n.id===id);if(!node||busy)return;
    editBackup.current={nodes:compiled,active,preview,result,previewColumns,error,status,identity:JSON.stringify([sourceId,version])};selectNode(node);setEditing(true);
  }
  function closeEditor(apply=false){
    if(busy)return;
    const backup=editBackup.current;
    if(!apply&&backup){const previous=backup.nodes.find(n=>n.id===backup.active);if(previous)selectNode(previous,backup.nodes);else{setNodes(backup.nodes);setActive('source');}}
    else setNodes(compiled);
    if(!apply&&backup&&backup.identity===JSON.stringify([sourceId,version])){setPreview(backup.preview);setResult(backup.result);setPreviewColumns(backup.previewColumns);setError(backup.error);setStatus(backup.status);}
    else{if(!apply)setPreview(null);setResult(null);setError('');}
    setEditing(false);editBackup.current=null;
  }
  function addNode(value:string,position?:{x:number;y:number},column=''){
    if(busy||nodes.length>=40)return;
    const kind:Mode=['source','join','concat','python'].includes(value)?value as Mode:'gui';
    const operation=kinds.find(item=>item[0]===value);
    editBackup.current={nodes:compiled,active,preview,result,previewColumns,error,status,identity:JSON.stringify([sourceId,version])};
    const parent=active;
    const placement=position??nextPosition(compiled,parent);
    const node:Node={...graphDefaults,id:uuid(),parent,output_name:compiled.length?'':t('전처리 결과'),...boundedNodePosition(placement.x,placement.y),name:operation?.[1]||modeName[kind],mode:kind,steps:kind==='gui'?[{...freshStep(),kind:operation?.[0]||'calculate',column}]:[],code:'',timeout_seconds:60};
    selectNode(node,[...compiled,node]);setPreview(null);setResult(null);setEditing(true);
  }
  function patchNode(patch:Partial<Node>){setNodes(compiled.map(n=>n.id===active?{...n,...patch}:n));setPreview(null);setResult(null);}
  function connectNodes(parent:string,id:string,side:'left'|'right'='left'){if(!canConnect(compiled,parent,id)){setError(t("순환 연결이나 잘못된 입력은 허용하지 않습니다."));return;}setNodes(compiled.map(n=>n.id===id?{...n,[side==='right'?'right_parent':'parent']:parent}:n));setPreview(null);setResult(null);setError('');setStatus('');}
  function deleteNode(){
    const removed=compiled.find(n=>n.id===active);if(!removed)return;
    const fallback=removed.mode==='source'?'source':removed.parent;
    const next=compiled.filter(n=>n.id!==active).map(n=>({...n,parent:n.parent===active?fallback:n.parent,right_parent:n.right_parent===active?fallback:n.right_parent}));
    if(next.length)selectNode(next[0],next);else{setNodes([]);setActive('source');}
    setPreview(null);setResult(null);setError('');setStatus('');
  }
  const selected=compiled.find(n=>n.id===active);
  const schemaKey=(all:Node[])=>JSON.stringify([sourceId,version,all.map(({x:_x,y:_y,output_name:_output,...n})=>n)]);
  const definitionKey=JSON.stringify([sourceId,version,compiled.map(({x:_x,y:_y,...n})=>n)]);
  const committedKey=useRef(definitionKey);
  useEffect(()=>{if(!editing&&committedKey.current!==definitionKey){committedKey.current=definitionKey;setOutputStates({});setOutputs([]);}},[definitionKey,editing]);
  function columnsAt(id:string):string[]{
    if(id==='source')return (source?.columns||[]).map(c=>c.name);
    const node=compiled.find(n=>n.id===id);if(!node)return [];
    const cached=nodeSchemas[schemaKey(pathTo(compiled,id))];if(cached)return cached;
    if(node.mode==='source')return (sourceProfiles[node.source_version]?.columns||[]).map(c=>c.name);
    const names=columnsAt(node.parent);
    if(node.mode==='gui')return applyStepColumns(names,node.steps);
    if(node.mode==='join'){if(['semi','anti'].includes(node.join_how))return names;return [...names,...columnsAt(node.right_parent).map(n=>names.includes(n)?n+'_right':n)];}
    if(node.mode==='concat')return [...new Set([...names,...columnsAt(node.right_parent)])];
    return names;
  }
  function columnsBefore(index:number){return applyStepColumns(columnsAt(selected?.parent||'source'),steps.slice(0,index)).map(value=>({value,label:value}));}
  async function loadSource(dataset_id:string){
    if(!selected||running.current)return;const id=selected.id;const snapshot=compiled;
    const controller=new AbortController();pending.current?.abort();pending.current=controller;running.current=true;
    setBusy(true);setError('');
    try{const dataset=await api<Dataset>(`/datasets/${dataset_id}`,{signal:controller.signal});if(controller.signal.aborted)return;setSourceProfiles(current=>({...current,[dataset.managed_source?.current_version_id||dataset.id]:dataset}));setNodes(snapshot.map(n=>n.id===id?{...n,dataset_id,source_version:dataset.managed_source?.current_version_id||dataset.id,name:dataset.name}:n));setPreview(null);}
    catch(e){if(!controller.signal.aborted)setError(e instanceof Error?e.message:t("소스를 읽지 못했습니다."));}
    finally{if(pending.current===controller){running.current=false;if(!controller.signal.aborted)setBusy(false);}}
  }
  const physical=source?.managed_source?.current_version_id || source?.id || '';
  const history=(source as (Dataset & {preparation?:{source_id:string;recipe:{name:string;mode:'gui'|'python'|'workflow'|'dag';target?:string;graph?:Node[];nodes?:Node[];steps:Step[];code:string;timeout_seconds:number}}}) | null)?.preparation;
  const recipe=(target=active==='source'?(compiled.find(n=>n.output_name)?.id||compiled[0]?.id||''):active)=>({name:compiled.find(n=>n.id===target)?.output_name||compiled.find(n=>n.id===target)?.name||t("전처리 결과"),mode:'dag',graph:compiled.map(n=>({...n,steps:n.mode==='gui'?payloadSteps(n.steps):[]})),target,expected_version:physical,preview_columns:previewColumns});
  const agentContext={page:'preparation',dataset_id:sourceId,text:t("전처리 DAG 편집 화면. 원본 행 없이 메타데이터로 GUI/Python 및 SQL 튜닝 초안을 제안하세요."),preparation:{recipe:(compiled.length?recipe():{name:t('전처리 결과'),mode:'gui',steps:[],expected_version:physical,preview_columns:previewColumns}) as Record<string,unknown>,selected_node:active}};
  async function applyAgent(proposal:AgentProposal){
    if(busy)throw new Error(t("실행 중에는 설정을 변경할 수 없습니다."));
    if(proposal.dataset_id!==sourceId||proposal.preparationBaseline!==JSON.stringify(agentContext.preparation))throw new Error(t("전처리 설정이 변경되었습니다. 최신 그래프로 다시 요청하세요."));
    if(proposal.type==='sql_tuning'){setSqlAdvice(proposal);closeChat?.();return;}
    if(!proposal.recipe||!Array.isArray(proposal.recipe.graph)||!proposal.recipe.graph.length)throw new Error(t("유효한 DAG 제안이 필요합니다."));
    if(proposal.recipe.expected_version!==physical)throw new Error(t("원본 버전이 변경되었습니다."));
    const proposed=(proposal.recipe.graph as Node[]).map(n=>({...graphDefaults,...n,steps:n.steps.map(s=>({...s,id:uuid(),value:typeof s.value==='string'?s.value:JSON.stringify(s.value)}))}));
    for(const n of proposed)pathTo(proposed,n.id);
    setGraphRevision(revision=>revision+1);
    selectNode(proposed.find(n=>n.id===proposal.recipe?.target)||proposed[0],proposed);setPreview(null);setResult(null);closeChat?.();setStatus(t("AI 전처리 초안을 적용했습니다. 미리보기 후 실행하세요."));
  }
  function restore(){
    if(!history)return;
    const saved=history.recipe;
    const raw=saved.mode==='dag'?saved.graph||[]:saved.mode==='workflow'?saved.nodes||[]:[{...graphDefaults,mode:saved.mode,steps:saved.steps,code:saved.code,timeout_seconds:saved.timeout_seconds,id:'legacy',parent:'source',output_name:saved.name,x:400,y:70,name:saved.mode==='gui'?t("GUI 전처리"):t("Python 전처리")}];
    const restored=raw.map((n,i)=>({...graphDefaults,...n,id:saved.mode==='dag'?n.id:`restored-${i}`,parent:saved.mode==='dag'?n.parent:i?`restored-${i-1}`:'source',output_name:saved.mode==='dag'?n.output_name:i===raw.length-1?saved.name:'',x:saved.mode==='dag'?n.x:(i+1)*310,y:saved.mode==='dag'?n.y:70,mode:n.mode as Mode,steps:n.steps.map(s=>({...s,id:uuid(),value:typeof s.value==='string'?s.value:JSON.stringify(s.value)}))}));
    if(!restored.length){setError(t('Saved preprocessing steps are unavailable.'));return;}
    setGraphRevision(revision=>revision+1);
    selectNode(restored.find(n=>n.id===saved.target)||restored[restored.length-1],restored);
    setSourceId(history.source_id);setPreview(null);setResult(null);
  }

  useEffect(()=>{
    if(!recipeToEdit||source?.id!==recipeToEdit||sourceId!==recipeToEdit)return;
    clearRecipeToEdit?.();
    if(history?.recipe)restore();
    else setError(t('Saved preprocessing steps are unavailable.'));
  },[recipeToEdit,source,sourceId]);

  function executionIssue(id:string){
    try{for(const node of pathTo(compiled,id)){const issue=nodeIssue(node,columnsAt,python,true);if(issue)return `${node.name}: ${t(issue)}`;}}catch(reason){return reason instanceof Error?reason.message:String(reason);}
    return '';
  }
  const selectedIssue=selected?executionIssue(active):'';
  const outputTargets=compiled.filter(node=>node.output_name.trim());
  const allInvalid=outputTargets.length>0&&outputTargets.every(node=>!!executionIssue(node.id));

  async function run(isPreview:boolean,allOutputs=false,failedOnly=false){
    if(!source||running.current)return;
    const targets=isPreview?[active]:allOutputs?compiled.filter(n=>n.output_name.trim()&&(!failedOnly||outputStates[n.id]?.status==='failed')).map(n=>n.id):[active];
    if(!targets.length){setError(t("결과로 저장할 노드에서 출력 데이터셋 이름을 지정하세요."));return;}
    running.current=true;
    const controller=new AbortController();pending.current?.abort();pending.current=controller;
    setBusy(true);setError('');setListRefreshFailed(false);if(isPreview)setPreview(null);setResult(null);setStatus(isPreview?t("선택 경로 미리보기 준비 중…"):tr`${targets.length}개 출력 작업 제출 중…`);
    const update=(id:string,state:OutputState)=>{if(!isPreview&&!controller.signal.aborted)setOutputStates(current=>({...current,[id]:state}));};
    try{
      // Each output has its own durable job: all are submitted before waiting.
      // A failed branch does not roll back successfully generated datasets.
      const submitted=await Promise.allSettled(targets.map(async id=>{const issue=executionIssue(id);if(issue)throw new Error(issue);const job=await api<Job>(`/datasets/${sourceId}/prepare?background=true&preview=${isPreview}`,{...post({...recipe(id),preview_columns:isPreview?previewColumns:[]}),signal:controller.signal});update(id,{status:job.status,jobId:job.id});return {id,job};}));
      let failures=0;const created:Dataset[]=[],failureMessages:string[]=[];
      await Promise.all(submitted.map(async (submission,index)=>{
        const id=targets[index];
        try{
          if(submission.status==='rejected')throw submission.reason;
          const done=await waitJob(submission.value.job,current=>update(id,{status:current.status,jobId:current.id}),controller.signal);
          if(controller.signal.aborted)return;
          if(isPreview){update(id,{status:'succeeded',jobId:done.id});const value=done.result?.value as Preview;setPreview(value);setNodeSchemas(current=>({...current,[schemaKey(pathTo(compiled,id))]:value.schema.map(c=>c.name)}));}
          else{const dataset=await api<Dataset>(`/datasets/${done.result?.dataset_id}`,{signal:controller.signal});created.push(dataset);update(id,{status:'succeeded',datasetId:dataset.id,jobId:done.id});}
        }catch(reason){failures++;failureMessages.push(reason instanceof Error?reason.message:t("전처리에 실패했습니다."));update(id,{status:'failed',jobId:submission.status==='fulfilled'?submission.value.job.id:undefined,error:reason instanceof Error?reason.message:t("전처리에 실패했습니다.")});}
      }));
      if(controller.signal.aborted)return;
      if(created.length)setOutputs(current=>[...current.filter(d=>!created.some(c=>c.id===d.id)),...created]);
      if(failures)setError(isPreview?failureMessages[0]:tr`${failures}개 경로에서 오류가 발생했습니다. 아래 실행 결과를 확인하세요. 성공한 출력은 유지됩니다.`);
      setStatus(isPreview?(failures?t("미리보기 실패"):t("선택 경로 미리보기 완료")):tr`출력 ${created.length}개 생성 · ${failures}개 실패`);
      if(created.length)try{await refreshDatasets();}catch{if(!controller.signal.aborted){setListRefreshFailed(true);setError(previous=>[previous,t('Dataset created. Refresh the dataset list to see it.')].filter(Boolean).join(' '));}}
    }catch(reason){if(!controller.signal.aborted)setError(reason instanceof Error?reason.message:t("전처리에 실패했습니다."));}
    finally{if(pending.current===controller)running.current=false;if(!controller.signal.aborted)setBusy(false);}
  }
  async function retryDatasetList(){
    if(running.current)return;running.current=true;setBusy(true);
    try{await refreshDatasets();setListRefreshFailed(false);const failures=Object.values(outputStates).filter(state=>state.status==='failed').length;setError(failures?tr`${failures}개 경로에서 오류가 발생했습니다. 아래 실행 결과를 확인하세요. 성공한 출력은 유지됩니다.`:'');}
    catch{setError(t('Dataset created. Refresh the dataset list to see it.'));}
    finally{running.current=false;setBusy(false);}
  }
  function example(pandas=false){
    const available=columnsAt(selected?.parent||'source');
    const numeric=source?.columns.find(c=>c.numeric&&available.includes(c.name))?.name;
    setCode(pandas ? '# pandas는 메모리에 데이터를 적재합니다.\nimport pandas as pd\ndata = pd.read_parquet("/input/source.parquet")\nresult = data.drop_duplicates()\n' : '# df는 원본을 읽는 Polars LazyFrame입니다.\nimport polars as pl\n'+(numeric?`result = df.with_columns((pl.col(${JSON.stringify(numeric)}) * 1.1).alias("보정값"))\n`:'result = df.unique()\n'));
    setPreview(null);setResult(null);
  }
  return <div className="preparation" inert={editing}>
    <div className="prepare-run-header">
      <div className="prepare-root-source" title={source?.name}>
        <SelectField searchable label={t("전처리 원본 데이터셋")} value={sourceId} onChange={setSourceId} options={datasets.map(d=>({value:d.id,label:tr`${d.name} · ${number(d.rows)}행`}))} disabled={busy}/>
        {source&&<span className="prepare-source-size" title={source.name}>{tx("{0}행 · {1}개 컬럼",[number(source.rows),number(source.columns.length)])}</span>}
      </div>
    <div className="prepare-actions"><button className="button" disabled={busy||!source||!selected||!!selectedIssue} onClick={()=>void run(true)}><Eye size={16} aria-hidden="true"/>{t("선택 노드까지 미리보기")}</button><button className={selected?"button primary":"button"} disabled={busy||!source||!selected||!!selectedIssue} onClick={()=>{if(selected?.output_name.trim())void run(false);else{openEditor(active);requestAnimationFrame(()=>{const details=outputInput.current?.closest('details');if(details)details.open=true;outputInput.current?.focus();});}}}>{t(selected?.output_name.trim()||!selected?'선택 출력 생성':'Name this output')}</button><button className={selected?"button":"button primary"} disabled={busy||!source||!outputTargets.length||allInvalid} onClick={()=>void run(false,true)}><Play size={16} aria-hidden="true"/>{t("모든 출력 데이터셋 생성")}</button><IconAction label={t("전처리 설정 다운로드")} icon="download" disabled={busy||!source||!compiled.length} onClick={()=>download(JSON.stringify(recipe(),null,2),'preparation-graph.json')}/></div>
    </div>
    {sourceError&&<div className="error-banner" role="alert"><span>{sourceError}</span><button className="button" onClick={()=>setMetadataRetry(value=>value+1)}>{t("원본 정보 다시 읽기")}</button></div>}
    <div className="dag-toolbar">
      <div className="button-row">
        <button className="button" disabled={busy||!source} onClick={()=>chatHost?.open()}><Sparkles size={16} aria-hidden="true"/>{t("AI 전처리 추천")}</button>
        <button className="button" disabled={busy||!selected} onClick={()=>openEditor(active)}><Settings2 size={16} aria-hidden="true"/>{t('Node settings')}</button>
        <button type="button" className="button" aria-expanded={quickOpen} aria-controls={quickPanelId} disabled={!source} onClick={()=>setQuickChoice({sourceId,initialColumn,open:!quickOpen})}>{t('Plan a change from a column')}</button>
        <HelpTip label={t("Workflow help")}>{t("New nodes connect after the selected node. Select an earlier node to branch, or drag a connector to change inputs. Deleting a node reconnects its children to its input.")}</HelpTip>
      </div>
      {compiled.some(node=>node.mode==='source')&&<p className="prepare-editor-target" title={selected?.name||source?.name}>{tx('Editing target: {0}',[selected?.name||source?.name||t('원본 데이터셋')])}</p>}
      <IconAction label={t("선택 노드 삭제")} icon="delete" className="danger" disabled={busy||!selected} onClick={deleteNode}/>
    </div>
    {source&&source.id===sourceId&&<PreparationByColumn id={quickPanelId} open={quickOpen} initialColumn={quickColumn} key={JSON.stringify([sourceId,version,quickColumn])} source={source} columns={quickOpen?columnsAt(active):[]}
      atSource={active==='source'} parentName={selected?.name||source.name} preview={preview} disabled={busy||compiled.length>=40}
      onAdd={(operation,column)=>addNode(operation,undefined,column)}/>}
    <PreparationGraph revision={graphRevision} palette={[...kinds.filter(([kind])=>!['fill_null','outliers_to_null'].includes(kind)).map(([value,label])=>({value,label})),...(['source','join','concat','python'] as Mode[]).map(value=>({value,label:modeName[value]}))]} onAdd={addNode} onEdit={openEditor} items={compiled} active={active} sourceName={source?.name||''} busy={busy} states={outputStates} onSelect={id=>{const n=compiled.find(n=>n.id===id);if(n)selectNode(n);else{setNodes(compiled);setActive('source');setPreview(null);setResult(null);setPreviewColumns([]);setError('');setStatus('');}}} onMove={(id,x,y)=>setNodes(compiled.map(n=>n.id===id?{...n,...boundedNodePosition(x,y)}:n))} onConnect={connectNodes} onLayout={positions=>setNodes(compiled.map(n=>({...n,x:positions.find(p=>p.id===n.id)?.x??n.x,y:positions.find(p=>p.id===n.id)?.y??n.y})))}/>

    {editing&&selected&&<PreparationNodeDialog wide={!!preview||mode==='join'||mode==='python'} busy={busy} invalid={!!nodeIssue(selected,columnsAt)} cancel={()=>closeEditor()} apply={()=>closeEditor(true)}><section className="dag-inspector" data-has-preview={!!preview} aria-label={t("선택 노드 설정")}><header className="preparation-editor-heading" tabIndex={-1}><NodeIcon kind={mode==='gui'&&steps.length===1?steps[0].kind:mode} size={22}/><div><strong>{selected.name}</strong><span>{tx("{0} 설정",[modeName[selected.mode]])}</span></div></header><div className="preparation-editor-fields">    {mode==='source'?<div className="prepare-source"><SelectField searchable label={t("추가 소스 데이터셋")} value={selected.dataset_id} disabled={busy} options={datasets.map(d=>({value:d.id,label:d.name}))} onChange={id=>void loadSource(id)}/><IconAction label={t("소스 정보 새로고침")} icon="refresh" disabled={busy||!selected.dataset_id} onClick={()=>void loadSource(selected.dataset_id)}/><p className="small-note">{t("선택한 데이터셋 버전을 실행 시 고정합니다. SQL 소스 갱신 후에는 새로고침하세요.")}</p></div>:mode==='join'||mode==='concat'?<div className="dag-merge">
      <div className="prepare-source"><SelectField searchable label={t("입력 노드")} value={selected.parent} disabled={busy} options={[{value:'source',label:t("원본 데이터셋")},...compiled.filter(n=>canConnect(compiled,n.id,active)).map(n=>({value:n.id,label:n.name}))]} onChange={parent=>connectNodes(parent,active)}/>
      <SelectField searchable label={t("오른쪽 입력 노드")} value={selected.right_parent} disabled={busy} options={[{value:'source',label:t("원본 데이터셋")},...compiled.filter(n=>canConnect(compiled,n.id,active)).map(n=>({value:n.id,label:n.name}))]} onChange={parent=>connectNodes(parent,active,'right')}/></div>
      {mode==='join'?<><div className="prepare-fields"><SelectField label={t("Join 방식")} value={selected.join_how} disabled={busy} options={['left','inner','right','full','semi','anti'].map(value=>({value,label:value}))} onChange={join_how=>patchNode({join_how})}/><SelectField label={t("Join 키 관계 검증")} value={selected.join_validation} disabled={busy} options={[{value:'m:1',label:t("여러 행 : 한 행 (오른쪽 키 고유)")},{value:'1:1',label:t("한 행 : 한 행")},{value:'1:m',label:t("한 행 : 여러 행")},{value:'m:m',label:t("여러 행 : 여러 행 (행 수 증가 가능)")}]} onChange={join_validation=>patchNode({join_validation})}/></div><div className="prepare-source"><FeatureSelector label={t("왼쪽 Join 키")} options={columnsAt(selected.parent)} value={selected.left_keys} onChange={left_keys=>patchNode({left_keys})} limit={20} disabled={busy}/><FeatureSelector label={t("오른쪽 Join 키")} options={columnsAt(selected.right_parent)} value={selected.right_keys} onChange={right_keys=>patchNode({right_keys})} limit={20} disabled={busy}/></div><ol className="prepare-key-pairs" aria-label={t('Join key pairs')}>{Array.from({length:Math.max(selected.left_keys.length,selected.right_keys.length)},(_,i)=><li key={i}><span>{i+1}</span><code>{selected.left_keys[i]||'—'}</code><span aria-hidden="true">↔</span><code>{selected.right_keys[i]||'—'}</code></li>)}</ol><p className="small-note">{t("선택한 키의 순서대로 짝을 맞춥니다. 오른쪽 중복 컬럼명에는 _right를 붙이며 결측 키는 서로 연결하지 않습니다. 다대다 Join은 결과 행이 크게 늘어날 수 있습니다.")}</p></>:<><SelectField label={t("Concat 컬럼 방식")} value={selected.concat_how} disabled={busy} options={[{value:'matching',label:t("동일 컬럼 이름으로 행 이어 붙이기")},{value:'union',label:t("모든 컬럼 합집합 · 없는 값은 null")}]} onChange={concat_how=>patchNode({concat_how})}/><p className="small-note">{t("위아래로 행을 이어 붙입니다. 컬럼 순서는 이름으로 정렬하며 호환되는 자료형은 승격합니다. 중복 행은 유지합니다.")}</p></>}
    </div>:
    mode==='gui'? <><ol className="prepare-steps">{steps.map((step,index)=>{const StepPanel=steps.length>1?'details':'div';const operationField=<SelectField searchable label={tr`${index+1}단계 작업`} value={step.kind} options={kinds.map(([value,label])=>({value,label}))} onChange={kind=>changeStep(index,{kind})} disabled={busy}/>;return <li key={step.id}>
      {steps.length===1&&<div className="prepare-single-step-operation">{operationField}</div>}<details className="prepare-step-tools" open={steps.length>1}><summary>{t('Step actions')}</summary><div className="prepare-step-heading"><strong>{tx("{0}단계",[index+1])}</strong><button className="icon-button" title={tr`${index+1}단계 위로`} aria-label={tr`${index+1}단계 위로`} disabled={busy||index===0} onClick={()=>{const next=[...steps];[next[index-1],next[index]]=[next[index],next[index-1]];changeSteps(next);}}><ArrowUp size={15}/></button><button className="icon-button" title={tr`${index+1}단계 아래로`} aria-label={tr`${index+1}단계 아래로`} disabled={busy||index===steps.length-1} onClick={()=>{const next=[...steps];[next[index+1],next[index]]=[next[index],next[index+1]];changeSteps(next);}}><ArrowDown size={15}/></button><IconAction label={t("Duplicate step")} icon="copy" disabled={busy||steps.length>=50} onClick={()=>changeSteps([...steps.slice(0,index+1),{...step,id:uuid()},...steps.slice(index+1)])}/><button className="icon-button danger" title={tr`${index+1}단계 삭제`} aria-label={tr`${index+1}단계 삭제`} disabled={busy} onClick={()=>changeSteps(steps.filter(s=>s.id!==step.id))}><Trash2 size={15}/></button></div></details>
      <StepPanel className="prepare-step-details" {...(steps.length>1?{open:true}:{})}>{steps.length>1&&<summary>{kinds.find(k=>k[0]===step.kind)?.[1]}{step.column?` · ${step.column}`:""}{stepIssue(step,index)&&<small className="prepare-incomplete"> · {t("Needs setup")}</small>}</summary>}<div className="prepare-fields">{steps.length>1&&operationField}
      {!['calculate','filter','infer_all'].includes(step.kind)&&<SelectField searchable label={tr`${index+1}단계 대상 컬럼`} value={step.column} options={columnsBefore(index).filter(col=>!(['treat_outliers','fill_mean','fill_median','outliers_to_null'].includes(step.kind)&&index===0&&selected.parent==='source'&&source?.columns.find(c=>c.name===col.value)?.numeric===false))} onChange={column=>changeStep(index,{column})} disabled={busy}/>}
      {!['treat_outliers','fill_mean','sort_asc','sort_desc','fill_median','drop_missing','outliers_to_null','drop','filter','unique','infer','infer_all'].includes(step.kind)&&<label className="field"><span>{tx("결과 컬럼 이름 {0}",[['calculate','rename'].includes(step.kind)?'':t("(비우면 기존 컬럼 변환)")])}</span><input value={step.output} maxLength={512} onChange={e=>changeStep(index,{output:e.target.value})} disabled={busy}/></label>}
      {step.kind==='replace'&&<><label className="field"><span>{t("찾을 문자열 (정규식 아님)")}</span><input value={step.find} maxLength={1000} onChange={e=>changeStep(index,{find:e.target.value})} disabled={busy}/></label><label className="field"><span>{t("바꿀 문자열")}</span><input value={step.replacement} maxLength={1000} onChange={e=>changeStep(index,{replacement:e.target.value})} disabled={busy}/></label></>}
      {step.kind==='cast'&&<SelectField label={t("변환 자료형")} value={step.dtype} onChange={dtype=>changeStep(index,{dtype})} options={['string','integer','float','boolean','date','datetime'].map(value=>({value,label:value}))} disabled={busy}/>}
      {step.kind==='cast'&&['date','datetime'].includes(step.dtype)&&<label className="field prepare-date-format"><span>{t("Input date format (optional)")}</span><input aria-label={t("Input date format (optional)")} value={step.date_format||''} maxLength={120} onChange={e=>changeStep(index,{date_format:e.target.value})} placeholder="%Y%m%d%H%M%S" disabled={busy}/><small>{t("Leave blank for automatic detection (including YYYYMMDD and YYYYMMDDhhmmss). Use %Y%m%d%H%M%S for 20261015135204 or %d/%m/%Y for 31/01/2026. Choose datetime to keep the time. Invalid values stop conversion; original data is preserved.")}</small></label>}
      {step.kind==='treat_outliers'&&<OutlierFields step={step} change={patch=>changeStep(index,patch)} disabled={busy}/>}
      {['fill_null','fill_missing'].includes(step.kind)&&<label className="field"><span>{t("채울 값 (숫자·문자열·true/false)")}</span><input value={step.value} onChange={e=>changeStep(index,{value:e.target.value})} disabled={busy}/></label>}
      </div>
      {['calculate','filter'].includes(step.kind)&&<Formula key={`${step.id}-${step.kind}`} initialColumn={step.column} value={step.expression} onChange={expression=>changeStep(index,{expression})} columns={columnsBefore(index)} filter={step.kind==='filter'} disabled={busy}/>}
      {!['treat_outliers','fill_mean','sort_asc','sort_desc','fill_median','drop_missing','outliers_to_null','drop','rename','filter','unique','infer','infer_all'].includes(step.kind)&&<label className="prepare-check"><input type="checkbox" checked={step.overwrite} onChange={e=>changeStep(index,{overwrite:e.target.checked})} disabled={busy}/>{t("결과 이름이 이미 있으면 해당 컬럼 덮어쓰기 허용")}</label>}
      {step.kind==='unique'&&<p className="small-note">{t("선택 컬럼의 값이 같은 행 중 첫 번째 행을 남깁니다. 다른 컬럼 값이 달라도 제거될 수 있습니다.")}</p>}
      {stepIssue(step,index)&&<p className="prepare-step-hint" role="status">{stepIssue(step,index)}</p>}</StepPanel>
    </li>;})}</ol></>:
    <div className="prepare-python"><div className="button-row"><Code2 size={18}/><strong>Python · pandas / Polars</strong><HelpTip label={t('Python execution')}>{t('df is the prior node result as a Polars LazyFrame. Assign the output table to result. The read-only input file is available at /input/source.parquet. Lazy Polars operations help limit memory use on large datasets.')}</HelpTip><button className="text-button" disabled={busy} onClick={()=>example()}>{t("Polars 예제")}</button><button className="text-button" disabled={busy} onClick={()=>example(true)}>{t("pandas 예제")}</button></div>{python&&<p className="prepare-python-scope" role="note">{t('Python code runs in an isolated container. Inputs are read-only; network access and package installation are unavailable.')}</p>}<label className="field"><span>{t("전처리 Python 코드")}</span><textarea aria-label={t("전처리 Python 코드")} className="prepare-code" spellCheck={false} value={code} maxLength={32000} onChange={e=>{setCode(e.target.value);setPreview(null);setResult(null);}} disabled={busy} placeholder={'result = df.with_columns(\n    (pl.col("매출") - pl.col("비용")).alias("이익")\n)'}/></label><label className="field"><span>{t("Python 실행 제한 시간 (초)")}</span><input type="number" min={1} max={3600} value={timeout} onChange={e=>{setTimeoutValue(Number(e.target.value));setPreview(null);setResult(null);}} disabled={busy}/></label>{!python&&<p className="prepare-warning" role="status">{t("Python은 관리자가 격리 실행 환경을 활성화한 뒤 사용할 수 있습니다. GUI 전처리는 바로 사용할 수 있습니다.")}</p>}</div>}
    <details className="prepare-node-metadata"><summary>{t('Node name, input and output')}</summary><div className="prepare-fields">
    <label className="field"><span>{t("선택한 노드 이름")}</span><input value={selected.name} maxLength={120} disabled={busy} onChange={e=>patchNode({name:e.target.value})}/></label>
    {mode!=='join'&&mode!=='concat'&&<SelectField searchable label={t("입력 노드")} value={selected.parent} disabled={busy} options={[{value:'source',label:t("원본 데이터셋")},...compiled.filter(n=>canConnect(compiled,n.id,active)).map(n=>({value:n.id,label:n.name}))]} onChange={parent=>connectNodes(parent,active)}/>}
    <label className="field"><span>{t("출력 데이터셋 이름 (비우면 중간 노드)")}</span><input ref={outputInput} value={selected.output_name} maxLength={120} disabled={busy} placeholder={t("예: 지역별 매출")} onChange={e=>patchNode({output_name:e.target.value})}/></label></div></details></div>
    <div className="prepare-inspect-preview" ref={comparisonRef}><button type="button" className="button" disabled={busy||!source||!!selectedIssue} onClick={()=>{scrollToComparison.current=true;void run(true);}}><Eye size={15}/>{t('Preview this change')}</button>
    {busy&&<p role="status">{status}</p>}
    <PreparationImpact preview={preview} gui={mode==='gui'} hasRightInput={mode==='join'||mode==='concat'}/>
    {preview&&<ResultPreview preview={preview}/>}
    </div>
    {(mode!=='gui'||!steps.length||!selected.name.trim())&&!!nodeIssue(selected,columnsAt)&&<p className="prepare-step-hint" role="status">{t(nodeIssue(selected,columnsAt))}</p>}{error&&<p className="error-banner" role="alert">{error}</p>}</section></PreparationNodeDialog>}
    <section className="prepare-selection" aria-label={t('Preview of selected node')}>
      <div className="prepare-selection-heading">
        <h3 title={selected?.name||source?.name}>{selected?.name||source?.name||t('원본 데이터셋')}</h3>
        {selected&&<HelpTip label={t('Workflow execution')}>{t("출력별 독립 작업으로 실행하며 성공한 출력은 다른 경로가 실패해도 유지됩니다. 공통 상위 경로는 출력별로 다시 실행됩니다.")} {t("미리보기: 원본 앞 1,000행에서 실행 → 결과 최대 100행·50개 컬럼. 전체 데이터의 결과·오류 여부를 보장하지 않습니다. 전체 생성은 서버 작업으로 실행됩니다.")}</HelpTip>}
      </div>
      {status&&!editing&&<p role="status">{status}</p>}
      {error&&!editing&&<div className="error-banner" role="alert"><span>{error}</span>{listRefreshFailed
        ? <button className="button" disabled={busy} onClick={()=>void retryDatasetList()}>{t("목록 새로고침")}</button>
        : status===t("미리보기 실패")&&<button className="button" disabled={busy||!!selectedIssue} onClick={()=>void run(true)}>{t('Retry')}</button>}</div>}
      {selectedIssue&&<p className="prepare-step-hint" role="status">{selectedIssue}</p>}
      {selected&&<><PreparationImpact preview={preview} gui={mode==='gui'} hasRightInput={mode==='join'||mode==='concat'}/>
        <details className="prepare-preview-columns"><summary>{t("미리보기 컬럼 선택 · 비우면 새 컬럼 우선 자동 선택")}</summary><FeatureSelector label={t("미리보기 컬럼")} options={columnsAt(active)} value={previewColumns} onChange={value=>{setPreviewColumns(value);setPreview(null);setStatus('');}} limit={50} disabled={busy}/></details>
      </>}
      {preview&&<section className="prepare-preview"><h3>{tx("변환 후 표본 · {0}개 컬럼",[preview.schema.length])}</h3><ResultPreview preview={preview} label={t("전처리 표본 미리보기")}/><details><summary>{t("변환 후 스키마")}</summary><Table columns={['name','dtype']} rows={preview.schema}/></details></section>}
    </section>
    <InputStatus datasetId={sourceId} version={version}/>
    {history&&<div className="prepare-history"><strong>{t("전처리로 생성된 데이터셋")}</strong><button className="button" disabled={busy} onClick={restore}>{t("Edit preprocessing workflow")}</button></div>}
    {Object.keys(outputStates).length>0&&<section className="dag-results"><h3>{t("경로별 실행 결과")}</h3>{Object.entries(outputStates).map(([id,state])=><div key={id} className={`dag-run ${state.status}`}><strong>{compiled.find(n=>n.id===id)?.output_name||compiled.find(n=>n.id===id)?.name}</strong><span>{({queued:t("대기"),running:t("실행 중"),succeeded:t("완료"),failed:t("실패")} as Record<string,string>)[state.status]||state.status}</span>{state.jobId&&<small>{tx("작업 {0}",[state.jobId.slice(0,8)])}</small>}{state.error&&<p role="alert">{state.error}</p>}</div>)}{Object.values(outputStates).some(s=>s.status==='failed')&&<button className="button" disabled={busy} onClick={()=>void run(false,true,true)}>{t("실패한 출력만 재시도")}</button>}</section>}
    {outputs.map(d=><div className="dag-created" key={d.id}><div><strong>{d.name}</strong><span>{tx("{0}행 · {1}개 컬럼",[number(d.rows),d.columns.length])}</span></div><button className="button" onClick={()=>setResult(d)}>{t("데이터 확인")}</button>{onAnalyze&&<button type="button" className="button" onClick={()=>onAnalyze(d)}>{t('Analyze this dataset')}</button>}<button className="button" onClick={()=>void onCreated(d)}>{t("차트 만들기")}</button></div>)}

    {sqlAdvice&&<section className="prepare-python"><h3>{sqlAdvice.title}</h3><p>{sqlAdvice.reason}</p><p className="small-note">{tx("{0} 원본 SQL 및 새로고침 설정은 변경하지 않습니다.",[sqlAdvice.validation])}</p><label className="field"><span>{t("SQL 튜닝 초안")}</span><textarea aria-label={t("SQL 튜닝 초안")} className="prepare-code" readOnly value={sqlAdvice.sql}/></label><button className="button" onClick={()=>download(sqlAdvice.sql||'','preparation-tuning.sql')}>{t("SQL 초안 다운로드")}</button></section>}
    {chatHost?.visible&&chatHost.shell.current&&createPortal(<PreparationAgent turns={agentTurns} setTurns={setAgentTurns} context={agentContext} close={()=>closeChat?.()} apply={applyAgent} busy={busy}/>,chatHost.shell.current)}
    {result&&<section className="prepare-preview"><h3>{tx("{0} · {1}행",[result.name,number(result.rows)])}</h3><DatasetTable dataset={result}/><button className="button primary" onClick={()=>onCreated(result)}>{t("생성한 데이터로 차트 만들기")}</button></section>}
  </div>;
}

function Formula({value,onChange,columns,filter,disabled,initialColumn}:{initialColumn?:string;value:string;onChange:(v:string)=>void;columns:{value:string;label:string}[];filter:boolean;disabled:boolean}){
  const [left,setLeft]=useState(columns.some(item=>item.value===initialColumn)?initialColumn||'':''),[right,setRight]=useState(''),[operator,setOperator]=useState(filter?'==':'+'),[constant,setConstant]=useState(''),[operand,setOperand]=useState('column');
  return <div className="prepare-formula"><div className="prepare-fields"><SelectField searchable label={t("왼쪽 컬럼")} value={left} onChange={setLeft} options={columns} disabled={disabled}/><SelectField label={t("연산")} value={operator} onChange={setOperator} options={(filter?['==','!=','>','>=','<','<=']:['+','-','*','/','%']).map(v=>({value:v,label:v}))} disabled={disabled}/>{!filter&&<SelectField label={t('Right operand')} value={operand} onChange={setOperand} options={[{value:'column',label:t('Column')},{value:'constant',label:t('Constant value')}]} disabled={disabled}/>}
    {filter||operand==='constant'?<label className="field"><span>{filter?t("비교 값"):t("Constant value")}</span><input value={constant} onChange={e=>setConstant(e.target.value)} disabled={disabled}/></label>:<SelectField searchable label={t("오른쪽 컬럼")} value={right} onChange={setRight} options={columns} disabled={disabled}/>}<button className="button" disabled={disabled||!left||(!filter&&operand==='column'&&!right)||((filter||operand==='constant')&&!constant.trim())} onClick={()=>onChange(`col(${JSON.stringify(left)}) ${operator} ${filter||operand==='constant'?pythonLiteral(constant):`col(${JSON.stringify(right)})`}`)}>{t("수식 적용")}</button></div><label className="field"><span>{tx("{0} · 직접 편집 가능",[filter?t("필터 조건"):t("계산 수식")])}</span><input value={value} maxLength={4000} onChange={e=>onChange(e.target.value)} disabled={disabled} placeholder={t("col(\"매출\") - col(\"비용\")")}/></label><p className="small-note">{t("컬럼은 col(\"이름\")으로 참조합니다. 사칙연산·비교·괄호·&amp;·| 지원, 0으로 나누면 결측값으로 처리합니다.").replace('&amp;','&')}</p></div>;
}
