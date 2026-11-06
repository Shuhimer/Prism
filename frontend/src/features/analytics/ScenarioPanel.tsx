import './scenario.css';
import { JointSupportDetails } from './JointSupportDetails';
import { supportFields, supportTable, type JointSupport } from './inputSupport';
import { ResponseSurface, type SurfaceData } from './ResponseSurface';
import { ChartView } from '../charts/ChartView';
import { chartOption } from '../charts/localizedChartOptions';
import { useState } from 'react';
import { api,post,waitJob,number } from '../../api';
import { t } from '../../i18n';
import { uuid } from '../../types';
import { Table,SelectField } from '../../components';
import type { AnalysisResult,Job,Widget } from '../../types';
export type ScenarioModel={features:string[];target:string;baseline:number[];minimum:number[];maximum:number[];classes?:string[]};
type Prediction={prediction:number|string;probabilities?:Record<string,number>;joint_support?:JointSupport};
type Outcome={surface?:SurfaceData;baseline:Prediction;scenario:Prediction;outside_training_range:string[];curve:Array<{input:number;prediction:number|string;probabilities?:Record<string,number>;extrapolated:boolean;joint_support?:JointSupport}>;notes:string[]};
export function ScenarioPanel({result,runId,onSave,canSave}:{result:AnalysisResult;runId:string;onSave:(w:Widget)=>void;canSave:boolean}) {
  const model=result.simulation!;
  const [query,setQuery]=useState(''),[dirty,setDirty]=useState(false);
  const [values,setValues]=useState<Record<string,number>>(()=>Object.fromEntries(model.features.map((f,i)=>[f,model.baseline[i]])));
  const [vary,setVary]=useState(model.features[0]);
  const [outcomeVary,setOutcomeVary]=useState(model.features[0]);
  const [two,setTwo]=useState(false);
  const [grid,setGrid]=useState(()=>({x:model.features[0],y:model.features[1]||'',x_lower:model.minimum[0],x_upper:model.maximum[0],y_lower:model.minimum[1]??0,y_upper:model.maximum[1]??1,points:11,rotation:35,elevation:35,class_label:model.classes?.[0]??null,display:'heatmap' as SurfaceData['display']}));
  const changeGrid=(patch:Partial<typeof grid>)=>{setGrid({...grid,...patch});setDirty(true);};
  const selectAxis=(axis:'x'|'y',feature:string)=>{const i=model.features.indexOf(feature),other=axis==='x'?'y':'x',previous=model.features.indexOf(grid[axis]);changeGrid({...(feature===grid[other]?{[other]:grid[axis],[other+'_lower']:model.minimum[previous],[other+'_upper']:model.maximum[previous]}:{}),[axis]:feature,[axis+'_lower']:model.minimum[i],[axis+'_upper']:model.maximum[i]});};
  const [outcome,setOutcome]=useState<Outcome|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState('');
  const index=model.features.indexOf(vary);
  const body=()=>({values,...(two?{surface:grid}:model.minimum[index]<model.maximum[index]?{vary,lower:model.minimum[index],upper:model.maximum[index],points:21}:{})});
  async function execute(save=false){
    setBusy(true);setError('');
    try {
      if(save){
        const job=await waitJob(await api<Job>(`/datasets/${result.dataset_id}/analysis?background=true`,post({...result.parameters,persist_model:false,scenario_run_id:runId,scenario:body()})));
        if(!job.result?.analysis)throw Error(t('Scenario result was not saved.'));
        onSave({id:uuid(),kind:'analysis',wide:true,datasetId:result.dataset_id!,runId:job.id,view:two?'plot':'table',tableIndex:1,config:{kind:'bar',title:`${t('Saved scenario')} · ${model.target}`,x:'case',y:'prediction',group:'',size:'',aggregation:'sum',bins:15,color:'#6c5ce7',filter_column:'',filter_op:'contains',filter_value:''}});
      }else {setOutcome(await api<Outcome>(`/analysis-runs/${runId}/simulate`,post(body())));setOutcomeVary(vary);setDirty(false);}
    }catch(e){setError(e instanceof Error?e.message:String(e));}finally{setBusy(false);}
  }
  return <section className="panel scenario-panel"><h2>{t('Prediction simulation')}</h2><p>{t('Change predictors and compare model predictions. This is not a causal effect. The saved fitted model is not retrained.')}</p>
    <div className="scenario-workspace"><div className="scenario-controls">
    <fieldset disabled={busy} style={{border:0,padding:0,minWidth:0,margin:0}}>
    <label className="field scenario-search"><span>{t('Search predictors')}</span><input type="search" value={query} onChange={e=>setQuery(e.target.value)}/></label>
    <div className="scenario-predictors">{model.features.map((name,i)=>({name,i})).filter(({name})=>name.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase())).map(({name,i})=><div className="scenario-predictor" key={name}>
      <label htmlFor={`${runId}-scenario-${i}`} title={name}>{name}</label>
      <input id={`${runId}-scenario-${i}`} aria-label={name} type="number" step="any" value={values[name]} onChange={e=>{if(e.target.value!==''&&Number.isFinite(+e.target.value)){setValues({...values,[name]:+e.target.value});setDirty(true);}}}/>
      <input className="scenario-slider" aria-label={`${name} ${t('Slider')}`} type="range" min={model.minimum[i]} max={model.maximum[i]} step="any" disabled={model.minimum[i]===model.maximum[i]} value={Math.max(model.minimum[i],Math.min(model.maximum[i],values[name]))} onChange={e=>{setValues({...values,[name]:+e.target.value});setDirty(true);}}/>
      <small>{t('Training range')}: {number(model.minimum[i])} – {number(model.maximum[i])}{(values[name]<model.minimum[i]||values[name]>model.maximum[i])&&` · ${t('Outside training range')}`}</small>
    </div>)}</div>
    {!model.features.some(name=>name.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()))&&<p role="status">{t('No matching predictors.')}</p>}
    {!two&&<SelectField label={t('Sensitivity predictor')} value={vary} options={model.features.map(value=>({value,label:value}))} onChange={v=>{setVary(v);setDirty(true);}}/>}
    {model.features.length>=2&&<label className="field"><span><input type="checkbox" checked={two} onChange={e=>{setTwo(e.target.checked);setDirty(true);}}/>{t('Vary two predictors together')}</span></label>}
    {two&&<div className="prepare-fields">
      {(['x','y'] as const).map(axis=><div key={axis}><SelectField label={axis==='x'?t('Surface X predictor'):t('Surface Y predictor')} value={grid[axis]} options={model.features.map(value=>({value,label:value}))} onChange={feature=>selectAxis(axis,feature)}/>
        {(['lower','upper'] as const).map(bound=>{const key=`${axis}_${bound}` as 'x_lower'|'x_upper'|'y_lower'|'y_upper';return <label className="field" key={key}><span>{axis.toUpperCase()} · {bound==='lower'?t('Lower bound'):t('Upper bound')}</span><input aria-label={`${axis.toUpperCase()} ${bound}`} type="number" step="any" value={grid[key]} onChange={e=>{if(e.target.value!==''&&Number.isFinite(+e.target.value))changeGrid({[key]:+e.target.value});}}/></label>;})}</div>)}
      <label className="field"><span>{t('Grid points per axis (2–21)')}</span><input type="number" min="2" max="21" value={grid.points} onChange={e=>{if(e.currentTarget.checkValidity()&&e.target.value!=='')changeGrid({points:+e.target.value});}}/></label>
      {!!model.classes?.length&&<SelectField label={t('Probability class')} value={grid.class_label||''} options={model.classes.map(value=>({value,label:value}))} onChange={class_label=>changeGrid({class_label})}/>}
      <p>{t('At most 441 predictions. Other predictors use the values entered above.')}</p>
    </div>}
    </fieldset>
    <div className="button-row"><button className="button primary" disabled={busy} onClick={()=>execute()}>{t('Compare predictions')}</button><button className="button" disabled={busy||!canSave||!outcome||dirty} onClick={()=>execute(true)}>{t('Save scenario to dashboard')}</button><button className="button" disabled={busy} onClick={()=>{setValues(Object.fromEntries(model.features.map((f,i)=>[f,model.baseline[i]])));setDirty(true);}}>{t('Reset to baseline')}</button></div>
    {error&&<p role="alert">{error}</p>}</div><div className="scenario-preview" aria-busy={busy}>
    {dirty&&outcome&&<p role="status" className="small-note">{t('Inputs changed. Compare predictions to update the chart.')}</p>}
    {!outcome&&<p className="small-note">{t('Adjust predictors and compare predictions to see the result here.')}</p>}
    {outcome&&<><p><strong>{t('Baseline')}: {typeof outcome.baseline.prediction==='number'?number(outcome.baseline.prediction):outcome.baseline.prediction} → {t('Scenario')}: {typeof outcome.scenario.prediction==='number'?number(outcome.scenario.prediction):outcome.scenario.prediction}</strong></p>{outcome.outside_training_range.length>0&&<p role="status">{t('Outside training range')}: {outcome.outside_training_range.join(', ')}</p>}
    <JointSupportDetails value={outcome.scenario.joint_support}/>
    {outcome.scenario.probabilities&&<Table columns={['Class','Baseline probability','Scenario probability']} rows={Object.entries(outcome.scenario.probabilities).map(([label,p])=>({'Class':label,'Baseline probability':outcome.baseline.probabilities?.[label]??null,'Scenario probability':p}))}/>}
    {outcome.surface&&<ResponseSurface data={outcome.surface} onView={view=>setGrid(previous=>({...previous,...view}))}/>}
    {outcome.surface&&<Table {...supportTable({title:'Two-predictor response grid',columns:['x','y','value','extrapolated','support_status','support_reason','support_distance'],rows:outcome.surface.cells},t)}/>}
    {outcome.curve.length>0&&<ChartView option={chartOption({kind:'scatter',color:'#6c5ce7',x:outcomeVary,y:model.target},{kind:'scatter',source_rows:outcome.curve.length,x_label:outcomeVary,y_label:outcome.scenario.probabilities?t('Class probability'):model.target,data:outcome.curve.flatMap(r=>r.probabilities?Object.entries(r.probabilities).map(([label,value])=>({x:r.input,y:value,size:1,group:label})):typeof r.prediction==='number'?[{x:r.input,y:r.prediction,size:1,group:t('Prediction')}]:[])})}/>}
    {outcome.curve.length>0&&<Table {...supportTable({title:'Prediction sensitivity',columns:['Input','Prediction','Extrapolated','support_status','support_reason','support_distance'],rows:outcome.curve.map(r=>({'Input':r.input,'Prediction':r.prediction,'Extrapolated':String(r.extrapolated),...supportFields(r.joint_support)}))},t)}/>}</>}
    </div></div>
  </section>;
}
