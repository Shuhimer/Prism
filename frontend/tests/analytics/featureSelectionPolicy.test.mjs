import test from 'node:test';import assert from 'node:assert/strict';import {readFile} from 'node:fs/promises';import ts from 'typescript';
const source=await readFile(new URL('../../src/features/analytics/featureSelectionPolicy.ts',import.meta.url),'utf8');
const {analysisFeatureLimit,compatibleAnalysisFeatures,analysisRoleColumns,orderColumnCompatible,categoryColumnCompatible,numericRoleOptions,compatibleAnalysisGroup}=await import('data:text/javascript;base64,'+Buffer.from(ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64'));
test('cold catalog honors single, paired, joint and all-column caps',()=>{
 for(const [method,expected] of Object.entries({paired_t:2,wilcoxon:2,kendall:2,cusum:1,pettitt:1,autoregression:1,seasonal_decompose:1,kaplan_meier:0,ruptures:10,gaussian_mixture:10,hdbscan:20,agglomerative_clustering:20,descriptive:350,normality:30}))assert.equal(analysisFeatureLimit(method,{},350),expected,method);
 assert.equal(analysisFeatureLimit('normality',{normality:{maximum:12}},350),12);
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
 assert.equal(compatibleAnalysisGroup('anova','array',columns),'array');
});

test('KS defaults avoid exact multi-level groups without treating approximate counts as proof',()=>{
 const columns=[{name:'eight',numeric:false,dtype:'VARCHAR',unique:8},{name:'two',numeric:false,dtype:'VARCHAR',unique:2}];
 assert.equal(compatibleAnalysisGroup('ks_2samp','eight',columns),'two');
 assert.equal(compatibleAnalysisGroup('welch_anova','eight',columns),'eight');
 assert.equal(compatibleAnalysisGroup('ks_2samp','eight',[columns[0]]),'');
 assert.equal(compatibleAnalysisGroup('ks_2samp','eight',[{...columns[0],unique_approximate:true}]),'eight');
});
