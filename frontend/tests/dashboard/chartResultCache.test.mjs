import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source = await readFile(new URL('../../src/features/charts/chartResultCache.ts', import.meta.url), 'utf8');
const compiled = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const { ChartResultCache, chartResultCacheKey, estimatePayloadBytes, retryCountForKey, incrementRetryForKey, completeRetryForKey } = await import(`data:text/javascript;base64,${Buffer.from(compiled).toString('base64')}`);

test('filter result A → B → A reuses only the exact widget query', () => {
  const cache = new ChartResultCache({ maxEntries: 8, maxBytes: 1000 }, value => value.size);
  const a = chartResultCacheKey('widget-1', JSON.stringify(['board-1', 'role-editor', 'v1', { filters: ['A'] }]));
  const b = chartResultCacheKey('widget-1', JSON.stringify(['board-1', 'role-editor', 'v1', { filters: ['B'] }]));
  const nextVersion = chartResultCacheKey('widget-1', JSON.stringify(['board-1', 'role-editor', 'v2', { filters: ['A'] }]));
  const otherRole = new ChartResultCache({ maxBytes: 1000 }, value => value.size);
  cache.set(a, { label: 'A', size: 100 });
  cache.set(b, { label: 'B', size: 100 });
  assert.equal(cache.get(a).label, 'A');
  assert.equal(cache.get(b).label, 'B');
  assert.equal(cache.get(nextVersion), undefined);
  assert.equal(otherRole.get(a), undefined);
});

test('cache respects widget identity for current dashboard results', () => {
  const cache = new ChartResultCache({ maxEntries: 8, maxBytes: 1000 }, value => value.size);
  const request = JSON.stringify(['same filters']);
  const one = { label: 'one', size: 10 };
  const two = { label: 'two', size: 10 };
  cache.setCurrent('widget-1', request, one);
  cache.setCurrent('widget-2', request, two);
  assert.equal(cache.getForRequest('widget-1', request).label, 'one');
  assert.equal(cache.getForRequest('widget-2', request).label, 'two');
  assert.equal(cache.getForRequest('widget-1', 'different request'), undefined);
});

test('LRU evicts for both entry and byte budgets, and oversized retries replace old results', () => {
  const cache = new ChartResultCache({ maxEntries: 2, maxBytes: 10 }, value => value.size);
  cache.set('a', { size: 4 });
  cache.set('b', { size: 4 });
  cache.get('a'); // promote a; b is now least recently used
  cache.set('c', { size: 4 });
  assert.equal(cache.get('b'), undefined);
  assert.equal(cache.size, 2);
  assert.equal(cache.retainedBytes, 8);
  cache.set('a', { size: 11 });
  assert.equal(cache.get('a'), undefined);
  assert.equal(cache.size, 1);
  assert.equal(cache.retainedBytes, 4);
});


test('payload estimation does not serialize and stops at large array bounds', () => {
  const value = { points: [1, 2], toJSON() { throw new Error('serialization must not run'); } };
  assert.doesNotThrow(() => estimatePayloadBytes(value));
  let readIndex = false;
  const huge = new Proxy([], { get(target, key, receiver) {
    if (key === 'length') return 1_000_000_000;
    if (key === '0') readIndex = true;
    return Reflect.get(target, key, receiver);
  } });
  assert.equal(estimatePayloadBytes({ points: huge }), Infinity);
  assert.equal(readIndex, false);
});

test('retry bypass is scoped to its query and resets only after that query succeeds', () => {
  let retryState = incrementRetryForKey({ key: '', count: 0 }, 'query-A');
  assert.equal(retryCountForKey(retryState, 'query-A'), 1);
  assert.equal(retryCountForKey(retryState, 'query-B'), 0);
  retryState = incrementRetryForKey(retryState, 'query-B');
  assert.equal(retryCountForKey(retryState, 'query-A'), 0);
  assert.equal(retryCountForKey(retryState, 'query-B'), 1);
  retryState = completeRetryForKey(retryState, 'query-B');
  assert.equal(retryCountForKey(retryState, 'query-B'), 0);
  assert.equal(retryCountForKey(retryState, 'query-A'), 0);
});


test('can reuse a still-live oversized result per placed widget and purges it on removal', () => {
  const cache = new ChartResultCache({ maxEntries: 2, maxBytes: 10, maxEntryBytes: 10 }, value => value.size);
  const key = JSON.stringify(['widget', 'oversized-query']);
  const result = { size: 11, points: ['large chart data'] };
  assert.equal(cache.set(chartResultCacheKey('large-widget', key), result), false);
  cache.setCurrent('large-widget', key, result);
  assert.equal(cache.getForRequest('large-widget', key), result);
  assert.deepEqual(cache.widgetIds(), ['large-widget']);
  cache.deleteWidget('large-widget');
  assert.equal(cache.getForRequest('large-widget', key), undefined);
  assert.deepEqual(cache.widgetIds(), []);
});

test('an incomplete estimate is refused even when the LRU byte budget exceeds the estimation cutoff', () => {
  const cache = new ChartResultCache();
  const value = {points: new Array(25_000)};
  assert.equal(cache.set('dense',value),false);
  assert.equal(cache.retainedBytes,0);
});

test('a collected current result falls back to the bounded cache or a miss', () => {
  const cache = new ChartResultCache({maxEntryBytes:64}, value=>value.size);
  const nativeWeakRef=globalThis.WeakRef;
  try {
    globalThis.WeakRef=class { deref(){return undefined;} };
    cache.setCurrent('w','old',{size:100});
    assert.equal(cache.getForRequest('w','old'),undefined);
    assert.deepEqual(cache.widgetIds(),[]);
    const small={size:8};
    cache.set(chartResultCacheKey('w','small'),small);
    cache.setCurrent('w','small',small);
    assert.equal(cache.getForRequest('w','small'),small);
  } finally {
    globalThis.WeakRef=nativeWeakRef;
  }
});
