import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/inputs/catalogPopupPosition.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext}}).outputText;
const {catalogPopupPosition:position}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
test('desktop catalog stays inside its dialog and opens above when that has more room',()=>{
 const result=position({left:810,right:1100,top:640,bottom:680},{left:0,right:1440,top:0,bottom:1000},{left:200,right:1240,top:90,bottom:910});
 assert.ok(result.left>=208);assert.ok(result.left+result.width<=1232);
 assert.ok(result.top>=98);assert.ok(result.top+result.maxHeight<640);
});
test('short results use below space; narrow keyboard viewport clamps both dimensions',()=>{
 const below=position({left:810,right:1100,top:640,bottom:680},{left:0,right:1440,top:0,bottom:1000},{left:200,right:1240,top:90,bottom:910},80);
 assert.equal(below.top,684);
 const mobile=position({left:42,right:333,top:250,bottom:290},{left:0,right:375,top:0,bottom:330},{left:8,right:367,top:8,bottom:740});
 assert.ok(mobile.left>=16);assert.ok(mobile.left+mobile.width<=359);
 assert.ok(mobile.top>=16);assert.ok(mobile.top+mobile.maxHeight<=322);
 assert.ok(mobile.maxHeight>100);
});
