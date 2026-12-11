import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from '@typescript/typescript6';
import vm from 'node:vm';
const source=await readFile(new URL('../../src/features/inputs/modalScroll.ts',import.meta.url),'utf8');
const compiled=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.CommonJS}}).outputText;
test('nested dialogs retain scroll lock until last close and restore original inline style',()=>{
 for(const original of ['', 'scroll']) {
  let value=original,priority=original?'important':'';
  const style={getPropertyValue:()=>value,getPropertyPriority:()=>priority,setProperty:(_,v,p='')=>{value=v;priority=p;},removeProperty:()=>{value='';priority='';}};
  const context={exports:{},document:{documentElement:{style}}};
  vm.runInNewContext(compiled,context);
  const first=context.exports.lockModalScroll(),second=context.exports.lockModalScroll();
  assert.equal(value,'hidden');first();first();assert.equal(value,'hidden');second();
  assert.equal(value,original);assert.equal(priority,original?'important':'');
  const next=context.exports.lockModalScroll();assert.equal(value,'hidden');next();assert.equal(value,original);
 }
});

test('locks in a second document do not release or alter the main document',()=>{
 const make=()=>{let value='auto';return {documentElement:{style:{getPropertyValue:()=>value,getPropertyPriority:()=>'',setProperty:(_,v)=>{value=v;},removeProperty:()=>{value='';}}},value:()=>value};};
 const main=make(),other=make(),context={exports:{},document:main};vm.runInNewContext(compiled,context);
 const first=context.exports.lockModalScroll(),second=context.exports.lockModalScroll(other),nested=context.exports.lockModalScroll(other);
 second();assert.equal(other.value(),'hidden');first();assert.equal(main.value(),'auto');assert.equal(other.value(),'hidden');nested();assert.equal(other.value(),'auto');
});
