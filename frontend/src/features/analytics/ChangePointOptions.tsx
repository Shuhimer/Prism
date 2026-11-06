import {SelectField} from '../../components';
import {t} from '../../i18n';
import {OrderColumns} from './OrderColumns';
import type {AnalysisConfig,Dataset} from '../../types';
export type ChangePointSettings={algorithm:'pelt'|'binseg'|'bottomup'|'window'|'dynp'|'kernel';cost:'l2'|'l1'|'rbf'|'normal';kernel:'linear'|'rbf'|'cosine';penalty:number;n_bkps:number;min_size:number;jump:number;width:number;standardize:boolean;overflow?:'latest'|'error';window_rows?:number|null};
const defaults:ChangePointSettings={algorithm:'pelt',cost:'l2',kernel:'linear',penalty:10,n_bkps:3,min_size:10,jump:5,width:40,standardize:true,overflow:'latest',window_rows:null};
export function ChangePointOptions({config,dataset,change}:{config:AnalysisConfig;dataset:Dataset|null;change:(c:AnalysisConfig)=>void}){
 const s={...defaults,...config.change_points};
 const cap=s.algorithm==='dynp'||s.algorithm==='kernel'||['rbf','normal'].includes(s.cost)?3000:20000;
 const update=(patch:Partial<ChangePointSettings>)=>{const next={...s,...patch};const limit=next.algorithm==='dynp'||next.algorithm==='kernel'||['rbf','normal'].includes(next.cost)?3000:20000;if(next.window_rows)next.window_rows=Math.min(next.window_rows,limit);change({...config,change_points:next});};
 const numeric=(key:'penalty'|'n_bkps'|'min_size'|'jump'|'width',label:string,min:number,max:number,step:number|'any'=1)=><label className="field"><span>{t(label)}</span><input type="number" value={s[key]} min={min} max={max} step={step} onChange={e=>{if(e.target.value!==''&&e.currentTarget.checkValidity())update({[key]:+e.target.value});}}/></label>;
 return <section className="change-point-options">
  <p className="small-note">{t('Find changes between time segments, not isolated anomalous points. Multiple measured columns are segmented jointly.')}</p>
  <SelectField label={t('Ordered analysis range')} value={s.overflow||'latest'} onChange={overflow=>update({overflow:overflow as 'latest'|'error'})} options={[{value:'latest',label:t('Analyze latest ordered rows (default)')},{value:'error',label:t('Require all rows; stop above limit')}]}/>
  {s.overflow!=='error'&&<label className="field"><span>{t('Latest rows to analyze')}</span><input type="number" aria-label={t('Latest rows to analyze')} aria-describedby="change-point-window-help" min={2} max={cap} step={1} value={Math.min(s.window_rows||cap,cap)} onChange={e=>{if(e.target.value!==''&&e.currentTarget.checkValidity())update({window_rows:+e.target.value});}}/><small id="change-point-window-help">{t('Sorted by your time/order columns, not upload order. Limited to the algorithm budget. Results describe this window only.')}</small></label>}
  <OrderColumns config={config} dataset={dataset} change={change}/>
  <SelectField label={t('Segmentation algorithm')} value={s.algorithm} onChange={algorithm=>update({algorithm:algorithm as ChangePointSettings['algorithm']})} options={[{value:'pelt',label:'PELT'},{value:'binseg',label:'Binary segmentation'},{value:'bottomup',label:'Bottom-up'},{value:'window',label:'Sliding window'},{value:'dynp',label:'Dynamic programming'},{value:'kernel',label:'KernelCPD'}]}/>
  <p className="small-note">{t(s.algorithm==='pelt'?'PELT selects the number of changes using a penalty. Higher penalties usually produce fewer changes.':'Specify the number of change points. This is a requested segmentation, not evidence that those changes are significant.')}</p>
  {s.algorithm==='kernel'?<SelectField label={t('Kernel')} value={s.kernel} onChange={kernel=>update({kernel:kernel as ChangePointSettings['kernel']})} options={['linear','rbf','cosine'].map(value=>({value,label:value}))}/>:<SelectField label={t('Segment cost')} value={s.cost} onChange={cost=>update({cost:cost as ChangePointSettings['cost']})} options={[{value:'l2',label:t('L2 · mean shifts')},{value:'l1',label:t('L1 · robust location shifts')},{value:'rbf',label:t('RBF · distribution shifts')},{value:'normal',label:t('Normal · mean and covariance shifts')}]}/>}
  {s.algorithm==='pelt'?numeric('penalty','Change penalty',0.001,1000000,'any'):numeric('n_bkps','Requested change points',1,50)}
  {numeric('min_size','Minimum segment rows',2,10000)}
  <details className="change-point-advanced"><summary>{t('Search settings and processing limits')}</summary>
  {s.algorithm!=='kernel'&&numeric('jump','Candidate step (rows)',1,1000)}
  {s.algorithm==='window'&&numeric('width','Window width (rows)',4,10000)}
  <label className="settings-check"><input type="checkbox" checked={s.standardize} onChange={e=>update({standardize:e.target.checked})}/>{t('Standardize measured columns')}</label>
  <p className="small-note">{t('Latest rows are selected on the server before analysis. RBF/Normal, Dynp and KernelCPD: up to 3,000 rows; other configurations: up to 20,000 rows. Missing observations in the selected window must be prepared first. These are resource bounds, not runtime guarantees.')}</p>
  {s.algorithm==='kernel'&&<p className="small-note">{t('KernelCPD evaluates every position. Cosine kernel requires nonzero observations after preprocessing.')}</p>}
  <a href="https://centre-borelli.github.io/ruptures-docs/" target="_blank" rel="noopener noreferrer">{t('Method documentation')}</a>
  </details>
 </section>;
}
