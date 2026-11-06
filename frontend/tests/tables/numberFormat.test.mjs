import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from 'typescript';
const source=await readFile(new URL('../../src/features/tables/numberFormat.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {formatNumber}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('tiny finite values remain distinguishable from zero in supported locales',()=>{
 for(const locale of ['en','ko','de','ar','ja'])for(const value of [.0001,-.0001,1e-20,Number.MIN_VALUE]){
  assert.notEqual(formatNumber(value,locale),formatNumber(0,locale));
  assert.ok(formatNumber(value,locale).length>1);
 }
 assert.equal(formatNumber(-0,'en'),'0');
 assert.equal(formatNumber(.125,'en'),'0.125');
 assert.equal(formatNumber('9007199254740993','en'),'9007199254740993');
 assert.equal(formatNumber(null,'en'),'—');
});
