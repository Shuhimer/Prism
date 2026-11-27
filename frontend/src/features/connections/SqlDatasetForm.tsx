import {HelpTip} from '../inputs/HelpTip';
import {useEffect,useRef,useState} from 'react';
import {Play,Plus,LoaderCircle,CheckCircle2} from 'lucide-react';
import {ApiError,api,post,waitJob} from '../../api';
import {SelectField} from '../../components';
import {t,timezone} from '../../i18n';
import type {Cell,Dataset,Job} from '../../types';
import {parameterNames,defaultParameter,sqlFormProblem,type SqlParameter} from './sqlParameters';
import './sqlDataset.css';
import {RegistrationAttempt} from './registrationAttempt';
import {buildInitialManagedDataset} from './initialManagedBuild';
import {tableReference} from './sqlIdentifiers';
import {SqlTemporalParameter} from './SqlTemporalParameter';
import {SqlTableBrowser} from './SqlTableBrowser';
import {SqlRegistrationDialog} from './SqlRegistrationDialog';
import {SqlIncrementalOptions} from './SqlIncrementalOptions';
import {freshIncremental,incrementalConfig,validIncremental,simpleIncrementalSql} from './incrementalForm';
export type SqlPreview={connection_revision?:number;schema?:{name:string;dtype:string|null}[];columns:string[];rows:Record<string,Cell>[];truncated:boolean;parameters:Record<string,Cell>;executed_at:string;timezone:string};
export function SqlDatasetForm({connection,connectionRevision,kind,tables,name,timeout,onPreview,onCreated,onBusyChange}:{connection:string;connectionRevision?:number;kind:string;tables:string[];name:string;timeout:number;onPreview:(value:SqlPreview|null)=>void;onCreated:(data:Dataset)=>Promise<void>;onBusyChange?:(busy:boolean)=>void}){
 const [incremental,setIncremental]=useState(freshIncremental);const [previewColumns,setPreviewColumns]=useState<string[]>([]);const incrementalAvailable=managedPilot(kind);
 const [sql,setSql]=useState(tables.length?`SELECT * FROM ${tableReference(tables[0],kind)}`:'');const [parameters,setParameters]=useState<Record<string,SqlParameter>>({});
 const [zone,setZone]=useState(timezone());const [managed,setManaged]=useState(true);const [interval,setInterval]=useState(()=>['sqlite','duckdb'].includes(kind)?'':'60');
 const editor=useRef<HTMLTextAreaElement>(null);const [preview,setPreview]=useState<SqlPreview|null>(null),[confirming,setConfirming]=useState(false);
 const [busy,setBusy]=useState(false),[staleConnection,setStaleConnection]=useState(false);const [error,setError]=useState('');const [tested,setTested]=useState('');const controller=useRef<AbortController|null>(null);const attempt=useRef(new RegistrationAttempt());const busyCallback=useRef(onBusyChange);busyCallback.current=onBusyChange;useEffect(()=>()=>{controller.current?.abort();busyCallback.current?.(false);},[]);
 const names=parameterNames(sql),params=Object.fromEntries(names.map(key=>[key,parameters[key]||defaultParameter(key)]));const spec={connection,name,sql,parameters:params,timezone:zone,timeout_seconds:timeout,expected_connection_revision:connectionRevision??null};
 const signature=JSON.stringify({connection,connectionRevision,sql,parameters:params,timezone:zone,timeout_seconds:timeout});const latestSignature=useRef(signature);latestSignature.current=signature;
 useEffect(()=>{setTested('');setError('');setPreview(null);setConfirming(false);onPreview(null);},[signature]);
 const schemaSignature=JSON.stringify({connection,sql,parameters:params});
 useEffect(()=>{setPreviewColumns([]);setIncremental(previous=>({...previous,key:'',watermark:'',confirmed:false,timeColumn:''}));},[schemaSignature]);
 const temporalColumns=(preview?.schema||[]).filter(column=>!column.dtype||/date|time|string|text/i.test(column.dtype)).map(column=>column.name);
 const problem=sqlFormProblem(name,sql,params,zone,timeout,interval,managed&&!['sqlite','duckdb'].includes(kind));const valid=!problem;
 function change(key:string,patch:Partial<SqlParameter>){setParameters(previous=>({...previous,[key]:{...params[key],...patch}}));}
 const ready=valid&&!staleConnection&&tested===signature&&!!preview?.rows.length&&(!managed||!incrementalAvailable||(validIncremental(incremental)&&(!incremental.enabled||(previewColumns.includes(incremental.key)&&previewColumns.includes(incremental.watermark)&&(!incremental.maxAgeDays||temporalColumns.includes(incremental.timeColumn))&&names.length===0&&simpleIncrementalSql(sql)))));
 function insertTable(table:string){const input=editor.current;if(!sql.trim()||tables.some(item=>sql.trim()===`SELECT * FROM ${tableReference(item,kind)}`||sql.trim()===`SELECT * FROM ${item}`)){setSql(`SELECT * FROM ${tableReference(table,kind)}`);requestAnimationFrame(()=>input?.focus());return;}const start=input?.selectionStart??sql.length,end=input?.selectionEnd??start,reference=tableReference(table,kind);const text=sql.slice(0,start)+reference+sql.slice(end);setSql(text);requestAnimationFrame(()=>{input?.focus();input?.setSelectionRange(start+reference.length,start+reference.length);});}
 async function run(test:boolean){
  if(busy||!valid||(!test&&!ready))return;
  const registrationSignature=JSON.stringify({spec,managed,interval,incremental});
  if(!attempt.current.enter(test?`test:${signature}`:registrationSignature))return;
  const abort=new AbortController();controller.current=abort;
  setBusy(true);onBusyChange?.(true);setError('');
  try{
   if(test){
    setTested('');setPreview(null);setPreviewColumns([]);onPreview(null);
    const result=await api<SqlPreview>('/connectors/query/test',{...post(spec),signal:abort.signal});
    if(latestSignature.current!==signature)return;
    if(connectionRevision!==undefined&&result.connection_revision!==undefined&&result.connection_revision!==connectionRevision)throw new Error(t('Connection changed. Reload the connection and test SQL again.'));
    setPreview(result);onPreview(result);
    setPreviewColumns(result.schema?result.schema.filter(column=>/^int(8|16|32|64)$/.test(column.dtype||'')).map(column=>column.name):[]);
    if(result.rows.length)setTested(signature);
    else setError(t('SQL returned no rows. Adjust filters or parameter values.'));
   }else{
    const datasetId=await attempt.current.datasetId(async()=>{
     let endpoint='/connectors/query',body:unknown={...spec,expected_connection_revision:preview?.connection_revision??connectionRevision??null};
     if(managed){
      const sourceId=await attempt.current.sourceId(async()=>{
       const source=await api<{id:string}>('/managed-sources',{
        ...post({...spec,expected_connection_revision:preview?.connection_revision??connectionRevision??null,refresh_interval_seconds:!['sqlite','duckdb'].includes(kind)&&interval?+interval*60:null,
         incremental:incrementalAvailable?incrementalConfig(incremental):null}),signal:abort.signal});
       return source.id;
      });
      return buildInitialManagedDataset(sourceId,abort.signal);
     }
     const job=await waitJob(await api<Job>(endpoint,{...post(body),signal:abort.signal}),undefined,abort.signal);
     if(!job.result?.dataset_id)throw new Error('Dataset build completed without a dataset.');
     return String(job.result.dataset_id);
    });
    await onCreated(await api<Dataset>(`/datasets/${datasetId}`,{signal:abort.signal}));
    setConfirming(false);setTested('');setPreview(null);
   }
  }catch(reason){
   if(!abort.signal.aborted){setError(reason instanceof Error?reason.message:String(reason));if(reason instanceof ApiError&&reason.code==='connection_revision_changed'||reason instanceof Error&&reason.message===t('Connection changed. Reload the connection and test SQL again.'))setStaleConnection(true);}
  }finally{
   attempt.current.leave();
   if(!abort.signal.aborted){setBusy(false);onBusyChange?.(false);}
  }
 }

 return <><fieldset className="sql-dataset" disabled={busy}><div className="sql-form-guidance"><p className="small-note">{t('Choose a table or write SQL.')}</p><HelpTip label={t('SQL setup')}>{t('Choose a table or write SQL, test to preview up to 100 rows, then review registration. Changing SQL or parameters requires another test.')}</HelpTip></div><div className="sql-query-workspace"><SqlTableBrowser tables={tables} insert={insertTable} disabled={busy}/><label className="field"><span>SQL<HelpTip label={t('SQL')}>{t('Use :name parameters without quotes. Only named parameters are supported.')}</HelpTip></span><small className="sql-query-scope" role="note">{t('Only read-only SELECT queries are allowed. This connection cannot change source data.')}</small><textarea ref={editor} rows={7} value={sql} onChange={e=>setSql(e.target.value)} spellCheck={false} aria-label="SQL" placeholder="SELECT * FROM public.orders WHERE order_date >= :dt"/></label></div>

 {names.length>0&&<><label className="field"><span>{t('Parameter time zone')}<HelpTip label={t('Parameter time zone')}>{t('Date parameters are recalculated for every execution in this time zone. Native timestamps use local wall time.')}</HelpTip></span><input value={zone} onChange={e=>setZone(e.target.value)} placeholder="Asia/Seoul"/></label>{names.map(key=><div className="sql-parameter" key={key}><strong>:{key}</strong><SelectField label={t('Value source')} value={params[key].source} onChange={source=>change(key,{source:source as SqlParameter['source'],...(source==='relative'?{value:'today',offset_days:0}:{})})} options={[['literal','Fixed value'],['today','Execution date'],['now','Execution time'],['relative','Relative date / time']].map(([value,label])=>({value,label:t(label)}))}/>{params[key].source==='literal'?<><SelectField label={t('Value type')} value={params[key].type} onChange={type=>change(key,{type:type as SqlParameter['type']})} options={['text','integer','number','boolean','date','datetime'].map(value=>({value,label:value}))}/><label className="field"><span>{t('Value')}</span><input maxLength={4096} inputMode={['integer','number'].includes(params[key].type)?'decimal':undefined} placeholder={params[key].type==='date'?'YYYY-MM-DD':params[key].type==='datetime'?'YYYY-MM-DDTHH:mm:ss':params[key].type==='boolean'?'true / false':undefined} value={params[key].value} onChange={e=>change(key,{value:e.target.value})}/></label></>:<SqlTemporalParameter value={params[key]} onChange={patch=>change(key,patch)}/>}</div>)}</>}
 {<><label className="managed-opt-in"><input type="checkbox" checked={managed} onChange={e=>setManaged(e.target.checked)}/>{t('갱신 가능한 SQL 데이터셋으로 등록')}</label>{managed&&!['sqlite','duckdb'].includes(kind)&&<label className="field"><span>{t('자동 갱신 간격 (분)')}</span><input type="number" min={1} max={43200} step={1} value={interval} onChange={e=>setInterval(e.target.value)} placeholder={t('Manual refresh')}/></label>}</>}
 {managed&&incrementalAvailable&&<SqlIncrementalOptions value={incremental} onChange={setIncremental} columns={previewColumns} tested={tested===signature} temporalColumns={temporalColumns} zone={zone} onZoneChange={setZone}/>}
 {tested===signature&&preview&&<p role="status" className="sql-test-passed"><CheckCircle2 size={16}/>{t('SQL test passed')}</p>}
 {managed&&incrementalAvailable&&incremental.enabled&&(names.length>0||!simpleIncrementalSql(sql))&&<p role="alert" className="modeler-error">{t('Incremental refresh requires SELECT * FROM one table, without parameters or filters. Use retention settings for the rolling time window.')}</p>}
 {!ready&&!problem&&!error&&<p role="status" className="small-note">{t(tested!==signature?'Test SQL successfully before reviewing registration.':'Complete the refresh settings before reviewing registration.')}</p>}
 {problem&&<p role="status" className="small-note">{t(problem)}</p>}
 {error&&!confirming&&<p role="alert" className="modeler-error">{t(error)}{staleConnection&&<button type="button" className="button" onClick={()=>window.dispatchEvent(new Event('prism:connections-changed'))}>{t('새로고침')}</button>}</p>}<div className="sql-actions"><button type="button" className="button" disabled={!valid||busy} onClick={()=>void run(true)}>{busy?<LoaderCircle size={16} className="spin"/>:<Play size={16}/>} {t('Test SQL')}</button><button type="button" className="button primary" disabled={busy||!ready} onClick={()=>setConfirming(true)}><Plus size={16}/>{t('Review registration')}</button><HelpTip label={t('Test SQL')}>{t('Test shows up to 100 rows. Changing SQL or parameters requires another test before registration.')}</HelpTip></div></fieldset>
 {confirming&&preview&&<SqlRegistrationDialog name={name} connection={connection} sql={sql} preview={preview} managed={managed} interval={interval} busy={busy} error={t(error)} reload={staleConnection?()=>window.dispatchEvent(new Event('prism:connections-changed')):undefined} recipes={params} incremental={managed&&incrementalAvailable?incrementalConfig(incremental):null} close={()=>setConfirming(false)} confirm={()=>void run(false)}/>}</>;

}

function managedPilot(kind:string){return ['sqlite','postgres','jdbc'].includes(kind);}
