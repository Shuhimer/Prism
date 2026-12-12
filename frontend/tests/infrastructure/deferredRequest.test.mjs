import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source = await readFile(new URL('../../src/lib/async/deferredRequest.ts', import.meta.url), 'utf8');
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const { deferredRequest } = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
const tick = () => new Promise(resolve => setTimeout(resolve, 10));
const callbacks = events => ({ success: value => events.push(value), failure: error => events.push(error.message), settled: () => events.push('settled') });

test('disposing before debounce prevents submission', async () => {
  const events = [];
  const dispose = deferredRequest(async () => { events.push('request'); }, callbacks(events), 1);
  dispose(); await tick(); assert.deepEqual(events, []);
});
test('late success after cancellation cannot replace the current viewport', async () => {
  const events = []; let complete; let signal;
  const dispose = deferredRequest(s => { signal = s; return new Promise(resolve => { complete = resolve; }); }, callbacks(events), 0);
  await tick(); dispose(); assert.equal(signal.aborted, true);
  deferredRequest(async () => 'new viewport', callbacks(events), 0);
  complete('old viewport'); await tick();
  assert.deepEqual(events, ['new viewport', 'settled']);
});
test('late errors are suppressed, active failures settle and can be retried', async () => {
  const events = []; let reject;
  const dispose = deferredRequest(() => new Promise((_, fail) => { reject = fail; }), callbacks(events), 0);
  await tick(); dispose(); reject(new Error('obsolete')); await tick();
  assert.deepEqual(events, []);
  deferredRequest(() => { throw new Error('active error'); }, callbacks(events), 0);
  await tick(); assert.deepEqual(events, ['active error', 'settled']);
  deferredRequest(async () => 'retry', callbacks(events), 0);
  await tick(); assert.deepEqual(events, ['active error', 'settled', 'retry', 'settled']);
});
