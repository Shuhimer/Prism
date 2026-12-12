import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/analytics/catalogCompatibility.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {compatibleCategories}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
test('new server methods cannot become unsupported initial UI selections',()=>{
 const categories=[{id:'comparison',methods:['new_method','anova','ttest']},{id:'future',methods:['future_only']}],known=[{method:'anova'},{method:'ttest'}];
 const actual=compatibleCategories(categories,known);assert.deepEqual(actual,[{id:'comparison',methods:['anova','ttest']}]);assert.equal(categories[0].methods[0],'new_method');
 assert.deepEqual(compatibleCategories(categories,[...known,{method:'new_method'}])[0].methods,['new_method','anova','ttest']);
});
