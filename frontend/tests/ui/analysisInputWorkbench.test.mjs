import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from 'typescript';
const catalog=JSON.parse(await readFile(new URL('../../src/features/analytics/analysisCatalog.generated.json',import.meta.url),'utf8'));
async function load(file,replace=source=>source){
 const source=replace(await readFile(new URL(`../../src/features/analytics/${file}.ts`,import.meta.url),'utf8'));
 const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
 return import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
}
const {analysisFeatureLabel}=await load('analysisInputLabels');
const {primaryControlKeys}=await load('primaryControlKeys');
const {changedAnalysisSettings}=await load('changedAnalysisSettings',source=>source.replace("import {primaryControlKeys} from './primaryControlKeys';",`const primaryControlKeys=${primaryControlKeys.toString()};`).replace("import {additionalMethods} from './additionalMethods';",`const additionalMethods=${JSON.stringify(catalog.additional_methods)};`).replace("import {t} from '../../i18n';","const t=value=>value;"));
const base={method:'kmeans',features:['x','y'],k:3,eps:.7,min_samples:5,contamination:.05,correlation:'pearson',alpha:1};
test('restored and agent configurations expose changed active settings without relying on edit history',()=>{
 assert.deepEqual(changedAnalysisSettings(base),[]);
 assert.deepEqual(changedAnalysisSettings({...base,k:7,hyperparameters:{max_iter:250,seed:73}}),['군집 수 (K): 7','Maximum iterations: 250','Random seed: 73']);
 const restored=structuredClone({...base,k:7,tuning:{enabled:true,folds:5},persist_model:true});
 assert.ok(changedAnalysisSettings(restored).some(value=>value==='CV folds: 5'));
 assert.ok(changedAnalysisSettings(restored).some(value=>value.includes('Training-only parameter search')));
});
test('a different method does not report retained parameters as current model changes',()=>{
 assert.deepEqual(changedAnalysisSettings({...base,method:'descriptive',k:8,hyperparameters:{n_estimators:180,seed:73}}),[]);
 assert.deepEqual(changedAnalysisSettings({...base,method:'pca',hyperparameters:{pca_components:2,batch_size:8192}}),[]);
 assert.ok(changedAnalysisSettings({...base,method:'pca',hyperparameters:{pca_components:null}}).includes('PCA component count: Automatic'));
});
test('descriptor defaults are unchanged for every additional model and explicit modifications remain visible',()=>{
 for(const [method,spec] of Object.entries(catalog.additional_methods)){
  const config={...base,method,algorithm_parameters:Object.fromEntries(Object.entries(spec.controls).map(([key,control])=>[key,control.default]))};
  assert.deepEqual(changedAnalysisSettings(config),[],method);
  const choice=Object.entries(spec.controls).find(([key,control])=>!primaryControlKeys(spec).has(key)&&!control.when&&control.type==='choice'&&control.choices.length>1);
  if(choice){const [key,control]=choice;config.algorithm_parameters[key]=control.choices.find(value=>value!==control.default);assert.ok(changedAnalysisSettings(config).some(value=>value.startsWith(control.label+':')),method);}
 }
});
test('input labels explain the visible role while retaining coverage of all 101 methods',()=>{
 const methods=catalog.categories.flatMap(category=>category.methods);
 assert.equal(methods.length,101);
 for(const method of methods)assert.ok(analysisFeatureLabel(method).length>0,method);
 assert.equal(analysisFeatureLabel('descriptive'),'Columns to summarize');
 assert.equal(analysisFeatureLabel('normality'),'Measurements to inspect');
 assert.equal(analysisFeatureLabel('welch_anova'),'Measurements to compare');
 for(const category of catalog.categories.filter(category=>['prediction','classification'].includes(category.id)))for(const method of category.methods)assert.equal(analysisFeatureLabel(method,true),'Predictor columns (X)');
});

test('forecast length and optimization meaning stay primary, with no duplication in optional summaries',()=>{
 for(const [method,spec] of Object.entries(catalog.additional_methods)){
  const primary=primaryControlKeys(spec);
  if(spec.family==='forecast'){assert.ok(primary.has('horizon'),method);assert.equal(primary.has('period'),'period' in spec.controls,method);}
  else if(spec.family==='optimization')assert.deepEqual([...primary],['direction','lower_bound','use_upper_bound','upper_bound'],method);
  else assert.equal(primary.size,0,method);
 }
 assert.deepEqual(changedAnalysisSettings({...base,method:'linear_programming',algorithm_parameters:{direction:'maximize',lower_bound:-10,use_upper_bound:true,upper_bound:100}}),[]);
});

const {hasOptionalAnalysisSettings,activeAdditionalControls}=await load('analysisOptionPolicy',source=>source
 .replace("import {additionalIds,additionalMethods} from './additionalMethods';",`const additionalMethods=${JSON.stringify(catalog.additional_methods)};const additionalIds=(...families)=>Object.entries(additionalMethods).filter(([,spec])=>families.includes(spec.family)).map(([id])=>id);`)
 .replace("import {primaryControlKeys} from './primaryControlKeys';",`const primaryControlKeys=${primaryControlKeys.toString()};`));
test('basic analyses never promise an empty optional accordion while model controls remain discoverable',()=>{
 for(const method of ['normality','descriptive','welch_anova','binomial_test','kaplan_meier'])assert.equal(hasOptionalAnalysisSettings({...base,method}),false,method);
 for(const method of ['regression','kmeans','hdbscan','agglomerative_clustering','gaussian_mixture'])assert.equal(hasOptionalAnalysisSettings({...base,method}),true,method);
 const methods=catalog.categories.flatMap(category=>category.methods);
 assert.equal(methods.length,101);
 for(const method of methods){
  const config={...base,method},spec=catalog.additional_methods[method];
  assert.equal(typeof hasOptionalAnalysisSettings(config),'boolean',method);
  if(spec)assert.equal(hasOptionalAnalysisSettings(config),activeAdditionalControls(config).some(([key])=>!primaryControlKeys(spec).has(key)),method);
 }
});
test('descriptor optional availability follows the same current conditions as its controls',()=>{
 const svm={...base,method:'svm_classification',algorithm_parameters:{kernel:'rbf'}};
 assert.equal(activeAdditionalControls(svm).some(([key])=>key==='degree'),false);
 assert.equal(activeAdditionalControls({...svm,algorithm_parameters:{kernel:'poly'}}).some(([key])=>key==='degree'),true);
 const forecast={...base,method:'holt_winters',algorithm_parameters:{seasonal:'none',trend:'none'}};
 assert.equal(activeAdditionalControls(forecast).some(([key])=>key==='damped_trend'),false);
 assert.equal(activeAdditionalControls({...forecast,algorithm_parameters:{seasonal:'add',trend:'add'}}).some(([key])=>key==='damped_trend'),true);
 assert.equal(primaryControlKeys(catalog.additional_methods.holt_winters).has('period'),true);
});

test('the editable independent-group question describes the selected test and its input roles',async()=>{
 const {comparisonQuestion}=await load('guidance/comparisonMethods');
 for(const [word,methods] of Object.entries({
  means:['ttest','welch_anova','anova'], 'rank distributions':['kruskal','mannwhitney'],
  variances:['bartlett','levene'], distributions:['ks_2samp'],
 })){
  for(const method of methods)assert.equal(comparisonQuestion(method),`Across {0}, do the ${word} of {1} differ?`,method);
 }
 for(const method of ['paired_t','wilcoxon','friedman','mcnemar','fisher_exact','chi_square','regression','logistic_classification','descriptive'])
  assert.equal(comparisonQuestion(method),undefined,method);
});
