import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/analytics/recommendationMessages.ts',import.meta.url),'utf8');
const {recommendationReasonText,recommendationWarningText}=await import('data:text/javascript;base64,'+Buffer.from(ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64'));

test('unavailable required role has a translated readable candidate reason',()=>{
 assert.equal(recommendationReasonText('required_role_unavailable',key=>`translated:${key}`),'translated:A required role column is unavailable');
 assert.equal(recommendationReasonText('unknown_reason',key=>key),'unknown_reason');
});

test('known role warning labels and reasons translate independently',()=>{
 const labels={target:'Target variable',group:'Group column',order_column:'Order column',event_column:'Event column (1 event, 0 censored)'};
 for(const [role,label] of Object.entries(labels)){
  const keys=[];
  const text=recommendationWarningText(`${role}: Requires a numeric column.`,key=>{keys.push(key);return `[${key}]`;});
  assert.deepEqual(keys,[label,'Requires a numeric column.']);
  assert.equal(text,`[${label}]: [Requires a numeric column.]`);
 }
});

test('ordinary warnings and unknown prefixes preserve the full translation key',()=>{
 for(const warning of ['Other recommendation warning.','unexpected: Requires a numeric column.','target:']){
  const keys=[];
  recommendationWarningText(warning,key=>{keys.push(key);return key;});
  assert.deepEqual(keys,[warning]);
 }
});
