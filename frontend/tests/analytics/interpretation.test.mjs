import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from 'typescript';
import {generatedAnalysisCatalog} from './catalogTestSupport.mjs';

const root=new URL('../../src/features/analytics/interpretation/',import.meta.url);
const read=async name=>readFile(new URL(name,root),'utf8');
const moduleUrl=source=>'data:text/javascript;base64,'+Buffer.from(source).toString('base64');
const compile=source=>ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const statsUrl=moduleUrl(compile(await read('statistics.ts')));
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

test('descriptive summary skips empty or malformed leading columns and stops after two usable rows',()=>{
 const recorded=[
  {column:'empty',count:0,mean:null,'50%':null,min:null,max:null,unique:0},
  {column:'invalid-count',count:null,unique:0},
  null,
  {column:'invalid-status',count:10,unique:2,status:'unavailable'},
  {column:'first-valid',count:10,mean:3,'50%':2,min:0,max:8},
  {column:'second-valid',count:8,unique:3},
  {get column(){throw new Error('summary scanned beyond two usable rows');}},
 ];
 const result=base('descriptive',{tables:[{title:'summary',columns:[],rows:recorded}]});
 const lines=interpretStatistics(result,key=>key,(key,values)=>key+' '+values.join(' '));
 assert.equal(lines.length,3);
 assert.equal(lines[0],'interpretationCoverage 2 7');
 assert.match(lines[1],/first-valid/);
 assert.match(lines[2],/second-valid/);
 assert.doesNotMatch(lines.join(' '),/invalid-status|invalid-count/);
 assert.equal(result.tables[0].rows,recorded);
 assert.equal(recorded.length,7);
});

test('all catalog methods have an integration interpretation path, including no-evidence output',()=>{
 const methods=generatedAnalysisCatalog.categories.flatMap(category=>category.methods);
 assert.equal(methods.length,101);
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
