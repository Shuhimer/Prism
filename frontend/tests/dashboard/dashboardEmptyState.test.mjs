import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const data=source=>'data:text/javascript;base64,'+Buffer.from(source).toString('base64');
const jsx=data('export const jsx=(type,props)=>({type,props});export const jsxs=jsx;');
const i18n=data('export const t=value=>value;');
const source=(await readFile(new URL('../../src/features/dashboards/DashboardEmptyState.tsx',import.meta.url),'utf8')).replace("'../../i18n'",JSON.stringify(i18n)).replace("import './dashboardEmptyState.css';",'');
const compiled=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022,jsx:ts.JsxEmit.ReactJSX}}).outputText.replace('"react/jsx-runtime"',JSON.stringify(jsx));
const {DashboardEmptyState}=await import(data(compiled));
const children=node=>node&&typeof node==='object'?[node,...[node.props?.children].flat(Infinity).flatMap(children)]:[];
const base={placed:0,unplaced:0,editable:true,presenting:false,onCreateChart:()=>{},onShowObjects:()=>{}};

test('empty authoring canvas opens chart creation through the supplied callback',()=>{
 let created=0,opened=0;
 const tree=DashboardEmptyState({...base,onCreateChart:()=>created++,onShowObjects:()=>opened++});
 const button=children(tree).find(node=>node.type==='button');
 button.props.onClick();
 assert.equal(created,1);assert.equal(opened,0);
 assert.equal(tree.props['data-export-ignore'],'true');
});
test('unplaced objects use the existing object shelf rather than creating another chart',()=>{
 let created=0,opened=0;
 const tree=DashboardEmptyState({...base,unplaced:3,onCreateChart:()=>created++,onShowObjects:()=>opened++});
 const button=children(tree).find(node=>node.type==='button');
 assert.equal(button.props['aria-controls'],'dashboard-object-shelf');
 button.props.onClick();assert.equal(opened,1);assert.equal(created,0);
});
test('an open shelf already provides placement actions',()=>{
 assert.equal(DashboardEmptyState({...base,unplaced:2,shelfOpen:true}),null);
 assert.ok(DashboardEmptyState({...base,unplaced:0,shelfOpen:true}));
});
test('viewers get no mutation actions and populated or presentation canvases get no authoring prompt',()=>{
 for(const unplaced of [0,2])assert.equal(children(DashboardEmptyState({...base,unplaced,editable:false})).filter(node=>node.type==='button').length,0);
 assert.equal(DashboardEmptyState({...base,placed:1}),null);
 assert.equal(DashboardEmptyState({...base,presenting:true}),null);
});
