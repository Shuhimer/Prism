import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createRequire} from 'node:module';
import vm from 'node:vm';
import ts from '@typescript/typescript6';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
const require=createRequire(import.meta.url);
const source=await readFile(new URL('../../src/features/settings/SettingsNavigation.tsx',import.meta.url),'utf8');
const compiled=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.CommonJS,jsx:ts.JsxEmit.ReactJSX}}).outputText;
const context={exports:{},require:name=>name==='lucide-react'?new Proxy({},{get:()=>()=>null}):name==='../../i18n'?{t:value=>value}:name==='../../components'?{SelectField:({options})=>React.createElement('select',{},options.map(({value})=>React.createElement('option',{key:value,value},value)))}:require(name)};
vm.runInNewContext(compiled,context);
const render=(admin,cluster)=>renderToStaticMarkup(React.createElement(context.exports.SettingsNavigation,{tab:'profile',admin,cluster,onChange:()=>{}}));
test('cluster members discover basic operations in desktop and mobile settings without admin navigation',()=>{
 const html=render(false,true);
 assert.match(html,/<option value="operations">/);
 assert.match(html,/운영 상태/);
 for(const tab of ['accounts','connections','builds','environment','language','smtp','activity','audit','assets','retention'])assert.doesNotMatch(html,new RegExp(`<option value="${tab}">`));
});
test('administrators keep operations navigation in both deployment modes',()=>{
 for(const cluster of [false,true])assert.match(render(true,cluster),/<option value="operations">/);
 assert.doesNotMatch(render(false,false),/<option value="operations">/);
});
test('settings links fall back to the profile section when malformed or unauthorized',()=>{
 const section=context.exports.settingsSection;
 assert.equal(section('not-a-tab',false,true).key,'profile');
 assert.equal(section('accounts',false,true).key,'profile');
 assert.equal(section('accounts',true,true).key,'accounts');
 assert.equal(section('operations',false,true).key,'operations');
 assert.equal(section('operations',false,false).key,'profile');
});
