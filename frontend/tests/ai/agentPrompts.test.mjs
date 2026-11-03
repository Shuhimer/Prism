import {resolveI18n} from '../i18n-loader.mjs';
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from 'typescript';
const source = await readFile(new URL('../../src/features/ai/agentPrompts.ts', import.meta.url), 'utf8');
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const { suggestedPrompts } = await import(`data:text/javascript;base64,${Buffer.from(resolveI18n(js)).toString('base64')}`);
const options = { enabled: true, busy: false, readonly: false, hasImages: false, hasAnalysis: false, recentQuestions: [] };
test('no suggestions while unavailable, busy or lacking context', () => {
  for (const change of [{ enabled: false }, { busy: true }]) assert.deepEqual(suggestedPrompts({ page: 'data', dataset_id: 'd' }, { ...options, ...change }), []);
  assert.deepEqual(suggestedPrompts({ page: 'data' }, options), []);
});
test('at most three unique prompts reflect image, analysis and filter context', () => {
  const prompts = suggestedPrompts({ page: 'dashboard', dataset_id: 'd', filters: [{}] }, { ...options, hasImages: true, hasAnalysis: true });
  assert.equal(prompts.length, 3);
  assert.equal(new Set(prompts).size, 3);
  assert.match(prompts[0], /이미지/); assert.match(prompts[1], /분석 결과/); assert.match(prompts[2], /필터/);
});
test('read-only chart suggestions do not invite mutations', () => {
  const prompts = suggestedPrompts({ page: 'dashboard', dataset_id: 'd', widget_id: 'c' }, { ...options, readonly: true });
  assert.equal(prompts.length, 1); assert.match(prompts[0], /해석/);
});
test('recently selected questions are not repeated', () => {
  const context = { page: 'data', dataset_id: 'd' };
  const prompts = suggestedPrompts(context, options);
  assert.equal(prompts.length, 3);
  assert.deepEqual(suggestedPrompts(context, { ...options, recentQuestions: prompts }), []);
});

test('preparation prompts cover GUI, Python and SQL tuning',()=>{
 const prompts=suggestedPrompts({page:'preparation',dataset_id:'d'},options);
 assert.equal(prompts.length,3);assert.match(prompts[0],/GUI/);assert.match(prompts[1],/Python/);assert.match(prompts[2],/SQL/);
});
