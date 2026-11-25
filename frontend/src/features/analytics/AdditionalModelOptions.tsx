import {activeAdditionalControls} from './analysisOptionPolicy';
import {SelectField} from '../../components';
import {t} from '../../i18n';
import type {AnalysisConfig,Dataset} from '../../types';
import {primaryControlKeys} from './primaryControlKeys';
import {additionalMethods} from './additionalMethods';
import {NumericParameter} from './NumericParameter';
import {analysisColumnOptions} from './analysisAvailability';
import {AnalysisAvailabilityContext} from './useAnalysisAvailability';
import {useContext} from 'react';
import {HelpTip} from '../inputs/HelpTip';

/** The same trusted descriptor drives API validation, Agent tools and model controls. */
export function AdditionalModelOptions({config,dataset,change,rolesOnly=false,parametersOnly=false}:{config:AnalysisConfig;dataset:Dataset|null;change:(value:AnalysisConfig)=>void;rolesOnly?:boolean;parametersOnly?:boolean}){
 const availability=useContext(AnalysisAvailabilityContext);
 const spec=additionalMethods[config.method]!;
 const values=Object.fromEntries(Object.entries(spec.controls).map(([name,control])=>[name,config.algorithm_parameters?.[name]??control.default]));
 const set=(name:string,value:number|string|boolean)=>change({...config,algorithm_parameters:{...config.algorithm_parameters,[name]:value}});
 const primary=primaryControlKeys(spec),controls=activeAdditionalControls(config);
 const renderControls=(isPrimary:boolean)=>controls.filter(([name])=>primary.has(name)===isPrimary).map(([name,control])=>control.type==='choice'?<SelectField key={name} label={t(control.label)} value={String(values[name])} options={(control.choices||[]).map(value=>({value,label:t(name==='predictor_scope'?(value==='all_numeric'?'All numeric predictors':'Selected predictors'):value)}))} onChange={value=>set(name,value)}/>:control.type==='boolean'?<label key={name} className="field"><span><input type="checkbox" checked={values[name]===true} onChange={event=>set(name,event.target.checked)}/> {t(control.label)}</span></label>:<NumericParameter key={name} label={control.label} value={Number(values[name])} min={control.minimum!} max={control.maximum!} step={control.type==='integer'?1:'any'} onChange={value=>set(name,value)}/>);
 const columns=dataset?.columns||[];
 const role=(key:'target'|'group'|'order_column',value:string)=>change({...config,[key]:value,features:config.features.filter(name=>name!==value),...(key==='target'?{classification_positive_class:null}:{}),...(key==='order_column'?{order_columns:[]}:{} )});
 const selector=(key:'target'|'group'|'order_column',label:string,kind:'numeric'|'category'|'order',optional=false)=>{
  const hasTargetAndGroup=spec.family==='mixed'||spec.family==='optimization';
  const conflictingRole=hasTargetAndGroup?(key==='target'?config.group:key==='group'?config.target:''):'';
  return <SelectField searchable label={t(label)} value={config[key]||''} empty={t(optional?'None':'Select a column')} options={analysisColumnOptions(columns,availability?.roles[key],kind,t,new Set([conflictingRole]))} onChange={value=>role(key,value)}/>;
 };
 const pairwiseScreening=config.method==='mutual_information'&&(values.predictor_scope==='all_numeric'||config.features.length>(spec.shared_cohort_maximum_features??Infinity));
 if(rolesOnly&&!['classification','regression','mixed','feature_selection','optimization','grouped','forecast'].includes(spec.family))return null;
 return <div className="config-section additional-model-options" data-algorithm={config.method}>
  {!parametersOnly&&<>
  {spec.family==='regression'&&selector('target','Outcome to explain or predict (Y)','numeric')}
  {spec.family==='classification'&&selector('target','Category to predict','category')}
  {['mixed','feature_selection','optimization'].includes(spec.family)&&selector('target',spec.family==='optimization'?'Constraint right-hand side':spec.family==='feature_selection'?'Numeric target (Y)':'Outcome to explain or predict (Y)','numeric')}
  {['grouped','mixed'].includes(spec.family)&&<div data-comparison-group>{selector('group','Group column','category')}</div>}
  {spec.family==='forecast'&&<>{selector('order_column','Order column','order')}<SelectField label={t('Time grid')} value={config.hyperparameters?.series_grid||'auto'} options={['auto','elapsed','calendar'].map(value=>({value,label:t(value)}))} onChange={value=>change({...config,hyperparameters:{...config.hyperparameters,series_grid:value as 'auto'|'elapsed'|'calendar'}})}/><label className="field"><span>{t('Time zone')}</span><input value={config.hyperparameters?.series_time_zone||'UTC'} onChange={event=>change({...config,hyperparameters:{...config.hyperparameters,series_time_zone:event.target.value}})}/></label></>}
  {spec.family==='optimization'&&<>{selector('group','Constraint relation column (optional)','category',true)}<div className="context-help">{t('Decision variables')}<HelpTip label={t('Decision variables')}>{t('Each selected numeric column contains constraint coefficients for one decision variable. Rows are constraints; the target is the right-hand side. Optional relation values: <=, =, >=. Without a relation column, all rows use <=. All constraints are retained.')}</HelpTip></div>{config.features.map(name=><div key={name} className="optimization-variable"><NumericParameter label={`${name} · ${t('Objective coefficient')}`} value={config.objective?.[name]??0} min={-1e12} max={1e12} step="any" onChange={value=>change({...config,objective:{...config.objective,[name]:value}})}/>{config.method==='mixed_integer_programming'&&<label><input type="checkbox" checked={config.integer_features?.includes(name)||false} onChange={event=>change({...config,integer_features:event.target.checked?[...(config.integer_features||[]),name]:(config.integer_features||[]).filter(item=>item!==name)})}/> {t('Integer variable')}</label>}</div>)}</>}
  {renderControls(true)}
  {config.method==='mutual_information'&&<small className="small-note" role="status">{t(pairwiseScreening?'Each predictor uses its own valid rows with the target.':'All selected predictors share the same valid rows with the target.')}</small>}
  </>}
  {!rolesOnly&&<>
  <div className="context-help">{t('Model parameters')}<HelpTip label={t('Model parameters')}>{t(spec.description)} {t('Fitting limit')}: {spec.max_rows.toLocaleString()}. {t(spec.family==='forecast'?'Uses a contiguous regular ordered window, never random sampling.':spec.family==='optimization'?'All constraints must fit within the limit; none are sampled.':pairwiseScreening?'Automatic mode applies a bounded sample separately to each predictor’s finite pairs.':'Automatic mode samples complete observations when the fitting limit is exceeded. Results describe the selected cohort.')}</HelpTip></div>
  {renderControls(false)}
 </>}
 </div>;
}
