import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/analytics/fundamentalInputs.ts',import.meta.url),'utf8');
const {customCategoryToken,appendExpectedCategory,categoryTokenLabel,preciseNumericReference,categoricalHypothesisReset}=await import('data:text/javascript;base64,'+Buffer.from(ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64'));
test('custom typed support preserves exact decimal identities and canonical numeric equality',()=>{
 assert.equal(customCategoryToken('number','9007199254740993123456789.00'),'["number","9007199254740993123456789"]');
 for(const [input,want] of [['.00120','0.0012'],['-0.0','0'],['1.20e3','1200'],['1e-3','0.001'],['001','1']])assert.equal(customCategoryToken('number',input),JSON.stringify(['number',want]));
 assert.notEqual(customCategoryToken('string','1'),customCategoryToken('number','1'));
 assert.notEqual(customCategoryToken('boolean','true'),customCategoryToken('string','true'));
 assert.equal(customCategoryToken('string',''),'["string",""]');
 for(const input of ['NaN','Infinity','1e50000','.', '1.2.3'])assert.equal(customCategoryToken('number',input),null);
});
test('null support only grows by explicit additions and never infers a probability',()=>{
 const first=appendExpectedCategory([],'["string","unobserved"]');
 assert.equal(first.length,1);assert.ok(Number.isNaN(first[0].probability));
 assert.equal(appendExpectedCategory(first,first[0].category_token),first);
 const twenty=Array.from({length:20},(_,i)=>({category_token:String(i),probability:.05}));
 assert.equal(appendExpectedCategory(twenty,'another'),twenty);
 assert.equal(categoryTokenLabel('["string",""]'),' (string)');
});

test('numeric references reject silently rounded integer values while keeping ordinary decimals',()=>{assert.ok(Number.isNaN(preciseNumericReference(Number('9007199254740993'))));assert.equal(preciseNumericReference(9007199254740991),9007199254740991);assert.equal(preciseNumericReference(.25),.25);});

test('reapplying an identical recommended category retains its null hypothesis; changed roles reset it',()=>{
 for(const method of ['binomial_test','chi_square_gof','mcnemar']){
  assert.deepEqual(categoricalHypothesisReset(method,['category'],['category']),{});
  assert.deepEqual(categoricalHypothesisReset(method,['category'],['other']),{positive_category:'',gof_expected:[]});
 }
 assert.deepEqual(categoricalHypothesisReset('mcnemar',['before','after'],['after','before']),{positive_category:'',gof_expected:[]});
 assert.deepEqual(categoricalHypothesisReset('sign_test',['x'],['y']),{});
});
