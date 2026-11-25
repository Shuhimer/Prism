import type {AnalysisConfig} from '../../types';
import {primaryControlKeys} from './primaryControlKeys';
import {additionalMethods} from './additionalMethods';
import {t,tx} from '../../i18n';

// Read the current configuration so restored runs and agent changes are represented too.
const defaults:Record<string,unknown>={levene_center:'median',wilcoxon_alternative:'two-sided',wilcoxon_zero_method:'wilcox',wilcoxon_correction:true,mannwhitney_alternative:'two-sided',mannwhitney_continuity:true,kmeans_algorithm:'lloyd',pca_solver:'auto',neighbor_algorithm:'auto',mixture_init:'kmeans',logistic_solver:'lbfgs',logistic_tol:.0001,regression_selection:'none',regression_interactions:false,regression_center_interactions:false,k:3,eps:.7,min_samples:5,contamination:.05,correlation:'pearson',alpha:1,n_estimators:100,max_depth:8,min_samples_leaf:2,learning_rate:.1,max_iter:100,l1_ratio:.5,epsilon:1.35,svr_epsilon:.1,neighbors:20,n_init:10,class_weight:'none',test_size:.25,seed:42,hdbscan_min_cluster_size:5,hdbscan_min_samples:0,hdbscan_selection_method:'eom',hdbscan_allow_single_cluster:false,hdbscan_selection_epsilon:0,agglomerative_clusters:3,agglomerative_linkage:'ward',agglomerative_metric:'euclidean',mixture_components:3,covariance_type:'diag',reg_covar:.000001,gmm_n_init:1,mixture_tol:.001,pca_components:2,kmeans_init:'k-means++',kmeans_tol:.0001,batch_size:8192,kmeans_batch_passes:1,distance_metric:'euclidean',leaf_size:30,svr_kernel:'rbf',gamma:'scale',svr_degree:3,svr_coef0:0,svr_max_iter:10000,min_samples_split:2,forest_max_features:'default',forest_bootstrap:true,max_leaf_nodes:31,l2_regularization:0,iforest_max_samples:256,iforest_max_features:1,iforest_bootstrap:false,min_support:.1,min_confidence:.5,max_itemset:2,survival_time:10};
const labels:Record<string,string>={levene_center:'Center for Levene test',wilcoxon_alternative:'Wilcoxon alternative',wilcoxon_zero_method:'Zero difference handling',wilcoxon_correction:'Continuity correction',mannwhitney_alternative:'Mann–Whitney alternative',mannwhitney_continuity:'Continuity correction',kmeans_algorithm:'K-means algorithm',pca_solver:'PCA solver',neighbor_algorithm:'Neighbor search algorithm',mixture_init:'Mixture initialization',logistic_solver:'Logistic solver',logistic_tol:'Logistic convergence tolerance',regression_selection:'Predictor selection',regression_interactions:'Include pairwise interactions',regression_center_interactions:'Mean-center predictors before forming interactions',k:'군집 수 (K)',eps:'이웃 거리 (eps)',min_samples:'최소 이웃 수',contamination:'예상 이상치 비율',alpha:'규제 강도 / SVR C',max_iter:'Maximum iterations',seed:'Random seed',n_estimators:'Number of trees',max_depth:'Maximum tree depth',min_samples_leaf:'Minimum rows per leaf',learning_rate:'Learning rate',test_size:'Holdout fraction',n_init:'Initialization count',class_weight:'Class weighting',pca_components:'PCA component count',batch_size:'Training batch rows',kmeans_init:'Centroid initialization',kmeans_tol:'Convergence tolerance',kmeans_batch_passes:'Full-data training passes',distance_metric:'Distance metric',leaf_size:'Tree leaf size',neighbors:'Neighbor count',mixture_components:'Mixture components',covariance_type:'Covariance type',reg_covar:'Covariance regularization',gmm_n_init:'Mixture initialization starts',mixture_tol:'Mixture convergence tolerance',hdbscan_min_cluster_size:'Minimum cluster size',hdbscan_min_samples:'Minimum samples (0 = automatic)',hdbscan_selection_method:'Cluster selection method',hdbscan_allow_single_cluster:'Allow a single cluster',hdbscan_selection_epsilon:'Selection epsilon (standardized distance)',agglomerative_clusters:'Cluster count',agglomerative_linkage:'Linkage',agglomerative_metric:'Distance metric'};
const label=(key:string)=>labels[key]||key.replace(/_/g,' ').replace(/^./,value=>value.toUpperCase());
function activeHyperparameters(config:AnalysisConfig):Set<string>{
 const method=config.method;
 const fields:Record<string,string>={levene:'levene_center',wilcoxon:'wilcoxon_alternative wilcoxon_zero_method wilcoxon_correction',mannwhitney:'mannwhitney_alternative mannwhitney_continuity',regression:'regression_selection regression_interactions',hdbscan:'hdbscan_min_cluster_size hdbscan_min_samples hdbscan_selection_method hdbscan_allow_single_cluster hdbscan_selection_epsilon seed',agglomerative_clustering:'agglomerative_clusters agglomerative_linkage agglomerative_metric seed',gaussian_mixture:'mixture_init mixture_components covariance_type reg_covar gmm_n_init max_iter mixture_tol seed',pca:'pca_solver seed pca_components batch_size',kmeans:'kmeans_algorithm max_iter n_init seed kmeans_init kmeans_tol batch_size kmeans_batch_passes',dbscan:'neighbor_algorithm distance_metric leaf_size',lof:'neighbor_algorithm neighbors distance_metric leaf_size',isolation_forest:'n_estimators seed iforest_max_samples iforest_max_features iforest_bootstrap',svr:'svr_epsilon svr_kernel gamma svr_degree svr_coef0 svr_max_iter',elasticnet:'l1_ratio max_iter',huber:'epsilon max_iter',lasso:'max_iter',logistic_classification:'logistic_solver logistic_tol max_iter class_weight',autoregression:'',cox_ph:'max_iter survival_time',association_rules:'min_support min_confidence max_itemset',pls_regression:'components'};
 const active=new Set((fields[method]||'').split(' '));
 if(method==='regression'&&config.hyperparameters?.regression_interactions)active.add('regression_center_interactions');
 const forest=['random_forest_regression','random_forest_classification'].includes(method),boost=method.startsWith('gradient_boosting');
 if(forest||boost)for(const key of 'n_estimators max_depth min_samples_leaf'.split(' '))active.add(key);
 if(forest)for(const key of 'min_samples_split forest_max_features forest_bootstrap'.split(' '))active.add(key);
 if(boost)for(const key of 'learning_rate max_iter max_leaf_nodes l2_regularization'.split(' '))active.add(key);
 const evaluation=['regression','regression_compare','ridge','lasso','elasticnet','huber','quantile_regression','random_forest_regression','gradient_boosting_regression','svr','pls_regression','logistic_classification','random_forest_classification','gradient_boosting_classification','autoregression'].includes(method);
 if(evaluation){active.add('test_size');if(method!=='autoregression'||config.tuning?.enabled)active.add('seed');}
 if(method.endsWith('_classification'))active.add('class_weight');
 return active;
}

export function changedAnalysisSettings(config:AnalysisConfig):string[]{
 const entries:string[]=[];
 const display=(value:unknown)=>value===null?t('Automatic'):typeof value==='boolean'?t(value?'On':'Off'):typeof value==='string'?t(value):String(value);
 const append=(key:string,value:unknown,initial:unknown,title=label(key))=>{if(value!==undefined&&value!==initial)entries.push(`${t(title)}: ${display(value)} (${tx('Default: {0}',[display(initial)])})`);};
 for(const key of ['k','eps','min_samples','contamination','alpha'] as const){
  const applies=key==='k'?config.method==='kmeans':key==='eps'||key==='min_samples'?config.method==='dbscan':key==='contamination'?['lof','isolation_forest'].includes(config.method):['ridge','lasso','elasticnet','huber','quantile_regression','svr','logistic_classification','autoregression','cox_ph','regression_compare'].includes(config.method);
  if(applies)append(key,config[key],defaults[key]);
 }
 const active=activeHyperparameters(config);
 for(const [key,value] of Object.entries(config.hyperparameters||{}))if(active.has(key))append(key,value,key==='components'?Math.min(2,config.features.length||2):defaults[key]);
 const spec=additionalMethods[config.method];
 for(const [key,value] of Object.entries(config.algorithm_parameters||{})){if(spec&&primaryControlKeys(spec).has(key))continue;const control=spec?.controls[key];const values=Object.fromEntries(Object.entries(spec?.controls||{}).map(([name,item])=>[name,config.algorithm_parameters?.[name]??item.default]));if(control&&(!control.when||Object.entries(control.when).every(([name,allowed])=>allowed.includes(values[name]))))append(key,value,control.default,control.label);}
 if(config.tuning?.enabled){entries.push(`${t('Training-only parameter search')}: ${t('On')} (${tx('Default: {0}',[t('Off')])})`);append('folds',config.tuning.folds,3,'CV folds');append('trials',config.tuning.trials,4,'Maximum candidates');}
 if(config.persist_model)entries.push(`${t('모델 보관 · 전체 행 결과 데이터셋 만들기')}: ${t('On')} (${tx('Default: {0}',[t('Off')])})`);
 return entries;
}

/** Restore optional model controls while preserving primary analysis inputs. */
export function resetAnalysisSettings(config:AnalysisConfig):AnalysisConfig{
 const hyperparameters={...config.hyperparameters};
 for(const key of activeHyperparameters(config))delete hyperparameters[key as keyof typeof hyperparameters];
 const spec=additionalMethods[config.method];
 const primary=spec?primaryControlKeys(spec):new Set<string>();
 const algorithm_parameters=Object.fromEntries(Object.entries(config.algorithm_parameters||{}).filter(([key])=>primary.has(key)));
 const next={...config,hyperparameters,algorithm_parameters,tuning:{enabled:false},persist_model:false};
 if(config.method==='kmeans')next.k=3;
 if(config.method==='dbscan'){next.eps=.7;next.min_samples=5;}
 if(['lof','isolation_forest'].includes(config.method))next.contamination=.05;
 if(['ridge','lasso','elasticnet','huber','quantile_regression','svr','logistic_classification','autoregression','cox_ph','regression_compare'].includes(config.method))next.alpha=1;
 return next;
}
