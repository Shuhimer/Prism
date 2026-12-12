import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from '@typescript/typescript6';
import {readFile as readCatalogFile} from 'node:fs/promises';
const source = await readFile(new URL('../../src/features/workbench/popularOrder.ts', import.meta.url), 'utf8');
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const { prioritize, popularCharts, popularAnalyses } = await import('data:text/javascript;base64,' + Buffer.from(js).toString('base64'));
const catalog = await readFile(new URL('../../src/catalog.ts', import.meta.url), 'utf8');
const chartIds = [...catalog.matchAll(/kind:\s*'([^']+)'/g)].map(match => match[1]);
const analysisCatalog=JSON.parse(await readCatalogFile(new URL('../../src/features/analytics/analysisCatalog.generated.json',import.meta.url),'utf8'));
const methodIds=analysisCatalog.categories.flatMap(category=>category.methods);

test('common choices lead without losing specialized or future items', () => {
  assert.equal(new Set(methodIds).size,methodIds.length);
  for(const method of ['binomial_test','sign_test','chi_square_gof','poisson_regression'])assert.ok(methodIds.includes(method),method);
  assert.equal(analysisCatalog.additional_methods.poisson_regression.family,'regression');
  for (const [ids, preferred] of [[chartIds, popularCharts], [methodIds, popularAnalyses]]) {
    assert.equal(new Set(preferred).size, preferred.length);
    assert.ok(preferred.every(id => ids.includes(id)));
    const input = ids.map(id => ({ id }));
    const ordered = prioritize(input, preferred, item => item.id);
    assert.deepEqual(ordered.slice(0, preferred.length).map(item => item.id), preferred);
    assert.deepEqual(new Set(ordered.map(item => item.id)), new Set(ids));
    assert.deepEqual(input.map(item => item.id), ids);
    assert.deepEqual(ordered.filter(item => !preferred.includes(item.id)).map(item => item.id), ids.filter(id => !preferred.includes(id)));
  }
});
test('category restrictions keep popular models first and never add forbidden models', () => {
  const allowed = ['bootstrap_mean_ci', 'kruskal', 'welch_anova', 'anova', 'ttest'];
  assert.deepEqual(prioritize(allowed, popularAnalyses, id => id), ['ttest', 'anova', 'welch_anova', 'kruskal', 'bootstrap_mean_ci']);
  assert.deepEqual(prioritize(['future_b', 'line', 'future_a', 'bar'], popularCharts, id => id), ['bar', 'line', 'future_b', 'future_a']);
});

test('category picker restores the editorial order from shuffled method cards', () => {
  const expected = Object.fromEntries(analysisCatalog.categories.map(category => [category.id, category.methods]));
  for (const [category, ids] of Object.entries(expected)) {
    const shuffled = ids.map(id => ({ id })).reverse();
    assert.deepEqual(prioritize(shuffled, popularAnalyses, item => item.id).map(item => item.id), ids, category);
  }
});
