import {resolveI18n} from '../i18n-loader.mjs';
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from '@typescript/typescript6';

const source = await readFile(new URL('../../src/features/tables/tableSelection.ts', import.meta.url), 'utf8');
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const { cellSelection } = await import(`data:text/javascript;base64,${Buffer.from(resolveI18n(js)).toString('base64')}`);

test('table cells select, toggle, and combine values on one column', () => {
  const first = cellSelection('category', 'A', null, false);
  assert.deepEqual(first.conditions, [{ column: 'category', operator: 'in', values: ['A'] }]);
  const second = cellSelection('category', 'B', first, true);
  assert.deepEqual(second.conditions[0].values, ['A', 'B']);
  assert.deepEqual(cellSelection('category', 'A', second, true).conditions[0].values, ['B']);
  assert.equal(cellSelection('category', 'A', first, false), null);
});

test('switching columns replaces the condition and null is selectable', () => {
  const first = cellSelection('category', 'A', null, false);
  assert.deepEqual(cellSelection('region', null, first, true).conditions, [{ column: 'region', operator: 'in', values: [null] }]);
});
