import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from 'typescript';
const source = await readFile(new URL('../../src/features/tables/retainedWindow.ts', import.meta.url), 'utf8');
const compiled = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const { containsViewport } = await import(`data:text/javascript;base64,${Buffer.from(compiled).toString('base64')}`);

test('reuse requires the same query and coverage on both axes', () => {
  const cached = { key: 'query-a', rowStart: 0, rowEnd: 40, columnStart: 0, columnEnd: 8 };
  const viewport = { rowStart: 5, rowEnd: 25, columnStart: 1, columnEnd: 6 };
  assert.equal(containsViewport(cached, 'query-a', viewport), true);
  assert.equal(containsViewport(cached, 'query-b', viewport), false);
  assert.equal(containsViewport(cached, 'query-a', { ...viewport, rowEnd: 41 }), false);
  assert.equal(containsViewport(cached, 'query-a', { ...viewport, columnEnd: 9 }), false);
  assert.equal(containsViewport(null, 'query-a', viewport), false);
});
