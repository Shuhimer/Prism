import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const compile=source=>ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022,jsx:ts.JsxEmit.ReactJSX}}).outputText;
const url=source=>'data:text/javascript;base64,'+Buffer.from(source).toString('base64');
const helperURL=url(compile(await readFile(new URL('../../src/features/analytics/ksPresentation.ts',import.meta.url),'utf8')));
const {ksTablePresentation,ksCellText,ksMetricText}=await import(helperURL);
const t=value=>value;
const numericURL=url(compile(await readFile(new URL('../../src/features/tables/numericCell.ts',import.meta.url),'utf8')));
const viewURL=url(compile((await readFile(new URL('../../src/features/tables/tableView.ts',import.meta.url),'utf8')).replace("'./numericCell'",JSON.stringify(numericURL))));
const {applyTableView}=await import(viewURL);
test('KS combined presentation explains zero calibration while preserving raw numeric sort/filter',()=>{
 const table={title:'Per-column results',columns:['column','p-value','p-value (Holm)','p_status','requested_p_method','actual_p_method','group_counts'],rows:[{column:'under','p-value':0,'p-value (Holm)':0,p_status:'underflow',requested_p_method:'exact',actual_p_method:'exact',group_counts:'first: 50/50/50'},{column:'approx','p-value':0,'p-value (Holm)':0,p_status:'zero_approximation',requested_p_method:'asymp',actual_p_method:'asymp'},{column:'finite','p-value':.2,'p-value (Holm)':.4,p_status:'finite',requested_p_method:'auto',actual_p_method:'exact'}]};
 const shown=ksTablePresentation(table,t);assert.equal(shown.rows[0]['P-value status'],'Numerical underflow');assert.equal(shown.rows[1]['Applied calculation'],'Asymptotic calculation');assert.equal(shown.rows[0]['p-value'],0);assert.equal(table.rows[0].p_status,'underflow');
 assert.match(ksCellText('p-value',0,shown.rows[0],t),/underflow/);assert.match(ksCellText('p-value (Holm)',0,shown.rows[1],t),/Asymptotic zero/);
 const filtered=applyTableView(shown.rows,{sort:{column:'p-value',direction:'asc'},table_filters:[{column:'p-value',operator:'lt',value:'.1'}]});assert.deepEqual(filtered.map(row=>row.column),['under','approx']);
 assert.equal(ksCellText('user_label','underflow',shown.rows[0],t),undefined);const user={title:'Dataset',columns:['user_label'],rows:[{user_label:'asymp'}]};assert.equal(ksTablePresentation(user,t),user);
 assert.equal(ksMetricText({method:'ks_2samp',ks_test:{p_status:'underflow'}},{label:'p-value',value:0},t),'Below numerical precision');
 assert.equal(ksMetricText({method:'ks_2samp',ks_test:{p_status:'zero_approximation'}},{label:'p-value',value:0},t),'Asymptotic approximation zero');
});
const {createElement}=await import('react');const {renderToStaticMarkup}=await import('react-dom/server');
const stubs=url('export const t=value=>value;export const number=value=>String(value);export const Table=()=>null;export const ScopeReceipt=()=>null;');
let component=compile(await readFile(new URL('../../src/features/analytics/KsReceipt.tsx',import.meta.url),'utf8'));
component=component.replace(/(['"])\.\.\/\.\.\/(i18n|api|components)\1/g,JSON.stringify(stubs)).replace(/(['"])\.\/ksPresentation\1/g,JSON.stringify(helperURL)).replace(/(['"])\.\/ScopeReceipt\1/g,JSON.stringify(stubs)).replace(/(['"])react\/jsx-runtime\1/g,JSON.stringify(new URL('../../node_modules/react/jsx-runtime.js',import.meta.url).href));
const {KsReceipt,KsGroupOrder}=await import(url(component));
test('lean KS snapshots retain ordered group identity, actual calibration and no-gap meaning',()=>{
 const receipt={alternative:'greater',requested_p_method:'asymp',actual_p_method:'exact',fallback_reason:'nonfinite_asymptotic',statistic:0,p_value:1,p_status:'finite',ties_present:true,group_counts:[{label:'<first>',source_rows:2,eligible_rows:1,selected_rows:1},{label:'second',source_rows:1,eligible_rows:1,selected_rows:1}]};
 const html=renderToStaticMarkup(createElement(KsReceipt,{result:{method:'ks_2samp',ks_test:receipt}}));assert.match(html,/&lt;first&gt;/);assert.match(html,/F\(first\) &gt; F\(second\)/);assert.match(html,/Asymptotic calculation/);assert.match(html,/Exact calculation/);assert.match(html,/No observed ECDF gap/);assert.match(html,/replaced an unavailable asymptotic/);assert.match(html,/2 \/ 1 \/ 1/);
 const before=renderToStaticMarkup(createElement(KsGroupOrder,{checks:[{column:'measure',group_counts:receipt.group_counts}]}));assert.match(before,/First group \(CDF\)/);assert.match(before,/&lt;first&gt;/);
});

test('compact KS keeps ordered selected Ns inline and context behind native disclosure',()=>{
 const receipt={requested_p_method:'auto',actual_p_method:'exact',p_status:'finite',group_counts:[{label:'before',selected_rows:5000,source_rows:10000},{label:'after',selected_rows:5000,source_rows:10000}]};
 const html=renderToStaticMarkup(createElement(KsReceipt,{result:{method:'ks_2samp',ks_test:receipt},compact:true}));
 assert.match(html,/before.*n=5000.*after.*n=5000/);assert.match(html,/<details class="compact-receipt-details"><summary>/);assert.doesNotMatch(html,/<details[^>]* open/);
 const warning=renderToStaticMarkup(createElement(KsReceipt,{result:{method:'ks_2samp',ks_test:{...receipt,p_status:'underflow',requested_p_method:'asymp',fallback_reason:'nonfinite'}},compact:true}));
 assert.match(warning,/<strong>Numerical underflow<\/strong>/);assert.match(warning,/<strong>Requested calculation/);
});
