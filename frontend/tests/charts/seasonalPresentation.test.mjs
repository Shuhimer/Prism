import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const compile=source=>ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022,jsx:ts.JsxEmit.ReactJSX}}).outputText;
const url=source=>'data:text/javascript;base64,'+Buffer.from(source).toString('base64');
const {seasonalTablePresentation}=await import(url(compile(await readFile(new URL('../../src/features/analytics/seasonalPresentation.ts',import.meta.url),'utf8'))));
test('decomposition protocol labels preserve raw numeric/null components and arbitrary native order strings',()=>{
 const table={title:'Decomposition components',columns:['order','trend','trend_status','seasonal','units'],rows:[{order:'<native order>',trend:null,trend_status:'edge',seasonal:1.2,units:'dimensionless'}]};
 const shown=seasonalTablePresentation(table,key=>'t:'+key);assert.equal(shown.rows[0]['Order column'],'<native order>');assert.equal(shown.rows[0].Trend,null);assert.equal(shown.rows[0].Seasonal,1.2);assert.equal(shown.rows[0].Units,'t:Dimensionless ratio');assert.equal(table.rows[0].units,'dimensionless');
});
const {createElement}=await import('react');const {renderToStaticMarkup}=await import('react-dom/server');
const stubs=url('export const locale=()=>"en";export const t=value=>value;export const tx=(template,values)=>values.reduce((s,v,i)=>s.replace("{"+i+"}",v),template);export const number=value=>String(value);');
let component=compile(await readFile(new URL('../../src/features/analytics/SeriesReceipt.tsx',import.meta.url),'utf8'));
component=component.replace(/(['"])\.\.\/\.\.\/(i18n|api)\1/g,JSON.stringify(stubs)).replace(/(['"])react\/jsx-runtime\1/g,JSON.stringify(new URL('../../node_modules/react/jsx-runtime.js',import.meta.url).href));
const {DecompositionReceipt,SeriesPreflight,SeriesFacts,displayCadence}=await import(url(component));
test('lean public seasonal receipt preserves dimensionless selected units/latest cohort without parameters or hidden arrays',()=>{
 const cohort={source_rows:48,selected_rows:32,older_rows:16,scope_applied:'latest',cadence:'month',window_start:'2020-01',window_end:'2022-08',grid_applied:'calendar',time_zone:'UTC'};
 const result={method:'seasonal_decompose',decomposition:{model:'multiplicative',component_view:'residual',period:4,selected_rows:32,displayed_rows:32,scope:cohort,cycle_count:8}};
 const html=renderToStaticMarkup(createElement(DecompositionReceipt,{result}));assert.match(html,/Dimensionless ratio/);assert.match(html,/Residual component/);assert.match(html,/Latest contiguous window/);assert.match(html,/2020-01/);assert.match(html,/32.*48/);assert.doesNotMatch(html,/<details[^>]* open/);
 const before=renderToStaticMarkup(createElement(SeriesPreflight,{cohort}));assert.match(before,/data-series-preflight/);assert.match(before,/month/);assert.match(before,/latest|Latest/);
 const absent=renderToStaticMarkup(createElement(SeriesFacts,{cohort:{scope_applied:'full'}}));assert.doesNotMatch(absent,/Selected rows: 0/);
 const weak=renderToStaticMarkup(createElement(DecompositionReceipt,{result:{...result,decomposition:{...result.decomposition,cycle_count:2}}}));assert.match(weak,/<strong>Fewer than three cycles/);
});

test('fixed cadence is readable while native numeric and calendar labels are preserved',()=>{
 assert.equal(displayCadence('3600000000000 nanoseconds'),'1 hour');
 assert.equal(displayCadence('120000000000 nanoseconds'),'2 minutes');
 assert.equal(displayCadence('calendar month'),'calendar month');
 assert.equal(displayCadence('123 nanoseconds'),'123 nanoseconds');
});
