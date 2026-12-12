import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
import {injectAdditionalModule} from '../analytics/catalogTestSupport.mjs';
const source=await readFile(new URL('../../src/features/analytics/categoricalInputs.ts',import.meta.url),'utf8');
const js=ts.transpileModule(injectAdditionalModule(source),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {analysisPayload,changeCategoricalRole,hasRequiredAnalysisFeatures,fullExecutionMode,agglomerativeSettings,sampledExecutionMode}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
test('categorical roles preserve ordered incomplete positions and duplicate recovery',()=>{
 assert.deepEqual(changeCategoricalRole([],1,'outcome'),['','outcome']);
 assert.equal(hasRequiredAnalysisFeatures({method:'chi_square',features:['','outcome']}),false);
 assert.deepEqual(changeCategoricalRole(['channel','outcome'],0,'outcome'),['outcome','']);
 assert.equal(hasRequiredAnalysisFeatures({method:'chi_square',features:['channel','outcome']}),true);
 assert.equal(hasRequiredAnalysisFeatures({method:'chi_square',features:['a','a']}),false);
 assert.equal(hasRequiredAnalysisFeatures({method:'chi_square',features:['a','b','c']}),false);
 assert.equal(hasRequiredAnalysisFeatures({method:'descriptive',features:['a']}),true);
 assert.equal(hasRequiredAnalysisFeatures({method:'kaplan_meier',features:[]}),true);
});

test('paired binary roles require explicit opaque positive state without altering it',()=>{
 const token='["number","9007199254740993"]';
 assert.equal(hasRequiredAnalysisFeatures({method:'mcnemar',features:['before','after']}),false);
 assert.equal(hasRequiredAnalysisFeatures({method:'mcnemar',features:['before','after'],positive_category:token}),true);
 assert.equal(hasRequiredAnalysisFeatures({method:'mcnemar',features:['before','before'],positive_category:token}),false);
});

test('additional classifier payloads retain their selected class and generated algorithm parameters',()=>{
 const positive='["number","9007199254740993"]';
 const config={method:'decision_tree_classification',target:'class',group:'',features:['x'],classification_positive_class:positive,persist_model:true,tuning:{enabled:true},algorithm_parameters:{criterion:'entropy',max_depth:9}};
 const payload=analysisPayload(config);
 assert.equal(payload.classification_positive_class,positive);
 assert.deepEqual(payload.algorithm_parameters,config.algorithm_parameters);
 assert.equal(payload.persist_model,false);
 assert.deepEqual(payload.tuning,{enabled:false});
});

test('categorical payload excludes invalid hidden numeric model controls',()=>{
 const config={method:'mcnemar',features:['before','after'],positive_category:'["text","yes"]',eps:NaN,hyperparameters:{max_iter:NaN},execution_mode:'exact'};
 assert.deepEqual(analysisPayload(config),{method:'mcnemar',features:['before','after'],positive_category:'["text","yes"]',execution_mode:'exact'});
 const numeric={method:'dbscan',features:['x'],eps:NaN};assert.equal(analysisPayload(numeric),numeric);
});

test('Gaussian mixture request keeps only used model settings and leaves KMeans k untouched',()=>{
 const config={method:'gaussian_mixture',features:['x'],target:'old',group:'old',order_column:'old',persist_model:true,tuning:{enabled:true},k:1,eps:NaN,execution_mode:'auto',hyperparameters:{mixture_components:1,covariance_type:'diag',gmm_n_init:1,reg_covar:1e-6,mixture_tol:.001,max_iter:100,seed:42,n_init:NaN}};
 const payload=analysisPayload(config);assert.equal(payload.hyperparameters.mixture_components,1);assert.equal(payload.hyperparameters.gmm_n_init,1);assert.equal(payload.hyperparameters.n_init,undefined);assert.equal(payload.target,undefined);assert.equal(payload.persist_model,undefined);assert.equal(payload.k,undefined);
 const kmeans={...config,method:'kmeans',k:2};assert.equal(analysisPayload(kmeans),kmeans);
});

test('KS payload separates p calculation from scope and excludes unrelated model state',()=>{
 const config={method:'ks_2samp',features:['x','y'],group:'cohort',execution_mode:'sample',sample_size:100,persist_model:true,target:'stale',eps:NaN,hyperparameters:{ks_alternative:'greater',ks_p_method:'exact',reg_covar:NaN}};
 const payload=analysisPayload(config);assert.deepEqual(payload.hyperparameters,{ks_alternative:'greater',ks_p_method:'exact'});assert.equal(payload.execution_mode,'sample');assert.equal(payload.group,'cohort');assert.equal(payload.persist_model,undefined);assert.equal(payload.target,undefined);
});

test('Welch payload keeps full source roles and ignores stale unused model settings',()=>{
 const payload=analysisPayload({method:'welch_anova',features:['a','b'],group:'g',execution_mode:'auto',target:'bad',persist_model:true,sample_size:NaN,k:NaN,hyperparameters:{seed:NaN}});assert.deepEqual(payload,{method:'welch_anova',features:['a','b'],group:'g',execution_mode:'auto',welch_contrasts:'none'});
});

test('Welch scope UI and request agree after switching or restoring unsupported sampled/latest modes',()=>{
 for(const value of ['auto','exact','sample','latest',undefined]){const mode=fullExecutionMode(value);assert.ok(['auto','exact'].includes(mode));assert.equal(analysisPayload({method:'welch_anova',features:['x'],group:'g',execution_mode:value}).execution_mode,mode);}
 assert.equal(fullExecutionMode('exact'),'exact');assert.equal(fullExecutionMode('sample'),'auto');
});

test('seasonal one-series request strips stale multiorder/models and uses coherent ordered scope',()=>{
 for(const mode of ['auto','exact','latest','sample']){const payload=analysisPayload({method:'seasonal_decompose',features:['amount'],order_column:'time',order_columns:['stale','extra'],target:'bad',group:'bad',sample_size:NaN,k:NaN,persist_model:true,scenario_run_id:'old',tuning:{enabled:true},execution_mode:mode,hyperparameters:{seed:NaN,seasonal_period:4,seasonal_model:'multiplicative',seasonal_component_view:'residual'}});assert.equal(payload.execution_mode,mode==='sample'?'auto':mode);assert.equal(payload.order_column,'time');assert.equal(payload.hyperparameters.seasonal_period,4);for(const key of ['group','target','order_columns','persist_model','tuning','scenario_run_id','sample_size','k'])assert.ok(!(key in payload));assert.ok(!('seed'in payload.hyperparameters));}
});

test('hierarchy UI/request normalize Ward metric, unsupported latest and cohort-only seed without stale models',()=>{
 const base={method:'agglomerative_clustering',features:['x'],execution_mode:'latest',sample_size:2000,group:'old',target:'old',order_column:'old',persist_model:true,k:NaN,tuning:{enabled:true},hyperparameters:{agglomerative_clusters:1,agglomerative_linkage:'ward',agglomerative_metric:'manhattan',mixture_components:NaN,seed:0}};
 const payload=analysisPayload(base);assert.equal(sampledExecutionMode('latest'),'auto');assert.equal(payload.execution_mode,'auto');assert.equal(agglomerativeSettings(base).agglomerative_metric,'euclidean');assert.equal(payload.hyperparameters.agglomerative_metric,'euclidean');assert.equal(payload.hyperparameters.seed,0);for(const key of ['target','group','order_column','persist_model','k','tuning'])assert.ok(!(key in payload));assert.ok(!('mixture_components'in payload.hyperparameters));
 const nonWard=analysisPayload({...base,hyperparameters:{...base.hyperparameters,agglomerative_linkage:'average'}});assert.equal(nonWard.hyperparameters.agglomerative_metric,'manhattan');
 const exact=analysisPayload({...base,execution_mode:'exact',sample_size:NaN,hyperparameters:{...base.hyperparameters,seed:NaN}});assert.ok(!('sample_size'in exact));assert.ok(!('seed'in exact.hyperparameters));
});
test('bootstrap uses only its active independent-interval inputs and preserves declared invalid designs for server rejection',()=>{
 const stale={method:'bootstrap_mean_ci',features:['a','b'],observation_unit:'time',execution_mode:'latest',confidence_level:.975,alpha:NaN,target:'stale',group:'old',order_column:'time',persist_model:true,k:NaN,hyperparameters:{bootstrap_resamples:199,bootstrap_method:'basic',seed:0,agglomerative_clusters:NaN}},payload=analysisPayload(stale);
 assert.equal(payload.execution_mode,'auto');assert.equal(payload.observation_unit,'time');assert.equal(payload.confidence_level,.975);assert.deepEqual(payload.hyperparameters,{bootstrap_resamples:199,bootstrap_method:'basic',seed:0});for(const key of ['target','group','order_column','k','alpha','persist_model'])assert.equal(payload[key],undefined);assert.equal(analysisPayload({...stale,execution_mode:'exact'}).sample_size,undefined);
});
test('HDBSCAN preserves independent density knobs and zero cohort seed while stripping unused model inputs',()=>{const cfg={method:'hdbscan',features:['x'],execution_mode:'latest',persist_model:true,group:'old',target:'old',k:NaN,hyperparameters:{hdbscan_min_cluster_size:5,hdbscan_min_samples:2,hdbscan_selection_method:'leaf',hdbscan_allow_single_cluster:true,hdbscan_selection_epsilon:.2,seed:0,agglomerative_clusters:NaN}};const p=analysisPayload(cfg);assert.equal(p.execution_mode,'auto');assert.equal(p.hyperparameters.hdbscan_min_cluster_size,5);assert.equal(p.hyperparameters.hdbscan_min_samples,2);assert.equal(p.hyperparameters.hdbscan_selection_epsilon,.2);assert.equal(p.hyperparameters.seed,0);for(const key of ['persist_model','group','target','k'])assert.equal(p[key],undefined);assert.equal(p.hyperparameters.agglomerative_clusters,undefined);assert.equal(analysisPayload({...cfg,execution_mode:'exact'}).hyperparameters.seed,undefined);});

test('unsupported leaf with positive epsilon remains an explicit requested combination for preflight rejection',()=>{const p=analysisPayload({method:'hdbscan',features:['x'],hyperparameters:{hdbscan_selection_method:'leaf',hdbscan_selection_epsilon:.1}});assert.equal(p.hyperparameters.hdbscan_selection_method,'leaf');assert.equal(p.hyperparameters.hdbscan_selection_epsilon,.1);const repaired=analysisPayload({method:'hdbscan',features:['x'],hyperparameters:{hdbscan_selection_method:'eom',hdbscan_selection_epsilon:.1}});assert.equal(repaired.hyperparameters.hdbscan_selection_epsilon,.1);});
test('existing mean/Hotelling parameters project active confidence and exact map without hidden scalar NaN',()=>{const base={method:'hotelling',features:['bp','cholesterol'],null_mean:NaN,null_mean_by_feature:{bp:120,cholesterol:200},alpha:NaN,group:'old',target:'old',hyperparameters:{seed:NaN}};const p=analysisPayload(base);assert.deepEqual(p.null_mean_by_feature,{bp:120,cholesterol:200});assert.equal(p.null_mean,undefined);assert.equal(p.alpha,undefined);assert.deepEqual(analysisPayload({...base,null_mean_by_feature:{}}).null_mean_by_feature,{});assert.equal(analysisPayload({...base,null_mean_by_feature:null,null_mean:2}).null_mean,2);const ci=analysisPayload({...base,method:'paired_t',confidence_level:.975});assert.equal(ci.confidence_level,.975);assert.equal(ci.null_mean_by_feature,undefined);assert.equal(ci.group,undefined);});

test('Welch contrasts project an explicit pointwise level only for all-pairs and keep the single source family',()=>{const common={method:'welch_anova',features:['x','y'],group:'g',confidence_level:.975,classification_positive_class:'stale',hyperparameters:{seed:NaN}};const selected=analysisPayload({...common,welch_contrasts:'all_pairs'});assert.equal(selected.welch_contrasts,'all_pairs');assert.equal(selected.confidence_level,.975);assert.equal(selected.classification_positive_class,undefined);assert.equal(analysisPayload({...common,welch_contrasts:'none',confidence_level:NaN}).confidence_level,undefined);});
test('classifier positive class remains an exact string or null, never the McNemar value or stale nonclassifier field',()=>{for(const label of ['', '0','__legacy_class__','event']){const p=analysisPayload({method:'logistic_classification',features:['x'],classification_positive_class:label,welch_contrasts:'all_pairs'});assert.equal(p.classification_positive_class,label);assert.equal(p.welch_contrasts,undefined);}assert.equal(analysisPayload({method:'ridge',features:['x'],classification_positive_class:'event',welch_contrasts:'all_pairs'}).classification_positive_class,undefined);});
test('descriptive ECDF/QQ restore unsupported latest as auto and discard unused model and grouping state',()=>{for(const method of ['ecdf','qq']){const p=analysisPayload({method,features:['one'],execution_mode:'latest',sample_size:NaN,persist_model:true,tuning:{enabled:true},group:'old',target:'old',classification_positive_class:'old',hyperparameters:{seed:NaN}});assert.deepEqual(p,{method,features:['one'],execution_mode:'auto'});assert.equal(analysisPayload({method,features:['one'],execution_mode:'sample',sample_size:23}).sample_size,23);}});

test('fundamental tests isolate active null settings without stale model numbers or inferred GOF support',()=>{
 const stale={features:['category'],target:'old',group:'old',alpha:NaN,persist_model:true,hyperparameters:{seed:NaN},null_proportion:.3,null_median:10,test_alternative:'greater',positive_category:'["string","yes"]',confidence_level:.9};
 const binomial=analysisPayload({...stale,method:'binomial_test'});
 assert.deepEqual(binomial,{method:'binomial_test',features:['category'],execution_mode:'auto',positive_category:stale.positive_category,null_proportion:.3,test_alternative:'greater',confidence_level:.9});
 assert.deepEqual(analysisPayload({...stale,method:'sign_test',features:['x','y']}),{method:'sign_test',features:['x','y'],execution_mode:'auto',null_median:10,test_alternative:'greater',confidence_level:.9});
 const support=[{category_token:'["string","missing"]',probability:.4},{category_token:'["string","yes"]',probability:.6}];
 const gof=analysisPayload({...stale,method:'chi_square_gof',gof_expected:support});
 assert.deepEqual(gof.gof_expected,support);assert.equal(gof.positive_category,undefined);assert.equal(gof.test_alternative,undefined);
 assert.deepEqual(analysisPayload({...stale,method:'chi_square_gof'}).gof_expected,[]);
 assert.equal(hasRequiredAnalysisFeatures({method:'binomial_test',features:['a']}),false);
 assert.equal(hasRequiredAnalysisFeatures({method:'binomial_test',features:['a'],positive_category:stale.positive_category}),true);
 assert.equal(hasRequiredAnalysisFeatures({method:'chi_square_gof',features:['a','b']}),false);
});

test('unfinished fundamental numeric controls do not block a different method after switching',()=>{
 const config={method:'ridge',features:['x'],null_proportion:NaN,null_median:NaN,gof_expected:[{category_token:'["string","a"]',probability:NaN}],gof_resamples:NaN,gof_seed:NaN,test_alternative:'less',gof_p_method:'monte_carlo'};
 const payload=analysisPayload(config);
 for(const field of ['null_proportion','null_median','gof_expected','gof_resamples','gof_seed','test_alternative','gof_p_method'])assert.equal(payload[field],undefined);
});

test('GOF p-value controls preserve reproducibility and omit inactive Monte Carlo numbers',()=>{
 const base={method:'chi_square_gof',features:['category'],gof_expected:[],gof_seed:0,gof_resamples:199};
 assert.equal(analysisPayload(base).gof_seed,0);
 assert.equal(analysisPayload(base).gof_resamples,199);
 const asymptotic=analysisPayload({...base,gof_p_method:'asymptotic',gof_seed:NaN,gof_resamples:NaN});
 assert.equal(asymptotic.gof_seed,undefined);assert.equal(asymptotic.gof_resamples,undefined);
 for(const method of ['binomial_test','sign_test','chi_square_gof'])for(const execution_mode of ['sample','latest'])assert.equal(analysisPayload({...base,method,execution_mode}).execution_mode,'auto');
});
