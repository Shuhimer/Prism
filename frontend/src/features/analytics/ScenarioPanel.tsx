import { ChartView } from '../charts/ChartView';
import { chartOption } from '../charts/localizedChartOptions';
import { useState } from 'react';
import { api,post,waitJob,number } from '../../api';
import { t } from '../../i18n';
import { uuid } from '../../types';
import { Table,SelectField } from '../../components';
import type { AnalysisResult,Job,Widget } from '../../types';
export type ScenarioModel={features:string[];target:string;baseline:number[];minimum:number[];maximum:number[]};
type Prediction={prediction:number|string;probabilities?:Record<string,number>};
type Outcome={baseline:Prediction;scenario:Prediction;outside_training_range:string[];curve:Array<{input:number;prediction:number|string;probabilities?:Record<string,number>;extrapolated:boolean}>;notes:string[]};
export function ScenarioPanel({result,runId,onSave,canSave}:{result:AnalysisResult;runId:string;onSave:(w:Widget)=>void;canSave:boolean}) {
  const model=result.simulation!;
  const [values,setValues]=useState<Record<string,number>>(()=>Object.fromEntries(model.features.map((f,i)=>[f,model.baseline[i]])));
  const [vary,setVary]=useState(model.features[0]);
  const [outcome,setOutcome]=useState<Outcome|null>(null),[busy,setBusy]=useState(false),[error,setError]=useState('');
  const index=model.features.indexOf(vary);
  const body=()=>({values,...(model.minimum[index]<model.maximum[index]?{vary,lower:model.minimum[index],upper:model.maximum[index],points:21}:{})});
  async function execute(save=false){
    setBusy(true);setError('');
    try {
      if(save){
        const job=await waitJob(await api<Job>(`/datasets/${result.dataset_id}/analysis?background=true`,post({...result.parameters,persist_model:false,scenario_run_id:runId,scenario:body()})));
        if(!job.result?.analysis)throw Error(t('Scenario result was not saved.'));
        onSave({id:uuid(),kind:'analysis',wide:true,datasetId:result.dataset_id!,runId:job.id,view:'table',tableIndex:1,config:{kind:'bar',title:`${t('Saved scenario')} · ${model.target}`,x:'case',y:'prediction',group:'',size:'',aggregation:'sum',bins:15,color:'#6c5ce7',filter_column:'',filter_op:'contains',filter_value:''}});
      }else setOutcome(await api<Outcome>(`/analysis-runs/${runId}/simulate`,post(body())));
    }catch(e){setError(e instanceof Error?e.message:String(e));}finally{setBusy(false);}
  }
  return <section className="panel" style={{padding:20}}><h2>{t('Prediction simulation')}</h2><p>{t('Change predictors and compare model predictions. This is not a causal effect. The saved fitted model is not retrained.')}</p>
    <div className="prepare-fields">{model.features.map((name,i)=><label className="field" key={name}><span>{name}</span><input aria-label={name} type="number" step="any" value={values[name]} onChange={e=>{if(e.target.value!==''&&Number.isFinite(+e.target.value)){setValues({...values,[name]:+e.target.value});setOutcome(null);}}}/><small>{t('Training range')}: {number(model.minimum[i])} – {number(model.maximum[i])}</small></label>)}</div>
    <SelectField label={t('Sensitivity predictor')} value={vary} options={model.features.map(value=>({value,label:value}))} onChange={v=>{setVary(v);setOutcome(null);}}/>
    <div className="button-row"><button className="button primary" disabled={busy} onClick={()=>execute()}>{t('Compare predictions')}</button><button className="button" disabled={busy||!canSave||!outcome} onClick={()=>execute(true)}>{t('Save scenario to dashboard')}</button><button className="button" disabled={busy} onClick={()=>{setValues(Object.fromEntries(model.features.map((f,i)=>[f,model.baseline[i]])));setOutcome(null);}}>{t('Reset to baseline')}</button></div>
    {error&&<p role="alert">{error}</p>}{outcome&&<><p><strong>{t('Baseline')}: {String(outcome.baseline.prediction)} → {t('Scenario')}: {String(outcome.scenario.prediction)}</strong></p>{outcome.outside_training_range.length>0&&<p role="status">{t('Outside training range')}: {outcome.outside_training_range.join(', ')}</p>}
    {outcome.scenario.probabilities&&<Table columns={['Class','Baseline probability','Scenario probability']} rows={Object.entries(outcome.scenario.probabilities).map(([label,p])=>({'Class':label,'Baseline probability':outcome.baseline.probabilities?.[label]??null,'Scenario probability':p}))}/>}
    {outcome.curve.length>0&&<ChartView option={chartOption({kind:'scatter',color:'#6c5ce7',x:vary,y:model.target},{kind:'scatter',source_rows:outcome.curve.length,x_label:vary,y_label:outcome.scenario.probabilities?t('Class probability'):model.target,data:outcome.curve.flatMap(r=>r.probabilities?Object.entries(r.probabilities).map(([label,value])=>({x:r.input,y:value,size:1,group:label})):typeof r.prediction==='number'?[{x:r.input,y:r.prediction,size:1,group:t('Prediction')}]:[])})}/>}
    {outcome.curve.length>0&&<Table columns={['Input','Prediction','Extrapolated']} rows={outcome.curve.map(r=>({'Input':r.input,'Prediction':r.prediction,'Extrapolated':String(r.extrapolated)}))}/>}</>}
  </section>;
}
