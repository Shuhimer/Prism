import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/tables/tableLabels.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {filterLabels}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('temporal labels use time semantics without changing numeric or text comparisons',()=>{
 const t=key=>key;
 for(const kind of ['date','datetime']){
  const labels=filterLabels(kind,t);
  assert.equal(labels.gt,'After date');assert.equal(labels.lte,'On or before');
  assert.equal(labels.eq,'Equals');assert.equal(labels.is_null,'Is empty (null)');
 }
 assert.equal(filterLabels('numeric',t).gt,'Greater than');
 assert.equal(filterLabels('text',t).not_contains,'Does not contain text');
 assert.equal(filterLabels('boolean',t).eq,'Equals');
});
