import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/analytics/mixturePresentation.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {hasModelRangeStatus,mixtureProjection}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
test('lean mixture plots retain one-feature projection and never invent omitted row counts',()=>{
 const result={method:'gaussian_mixture',plot:{fitted_rows:10000,displayed_rows:2000,projection_features:['x'],coordinate_space:'standardized selected complete rows'}};
 assert.deepEqual(mixtureProjection(result),{fitted:10000,displayed:2000,features:['x'],space:'standardized selected complete rows',converged:undefined});
 assert.equal(mixtureProjection({method:'gaussian_mixture'}).fitted,null);assert.equal(mixtureProjection({method:'gaussian_mixture'}).displayed,null);
 assert.equal(hasModelRangeStatus([[['finite','overflow']]]),true);assert.equal(hasModelRangeStatus([['finite','underflow']]),true);assert.equal(hasModelRangeStatus([['finite']]),false);
});

const {createElement}=await import('react');const {renderToStaticMarkup}=await import('react-dom/server');
const url=source=>'data:text/javascript;base64,'+Buffer.from(source).toString('base64');
const stubs=url('export const t=value=>value;export const number=value=>String(value);export const ScopeReceipt=()=>null;');
let component=ts.transpileModule(await readFile(new URL('../../src/features/analytics/MixtureReceipt.tsx',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022,jsx:ts.JsxEmit.ReactJSX}}).outputText;
component=component.replace(/(['"])\.\.\/\.\.\/(i18n|api)\1/g,JSON.stringify(stubs)).replace(/(['"])\.\/ScopeReceipt\1/g,JSON.stringify(stubs)).replace(/(['"])\.\/mixturePresentation\1/g,JSON.stringify(url(js))).replace(/(['"])react\/jsx-runtime\1/g,JSON.stringify(new URL('../../node_modules/react/jsx-runtime.js',import.meta.url).href));
const {MixtureReceipt}=await import(url(component));
test('compact public mixture uses scalar diagnostics without model/scaler payload',()=>{
 const result={method:'gaussian_mixture',automatic_selection:{eligible_rows:15000},mixture_model:{converged:false,fitted_rows:10000,displayed_rows:2000,projection_features:['visible_x'],constant_features:['visible_x'],original_unit_range_warning:true}};
 const html=renderToStaticMarkup(createElement(MixtureReceipt,{result,compact:true}));
 assert.match(html,/Fitted \/ eligible rows.*10000.*15000.*Displayed points.*2000/);assert.match(html,/<strong>Not converged/);assert.match(html,/original-unit summaries exceed numeric range/);assert.match(html,/Constant features/);assert.match(html,/<details class="compact-receipt-details"><summary>/);assert.doesNotMatch(html,/<details[^>]* open/);
});

test('public fitted-mean precision qualification is visible without full model parameters',()=>{const html=renderToStaticMarkup(createElement(MixtureReceipt,{result:{method:'gaussian_mixture',mixture_model:{fitted_rows:3,displayed_rows:3,raw_mean_precision_limited_count:1}},compact:true}));assert.match(html,/fitted original-unit means are unavailable at the recorded numeric precision/);});
