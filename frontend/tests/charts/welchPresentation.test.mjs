import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const compile=source=>ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022,jsx:ts.JsxEmit.ReactJSX}}).outputText;
const url=source=>'data:text/javascript;base64,'+Buffer.from(source).toString('base64');
const helperURL=url(compile(await readFile(new URL('../../src/features/analytics/welchPresentation.ts',import.meta.url),'utf8')));
const {welchTablePresentation,welchCellText,welchMetricText}=await import(helperURL),t=key=>key;
test('Welch unavailable and underflow presentation keeps raw null/numeric p and all requested rows',()=>{
 const table={title:'Per-column results',columns:['column','p-value','p-value (Holm)','test_status','p_status','group_counts'],rows:[{column:'ok','p-value':.07,'p-value (Holm)':.14,test_status:'computed',p_status:'finite'},{column:'constant','p-value':null,'p-value (Holm)':null,test_status:'unavailable_zero_variance',p_status:'unavailable_zero_variance'},{column:'small','p-value':null,test_status:'unavailable_group_size'}]};
 const shown=welchTablePresentation(table,t);assert.equal(shown.rows.length,3);assert.equal(shown.rows[1]['p-value'],null);assert.equal(shown.rows[1]['Test availability'],'Zero within-group variance');assert.equal(welchCellText('p-value',null,shown.rows[2],t),'Insufficient group observations');assert.equal(welchMetricText({method:'welch_anova',welch_test:{test_status:'unavailable_group_size'}},{label:'Welch F',value:null},t),'Unavailable');assert.match(welchCellText('p-value',0,{p_status:'underflow'},t),/underflow/);
});
const {createElement}=await import('react');const {renderToStaticMarkup}=await import('react-dom/server');
const stubs=url('export const t=value=>value;export const number=value=>String(value);export const Table=()=>null;');
let component=compile(await readFile(new URL('../../src/features/analytics/WelchReceipt.tsx',import.meta.url),'utf8'));
component=component.replace(/(['"])\.\.\/\.\.\/(i18n|api|components)\1/g,JSON.stringify(stubs)).replace(/(['"])\.\/welchPresentation\1/g,JSON.stringify(helperURL)).replace(/(['"])react\/jsx-runtime\1/g,JSON.stringify(new URL('../../node_modules/react/jsx-runtime.js',import.meta.url).href));
const {WelchReceipt,WelchPreflight}=await import(url(component));
test('lean public Welch selection preserves unavailable reason and all-unavailable Holm family without params/Metrics',()=>{
 const result={method:'welch_anova',tables:[],multiple_testing:{family_size:2,available_p_values:0,status:'no_available_p_values'},welch_test:{test_status:'unavailable_group_size',p_status:'unavailable_group_size',eligible_rows:4,groups:[{label:'empty',n:0},{label:'other',n:4}]}};
 const html=renderToStaticMarkup(createElement(WelchReceipt,{result}));assert.match(html,/Insufficient group observations/);assert.match(html,/No available p-values/);assert.match(html,/0\/2/);assert.match(html,/empty/);assert.match(html,/n=<!-- -->0|n=0/);assert.doesNotMatch(html,/<details[^>]* open/);
 const preflight=renderToStaticMarkup(createElement(WelchPreflight,{checks:[{column:'x',test_status:'computed'},{column:'y',test_status:'unavailable_group_size'}]}));assert.match(preflight,/1\/2|1<!-- -->\/<!-- -->2/);assert.match(preflight,/Group descriptives remain available/);
});
