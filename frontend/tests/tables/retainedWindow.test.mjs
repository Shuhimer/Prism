import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source = await readFile(new URL('../../src/features/tables/retainedWindow.ts', import.meta.url), 'utf8');
const compiled = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const { containsViewport, findRetainedWindow, rememberWindow, MAX_RETAINED_WINDOWS } = await import(`data:text/javascript;base64,${Buffer.from(compiled).toString('base64')}`);

test('reuse requires the same query and coverage on both axes', () => {
  const cached = { key: 'query-a', rowStart: 0, rowEnd: 40, columnStart: 0, columnEnd: 8 };
  const viewport = { rowStart: 5, rowEnd: 25, columnStart: 1, columnEnd: 6 };
  assert.equal(containsViewport(cached, 'query-a', viewport), true);
  assert.equal(containsViewport(cached, 'query-b', viewport), false);
  assert.equal(containsViewport(cached, 'query-a', { ...viewport, rowEnd: 41 }), false);
  assert.equal(containsViewport(cached, 'query-a', { ...viewport, columnEnd: 9 }), false);
  assert.equal(containsViewport(null, 'query-a', viewport), false);
});

test('revisited windows reuse their page only for the same dataset version and view', () => {
  const cache = [];
  const first = { key: 'dataset-a:v1', rowStart: 0, rowEnd: 50, columnStart: 0, columnEnd: 8, value: 'first page' };
  const second = { key: 'dataset-a:v1', rowStart: 60, rowEnd: 110, columnStart: 0, columnEnd: 8, value: 'second page' };
  let populated = rememberWindow(cache, first);
  populated = rememberWindow(populated, second);
  assert.equal(findRetainedWindow(populated, first.key, { rowStart: 4, rowEnd: 30, columnStart: 1, columnEnd: 6 }).value, 'first page');
  assert.equal(findRetainedWindow(populated, 'dataset-a:v2', { rowStart: 4, rowEnd: 30, columnStart: 1, columnEnd: 6 }), undefined);
  assert.equal(findRetainedWindow(populated, first.key, { rowStart: 61, rowEnd: 100, columnStart: 1, columnEnd: 6 }).value, 'second page');
});

test('window cache is bounded and promotes recent reuse', () => {
  let cache = [];
  for (let index = 0; index < MAX_RETAINED_WINDOWS + 1; index++) {
    cache = rememberWindow(cache, { key: 'q', rowStart: index * 100, rowEnd: index * 100 + 50, columnStart: 0, columnEnd: 5, value: index });
  }
  assert.equal(cache.length, MAX_RETAINED_WINDOWS);
  assert.equal(findRetainedWindow(cache, 'q', { rowStart: 300, rowEnd: 320, columnStart: 0, columnEnd: 3 }).value, 3);
  assert.equal(findRetainedWindow(cache, 'q', { rowStart: 0, rowEnd: 10, columnStart: 0, columnEnd: 3 }), undefined);
});
