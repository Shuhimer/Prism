import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';

const source = await readFile(new URL('../../src/features/relationships/intelligence.ts', import.meta.url), 'utf8');
const js = ts.transpileModule(source, {
  compilerOptions: {module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022},
}).outputText;
const {connectedDatasets} = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);

const edge = (source, target, direction = 'forward') => ({source, target, direction});

test('connected analysis follows every saved intermediate and branch regardless of filter direction', () => {
  const graph = {relationships: [
    edge('regions', 'customers', 'reverse'),
    edge('customers', 'orders'),
    edge('products', 'orders', 'reverse'),
    edge('isolated', 'other'),
  ]};
  assert.deepEqual([...connectedDatasets(graph, 'orders')].sort(), ['customers', 'products', 'regions']);
  assert.deepEqual([...connectedDatasets(graph, 'regions')].sort(), ['customers', 'orders', 'products']);
  assert.deepEqual([...connectedDatasets(graph, 'isolated')].sort(), ['other']);
});

test('connected analysis returns no base node and does not mutate the relationship graph', () => {
  const graph = {relationships: [edge('a', 'b'), edge('b', 'c')]};
  const before = structuredClone(graph);
  assert.deepEqual([...connectedDatasets(graph, 'b')].sort(), ['a', 'c']);
  assert.deepEqual([...connectedDatasets(graph, 'missing')], []);
  assert.deepEqual(graph, before);
});
