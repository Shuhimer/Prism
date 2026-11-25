import {SelectField} from '../../components';
import {t} from '../../i18n';

const methods={iqr:'IQR',zscore:'Z-score',mad:'MAD',percentile:'Percentile tails'} as const;
const actions={missing:'Set to missing',remove:'Remove matching rows',clip:'Clip to bounds',median:'Replace with median'} as const;
export type OutlierOptions={outlier_method?:keyof typeof methods;outlier_action?:keyof typeof actions;outlier_limit?:number|null};

export function OutlierFields({step,change,disabled}:{step:OutlierOptions;change:(patch:OutlierOptions)=>void;disabled:boolean}){
 const method=step.outlier_method??'iqr';
 return <>
  <SelectField label={t('Outlier rule')} value={method} disabled={disabled} options={Object.entries(methods).map(([value,label])=>({value,label:t(label)}))} onChange={value=>{
   const next=value as keyof typeof methods;
   change({outlier_method:next,outlier_limit:{iqr:1.5,zscore:3,mad:3.5,percentile:1}[next]});
  }}/>
  <label className="field"><span>{t(method==='percentile'?'Percentage in each tail':'Threshold multiplier')}</span><input type="number" step="any" disabled={disabled} value={step.outlier_limit===null?'':step.outlier_limit??1.5} onChange={event=>change({outlier_limit:event.target.value===''?null:event.target.valueAsNumber})}/></label>
  <SelectField label={t('Outlier treatment')} value={step.outlier_action??'missing'} disabled={disabled} options={Object.entries(actions).map(([value,label])=>({value,label:t(label)}))} onChange={value=>change({outlier_action:value as keyof typeof actions})}/>
 </>;
}
