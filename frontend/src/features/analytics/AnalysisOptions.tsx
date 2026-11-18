import {analysisClassifiers,legacyRegressors,legacyForests,legacyBoosting,hasCommonModelParameters,hasOptionalAnalysisSettings} from './analysisOptionPolicy';
import {AdditionalModelOptions} from './AdditionalModelOptions';
import {additionalMethods} from './additionalMethods';
import {analysisColumnOptions} from './analysisAvailability';
import {AnalysisAvailabilityContext} from './useAnalysisAvailability';
import {useContext} from 'react';
import {agglomerativeSettings,sampledExecutionMode} from './categoricalInputs';
import {NumericParameter} from './NumericParameter';
import {CommonModelOptions} from './CommonModelOptions';
import {ChangePointOptions} from './ChangePointOptions';
import {OrderColumns} from './OrderColumns';
import { t } from '../../i18n';
import { SelectField } from '../../components';
import type { AnalysisConfig, Dataset } from '../../types';

export const classifiers=analysisClassifiers;
const regressors=legacyRegressors,forests=legacyForests,boosting=legacyBoosting;
export type Hyperparameters = {hdbscan_min_cluster_size?:number;hdbscan_min_samples?:number;hdbscan_selection_method?:'eom'|'leaf';hdbscan_allow_single_cluster?:boolean;hdbscan_selection_epsilon?:number;bootstrap_resamples?:number;bootstrap_method?:'percentile'|'basic';agglomerative_clusters?:number;agglomerative_linkage?:'ward'|'complete'|'average'|'single';agglomerative_metric?:'euclidean'|'manhattan'|'cosine';series_window_rows?:number;series_grid?:'auto'|'elapsed'|'calendar';series_time_zone?:string;seasonal_period?:number;seasonal_model?:'additive'|'multiplicative';seasonal_component_view?:'observed_trend'|'seasonal'|'residual'; ks_alternative?:'two-sided'|'less'|'greater';ks_p_method?:'auto'|'exact'|'asymp'; mixture_components?:number;covariance_type?:'diag'|'spherical'|'full'|'tied';gmm_n_init?:number;reg_covar?:number;mixture_tol?:number;
  test_size?:number; seed?:number; n_estimators?:number; max_depth?:number; min_samples_leaf?:number;
  learning_rate?:number; max_iter?:number; l1_ratio?:number; epsilon?:number; svr_epsilon?:number;
  gamma?:'scale'|'auto'|number; svr_kernel?:'rbf'|'linear'|'poly'|'sigmoid';svr_degree?:number;svr_coef0?:number;svr_max_iter?:number;min_samples_split?:number;forest_max_features?:'default'|'all'|'sqrt'|'log2';forest_bootstrap?:boolean;max_leaf_nodes?:number;l2_regularization?:number;pca_components?:number|null;kmeans_init?:'k-means++'|'random';kmeans_tol?:number;batch_size?:number;kmeans_batch_passes?:number;iforest_max_samples?:number;iforest_max_features?:number;iforest_bootstrap?:boolean;distance_metric?:'euclidean'|'manhattan'|'chebyshev';leaf_size?:number; components?:number|null; neighbors?:number; n_init?:number; class_weight?:'none'|'balanced';
  lags?:number; horizon?:number; min_support?:number; min_confidence?:number; max_itemset?:number; survival_time?:number;
};
export function AnalysisOptions({config,dataset,change,section='all'}:{config:AnalysisConfig;dataset:Dataset|null;change:(config:AnalysisConfig)=>void;section?:'all'|'inputs'|'parameters'}) {
  const availability=useContext(AnalysisAvailabilityContext);
  const options=(role:string,kind:'any'|'numeric'|'category'|'order'='any',excluded:ReadonlySet<string>=new Set())=>analysisColumnOptions(dataset?.columns||[],availability?.roles[role],kind,t,excluded);
  const method=config.method,h=config.hyperparameters||{};
  if(section==='parameters'&&!hasOptionalAnalysisSettings(config))return null;
  if(section==='inputs'&&additionalMethods[method])return null;
  if(additionalMethods[method])return <AdditionalModelOptions config={config} dataset={dataset} change={change} parametersOnly/>;
  const substantive=['ruptures','bootstrap_mean_ci','seasonal_decompose','ks_2samp'];
  if(section==='inputs'&&!substantive.includes(method)&&!['kaplan_meier','cox_ph','autoregression',...classifiers].includes(method))return null;
  if(section==='parameters'&&substantive.includes(method))return null;
  if(method==='ruptures')return <ChangePointOptions config={config} dataset={dataset} change={change}/>;
  const set=(key:keyof Hyperparameters,value:number|string)=>change({...config,hyperparameters:{...h,[key]:value}});
  const numeric=(key:keyof Hyperparameters,label:string,initial:number,min:number,max:number,step=1)=><NumericParameter key={key} label={label} value={h[key] as number??initial} min={min} max={max} step={Number.isInteger(initial)&&Number.isInteger(min)&&Number.isInteger(step)?step:'any'} onChange={value=>set(key,value)}/>;
  if(method==='hdbscan')return <div className="config-section">{numeric('hdbscan_min_cluster_size','Minimum cluster size',5,2,2000)}{numeric('hdbscan_min_samples','Minimum samples (0 = automatic)',0,0,2000)}<SelectField label={t('Cluster selection method')} value={h.hdbscan_selection_method||'eom'} options={[{value:'eom',label:t('Excess of mass (EOM)')},{value:'leaf',label:t('Leaf selection')}]} onChange={value=>set('hdbscan_selection_method',value)}/>{numeric('hdbscan_selection_epsilon','Selection epsilon (standardized distance)',0,0,h.hdbscan_selection_method==='leaf'?0:10,.01)}<label className="field"><span><input type="checkbox" aria-label={t('Allow a single cluster')} checked={h.hdbscan_allow_single_cluster??false} onChange={e=>change({...config,hyperparameters:{...h,hdbscan_allow_single_cluster:e.target.checked}})}/>{t('Allow a single cluster')}</span></label>{sampledExecutionMode(config.execution_mode)!=='exact'&&numeric('seed','Sampling seed',42,0,2147483647)}{h.hdbscan_selection_method==='leaf'&&<p className="small-note" role="note">{t('Leaf selection requires epsilon 0 in this runtime. Positive epsilon is supported with Excess of mass (EOM). Your requested values are preserved; choose EOM or set epsilon to 0.')}</p>}<p className="small-note">{t('Fixed standard scaling and Euclidean distance. Minimum samples includes the observation itself; automatic uses minimum cluster size. Sampling changes neighborhood density. Membership strength is not calibrated confidence.')}</p></div>;
  if(method==='bootstrap_mean_ci')return <div className="config-section">{numeric('bootstrap_resamples','Bootstrap resamples',9999,199,100000)}<SelectField label={t('Interval method')} value={h.bootstrap_method||'percentile'} options={[{value:'percentile',label:t('Percentile')},{value:'basic',label:t('Basic')}]} onChange={value=>set('bootstrap_method',value)}/>{numeric('seed','Resampling seed',42,0,2147483647)}<SelectField label={t('Observation unit')} value={config.observation_unit||'unknown'} options={['unknown','independent','time','grouped'].map(value=>({value,label:t(({unknown:'Design not specified',independent:'Independent observations',time:'Time-dependent observations',grouped:'Grouped or repeated observations'} as Record<string,string>)[value])}))} onChange={value=>change({...config,observation_unit:value as AnalysisConfig['observation_unit']})}/><p className="small-note">{t('Ordinary bootstrap assumes independent rows. Intervals are pointwise, not simultaneous. Resampling seed controls replacement draws; source-cohort sampling uses seed 42.')}</p></div>;
  if(method==='agglomerative_clustering'){
    const settings=agglomerativeSettings(config);
    return <div className="config-section">{numeric('agglomerative_clusters','Cluster count',3,1,20)}
      <SelectField label={t('Linkage')} value={settings.agglomerative_linkage} options={['ward','complete','average','single'].map(value=>({value,label:t(({ward:'Ward',complete:'Complete linkage',average:'Average linkage',single:'Single linkage'} as Record<string,string>)[value])}))} onChange={value=>change({...config,hyperparameters:{...h,agglomerative_linkage:value as Hyperparameters['agglomerative_linkage'],...(value==='ward'?{agglomerative_metric:'euclidean' as const}:{})}})}/>
      <SelectField label={t('Distance metric')} disabled={settings.agglomerative_linkage==='ward'} value={settings.agglomerative_metric} options={(settings.agglomerative_linkage==='ward'?['euclidean']:['euclidean','manhattan','cosine']).map(value=>({value,label:t(({euclidean:'Euclidean',manhattan:'Manhattan',cosine:'Cosine'} as Record<string,string>)[value])}))} onChange={value=>set('agglomerative_metric',value)}/>
      {sampledExecutionMode(config.execution_mode)!=='exact'&&numeric('seed','Sampling seed',42,0,2147483647)}
      <p className="small-note">{t('Features use fixed standard scaling. Ward requires Euclidean distance; cosine rejects centered zero vectors. Sampling seed controls only the fitted cohort. Linkage distances and cluster IDs are not confidence or natural classes.')}</p>
    </div>;
  }
  if(method==='seasonal_decompose')return <div className="config-section"><SelectField searchable label={t('Order column')} value={config.order_column||''} options={options('order_column','order')} empty={t('Select a column')} onChange={order_column=>change({...config,order_column})}/>
    {numeric('seasonal_period','Observations per cycle',12,2,10000)}
    <SelectField label={t('Decomposition model')} value={h.seasonal_model||'additive'} options={[{value:'additive',label:t('Additive')},{value:'multiplicative',label:t('Multiplicative')}]} onChange={value=>set('seasonal_model',value)}/>
    <SelectField label={t('Displayed component')} value={h.seasonal_component_view||'observed_trend'} options={[{value:'observed_trend',label:t('Observed and trend')},{value:'seasonal',label:t('Seasonal component')},{value:'residual',label:t('Residual component')}]} onChange={value=>set('seasonal_component_view',value)}/>
    <p className="small-note">{t('Classical centered moving-average decomposition is retrospective, not STL or forecasting. Use at least two cycles; multiplicative data must be positive. Seasonal and residual ratios are dimensionless in the multiplicative model.')}</p>
  </div>;
  if(method==='ks_2samp')return <div className="config-section"><SelectField label={t('KS alternative (CDF direction)')} value={h.ks_alternative||'two-sided'} options={[{value:'two-sided',label:t('The distributions differ')},{value:'less',label:t('F(first) < F(second)')},{value:'greater',label:t('F(first) > F(second)')}]} onChange={value=>set('ks_alternative',value)}/><SelectField label={t('KS p-value calculation')} value={h.ks_p_method||'auto'} options={[{value:'auto',label:t('Automatic calculation')},{value:'exact',label:t('Exact calculation')},{value:'asymp',label:t('Asymptotic calculation')}]} onChange={value=>set('ks_p_method',value)}/><p className="small-note">{t('A higher CDF means more observations at or below a value; it does not mean larger measured values. P-value calculation is separate from data scope.')}</p></div>;
  if(method==='gaussian_mixture')return <div className="config-section">
    {numeric('mixture_components','Mixture components',3,1,8)}
    <SelectField label={t('Covariance type')} value={h.covariance_type||'diag'} options={['diag','spherical','full','tied'].map(value=>({value,label:t(({diag:'Diagonal',spherical:'Spherical',full:'Full',tied:'Tied'} as Record<string,string>)[value])}))} onChange={value=>set('covariance_type',value)}/>
    {numeric('reg_covar','Covariance regularization',.000001,Number.MIN_VALUE,1,.000001)}
    <details><summary>{t('Optimization and reproducibility')}</summary>{numeric('gmm_n_init','Mixture initialization starts',1,1,5)}{numeric('max_iter','Maximum iterations',100,20,1000)}{numeric('mixture_tol','Mixture convergence tolerance',.001,Number.MIN_VALUE,.1,.001)}{numeric('seed','Random seed',42,0,2147483647)}</details>
  </div>;
  const batch=['kmeans','pca'].includes(method)&&(dataset?.rows||0)>100000&&!['sample','latest'].includes(config.execution_mode||'auto');
  const tunable=classifiers.includes(method)||regressors.includes(method)||method==='autoregression';
  const splitParameters=tunable||['regression','regression_compare'].includes(method);
  const hasParameters=hasCommonModelParameters(method);
  if(!hasParameters&&!['kaplan_meier'].includes(method))return null;
  const targets=options('target');
  return <div className="config-section">
    {section!=='parameters'&&classifiers.includes(method)&&<SelectField searchable label={t('Category to predict')} value={config.target} options={targets} onChange={target=>change({...config,target,features:config.features.filter(f=>f!==target)})}/>}
    {section!=='parameters'&&['kaplan_meier','cox_ph'].includes(method)&&<><SelectField searchable label={t('Duration column')} value={config.target} options={options('target','numeric',new Set([config.event_column||'']))} onChange={target=>change({...config,target,features:method==='cox_ph'?config.features.filter(f=>f!==target):[target]})}/><SelectField searchable label={t('Event column (1 event, 0 censored)')} value={config.event_column||''} options={options('event_column','numeric',new Set([config.target]))} empty={t('Select a column')} onChange={event_column=>change({...config,event_column,features:method==='cox_ph'?config.features.filter(f=>f!==event_column):config.features})}/></>}
    {section!=='parameters'&&method==='autoregression'&&<><OrderColumns config={config} dataset={dataset} change={change}/>{numeric('lags','Lag count',12,1,60)}{numeric('horizon','Forecast steps',12,1,100)}<p className="small-note">{t('Select one measure and equally spaced time values. Evaluation is chronological, not shuffled. Scenarios vary recorded lag values.')}</p></>}
    {section!=='inputs'&&hasParameters&&<details open key={method}><summary>{t('Model parameters and evaluation')}</summary>
      <p className="small-note">{t('Only parameters used by this method are shown. Validation limits protect shared workers.')}</p>
      {(forests.includes(method))&&numeric('n_estimators','Number of trees',100,10,200)}
      {(forests.includes(method)&&method!=='isolation_forest'||boosting.includes(method))&&<>{numeric('max_depth','Maximum tree depth',8,1,12)}{numeric('min_samples_leaf','Minimum rows per leaf',2,1,100)}</>}
      {(boosting.includes(method))&&numeric('learning_rate','Learning rate',.1,.001,1,.01)}
      {(boosting.includes(method)||['logistic_classification','lasso','elasticnet','huber','cox_ph'].includes(method)||(method==='kmeans'&&!batch))&&numeric('max_iter','Maximum iterations',100,20,boosting.includes(method)?200:1000)}
      {method==='elasticnet'&&numeric('l1_ratio','L1 mixing ratio',.5,0,1,.05)}
      {method==='huber'&&numeric('epsilon','Huber epsilon',1.35,1.01,3,.05)}
      {method==='svr'&&<>{numeric('svr_epsilon','SVR epsilon',.1,0,10,.05)}</>}
      {method==='pls_regression'&&numeric('components','Latent components',Math.min(2,config.features.length||2),1,Math.max(1,Math.min(10,config.features.length||10)))}
      {method==='lof'&&<>{numeric('neighbors','Neighbor count',20,2,100)}<p className="small-note">{t('Neighbors are capped at the analyzed row count minus one. Applied settings show the actual value.')}</p></>}
      {method==='kmeans'&&!batch&&numeric('n_init','Initialization count',10,1,30)}
      {classifiers.includes(method)&&<SelectField label={t('Class weighting')} value={h.class_weight||'none'} options={['none','balanced'].map(value=>({value,label:t(value)}))} onChange={v=>set('class_weight',v)}/>}
      {['logistic_classification','autoregression','cox_ph','regression_compare'].includes(method)&&<NumericParameter label={method==='logistic_classification'?'Inverse regularization C':'L2 regularization alpha'} value={config.alpha??1} min={.000001} max={100000} step="any" onChange={alpha=>change({...config,alpha})}/>}
      {method==='association_rules'&&<>{numeric('min_support','Minimum support',.1,.001,1,.01)}{numeric('min_confidence','Minimum confidence',.5,.001,1,.01)}{numeric('max_itemset','Maximum itemset size',2,2,3)}<p className="small-note">{t('One row per transaction; select 0/1 item columns. Missing transactions are excluded.')}</p></>}
      {method==='cox_ph'&&numeric('survival_time','Scenario survival horizon (duration units)',10,.001,1e9,.1)}
      <CommonModelOptions config={config} batch={batch} change={change}/>
      {(splitParameters||['kmeans','isolation_forest'].includes(method))&&<details><summary>{t('Evaluation and reproducibility')}</summary>{splitParameters&&numeric('test_size','Holdout fraction',.25,.1,.4,.05)}{(method!=='autoregression'||config.tuning?.enabled)&&numeric('seed','Random seed',42,0,2147483647)}</details>}
      {tunable&&<fieldset><legend>{t('Training-only parameter search')}</legend><label><input type="checkbox" checked={config.tuning?.enabled||false} onChange={e=>change({...config,tuning:{...config.tuning,enabled:e.target.checked}})}/>{t('Enable bounded cross-validation search')}</label>{config.tuning?.enabled&&<><label className="field"><span>{t('CV folds')}</span><input type="number" min="2" max="5" value={config.tuning.folds??3} onChange={e=>{if(e.currentTarget.checkValidity())change({...config,tuning:{...config.tuning,folds:+e.target.value}});}}/></label><label className="field"><span>{t('Maximum candidates')}</span><input type="number" min="2" max="8" value={config.tuning.trials??4} onChange={e=>{if(e.currentTarget.checkValidity())change({...config,tuning:{...config.tuning,trials:+e.target.value}});}}/></label><p className="small-note">{t('Up to 20,000 training rows. Only training folds choose parameters; holdout is reserved for final evaluation. Regression CV score is negative RMSE.')}</p></>}</fieldset>}
    </details>}
  </div>;
}
