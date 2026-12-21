import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
import {generatedAnalysisCatalog} from './catalogTestSupport.mjs';

const root=new URL('../../src/features/analytics/interpretation/',import.meta.url);
const read=async name=>readFile(new URL(name,root),'utf8');
const moduleUrl=source=>'data:text/javascript;base64,'+Buffer.from(source).toString('base64');
const compile=source=>ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const presentationUrl=moduleUrl(compile(await read('../analysisPresentation.ts')));
const {analysisColumnMessage,pValueText,pValueCellText,pValueMetricText}=await import(presentationUrl);
const statsUrl=moduleUrl(compile((await read('statistics.ts')).replace("'../analysisPresentation'",`'${presentationUrl}'`)));
const {interpretStatistics}=await import(statsUrl);
const modelsUrl=moduleUrl(compile(await read('models.ts')));
let diagnostic=await readFile(new URL('../../src/features/analytics/diagnosticPresentation.ts',import.meta.url),'utf8');
diagnostic=diagnostic.replace("'../../types'", "'data:text/javascript,export%20const%20unused=0'");
const diagnosticUrl=moduleUrl(compile(diagnostic));
const i18nUrl=moduleUrl(`export const t=k=>k; export const tx=(k,v)=>[k+' '+v.join(' ')];`);
let source=await read('index.ts');
source=source.replace("'../../../i18n'",`'${i18nUrl}'`).replace("'../diagnosticPresentation'",`'${diagnosticUrl}'`).replace("'./models'",`'${modelsUrl}'`).replace("'./statistics'",`'${statsUrl}'`);
const {interpretAnalysisResult}=await import(moduleUrl(compile(source)));
const base=(method,patch={})=>({method,parameters:{},source_rows:30,used_rows:30,dropped_rows:0,tables:[],metrics:[],plot:null,notes:[],...patch});

test('both sets of interval fields resolve to the shared bound labels',()=>{
 assert.deepEqual(['ci_low','ci_lower','ci_high','ci_upper'].map(analysisColumnMessage),[
  'Confidence interval lower bound','Confidence interval lower bound',
  'Confidence interval upper bound','Confidence interval upper bound',
 ]);
 assert.equal(analysisColumnMessage('user column'),'user column');
});

test('tests with a shared finding retain method-specific caveats',()=>{
 const cases=[
  [['normality','dagostino_normality'],'interpretationFindingNonNormalDistribution'],
  [['ttest','anova','welch_anova'],'interpretationFindingGroupMeanDifference'],
  [['chi_square','fisher_exact'],'interpretationFindingCategoricalAssociation'],
  [['levene','bartlett'],'interpretationFindingGroupVarianceDifference'],
  [['mannwhitney','kruskal'],'interpretationFindingGroupRankOrDistributionDifference'],
 ];
 for(const [methods,finding] of cases)for(const method of methods){
  const lines=interpretAnalysisResult(base(method,{metrics:[{label:'p-value',value:.01}]}));
  assert.ok(lines[0].includes(finding),method);
  assert.equal(lines.at(-1),'interpretationNull_'+method);
 }
});

test('descriptive summary skips empty or malformed leading columns and stops once both highest-priority measurements are known',()=>{
 const recorded=[
  {column:'empty',count:0,mean:null,'50%':null,min:null,max:null,unique:0},
  {column:'invalid-count',count:null,unique:0},
  null,
  {column:'invalid-status',count:10,unique:2,status:'unavailable'},
  {column:'first-valid',count:10,mean:3,'50%':2,min:0,max:8},
  {column:'second-valid',count:8,mean:4,'50%':3,min:1,max:9},
  {get column(){throw new Error('summary scanned beyond two usable rows');}},
 ];
 const result=base('descriptive',{tables:[{title:'summary',columns:[],rows:recorded}]});
 const lines=interpretStatistics(result,key=>key,(key,values)=>key+' '+values.join(' '));
 assert.equal(lines.length,3);
 assert.equal(lines.at(-1),'interpretationCoverage 2 7');
 assert.match(lines[0],/first-valid/);
 assert.match(lines[1],/second-valid/);
 assert.doesNotMatch(lines.join(' '),/invalid-status|invalid-count/);
 assert.equal(result.tables[0].rows,recorded);
 assert.equal(recorded.length,7);
});

test('descriptive reading prioritizes the requested quantitative measurements, leaving the source table untouched',()=>{
 const rows = [
  {column:'날짜',count:1440,dtype:'DATE',unique:30},
  {column:'월',count:1440,dtype:'VARCHAR',unique:6},
  {column:'fixed',count:1440,mean:1,'50%':1,min:1,max:1},
  ...['매출','이익','수량'].map(column => ({column,count:1400,mean:54,'50%':50,min:2,max:110})),
 ];
 const table={title:'summary',columns:[],rows};
 const config={features:['월','날짜','수량','이익','매출','fixed']};
 const result=base('descriptive',{parameters:config,tables:[table],approximate_quantiles:true,approximate_unique:true});
 const lines=interpretAnalysisResult(result);
 assert.match(lines.at(-1),/interpretationCoverage 2 6.*interpretationApproximateQuantiles/);
 assert.doesNotMatch(lines.at(-1),/interpretationApproximateUnique/);
 assert.match(lines[0],/interpretationDescriptiveNumeric 수량 1400 54 50 2 110/);
 assert.match(lines[1],/interpretationDescriptiveNumeric 이익/);
 assert.deepEqual(table.rows.map(row=>row.column), ['날짜','월','fixed','매출','이익','수량']);
 // Shared summaries can omit request parameters. Break ties in recorded order.
 delete result.parameters;
 assert.match(interpretAnalysisResult(result)[0],/interpretationDescriptiveNumeric 매출/);
});

test('descriptive categorical readings and their approximation warnings survive without usable measures',()=>{
 const rows = [
  {column:'unusable',count:0,unique:0},
  {column:'broken',count:12,mean:5,'50%':20,min:3,max:8},
  {column:'region',count:100,unique:4}, {column:'channel',count:92,unique:3},
 ];
 const result=base('descriptive',{tables:[{title:'summary',columns:[],rows}],approximate_unique:true,approximate_quantiles:true});
 const lines=interpretAnalysisResult(result);
 assert.match(lines.at(-1),/interpretationCoverage 2 4.*interpretationApproximateUnique/);
 assert.doesNotMatch(lines.join(' '),/interpretationApproximateQuantiles|broken|unusable/);
 assert.match(lines[0],/interpretationDescriptiveCount region 100 4/);
 assert.match(lines[1],/interpretationDescriptiveCount channel 92 3/);
});

test('all catalog methods have an integration interpretation path, including no-evidence output',()=>{
 const methods=generatedAnalysisCatalog.categories.flatMap(category=>category.methods);
 assert.equal(methods.length,102);
 const seenCategories=new Set();
 for(const category of generatedAnalysisCatalog.categories){
  const explanations=category.methods.map(method=>interpretAnalysisResult(base(method)));
  assert.ok(explanations.every(lines=>Array.isArray(lines)),category.id);
  assert.ok(explanations.some(lines=>lines.length>0),category.id);
  seenCategories.add(category.id);
 }
 assert.equal(seenCategories.size,generatedAnalysisCatalog.categories.length);
});

test('statistical inference interprets only finite usable p-values and qualifies the null conclusion',()=>{
 const result=base('ttest',{metrics:[{label:'p-value',value:0.01}]});
 const output=interpretAnalysisResult(result).join(' ');
 assert.match(output,/interpretationStatFound/);
 assert.match(output,/interpretationNull_ttest/);
 assert.match(interpretAnalysisResult(base('ttest',{metrics:[{label:'p-value',value:0.8}]})).join(' '),/interpretationStatNotFound/);
 for(const value of [null,NaN,Infinity,-0.1,1.01])assert.doesNotMatch(interpretAnalysisResult(base('ttest',{metrics:[{label:'p-value',value}]})).join(' '),/interpretationStatFound/);
});

test('p-value formatting retains threshold precision and preserves the recorded numeric value and status',()=>{
 assert.equal(pValueText(0.0009999),'p < 0.001');
 assert.equal(pValueText(0.001),'p = 0.001');
 assert.equal(pValueText(0.001002),'p = 0.001002');
 assert.equal(pValueText(0.04999),'p = 0.04999');
 assert.equal(pValueText(0.05001),'p = 0.05001');
 assert.equal(pValueText(0),'p = 0');
 assert.equal(pValueText(null),undefined);
 assert.equal(pValueMetricText({label:'p-value',value:0,status:'underflow'},key=>key),'Below numerical precision');
 const row={p_value:0,p_status:'underflow',p_value_holm:0.002};
 assert.equal(pValueCellText('welch_anova','p_value_holm',row.p_value_holm,row,key=>key),'p = 0.002');
 assert.equal(row.p_value_holm,0.002);
 assert.equal(pValueCellText('correlation','p_value',0.00001,{},key=>key),undefined);
 assert.equal(pValueMetricText({label:'Fitted CDF KS distance (no p-value)',value:0.001},key=>key),undefined);
});

test('Holm family summary, child interpretation, and failed-column status stay distinct',()=>{
 const child=base('ttest',{multiple_testing:{method:'Holm',family_size:2,available_p_values:2,status:'available'},metrics:[{label:'p-value (Holm)',value:0.02}]});
 const result=base('ttest',{multiple_testing:{method:'holm',family_size:2,available_p_values:2,status:'available'},column_results:[
  {column:'x',status:'succeeded',result:child},{column:'y',status:'failed',error:'unavailable'}
 ]});
 const lines=interpretAnalysisResult(result).join(' ');
 assert.match(lines,/produced results/);
 assert.match(lines,/Each column was analyzed separately/);
 assert.match(interpretAnalysisResult(child).join(' '),/interpretationStatHolmFound/);
});

test('model interpretation requires usable metric status and honors evidence scope',()=>{
 const valid=base('ridge',{evaluation:{evaluation_kind:'holdout'},metrics:[{label:'RMSE',value:2,status:'available'},{label:'R²',value:0.6}]});
 assert.match(interpretAnalysisResult(valid).join(' '),/held-out observations/);
 const invalid=base('ridge',{metrics:[{label:'RMSE',value:0,status:'overflow'},{label:'R²',value:Infinity}]});
 const output=interpretAnalysisResult(invalid).join(' ');
 assert.match(output,/no usable prediction-error metric/);
 assert.match(output,/do not establish prediction accuracy/);
});

test('diagnostic artifacts are interpreted separately from primary metrics',()=>{
 const result=base('ridge',{diagnostic_key:'residual_qq',metrics:[{label:'RMSE',value:999},{label:'Mean residual',value:0.2}]});
 const output=interpretAnalysisResult(result).join(' ');
 assert.match(output,/Mean residual/);
 assert.doesNotMatch(output,/RMSE|prediction error/);
});

test('empty saved artifacts have an explicit limitation and usable descriptive evidence is summarized',()=>{
 assert.match(interpretAnalysisResult(base('ridge')).join(' '),/no measurements to interpret/);
 const described=base('descriptive',{tables:[{title:'summary',columns:[],rows:[{column:'x',count:10,mean:3,'50%':2,min:0,max:8}]}]});
 assert.match(interpretAnalysisResult(described).join(' '),/interpretationDescriptiveNumeric/);
});

test('public dashboard projection works when request parameters are omitted',()=>{
 const result=base('ridge',{metrics:[{label:'RMSE',value:1.25}]});
 delete result.parameters;
 const output=interpretAnalysisResult(result).join(' ');
 assert.match(output,/RMSE/);
 assert.doesNotMatch(output,/undefined|null/);
});

test('named group comparisons give a direct answer using the recorded feature, group and family-wise p-value',()=>{
 for(const method of ['anova','welch_anova','ttest']) {
   const scoped=base(method,{parameters:{features:['sales'],group:'region'},metrics:[{label:'p-value',value:0.009}]});
   assert.match(interpretAnalysisResult(scoped)[0],/interpretationGroupMeanDifference sales region interpretationGroupP p = 0\.009/);
   assert.match(interpretAnalysisResult({...scoped, metrics:[{label:'p-value',value:0.04999999}]})[0],/0\.04999999/);
   const corrected={...scoped,multiple_testing:{method:'Holm',family_size:10},metrics:[...scoped.metrics,{label:'p-value (Holm)',value:0.081}]};
   assert.match(interpretAnalysisResult(corrected)[0],/interpretationGroupMeanInconclusive sales region interpretationGroupHolmP p = 0\.081 10/);
   assert.doesNotMatch(interpretAnalysisResult({...corrected,metrics:scoped.metrics})[0],/interpretationGroupMeanDifference/);
 }
 const two=base('welch_anova',{welch_test:{feature:'income',group_column:'arm',p_value:0.03,test_status:'computed',group_count:2},metrics:[{label:'p-value',value:0.03}]});
 assert.match(interpretAnalysisResult(two).join(' '),/interpretationTwoGroup_welch_anova/);
 assert.match(interpretAnalysisResult({...two,welch_test:{...two.welch_test,group_count:3}}).join(' '),/interpretationNull_welch_anova/);
 const invalid=interpretAnalysisResult({...two,welch_test:{...two.welch_test,test_status:'unavailable_zero_variance'}});
 assert.match(invalid[0],/Zero within-group variance/);
 assert.doesNotMatch(invalid[0],/interpretationGroupMeanDifference/);
});

test('selected Q-Q artifacts explain the recorded cohort and how to read the diagonal and tails',()=>{
 const child=base('qq',{plot:{kind:'qq'},distribution_diagnostic:{feature:'measurement',selected_rows:7,displayed_points:7,constant_or_singleton:false,display_mode:'all_ranks'}});
 const result=base('qq',{column_results:[{column:'measurement',status:'succeeded',result:child}]});
 assert.match(interpretAnalysisResult(result.column_results[0].result).join(' '),/interpretationQQ 7 measurement.*interpretationQQReading/);
 const constant={...child,distribution_diagnostic:{...child.distribution_diagnostic,constant_or_singleton:true}};
 const output=interpretAnalysisResult(constant).join(' ');
 assert.match(output,/interpretationDistributionConstant/);
 assert.doesNotMatch(output,/interpretationQQReading/);
 const thinned={...child,distribution_diagnostic:{...child.distribution_diagnostic,displayed_points:4}};
 assert.match(interpretAnalysisResult(thinned).join(' '),/interpretationDistributionDisplay 4 7/);
 assert.doesNotMatch(interpretAnalysisResult({...child,distribution_diagnostic:{feature:'measurement'}}).join(' '),/interpretationQQReading/);
});

test('VIF reading distinguishes exact dependence and constants from finite factors',()=>{
 const result=base('vif',{tables:[{columns:['predictor','vif','vif_status'],rows:[
  {predictor:'revenue',vif:null,vif_status:'unbounded'},
  {predictor:'fixed',vif:null,vif_status:'constant'},
  {predictor:'price',vif:2.4,vif_status:'finite'},
 ]}]});
 const lines=interpretAnalysisResult(result);
 assert.equal(lines.length,3);
 assert.match(lines[0],/linearly dependent.*1/);
 assert.match(lines[1],/constant.*1/);
 assert.match(lines[2],/finite.*price 2.4/);
});
