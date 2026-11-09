import type {AnalysisConfig} from '../../types';
/** Stable row/column roles; an unfinished role keeps its position in the request. */
export function changeCategoricalRole(features:string[],index:number,value:string):string[]{
 const next=[features[0]||'',features[1]||''];
 next[index]=value;
 if(value&&next[1-index]===value)next[1-index]='';
 return next;
}
export function hasRequiredAnalysisFeatures(config:Pick<AnalysisConfig,'method'|'features'|'positive_category'>){
 return config.method==='kaplan_meier'||(['chi_square','mcnemar','fisher_exact'].includes(config.method)?config.features.length===2&&config.features.every(Boolean)&&new Set(config.features).size===2&&(config.method!=='mcnemar'||!!config.positive_category):config.features.length>0);
}
export function sampledExecutionMode(value:unknown):'auto'|'exact'|'sample'{return value==='exact'||value==='sample'?value:'auto';}
export function agglomerativeSettings(config:AnalysisConfig){const h=config.hyperparameters||{},linkage=['ward','complete','average','single'].includes(h.agglomerative_linkage||'')?h.agglomerative_linkage!:'ward';return {agglomerative_clusters:h.agglomerative_clusters??3,agglomerative_linkage:linkage,agglomerative_metric:linkage==='ward'?'euclidean' as const:['euclidean','manhattan','cosine'].includes(h.agglomerative_metric||'')?h.agglomerative_metric!:'euclidean' as const};}
export function orderedExecutionMode(value:unknown):'auto'|'exact'|'latest'{return value==='exact'||value==='latest'?value:'auto';}
export function fullExecutionMode(value:unknown):'auto'|'exact'{return value==='exact'?'exact':'auto';}
/** Categorical requests do not inherit hidden numeric model inputs from another method. */
export function analysisPayload(config:AnalysisConfig):Partial<AnalysisConfig>&Pick<AnalysisConfig,'method'|'features'>{
 if(['onesample_t','ttest','paired_t','hotelling'].includes(config.method))return {method:config.method,features:config.features,...(config.method==='ttest'?{group:config.group}:{}),...(config.method==='onesample_t'||config.method==='hotelling'&&config.null_mean_by_feature==null?{null_mean:config.null_mean??0}:{}),...(config.method==='hotelling'?{null_mean_by_feature:config.null_mean_by_feature??null}:{confidence_level:config.confidence_level??.95}),execution_mode:sampledExecutionMode(config.execution_mode),sample_size:config.sample_size??50000};
 if(config.method==='hdbscan'){const h=config.hyperparameters||{},mode=sampledExecutionMode(config.execution_mode);return {method:config.method,features:config.features,execution_mode:mode,...(mode!=='exact'?{sample_size:config.sample_size??2000}:{}),hyperparameters:{hdbscan_min_cluster_size:h.hdbscan_min_cluster_size??5,hdbscan_min_samples:h.hdbscan_min_samples??0,hdbscan_selection_method:h.hdbscan_selection_method||'eom',hdbscan_allow_single_cluster:h.hdbscan_allow_single_cluster??false,hdbscan_selection_epsilon:h.hdbscan_selection_epsilon??0,...(mode!=='exact'?{seed:h.seed??42}:{})}};}
 if(config.method==='bootstrap_mean_ci'){const h=config.hyperparameters||{},mode=sampledExecutionMode(config.execution_mode);return {method:config.method,features:config.features,observation_unit:config.observation_unit||'unknown',confidence_level:config.confidence_level??.95,execution_mode:mode,...(mode!=='exact'?{sample_size:config.sample_size??10000}:{}),hyperparameters:{bootstrap_resamples:h.bootstrap_resamples??9999,bootstrap_method:h.bootstrap_method||'percentile',seed:h.seed??42}};}
 if(config.method==='agglomerative_clustering'){const mode=sampledExecutionMode(config.execution_mode);return {method:config.method,features:config.features,execution_mode:mode,...(mode!=='exact'?{sample_size:config.sample_size??2000}:{}),hyperparameters:{...agglomerativeSettings(config),...(mode!=='exact'?{seed:config.hyperparameters?.seed??42}:{})}};}
 if(config.method==='seasonal_decompose'){const h=config.hyperparameters||{};return {method:config.method,features:config.features,order_column:config.order_column||'',execution_mode:orderedExecutionMode(config.execution_mode),hyperparameters:{series_window_rows:h.series_window_rows??100000,series_grid:h.series_grid||'auto',series_time_zone:h.series_time_zone??'UTC',seasonal_period:h.seasonal_period??12,seasonal_model:h.seasonal_model||'additive',seasonal_component_view:h.seasonal_component_view||'observed_trend'}};}
 if(config.method==='welch_anova')return {method:config.method,features:config.features,group:config.group,execution_mode:fullExecutionMode(config.execution_mode)};
 if(config.method==='ks_2samp'){const h=config.hyperparameters||{};return {method:config.method,features:config.features,group:config.group,execution_mode:config.execution_mode||'auto',sample_size:config.sample_size??10000,hyperparameters:{ks_alternative:h.ks_alternative||'two-sided',ks_p_method:h.ks_p_method||'auto'}};}
 if(config.method==='gaussian_mixture'){
  const h=config.hyperparameters||{};
  return {method:config.method,features:config.features,execution_mode:config.execution_mode||'auto',sample_size:config.sample_size??10000,hyperparameters:Object.fromEntries(['mixture_components','covariance_type','gmm_n_init','reg_covar','mixture_tol','max_iter','seed'].filter(key=>key in h).map(key=>[key,h[key as keyof typeof h]]))};
 }
 if(!['chi_square','mcnemar','fisher_exact'].includes(config.method))return config;
 return {method:config.method,features:config.features,execution_mode:config.execution_mode||'auto',...(config.method==='mcnemar'?{positive_category:config.positive_category||''}:config.method==='fisher_exact'?{confidence_level:config.confidence_level??.95,...(config.execution_mode==='sample'?{sample_size:config.sample_size??8000}:{})}:{})};
}
