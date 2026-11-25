import {NumericParameter} from './NumericParameter';
import {validSurfaceBounds} from './surfaceValidity';
import {HelpTip} from '../inputs/HelpTip';
import './scenario.css';
import { JointSupportDetails } from './JointSupportDetails';
import { supportFields, supportTable, type JointSupport } from './inputSupport';
import type { SurfaceData } from './ResponseSurface';
import { AnalysisPlot } from './AnalysisPlot';
import { chartOption } from '../charts/localizedChartOptions';
import { useEffect,useMemo,useRef,useState } from 'react';
import {RotateCcw,X} from 'lucide-react';
import { api,post,waitJob,number } from '../../api';
import { t, useLocale } from '../../i18n';
import { uuid } from '../../types';
import { Table,SelectField } from '../../components';
import type { AnalysisResult,ChartResult,Job,Widget } from '../../types';
export type ScenarioModel={features:string[];target:string;baseline:number[];minimum:number[];maximum:number[];classes?:string[]};
type Prediction={prediction:number|string;probabilities?:Record<string,number>;joint_support?:JointSupport};
type Outcome={surface?:SurfaceData;baseline:Prediction;scenario:Prediction;outside_training_range:string[];curve:Array<{input:number;prediction:number|string;probabilities?:Record<string,number>;extrapolated:boolean;joint_support?:JointSupport}>;notes:string[]};
export function ScenarioPanel({result,runId,onSave,canSave}:{result:AnalysisResult;runId:string;onSave:(w:Widget)=>void;canSave:boolean}) {
  const model=result.simulation!;
  const language=useLocale();
  const [auto,setAuto]=useState(true),[previewBusy,setPreviewBusy]=useState(false);
  const requestRef=useRef<AbortController|null>(null);
  const saveRequest=useRef<AbortController|null>(null);
  useEffect(()=>()=>saveRequest.current?.abort(),[]);
  const previewTimer=useRef<ReturnType<typeof setTimeout>|null>(null);
  const [drafts,setDrafts]=useState<Record<string,string>>({});
  const invalid=Object.entries(drafts).filter(([,value])=>value.trim()===''||!Number.isFinite(Number(value))).map(([name])=>name);
  const invalidKey=invalid.join('\0');
  const [active,setActive]=useState<string[]>(()=>model.features.slice(0,1)),[dirty,setDirty]=useState(false);
  const [values,setValues]=useState<Record<string,number>>(()=>Object.fromEntries(model.features.map((f,i)=>[f,model.baseline[i]])));
  const [vary,setVary]=useState(model.features[0]);
  const [outcomeVary,setOutcomeVary]=useState(model.features[0]);
  const [outcomeValues,setOutcomeValues]=useState(values);
  const [two,setTwo]=useState(false);
  const [grid,setGrid]=useState(()=>({x:model.features[0],y:model.features[1]||'',x_lower:model.minimum[0],x_upper:model.maximum[0],y_lower:model.minimum[1]??0,y_upper:model.maximum[1]??1,points:11,rotation:35,elevation:35,class_label:model.classes?.[0]??null,display:'heatmap' as SurfaceData['display']}));
  const gridInvalid=two&&!validSurfaceBounds(grid);
  const incomplete=invalid.length>0||gridInvalid;
  const changeGrid=(patch:Partial<typeof grid>)=>{setGrid({...grid,...patch});setDirty(true);};
  const selectAxis=(axis:'x'|'y',feature:string)=>{const i=model.features.indexOf(feature),other=axis==='x'?'y':'x',previous=model.features.indexOf(grid[axis]);changeGrid({...(feature===grid[other]?{[other]:grid[axis],[other+'_lower']:model.minimum[previous],[other+'_upper']:model.maximum[previous]}:{}),[axis]:feature,[axis+'_lower']:model.minimum[i],[axis+'_upper']:model.maximum[i]});};
  const [outcome,setOutcome]=useState<Outcome|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState('');
  const previewPlot=useMemo<ChartResult|null>(() => {
    if(outcome?.surface)return {kind:'heatmap',source_rows:outcome.surface.cells.length,data:[],surface:outcome.surface};
    if(!outcome?.curve.length)return null;
    return {
      kind:'scatter',source_rows:outcome.curve.length,x_label:outcomeVary,
      y_label:outcome.scenario.probabilities?t('Class probability'):model.target,
      data:[
        ...outcome.curve.flatMap(row=>row.probabilities
          ? Object.entries(row.probabilities).map(([group,y])=>({x:row.input,y,size:1,group}))
          : typeof row.prediction==='number'?[{x:row.input,y:row.prediction,size:1,group:t('Prediction')}]:[]),
        ...(typeof outcome.scenario.prediction==='number'
          ? [{x:outcomeValues[outcomeVary],y:outcome.scenario.prediction,size:8,group:t('Current scenario')}]:[]),
      ],
    };
  },[outcome,outcomeVary,outcomeValues,model.target,language]);
  const previewOption=useMemo(()=>previewPlot&&!previewPlot.surface
    ? chartOption({kind:'scatter',color:'#6c5ce7',x:outcomeVary,y:model.target},previewPlot):null,
    [previewPlot,outcomeVary,model.target]);
  function removePredictor(name:string){
    const next=active.filter(f=>f!==name),i=model.features.indexOf(name);
    setActive(next);setValues({...values,[name]:model.baseline[i]});
    setDrafts(previous=>{const updated={...previous};delete updated[name];return updated;});
    if(vary===name)setVary(next[0]||'');
    if(two&&(grid.x===name||grid.y===name))setTwo(false);
    setDirty(true);
  }
  const index=model.features.indexOf(vary);
  const body=()=>({values,...(two?{surface:grid}:model.minimum[index]<model.maximum[index]?{vary,lower:model.minimum[index],upper:model.maximum[index],points:21}:{})});
  const payloadKey=JSON.stringify({request:body(),invalid:invalidKey,gridInvalid},(key,value)=>['rotation','elevation','display'].includes(key)?undefined:value);
  const inputKeyRef=useRef(payloadKey);inputKeyRef.current=payloadKey;
  async function calculate(){
    if(incomplete)return;
    if(previewTimer.current)clearTimeout(previewTimer.current);
    const requestKey=payloadKey;
    requestRef.current?.abort();
    const controller=new AbortController();requestRef.current=controller;
    setPreviewBusy(true);setError('');
    try{
      const next=await api<Outcome>(`/analysis-runs/${runId}/simulate`,{...post(body()),signal:controller.signal});
      if(!controller.signal.aborted&&inputKeyRef.current===requestKey){setOutcome(next);setOutcomeVary(vary);setOutcomeValues({...values});setDirty(false);}
    }catch(e){if(!controller.signal.aborted)setError(e instanceof Error?e.message:String(e));}
    finally{if(requestRef.current===controller)setPreviewBusy(false);}
  }
  useEffect(()=>{
    requestRef.current?.abort();setPreviewBusy(false);
    if(!auto||incomplete)return;
    const timer=setTimeout(()=>void calculate(),400);previewTimer.current=timer;
    return()=>{clearTimeout(timer);requestRef.current?.abort();};
  },[payloadKey,auto,runId]);
  async function execute(save=false){
    if(!save){await calculate();return;}
    if(saveRequest.current||busy||!canSave||incomplete||dirty||previewBusy||!outcome)return;
    const controller=new AbortController();saveRequest.current=controller;
    setBusy(true);setError('');
    try {
      if(save){
        const job=await waitJob(await api<Job>(`/datasets/${result.dataset_id}/analysis?background=true`,{...post({...result.parameters,persist_model:false,scenario_run_id:runId,scenario:body()}),signal:controller.signal}),undefined,controller.signal);
        if(controller.signal.aborted)return;
        if(!job.result?.analysis)throw Error(t('Scenario result was not saved.'));
        onSave({id:uuid(),kind:'analysis',wide:true,datasetId:result.dataset_id!,runId:job.id,view:two?'plot':'table',tableIndex:1,config:{kind:'bar',title:`${t('Saved scenario')} · ${model.target}`,x:'case',y:'prediction',group:'',size:'',aggregation:'sum',bins:15,color:'#6c5ce7',filter_column:'',filter_op:'contains',filter_value:''}});
      }
    }catch(e){if(!controller.signal.aborted)setError(e instanceof Error?e.message:String(e));}finally{if(saveRequest.current===controller)saveRequest.current=null;if(!controller.signal.aborted)setBusy(false);}
  }
  return <section className="panel scenario-panel"><header className="scenario-heading"><div><h2>{t('Prediction simulation')}</h2><p className="small-note">{t('Model prediction, not a causal effect. No retraining.')}</p></div><label className="scenario-auto"><input type="checkbox" checked={auto} onChange={e=>setAuto(e.target.checked)}/>{t('Auto update')}</label></header>
    <div className="scenario-workspace"><div className="scenario-controls">
    <fieldset disabled={busy} style={{border:0,padding:0,minWidth:0,margin:0}}>
    {!two&&active.length>0&&<SelectField searchable label={t('Sensitivity predictor')} value={vary} options={active.map(value=>({value,label:value}))} onChange={v=>{setVary(v);setDirty(true);}}/>}
    {model.features.length>=2&&<label className="field"><span><input type="checkbox" checked={two} onChange={e=>{setTwo(e.target.checked);if(e.target.checked)setActive(previous=>[...new Set([...previous,grid.x,grid.y])]);setDirty(true);}}/>{t('Vary two predictors together')}</span></label>}
    {two&&<div className="prepare-fields">
      {(['x','y'] as const).map(axis=><div key={axis}><SelectField label={axis==='x'?t('Surface X predictor'):t('Surface Y predictor')} value={grid[axis]} options={model.features.map(value=>({value,label:value}))} onChange={feature=>selectAxis(axis,feature)}/>
        {(['lower','upper'] as const).map(bound=>{const key=`${axis}_${bound}` as 'x_lower'|'x_upper'|'y_lower'|'y_upper';return <NumericParameter key={key} label={`${axis.toUpperCase()} · ${bound==='lower'?t('Lower bound'):t('Upper bound')}`} value={grid[key]} min={-Number.MAX_VALUE} max={Number.MAX_VALUE} step="any" onChange={value=>changeGrid({[key]:value})}/>;})}</div>)}
      <NumericParameter label="Grid points per axis (2–21)" value={grid.points} min={2} max={21} onChange={points=>changeGrid({points})}/>
      <div className="context-help"><HelpTip label={t('Grid points per axis (2–21)')}>{t('At most 441 predictions. Other predictors use the values entered above.')}</HelpTip></div>
      {!!model.classes?.length&&<SelectField label={t('Probability class')} value={grid.class_label||''} options={model.classes.map(value=>({value,label:value}))} onChange={class_label=>changeGrid({class_label})}/>}
      {gridInvalid&&<p className="small-note" role="status" style={{gridColumn:'1 / -1'}}>{t('Enter finite increasing axis bounds and an integer grid size from 2 to 21.')}</p>}
    </div>}
    <div className="scenario-search"><SelectField key={active.join('\0')} searchable label={t('Add simulation variable')} value="" empty={t('Choose a predictor')} options={model.features.filter(name=>!active.includes(name)).map(name=>({value:name,label:name}))} disabled={active.length===model.features.length} onChange={name=>{if(model.features.includes(name)&&!active.includes(name)){setActive([...active,name]);if(!vary)setVary(name);}}}/><p className="small-note">{t('Variables not added stay at baseline. Removing a variable resets its value.')}</p></div>
    <div className="scenario-predictors">{model.features.map((name,i)=>({name,i})).filter(({name})=>active.includes(name)).map(({name,i})=><div className="scenario-predictor" key={name}>
      <button type="button" className="icon-button scenario-remove" aria-label={`${t('Remove simulation variable')} ${name}`} onClick={()=>removePredictor(name)}><X size={13}/></button>
      <label htmlFor={`${runId}-scenario-${i}`} title={name}>{name}{values[name]!==model.baseline[i]&&<span className="scenario-changed"> · {t('Modified')}</span>}</label>
      <input id={`${runId}-scenario-${i}`} aria-label={name} type="number" step="any" value={drafts[name]??String(values[name])} aria-invalid={invalid.includes(name)} onChange={e=>{const text=e.target.value;setDrafts({...drafts,[name]:text});setDirty(true);if(text!==''&&Number.isFinite(+text))setValues({...values,[name]:+text});}}/>
      <input className="scenario-slider" aria-label={`${name} ${t('Slider')}`} type="range" min={model.minimum[i]} max={model.maximum[i]} step="any" disabled={model.minimum[i]===model.maximum[i]} value={Math.max(model.minimum[i],Math.min(model.maximum[i],values[name]))} onChange={e=>{setValues({...values,[name]:+e.target.value});setDrafts({...drafts,[name]:e.target.value});setDirty(true);}}/>
      <button type="button" className="icon-button scenario-reset-one" disabled={values[name]===model.baseline[i]&&!invalid.includes(name)} aria-label={`${t('Reset to baseline')} ${name}`} onClick={()=>{setValues({...values,[name]:model.baseline[i]});setDrafts({...drafts,[name]:String(model.baseline[i])});setDirty(true);}}><RotateCcw size={13}/></button>
      <small>{t('Training range')}: {number(model.minimum[i])} – {number(model.maximum[i])}{(values[name]<model.minimum[i]||values[name]>model.maximum[i])&&` · ${t('Outside training range')}`}</small>
    </div>)}</div>
    {!active.length&&<p role="status">{t('Add a predictor to explore a scenario.')}</p>}
    </fieldset>
    <div className="button-row"><button className="button primary" disabled={busy||previewBusy||incomplete} onClick={()=>execute()}>{t('Compare predictions')}</button><button className="button" disabled={busy||previewBusy||incomplete||!canSave||!outcome||dirty} onClick={()=>execute(true)}>{t('Save scenario to dashboard')}</button><button className="button" disabled={busy} onClick={()=>{setValues(Object.fromEntries(model.features.map((f,i)=>[f,model.baseline[i]])));setDrafts({});setDirty(true);}}>{t('Reset to baseline')}</button></div>
    {error&&<p role="alert">{error}</p>}</div><div className="scenario-preview" aria-busy={previewBusy}>
    <p role="status" className="scenario-status">{gridInvalid?t('Enter finite increasing axis bounds and an integer grid size from 2 to 21.'):invalid.length?t('Enter a valid number for each predictor.'):error?t('Prediction update failed. Retry comparison.'):previewBusy?t('Updating prediction…'):dirty?(auto?t('Waiting to update…'):t('Inputs changed. Compare predictions to update the chart.')):outcome?t('Prediction is up to date.'):t('Adjust predictors to explore the result.')}</p>
    {!outcome&&<p className="small-note">{t('Adjust predictors and compare predictions to see the result here.')}</p>}
    {outcome&&<><div className="scenario-metrics"><div><span>{t('Baseline')}</span><strong>{typeof outcome.baseline.prediction==='number'?number(outcome.baseline.prediction):outcome.baseline.prediction}</strong></div><div><span>{t('Scenario')}</span><strong>{typeof outcome.scenario.prediction==='number'?number(outcome.scenario.prediction):outcome.scenario.prediction}</strong></div>{typeof outcome.baseline.prediction==='number'&&typeof outcome.scenario.prediction==='number'&&<div><span>{t('Change from baseline')}</span><strong>{number(outcome.scenario.prediction-outcome.baseline.prediction)}</strong></div>}</div>{outcome.outside_training_range.length>0&&<p role="status">{t('Outside training range')}: {outcome.outside_training_range.join(', ')}</p>}
    {outcome.scenario.probabilities&&<details><summary>{t('Class probabilities')}</summary><Table columns={['Class','Baseline probability','Scenario probability']} rows={Object.entries(outcome.scenario.probabilities).map(([label,p])=>({'Class':label,'Baseline probability':outcome.baseline.probabilities?.[label]??null,'Scenario probability':p}))}/></details>}
    {previewPlot&&<AnalysisPlot plot={previewPlot} option={previewOption} resultKey={JSON.stringify([runId,previewPlot.surface?.x_label||outcomeVary,previewPlot.surface?.y_label])} onSurfaceView={view=>setGrid(previous=>({...previous,...view}))}/>}
    {outcome.surface&&<details><summary>{t('Grid values')}</summary><Table {...supportTable({title:'Two-predictor response grid',columns:['x','y','value','extrapolated','support_status','support_reason','support_distance'],rows:outcome.surface.cells},t)}/></details>}
    {outcome.curve.length>0&&<details><summary>{t('Sensitivity values')}</summary><Table {...supportTable({title:'Prediction sensitivity',columns:['Input','Prediction','Extrapolated','support_status','support_reason','support_distance'],rows:outcome.curve.map(r=>({'Input':r.input,'Prediction':r.prediction,'Extrapolated':String(r.extrapolated),...supportFields(r.joint_support)}))},t)}/></details>}<JointSupportDetails value={outcome.scenario.joint_support}/></>}
    </div></div>
  </section>;
}
