import test from 'node:test';import assert from 'node:assert/strict';import {readFile} from 'node:fs/promises';import ts from '@typescript/typescript6';import {injectAdditionalModule,generatedAnalysisCatalog} from './catalogTestSupport.mjs';
const source=await readFile(new URL('../../src/features/analytics/featureSelectionPolicy.ts',import.meta.url),'utf8');
const injected=injectAdditionalModule(source);
const {descriptiveInitialFeatures,analysisFeatureLimit,compatibleAnalysisFeatures,analysisRoleColumns,orderColumnCompatible,categoryColumnCompatible,numericRoleOptions,compatibleAnalysisGroup}=await import('data:text/javascript;base64,'+Buffer.from(ts.transpileModule(injected,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64'));
test('cold catalog honors single, paired, joint and all-column caps',()=>{
 for(const [method,expected] of Object.entries({paired_t:2,wilcoxon:2,kendall:2,cusum:1,pettitt:1,autoregression:1,seasonal_decompose:1,kaplan_meier:0,ruptures:10,gaussian_mixture:10,hdbscan:20,agglomerative_clustering:20,descriptive:350,normality:30}))assert.equal(analysisFeatureLimit(method,{},350),expected,method);
 assert.equal(analysisFeatureLimit('normality',{normality:{maximum:12}},350),12);
 assert.equal(analysisFeatureLimit('mutual_information',{},350),350);
 assert.equal(analysisFeatureLimit('mutual_information',{mutual_information:{maximum:null}},350),350);
});
test('method transitions retain compatible measurements, exclude active roles and deduplicate',()=>{
 const columns=[{name:'x',numeric:true},{name:'time',numeric:true},{name:'text',numeric:false},{name:'y',numeric:true}];
 assert.deepEqual(compatibleAnalysisFeatures('cusum',['text','time','x','y'],columns,{},new Set(['time'])),['x']);
 assert.deepEqual(compatibleAnalysisFeatures('paired_t',['text','x','x','y'],columns,{}),['x','y']);
 assert.deepEqual(compatibleAnalysisFeatures('kaplan_meier',['x'],columns,{}),[]);
 assert.deepEqual(compatibleAnalysisFeatures('descriptive',['text','x'],columns,{}),['text','x']);
});
test('only currently used roles disable measurement choices; order ties can be text',()=>{
 const config={method:'normality',features:[],group:'group',target:'target',event_column:'event',order_column:'time',order_columns:['time','tie']};
 assert.deepEqual([...analysisRoleColumns(config)],[]);
 assert.deepEqual([...analysisRoleColumns({...config,method:'ruptures'})],['time','tie']);
 assert.deepEqual([...analysisRoleColumns({...config,method:'seasonal_decompose'})],['time']);
 assert.deepEqual([...analysisRoleColumns({...config,method:'cox_ph'})],['target','event']);
 assert.equal(orderColumnCompatible({numeric:false,dtype:'VARCHAR'},0),false);
 assert.equal(orderColumnCompatible({numeric:false,dtype:'TIMESTAMP'},0),true);
 assert.equal(orderColumnCompatible({numeric:false,dtype:'VARCHAR'},1),true);
});

test('categorical tests offer scalar codes and labels, not typed time or nested values',()=>{
 for(const dtype of ['VARCHAR','BOOLEAN','CHAR(20)','TEXT','ENUM(\"a\", \"b\")'])assert.equal(categoryColumnCompatible({numeric:false,dtype}),true,dtype);
 for(const dtype of ['TIMESTAMP','DATE','JSON','STRUCT(a BIGINT)','VARCHAR[]'])assert.equal(categoryColumnCompatible({numeric:false,dtype}),false,dtype);
});

test('survival roles accept numeric values and exclude the other role',()=>{
 const columns=[{name:'event',numeric:true},{name:'duration',numeric:true},{name:'text',numeric:false},{name:'time',numeric:false}];
 assert.deepEqual(numericRoleOptions(columns,'duration'),[{value:'event',label:'event'}]);
 assert.deepEqual(numericRoleOptions(columns,'event'),[{value:'duration',label:'duration'}]);
});

test('strict group defaults and method transitions clear stale nested/time roles',()=>{
 const columns=[{name:'array',numeric:false,dtype:'VARCHAR[]',unique:2},{name:'time',numeric:false,dtype:'TIMESTAMP',unique:2},{name:'category',numeric:false,dtype:'VARCHAR',unique:2},{name:'code',numeric:true,dtype:'INTEGER',unique:2}];
 assert.equal(compatibleAnalysisGroup('welch_anova','array',columns),'category');
 assert.equal(compatibleAnalysisGroup('ks_2samp','time',columns),'category');
 assert.equal(compatibleAnalysisGroup('ks_2samp','code',columns),'code');
 assert.equal(compatibleAnalysisGroup('ks_2samp','time',columns.slice(0,2)),'');
 assert.equal(compatibleAnalysisGroup('ks_2samp','time',[columns[1],columns[3]]),'code');
 assert.equal(compatibleAnalysisGroup('anova','array',columns),'array');
});

test('KS defaults avoid exact multi-level groups without treating approximate counts as proof',()=>{
 const columns=[{name:'eight',numeric:false,dtype:'VARCHAR',unique:8},{name:'two',numeric:false,dtype:'VARCHAR',unique:2}];
 assert.equal(compatibleAnalysisGroup('ks_2samp','eight',columns),'two');
 assert.equal(compatibleAnalysisGroup('welch_anova','eight',columns),'eight');
 assert.equal(compatibleAnalysisGroup('ks_2samp','eight',[columns[0]]),'');
 assert.equal(compatibleAnalysisGroup('ks_2samp','eight',[{...columns[0],unique_approximate:true}]),'eight');
});

test('additional algorithms use generated feature limits and reserve their active roles',()=>{
 const specs=generatedAnalysisCatalog.additional_methods;
 for(const [method,spec] of Object.entries(specs))assert.equal(analysisFeatureLimit(method,{},350),method==='mutual_information'?350:spec.maximum_features,method);
 assert.deepEqual([...analysisRoleColumns({method:'decision_tree_classification',target:'group',features:['measure']})],['group']);
 assert.deepEqual([...analysisRoleColumns({method:'polynomial_regression',target:'response',features:['measure']})],['response']);
 assert.deepEqual([...analysisRoleColumns({method:'bartlett',group:'group',features:['measure']})],['group']);
 assert.deepEqual([...analysisRoleColumns({method:'mixed_effects',target:'response',group:'group',features:['measure']})].sort(),['group','response']);
 assert.deepEqual([...analysisRoleColumns({method:'arima',order_column:'when',features:['measure']})],['when']);
 assert.deepEqual([...analysisRoleColumns({method:'linear_programming',target:'response',group:'group',features:['measure']})].sort(),['group','response']);
 assert.deepEqual([...analysisRoleColumns({method:'mutual_information',target:'',group:'',order_column:'',features:['measure']})],[]);
});

test('all additional control schemas expose valid defaults and usable input constraints',()=>{
 const specs=generatedAnalysisCatalog.additional_methods;
 assert.equal(Object.keys(specs).length,46);
 for(const [method,spec] of Object.entries(specs))for(const [name,control] of Object.entries(spec.controls)){
  assert.ok(['integer','number','choice','boolean'].includes(control.type),`${method}.${name} type`);
  if(control.type==='choice')assert.ok(control.choices?.includes(control.default),`${method}.${name} default choice`);
  else if(control.type==='boolean')assert.equal(typeof control.default,'boolean',`${method}.${name} boolean default`);
  else {assert.equal(typeof control.default,'number',`${method}.${name} numeric default`);assert.ok(control.default>=control.minimum&&control.default<=control.maximum,`${method}.${name} default bounds`);}
 }
 assert.ok(specs.arima.controls.horizon);
 assert.ok(specs.linear_programming.controls.direction);
 assert.ok(specs.fast_ica.controls.tolerance);
});

test('fundamental categorical roles preserve scalar labels with a single cap; sign keeps independent numeric columns',()=>{
 const columns=[{name:'label',numeric:false,dtype:'VARCHAR'},{name:'when',numeric:false,dtype:'TIMESTAMP'},{name:'nested',numeric:false,dtype:'VARCHAR[]'},{name:'x',numeric:true,dtype:'DOUBLE'},{name:'y',numeric:true,dtype:'INTEGER'}];
 for(const method of ['binomial_test','chi_square_gof']){
  assert.equal(analysisFeatureLimit(method,{},columns.length),1);
  assert.deepEqual(compatibleAnalysisFeatures(method,['nested','when','label','x'],columns,{}),['label']);
 }
 assert.deepEqual(compatibleAnalysisFeatures('sign_test',['label','x','y'],columns,{}),['x','y']);
});

test('descriptive defaults include every source type in source order, without the model cap',()=>{
 const columns=[{name:'label',numeric:false,dtype:'VARCHAR'},{name:'value',numeric:true,dtype:'DOUBLE'},{name:'date',numeric:false,dtype:'DATE'},...Array.from({length:100},(_,index)=>({name:`extra${index}`,numeric:false,dtype:'VARCHAR'}))];
 assert.deepEqual(descriptiveInitialFeatures(columns,{}),columns.map(column=>column.name));
 assert.deepEqual(descriptiveInitialFeatures(columns,{descriptive:{maximum:null}}),columns.map(column=>column.name));
 assert.deepEqual(descriptiveInitialFeatures(columns,{descriptive:{maximum:2}}),['label','value']);
 assert.deepEqual(descriptiveInitialFeatures(columns.filter(column=>!column.numeric),{}),columns.filter(column=>!column.numeric).map(column=>column.name));
 assert.deepEqual(descriptiveInitialFeatures([],{}),[]);
});
test('descriptive revisits preserve manual selections including clear-all, while discarding missing columns',()=>{
 const columns=[{name:'label',numeric:false},{name:'value',numeric:true}];
 assert.deepEqual(descriptiveInitialFeatures(columns,{},['value','label']),['value','label']);
 assert.deepEqual(descriptiveInitialFeatures(columns,{},[]),[]);
 assert.deepEqual(descriptiveInitialFeatures(columns,{},['removed','label']),['label']);
});

test('mutual information manual selections retain numeric predictors beyond 30 and exclude the target',()=>{
 const columns=Array.from({length:45},(_,index)=>({name:`x${index}`,numeric:true})).concat([{name:'label',numeric:false}]);
 const names=columns.map(column=>column.name);
 const config={method:'mutual_information',target:'x0',features:[]};
 assert.deepEqual(compatibleAnalysisFeatures('mutual_information',names,columns,{},analysisRoleColumns(config)),names.slice(1,45));
});
