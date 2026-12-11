import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/dashboards/widgetPolicy.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {canAddWidget,canPlaceWidget}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
test('placed and shelf widgets both consume the server board limit',()=>{
 assert.equal(canAddWidget(Array.from({length:99},()=>({placed:false}))),true);
 assert.equal(canAddWidget(Array.from({length:100},()=>({placed:false}))),false);
});
test('unfinished images stay on the shelf while configured images and text can be placed',()=>{
 for(const kind of ['image','background']){
  assert.equal(canPlaceWidget({kind,content:''}),false);
  assert.equal(canPlaceWidget({kind,content:'javascript:bad'}),false);
  assert.equal(canPlaceWidget({kind,content:'https://example.com/image.png'}),true);
  assert.equal(canPlaceWidget({kind,content:'data:image/png;base64,aGVsbG8='}),true);
 }
 assert.equal(canPlaceWidget({kind:'markdown',content:''}),true);
});
