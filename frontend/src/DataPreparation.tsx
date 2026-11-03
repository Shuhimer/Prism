import { useEffect, useRef, useState } from 'react';
import { ArrowDown, ArrowUp, Code2, Plus, Trash2 } from 'lucide-react';
import { api, download, number, post, waitJob } from './api';
import { SelectField, Table } from './components';
import { DatasetTable } from './DatasetTable';
import { FeatureSelector } from './FeatureSelector';
import { useDatasetVersion } from './DatasetVersions';
import type { Cell, Dataset, DatasetInfo, Job } from './types';
import { uuid } from './types';
import './preparation.css';

const kinds = [['calculate','계산 컬럼'],['replace','문자열 치환'],['trim','양쪽 공백 제거'],['lower','소문자 변환'],['upper','대문자 변환'],['fill_null','결측값 채우기'],['cast','자료형 변환'],['rename','컬럼 이름 변경'],['drop','컬럼 삭제'],['filter','행 필터'],['unique','컬럼 기준 중복 제거']];
type Step = { id:string; kind:string; column:string; output:string; expression:string; find:string; replacement:string; value:string; dtype:string; overwrite:boolean };
type Node = { id:string; name:string; mode:'gui'|'python'; steps:Step[]; code:string; timeout_seconds:number };
type Preview = { columns:string[]; rows:Record<string,Cell>[]; schema:{name:string;dtype:string}[]; source_version:string; input_limit:number; row_limit:number; column_limit:number };
const freshStep = ():Step => ({id:uuid(),kind:'calculate',column:'',output:'',expression:'',find:'',replacement:'',value:'',dtype:'string',overwrite:false});
const literal = (value:string):unknown => { try { const parsed=JSON.parse(value); return parsed===null||['string','number','boolean'].includes(typeof parsed)?parsed:value; } catch { return value; } };
const pythonLiteral = (value:string) => { const parsed=literal(value); return parsed===null?'None':parsed===true?'True':parsed===false?'False':JSON.stringify(parsed); };
const payloadSteps = (steps:Step[]) => steps.map(({id: _id, ...step}) => ({...step,value:literal(step.value)}));

export function DataPreparation({datasets,selectedId,onCreated,refreshDatasets}:{datasets:DatasetInfo[];selectedId:string;onCreated:(d:Dataset)=>Promise<void>;refreshDatasets:()=>Promise<void>}) {
  const [sourceId,setSourceId]=useState(selectedId || datasets[0]?.id || '');
  const version=useDatasetVersion(sourceId);
  const [source,setSource]=useState<Dataset|null>(null),[mode,setMode]=useState<'gui'|'python'>('gui');
  const [steps,setSteps]=useState<Step[]>([freshStep()]),[code,setCode]=useState('');
  const [nodes,setNodes]=useState<Node[]>([{id:'initial',name:'GUI 전처리',mode:'gui',steps:[],code:'',timeout_seconds:60}]);
  const [active,setActive]=useState('initial');
  const [name,setName]=useState('전처리 결과'),[timeout,setTimeoutValue]=useState(60);
  const [python,setPython]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState(''),[status,setStatus]=useState('');
  const [preview,setPreview]=useState<Preview|null>(null),[result,setResult]=useState<Dataset|null>(null);
  const [previewColumns,setPreviewColumns]=useState<string[]>([]),[previewSchema,setPreviewSchema]=useState<string[]>([]);
  const [nodeSchemas,setNodeSchemas]=useState<Record<string,string[]>>({});
  const pending=useRef<AbortController|null>(null);
  const [metadataRetry,setMetadataRetry]=useState(0);
  useEffect(()=>{const controller=new AbortController();api<{python:boolean}>('/preparation/capabilities',{signal:controller.signal}).then(v=>setPython(v.python)).catch(()=>{});return()=>controller.abort();},[]);
  useEffect(()=>{
    const controller=new AbortController();pending.current?.abort();setBusy(false);setSource(null);setPreview(null);setResult(null);setError('');setPreviewColumns([]);setPreviewSchema([]);
    if(sourceId) api<Dataset>(`/datasets/${sourceId}`,{signal:controller.signal}).then(setSource).catch(e=>{if(!controller.signal.aborted)setError(e.message);});
    return()=>controller.abort();
  },[sourceId,version,metadataRetry]);
  useEffect(()=>()=>pending.current?.abort(),[]);
  const changeSteps=(value:Step[])=>{setSteps(value);setPreview(null);setResult(null);};
  function changeStep(index:number,patch:Partial<Step>){changeSteps(steps.map((s,i)=>i===index?{...s,...patch}:s));}
  const compiled=nodes.map(n=>n.id===active?{...n,mode,steps,code,timeout_seconds:timeout}:n);
  function selectNode(node:Node, all=compiled){
    setNodes(all);setActive(node.id);setMode(node.mode);setSteps(node.steps);setCode(node.code);setTimeoutValue(node.timeout_seconds);
  }
  function addNode(kind:'gui'|'python'){
    const node:Node={id:uuid(),name:kind==='gui'?'GUI 전처리':'Python 전처리',mode:kind,steps:kind==='gui'?[freshStep()]:[],code:'',timeout_seconds:60};
    selectNode(node,[...compiled,node]);setPreview(null);setResult(null);
  }
  const schemaKey=(all:Node[])=>JSON.stringify([sourceId,version,all]);
  function columnsBefore(index:number){
    let names=(source?.columns || []).map(c=>c.name);
    const apply=(operations:Step[])=>{for(const step of operations){
      if(step.kind==='drop')names=names.filter(n=>n!==step.column);
      else if(step.kind==='rename')names=names.map(n=>n===step.column?step.output:n);
      else if(step.output && !names.includes(step.output))names.push(step.output);
    }};
    const prior=compiled.slice(0,compiled.findIndex(n=>n.id===active));
    prior.forEach((node,i)=>{if(node.mode==='gui')apply(node.steps);else names=nodeSchemas[schemaKey(prior.slice(0,i+1))]||names;});
    apply(steps.slice(0,index));
    return [...new Set(names)].filter(Boolean).map(value=>({value,label:value}));
  }
  const physical=source?.managed_source?.current_version_id || source?.id || '';
  const history=(source as (Dataset & {preparation?:{source_id:string;recipe:{name:string;mode:'gui'|'python'|'workflow';nodes?:Node[];steps:Step[];code:string;timeout_seconds:number}}}) | null)?.preparation;
  const recipe=()=>({name,mode:'workflow',nodes:compiled.map(({id:_id,...n})=>({...n,steps:n.mode==='gui'?payloadSteps(n.steps):[]})),expected_version:physical,preview_columns:previewColumns});
  function restore(){
    if(!history)return;
    const saved=history.recipe;
    const restored=(saved.mode==='workflow'?saved.nodes||[]:[{...saved,name:saved.mode==='gui'?'GUI 전처리':'Python 전처리'}]).map(n=>({...n,id:uuid(),mode:n.mode as 'gui'|'python',steps:n.steps.map(s=>({...s,id:uuid(),value:typeof s.value==='string'?s.value:JSON.stringify(s.value)}))}));
    if(restored.length)selectNode(restored[0],restored);
    setName(saved.name+' 재실행');setSourceId(history.source_id);setPreview(null);setResult(null);
  }

  async function run(isPreview:boolean,throughActive=false){
    if(!source)return;const controller=new AbortController();pending.current?.abort();pending.current=controller;
    setBusy(true);setError('');setResult(null);setStatus(isPreview?'미리보기 준비 중…':'전체 데이터 전처리 작업 제출 중…');
    try{
      const job=await api<Job>(`/datasets/${sourceId}/prepare?background=true&preview=${isPreview}`,{...post(throughActive?{...recipe(),nodes:recipe().nodes.slice(0,compiled.findIndex(n=>n.id===active)+1),preview_columns:[]}:recipe()),signal:controller.signal});
      const done=await waitJob(job,current=>setStatus(`전처리 ${current.status==='running'?'실행 중':'대기 중'} · ${current.id.slice(0,8)}`),controller.signal);
      if(controller.signal.aborted)return;
      if(isPreview){const value=done.result?.value as Preview;setPreview(value);setPreviewSchema(value.schema.map(c=>c.name));setNodeSchemas(current=>({...current,[schemaKey(throughActive?compiled.slice(0,compiled.findIndex(n=>n.id===active)+1):compiled)]:value.schema.map(c=>c.name)}));}
      else{const dataset=await api<Dataset>(`/datasets/${done.result?.dataset_id}`,{signal:controller.signal});setResult(dataset);await refreshDatasets();}
      setStatus(isPreview?'표본 미리보기 완료':'새 데이터셋 생성 완료');
    }catch(reason){if(!controller.signal.aborted){setError(reason instanceof Error?reason.message:'전처리에 실패했습니다.');setStatus('');}}
    finally{if(!controller.signal.aborted)setBusy(false);}
  }
  function example(pandas=false){
    const numeric=source?.columns.find(c=>c.numeric)?.name;
    setCode(pandas ? '# pandas는 메모리에 데이터를 적재합니다.\nimport pandas as pd\ndata = pd.read_parquet("/input/source.parquet")\nresult = data.drop_duplicates()\n' : '# df는 원본을 읽는 Polars LazyFrame입니다.\nimport polars as pl\n'+(numeric?`result = df.with_columns((pl.col(${JSON.stringify(numeric)}) * 1.1).alias("보정값"))\n`:'result = df.unique()\n'));
    setPreview(null);setResult(null);
  }
  return <div className="preparation">
    <div className="prepare-heading"><div><h2>데이터 전처리</h2><p>단계를 순서대로 적용하고 새 데이터셋으로 저장합니다. 원본은 보존되며 결과는 차트·Join·분석·대시보드에서 사용할 수 있습니다.</p></div></div>
    <div className="prepare-source"><SelectField searchable label="전처리 원본 데이터셋" value={sourceId} onChange={setSourceId} options={datasets.map(d=>({value:d.id,label:`${d.name} · ${number(d.rows)}행`}))} disabled={busy}/><label className="field"><span>새 데이터셋 이름</span><input value={name} maxLength={120} onChange={e=>setName(e.target.value)} disabled={busy}/></label></div>
    {source && <p className="small-note">원본 {number(source.rows)}행 · {source.columns.length}개 컬럼 · 실행 시 선택 버전에 고정됩니다.</p>}
    {history&&<div className="prepare-history"><strong>전처리로 생성된 데이터셋</strong><button className="button" disabled={busy} onClick={restore}>원본에서 이 전처리 설정 다시 사용</button></div>}
    <section className="prepare-workflow" aria-label="전처리 워크플로우">
      <div className="prepare-flow" role="list"><div className="prepare-node endpoint" role="listitem"><strong>원본</strong><span>{source?.name||'데이터셋 선택'}</span></div>
      {compiled.map((node,index)=><div className="prepare-node-wrap" key={node.id} role="listitem"><span aria-hidden="true">→</span><div className={`prepare-node ${node.id===active?'selected':''}`}><button className="text-button" aria-pressed={node.id===active} disabled={busy} onClick={()=>selectNode(node)}><strong>{index+1}. {node.name}</strong><span>{node.mode==='gui'?`GUI · ${node.steps.length}개 작업`:'Python · 격리 실행'}</span></button><div className="button-row"><button className="icon-button" aria-label={`${index+1}번 노드 앞으로`} disabled={busy||index===0} onClick={()=>{const next=[...compiled];[next[index-1],next[index]]=[next[index],next[index-1]];setNodes(next);setPreview(null);setResult(null);}}><ArrowUp size={14}/></button><button className="icon-button" aria-label={`${index+1}번 노드 뒤로`} disabled={busy||index===compiled.length-1} onClick={()=>{const next=[...compiled];[next[index+1],next[index]]=[next[index],next[index+1]];setNodes(next);setPreview(null);setResult(null);}}><ArrowDown size={14}/></button><button className="icon-button danger" aria-label={`${index+1}번 노드 삭제`} disabled={busy||compiled.length===1} onClick={()=>{const next=compiled.filter(n=>n.id!==node.id);selectNode(next.find(n=>n.id===active)||next[0],next);setPreview(null);setResult(null);}}><Trash2 size={14}/></button></div></div></div>)}
      <span aria-hidden="true">→</span><div className="prepare-node endpoint" role="listitem"><strong>결과 데이터셋</strong><span>{name}</span></div></div>
      <div className="button-row"><button className="button" disabled={busy||nodes.length>=20} onClick={()=>addNode('gui')}><Plus size={15}/>GUI 노드 추가</button><button className="button" disabled={busy||nodes.length>=20} onClick={()=>addNode('python')}><Plus size={15}/>Python 노드 추가</button></div>
      <p className="small-note">왼쪽부터 순서대로 실행합니다. 노드를 선택하면 아래에서 편집할 수 있습니다. 모든 노드가 성공한 경우에만 결과를 저장합니다.</p>
    </section>
    <label className="field"><span>선택한 노드 이름</span><input value={compiled.find(n=>n.id===active)?.name||''} maxLength={120} disabled={busy} onChange={e=>setNodes(compiled.map(n=>n.id===active?{...n,name:e.target.value}:n))}/></label>
    {mode==='gui'? <><ol className="prepare-steps">{steps.map((step,index)=><li key={step.id}>
      <div className="prepare-step-heading"><strong>{index+1}단계</strong><button className="icon-button" aria-label={`${index+1}단계 위로`} disabled={busy||index===0} onClick={()=>{const next=[...steps];[next[index-1],next[index]]=[next[index],next[index-1]];changeSteps(next);}}><ArrowUp size={15}/></button><button className="icon-button" aria-label={`${index+1}단계 아래로`} disabled={busy||index===steps.length-1} onClick={()=>{const next=[...steps];[next[index+1],next[index]]=[next[index],next[index+1]];changeSteps(next);}}><ArrowDown size={15}/></button><button className="icon-button danger" aria-label={`${index+1}단계 삭제`} disabled={busy} onClick={()=>changeSteps(steps.filter(s=>s.id!==step.id))}><Trash2 size={15}/></button></div>
      <div className="prepare-fields"><SelectField label={`${index+1}단계 작업`} value={step.kind} options={kinds.map(([value,label])=>({value,label}))} onChange={kind=>changeStep(index,{kind})} disabled={busy}/>
      {!['calculate','filter'].includes(step.kind)&&<SelectField searchable label={`${index+1}단계 대상 컬럼`} value={step.column} options={columnsBefore(index)} onChange={column=>changeStep(index,{column})} disabled={busy}/>}
      {!['drop','filter','unique'].includes(step.kind)&&<label className="field"><span>결과 컬럼 이름 {['calculate','rename'].includes(step.kind)?'':'(비우면 기존 컬럼 변환)'}</span><input value={step.output} onChange={e=>changeStep(index,{output:e.target.value})} disabled={busy}/></label>}
      {step.kind==='replace'&&<><label className="field"><span>찾을 문자열 (정규식 아님)</span><input value={step.find} onChange={e=>changeStep(index,{find:e.target.value})} disabled={busy}/></label><label className="field"><span>바꿀 문자열</span><input value={step.replacement} onChange={e=>changeStep(index,{replacement:e.target.value})} disabled={busy}/></label></>}
      {step.kind==='cast'&&<SelectField label="변환 자료형" value={step.dtype} onChange={dtype=>changeStep(index,{dtype})} options={['string','integer','float','boolean','date','datetime'].map(value=>({value,label:value}))} disabled={busy}/>}
      {step.kind==='fill_null'&&<label className="field"><span>채울 값 (숫자·문자열·true/false)</span><input value={step.value} onChange={e=>changeStep(index,{value:e.target.value})} disabled={busy}/></label>}
      </div>
      {['calculate','filter'].includes(step.kind)&&<Formula key={`${step.id}-${step.kind}`} value={step.expression} onChange={expression=>changeStep(index,{expression})} columns={columnsBefore(index)} filter={step.kind==='filter'} disabled={busy}/>}
      {!['drop','rename','filter','unique'].includes(step.kind)&&<label className="prepare-check"><input type="checkbox" checked={step.overwrite} onChange={e=>changeStep(index,{overwrite:e.target.checked})} disabled={busy}/>결과 이름이 이미 있으면 해당 컬럼 덮어쓰기 허용</label>}
      {step.kind==='unique'&&<p className="small-note">선택 컬럼의 값이 같은 행 중 첫 번째 행을 남깁니다. 다른 컬럼 값이 달라도 제거될 수 있습니다.</p>}
    </li>)}</ol><button className="button" onClick={()=>changeSteps([...steps,freshStep()])} disabled={busy||steps.length>=50}><Plus size={15}/>단계 추가</button></>:
    <div className="prepare-python"><div className="button-row"><Code2 size={18}/><strong>Python · pandas / Polars</strong><button className="text-button" disabled={busy} onClick={()=>example()}>Polars 예제</button><button className="text-button" disabled={busy} onClick={()=>example(true)}>pandas 예제</button></div><p className="small-note">df는 앞 노드의 결과를 읽는 Polars LazyFrame입니다. 최종 표를 result에 지정하세요. 파일 경로는 /input/source.parquet이며 읽기 전용입니다. 네트워크·추가 패키지 설치는 지원하지 않습니다. 대용량에는 Polars lazy 연산을 권장합니다.</p><label className="field"><span>전처리 Python 코드</span><textarea aria-label="전처리 Python 코드" className="prepare-code" spellCheck={false} value={code} maxLength={32000} onChange={e=>{setCode(e.target.value);setPreview(null);setResult(null);}} disabled={busy} placeholder={'result = df.with_columns(\n    (pl.col("매출") - pl.col("비용")).alias("이익")\n)'}/></label><label className="field"><span>Python 실행 제한 시간 (초)</span><input type="number" min={1} max={3600} value={timeout} onChange={e=>setTimeoutValue(Number(e.target.value))} disabled={busy}/></label>{!python&&<p className="prepare-warning" role="status">Python은 관리자가 격리 실행 환경을 활성화한 뒤 사용할 수 있습니다. GUI 전처리는 바로 사용할 수 있습니다.</p>}</div>}
    <details className="prepare-preview-columns"><summary>미리보기 컬럼 선택 · 비우면 새 컬럼 우선 자동 선택</summary><FeatureSelector label="미리보기 컬럼" options={mode==='gui'?columnsBefore(steps.length).map(c=>c.value):previewSchema.length?previewSchema:(source?.columns || []).map(c=>c.name)} value={previewColumns} onChange={value=>{setPreviewColumns(value);setPreview(null);}} limit={50} disabled={busy}/></details>
    <div className="prepare-actions"><button className="button" disabled={busy||!source||compiled.slice(0,compiled.findIndex(n=>n.id===active)+1).some(n=>n.mode==='python'&&!python)} onClick={()=>void run(true,true)}>선택 노드까지 미리보기</button><button className="button" disabled={busy||!source||!name.trim()||(compiled.some(n=>n.mode==='python')&&!python)} onClick={()=>void run(true)}>표본 미리보기</button><button className="button primary" disabled={busy||!source||!name.trim()||(compiled.some(n=>n.mode==='python')&&!python)} onClick={()=>void run(false)}>전체 데이터로 새 데이터셋 생성</button><button className="text-button" disabled={busy||!source} onClick={()=>download(JSON.stringify(recipe(),null,2),'preparation-recipe.json')}>전처리 설정 다운로드</button></div>
    <p className="small-note">미리보기: 원본 앞 1,000행에서 실행 → 결과 최대 100행·50열. 전체 데이터의 결과·오류 여부를 보장하지 않습니다. 전체 생성은 서버 작업으로 실행됩니다.</p>
    {status&&<p role="status">{status}</p>}{error&&<div className="error-banner" role="alert"><span>{error}</span><button className="button" disabled={busy} onClick={()=>setMetadataRetry(v=>v+1)}>원본 정보 다시 읽기</button></div>}
    {preview&&<section className="prepare-preview"><h3>변환 후 표본 · {preview.schema.length}개 컬럼</h3><Table columns={preview.columns} rows={preview.rows} label="전처리 표본 미리보기"/><details><summary>변환 후 스키마</summary><Table columns={['name','dtype']} rows={preview.schema}/></details></section>}
    {result&&<section className="prepare-preview"><h3>{result.name} · {number(result.rows)}행</h3><DatasetTable dataset={result}/><button className="button primary" onClick={()=>onCreated(result)}>생성한 데이터로 차트 만들기</button></section>}
  </div>;
}

function Formula({value,onChange,columns,filter,disabled}:{value:string;onChange:(v:string)=>void;columns:{value:string;label:string}[];filter:boolean;disabled:boolean}){
  const [left,setLeft]=useState(''),[right,setRight]=useState(''),[operator,setOperator]=useState(filter?'==':'+'),[constant,setConstant]=useState('');
  return <div className="prepare-formula"><div className="prepare-fields"><SelectField searchable label="왼쪽 컬럼" value={left} onChange={setLeft} options={columns} disabled={disabled}/><SelectField label="연산" value={operator} onChange={setOperator} options={(filter?['==','!=','>','>=','<','<=']:['+','-','*','/','%']).map(v=>({value:v,label:v}))} disabled={disabled}/>{filter?<label className="field"><span>비교 값</span><input value={constant} onChange={e=>setConstant(e.target.value)} disabled={disabled}/></label>:<SelectField searchable label="오른쪽 컬럼" value={right} onChange={setRight} options={columns} disabled={disabled}/>}<button className="button" disabled={disabled||!left||(!filter&&!right)} onClick={()=>onChange(`col(${JSON.stringify(left)}) ${operator} ${filter?pythonLiteral(constant):`col(${JSON.stringify(right)})`}`)}>수식 적용</button></div><label className="field"><span>{filter?'필터 조건':'계산 수식'} · 직접 편집 가능</span><input value={value} onChange={e=>onChange(e.target.value)} disabled={disabled} placeholder={'col("매출") - col("비용")'}/></label><p className="small-note">컬럼은 col("이름")으로 참조합니다. 사칙연산·비교·괄호·&amp;·| 지원, 0으로 나누면 결측값으로 처리합니다.</p></div>;
}
