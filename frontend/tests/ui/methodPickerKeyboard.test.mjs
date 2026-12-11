import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=(await readFile(new URL('../../src/MethodPicker.tsx',import.meta.url),'utf8')).replace(/^import[^\n]+\n/gm,'');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022,jsx:ts.JsxEmit.React}}).outputText;
const {methodGridTarget}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));

test('keyboard browsing follows grid rows, clamps incomplete rows, and reaches all methods without committing',()=>{
 assert.equal(methodGridTarget('ArrowRight',0,21,3),1);
 assert.equal(methodGridTarget('ArrowDown',1,21,3),4);
 assert.equal(methodGridTarget('ArrowUp',7,21,3),4);
 assert.equal(methodGridTarget('ArrowDown',19,21,4),20);
 assert.equal(methodGridTarget('ArrowLeft',0,21,3),0);
 assert.equal(methodGridTarget('End',0,101,4),100);
 assert.equal(methodGridTarget('Home',100,101,4),0);
 for(const key of ['Enter',' ','Tab','Escape','a'])assert.equal(methodGridTarget(key,4,21,3),null,key);
 assert.equal(methodGridTarget('ArrowDown',-1,0,0),null);
});
