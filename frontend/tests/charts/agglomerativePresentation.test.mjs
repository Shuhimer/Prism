import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const compile=source=>ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022,jsx:ts.JsxEmit.ReactJSX}}).outputText;
const url=source=>'data:text/javascript;base64,'+Buffer.from(source).toString('base64');
const {agglomerativeTablePresentation}=await import(url(compile(await readFile(new URL('../../src/features/analytics/agglomerativePresentation.ts',import.meta.url),'utf8'))));
test('hierarchy tables humanize protocol while preserving native features and numeric/null aggregate values',()=>{
 const table={title:'Cluster means',columns:['cluster','feature','mean','status','text'],rows:[{cluster:1,feature:'<private display feature>',mean:null,status:'overflow',text:'1.9e308'},{cluster:2,feature:'x',mean:2,status:'finite',text:'2'}]};
 const shown=agglomerativeTablePresentation(table,key=>'t:'+key);assert.equal(shown.rows[0].Feature,'<private display feature>');assert.equal(shown.rows[0].Mean,null);assert.equal(shown.rows[0]['Numeric status'],'t:Exceeds numeric range');assert.equal(shown.rows[1].Mean,2);assert.equal(table.rows[0].status,'overflow');
});
const {createElement}=await import('react');const {renderToStaticMarkup}=await import('react-dom/server');
const stubs=url('export const t=value=>value;export const number=value=>String(value);');
let component=compile(await readFile(new URL('../../src/features/analytics/AgglomerativeReceipt.tsx',import.meta.url),'utf8'));
component=component.replace(/(['"])\.\.\/\.\.\/(i18n|api)\1/g,JSON.stringify(stubs)).replace(/(['"])react\/jsx-runtime\1/g,JSON.stringify(new URL('../../node_modules/react/jsx-runtime.js',import.meta.url).href));
const {AgglomerativeReceipt,AgglomerativePreflight}=await import(url(component));
test('minimal public hierarchy receipt keeps cohort/seed/range status without params or hidden model arrays',()=>{
 const result={method:'agglomerative_clustering',agglomerative_model:{clusters:1,linkage:'ward',metric:'euclidean',fitted_rows:2000,displayed_rows:2000,eligible_rows:3000,seed:0,projection_features:['visible'],constant_features:[],constant_feature_count:1,merge_count:1999,displayed_merges:40,original_mean_range_status:'unrepresentable',features:['hidden feature name'],means:[['sensitive']]}};
 const html=renderToStaticMarkup(createElement(AgglomerativeReceipt,{result}));assert.match(html,/Sampled result/);assert.match(html,/2000.*3000/);assert.match(html,/Sampling seed.*0/);assert.match(html,/Constant features/);assert.match(html,/outside display range/);assert.doesNotMatch(html,/hidden feature name|sensitive/);assert.doesNotMatch(html,/<details[^>]* open/);
 const lean=renderToStaticMarkup(createElement(AgglomerativeReceipt,{result:{method:'agglomerative_clustering',plot:{fitted_rows:2,displayed_rows:2,projection_features:['x']},agglomerative_model:{}}}));assert.match(lean,/Fitted rows.*2/);
 const check=renderToStaticMarkup(createElement(AgglomerativePreflight,{value:{fitted_rows:2,feature_count:1,constant_features:['x']}}));assert.match(check,/data-agglomerative-preflight/);assert.match(check,/Standardized/);
});
