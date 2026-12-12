import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/analytics/fisherPresentation.ts',import.meta.url),'utf8');
const analysisSource=await readFile(new URL('../../src/features/analytics/analysisPresentation.ts',import.meta.url),'utf8');
const analysisJS=ts.transpileModule(analysisSource,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const analysisURL='data:text/javascript;base64,'+Buffer.from(analysisJS).toString('base64');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText.replace(/(['"])\.\/analysisPresentation\1/g,JSON.stringify(analysisURL));
const {confidenceOptions,inferenceValue,fisherMetricText}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
const t=value=>value,format=value=>String(value);
test('valid custom confidence is visible and retains its exact restored value',()=>{
 for(const value of [.8,.975]){
  const options=confidenceOptions(value);assert.deepEqual(options.find(option=>option.value===String(value)),{value:String(value),label:value===.8?'80%':'97.5%'});
  for(const preset of ['0.9','0.95','0.99'])assert.ok(options.some(option=>option.value===preset));
 }
 assert.equal(confidenceOptions(undefined).find(option=>option.value==='0.95').label,'95%');
});
test('partial inference distinguishes numerical underflow, zero, unboundedness and incomplete components',()=>{
 assert.equal(inferenceValue(0,'zero',format,t),'0');assert.equal(inferenceValue(0,'underflow',format,t),'Below numerical precision');
 assert.equal(inferenceValue(null,'infinite',format,t),'∞');assert.equal(inferenceValue(null,'unbounded',format,t),'∞');
 for(const status of ['unavailable_budget','unavailable_timeout','unavailable_error','unavailable_selected_levels'])assert.doesNotMatch(inferenceValue(null,status,format,t),/^0$|^—$/);
 const result={method:'fisher_exact',tables:[{title:'Metrics',rows:[{p_value:0,p_status:'underflow',conditional_odds_ratio:null,odds_ratio_status:'unavailable_budget'}]}]};
 assert.equal(fisherMetricText(result,{label:'p-value (exact two-sided)',value:0},format,t),'Below numerical precision');
 assert.equal(fisherMetricText({method:'fisher_exact'},{label:'p-value',value:.0001},format,t),'p < 0.001');
 assert.equal(fisherMetricText(result,{label:'Conditional odds ratio',value:null},format,t),'Not computed · component budget');
 assert.equal(fisherMetricText({method:'chi_square'},{label:'p-value',value:0},format,t),null);
});

const {createElement}=await import('react');
const {renderToStaticMarkup}=await import('react-dom/server');
const stubURL='data:text/javascript;base64,'+Buffer.from('export const t=value=>value;export const number=value=>String(value);').toString('base64');
const helperURL='data:text/javascript;base64,'+Buffer.from(js).toString('base64');
const component=await readFile(new URL('../../src/features/analytics/FisherInference.tsx',import.meta.url),'utf8');
let compiled=ts.transpileModule(component,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022,jsx:ts.JsxEmit.ReactJSX}}).outputText;
compiled=compiled.replace(/(['"])\.\.\/\.\.\/i18n\1/g,JSON.stringify(stubURL)).replace(/(['"])\.\.\/\.\.\/api\1/g,JSON.stringify(stubURL)).replace(/(['"])\.\/fisherPresentation\1/g,JSON.stringify(helperURL)).replace(/(['"])react\/jsx-runtime\1/g,JSON.stringify(new URL('../../node_modules/react/jsx-runtime.js',import.meta.url).href));
const {FisherInference}=await import('data:text/javascript;base64,'+Buffer.from(compiled).toString('base64'));
test('lean public plot/table payloads preserve inference meaning without parameters or Metrics',()=>{
 const result={method:'fisher_exact',tables:[],inference:{confidence_level:.99,p_value:0,p_status:'underflow',conditional_odds_ratio:null,odds_ratio_status:'unavailable_budget',ci_lower:null,ci_lower_status:'unavailable_budget',ci_upper:null,ci_upper_status:'unavailable_budget'}};
 const html=renderToStaticMarkup(createElement(FisherInference,{result,compact:true,estimate:true}));
 assert.match(html,/99%/);assert.match(html,/Not computed · component budget/);assert.match(html,/Below numerical precision/);assert.doesNotMatch(html,/Selected \/ eligible rows|0 \/ 0/);
 const cohort={...result,inference:{...result.inference,selected_rows:100,eligible_rows:100000}};assert.match(renderToStaticMarkup(createElement(FisherInference,{result:cohort,compact:true})),/100.*100000/);
 for(const status of ['unavailable_timeout','unavailable_selected_levels']){
  const lean={...result,tables:[{title:'Observed counts',rows:[]}],inference:{...result.inference,p_status:status,odds_ratio_status:status,ci_lower_status:status,ci_upper_status:status}};
  const rendered=renderToStaticMarkup(createElement(FisherInference,{result:lean,compact:true,estimate:true}));assert.match(rendered,status==='unavailable_timeout'?/time limit/:/sampled level missing/);
 }
 const infinite={...result,inference:{...result.inference,p_status:'finite',p_value:.1,odds_ratio_status:'infinite',ci_lower:0,ci_lower_status:'zero',ci_upper_status:'unbounded'}};
 const rendered=renderToStaticMarkup(createElement(FisherInference,{result:infinite,compact:true,estimate:true}));assert.match(rendered,/∞/);assert.match(rendered,/\[0, ∞\]/);
});
