import {NumericParameter} from './NumericParameter';
import {CommonModelOptions} from './CommonModelOptions';
import {ChangePointOptions} from './ChangePointOptions';
import {OrderColumns} from './OrderColumns';
import { t } from '../../i18n';
import { SelectField } from '../../components';
import type { AnalysisConfig, Dataset } from '../../types';

export const classifiers = ['logistic_classification','random_forest_classification','gradient_boosting_classification'];
const regressors=['ridge','lasso','elasticnet','huber','quantile_regression','random_forest_regression','gradient_boosting_regression','svr','pls_regression'];
const forests=['random_forest_classification','random_forest_regression','isolation_forest'];
const boosting=['gradient_boosting_classification','gradient_boosting_regression'];
export type Hyperparameters = {
  test_size?:number; seed?:number; n_estimators?:number; max_depth?:number; min_samples_leaf?:number;
  learning_rate?:number; max_iter?:number; l1_ratio?:number; epsilon?:number; svr_epsilon?:number;
  gamma?:'scale'|'auto'|number; svr_kernel?:'rbf'|'linear'|'poly'|'sigmoid';svr_degree?:number;svr_coef0?:number;svr_max_iter?:number;min_samples_split?:number;forest_max_features?:'default'|'all'|'sqrt'|'log2';forest_bootstrap?:boolean;max_leaf_nodes?:number;l2_regularization?:number;pca_components?:number|null;kmeans_init?:'k-means++'|'random';kmeans_tol?:number;batch_size?:number;kmeans_batch_passes?:number;iforest_max_samples?:number;iforest_max_features?:number;iforest_bootstrap?:boolean;distance_metric?:'euclidean'|'manhattan'|'chebyshev';leaf_size?:number; components?:number|null; neighbors?:number; n_init?:number; class_weight?:'none'|'balanced';
  lags?:number; horizon?:number; min_support?:number; min_confidence?:number; max_itemset?:number; survival_time?:number;
};
export function AnalysisOptions({config,dataset,change}:{config:AnalysisConfig;dataset:Dataset|null;change:(config:AnalysisConfig)=>void}) {
  const method=config.method,h=config.hyperparameters||{};
  if(method==='ruptures')return <ChangePointOptions config={config} dataset={dataset} change={change}/>;
  const set=(key:keyof Hyperparameters,value:number|string)=>change({...config,hyperparameters:{...h,[key]:value}});
  const numeric=(key:keyof Hyperparameters,label:string,initial:number,min:number,max:number,step=1)=><NumericParameter key={key} label={label} value={h[key] as number??initial} min={min} max={max} step={Number.isInteger(initial)&&Number.isInteger(min)&&Number.isInteger(step)?step:'any'} onChange={value=>set(key,value)}/>;
  const batch=['kmeans','pca'].includes(method)&&(dataset?.rows||0)>100000&&!['sample','latest'].includes(config.execution_mode||'auto');
  const tunable=classifiers.includes(method)||regressors.includes(method)||method==='autoregression';
  const splitParameters=tunable||['regression','regression_compare'].includes(method);
  const hasParameters=splitParameters||forests.includes(method)||['cox_ph','lof','kmeans','pca','dbscan','association_rules'].includes(method);
  if(!hasParameters&&!['kaplan_meier'].includes(method))return null;
  const targets=(dataset?.columns||[]).map(c=>({value:c.name,label:c.name}));
  return <div className="config-section">
    {classifiers.includes(method)&&<SelectField searchable label={t('Class target')} value={config.target} options={targets} onChange={target=>change({...config,target,features:config.features.filter(f=>f!==target)})}/>}
    {['kaplan_meier','cox_ph'].includes(method)&&<><SelectField searchable label={t('Duration column')} value={config.target} options={targets.filter(c=>dataset?.columns.find(d=>d.name===c.value)?.numeric)} onChange={target=>change({...config,target,features:method==='cox_ph'?config.features.filter(f=>f!==target):[target]})}/><SelectField searchable label={t('Event column (1 event, 0 censored)')} value={config.event_column||''} options={targets} empty={t('Select a column')} onChange={event_column=>change({...config,event_column,features:method==='cox_ph'?config.features.filter(f=>f!==event_column):config.features})}/></>}
    {method==='autoregression'&&<OrderColumns config={config} dataset={dataset} change={change}/>}
    {hasParameters&&<details open key={method}><summary>{t('Model parameters and evaluation')}</summary>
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
      {method==='autoregression'&&<>{numeric('lags','Lag count',12,1,60)}{numeric('horizon','Forecast steps',12,1,100)}<p className="small-note">{t('Select one measure and equally spaced time values. Evaluation is chronological, not shuffled. Scenarios vary recorded lag values.')}</p></>}
      {method==='association_rules'&&<>{numeric('min_support','Minimum support',.1,.001,1,.01)}{numeric('min_confidence','Minimum confidence',.5,.001,1,.01)}{numeric('max_itemset','Maximum itemset size',2,2,3)}<p className="small-note">{t('One row per transaction; select 0/1 item columns. Missing transactions are excluded.')}</p></>}
      {method==='cox_ph'&&numeric('survival_time','Scenario survival horizon (duration units)',10,.001,1e9,.1)}
      <CommonModelOptions config={config} batch={batch} change={change}/>
      {(splitParameters||['kmeans','isolation_forest'].includes(method))&&<details><summary>{t('Evaluation and reproducibility')}</summary>{splitParameters&&numeric('test_size','Holdout fraction',.25,.1,.4,.05)}{(method!=='autoregression'||config.tuning?.enabled)&&numeric('seed','Random seed',42,0,2147483647)}</details>}
      {tunable&&<fieldset><legend>{t('Training-only parameter search')}</legend><label><input type="checkbox" checked={config.tuning?.enabled||false} onChange={e=>change({...config,tuning:{...config.tuning,enabled:e.target.checked}})}/>{t('Enable bounded cross-validation search')}</label>{config.tuning?.enabled&&<><label className="field"><span>{t('CV folds')}</span><input type="number" min="2" max="5" value={config.tuning.folds??3} onChange={e=>{if(e.currentTarget.checkValidity())change({...config,tuning:{...config.tuning,folds:+e.target.value}});}}/></label><label className="field"><span>{t('Maximum candidates')}</span><input type="number" min="2" max="8" value={config.tuning.trials??4} onChange={e=>{if(e.currentTarget.checkValidity())change({...config,tuning:{...config.tuning,trials:+e.target.value}});}}/></label><p className="small-note">{t('Up to 20,000 training rows. Only training folds choose parameters; holdout is reserved for final evaluation. Regression CV score is negative RMSE.')}</p></>}</fieldset>}
    </details>}
  </div>;
}
