import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source = await readFile(new URL('../../src/features/tables/virtualGrid.ts', import.meta.url), 'utf8');
const compiled = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const { axisWindow, itemPosition, MAX_SCROLL_EXTENT } = await import(`data:text/javascript;base64,${Buffer.from(compiled).toString('base64')}`);

test('two dimensional windows remain bounded while both axes scroll', () => {
  for (const ratio of [0, .1, .5, .9, 1]) {
    const rows = axisWindow(200_000, 32, 340, 6_400_032 * ratio, 32, 5);
    const columns = axisWindow(1000, 160, 800, 160_048 * ratio, 48, 2);
    assert.ok(rows.start >= 0 && rows.end <= 200_000);
    assert.ok(columns.start >= 0 && columns.end <= 1000);
    assert.ok(rows.end - rows.start <= 21);
    assert.ok(columns.end - columns.start <= 10);
    assert.ok((rows.end - rows.start) * (columns.end - columns.start) <= 210);
  }
});

test('100,000,001 rows reach the final absolute row without exceeding browser scroll limits', () => {
  const count = 100_000_001;
  const start = axisWindow(count, 32, 340, 0, 32, 5);
  const end = axisWindow(count, 32, 340, Number.MAX_SAFE_INTEGER, 32, 5);
  assert.equal(start.start, 0);
  assert.equal(end.extent, MAX_SCROLL_EXTENT);
  assert.equal(end.end, count);
  assert.ok(end.end - end.start <= 21);
  assert.equal(itemPosition(count - 1, 32, 32, end) + 32, end.extent);
  // Last cell remains on screen at natural row height, not compressed text.
  assert.equal(itemPosition(count - 1, 32, 32, end) - end.physicalScroll, 308);
});

test('ordinary geometry is unscaled and offsets produce stable absolute indexes', () => {
  const rows = axisWindow(200, 32, 340, 320, 32, 5);
  assert.equal(rows.logicalScroll, 320);
  assert.equal(rows.start, 5);
  assert.equal(itemPosition(10, 32, 32, rows), 352);
  const loadedRowOffset = rows.start;
  const loaded = Array.from({ length: rows.end - rows.start }, (_, i) => loadedRowOffset + i);
  assert.equal(loaded[10 - loadedRowOffset], 10);
});

test('empty and short tables never invent rows outside the source', () => {
  assert.deepEqual(axisWindow(0, 32, 340, 50, 32, 5), { start: 0, end: 0, extent: 32, logicalScroll: 0, physicalScroll: 0 });
  const short = axisWindow(3, 32, 340, 1000, 32, 5);
  assert.equal(short.start, 0);
  assert.equal(short.end, 3);
  assert.equal(short.logicalScroll, 0);
});


test('logical anchor retains an arbitrary huge-table row despite rounded physical scrollTop', () => {
  const count = 100_000_001, target = 12_345_678, logical = target * 32;
  const extent = Math.min(MAX_SCROLL_EXTENT, 32 + count * 32);
  const physical = Math.round(logical * (extent - 340) / (32 + count * 32 - 340));
  const anchored = axisWindow(count, 32, 340, physical, 32, 5, logical);
  assert.equal(anchored.logicalScroll, logical);
  assert.equal(anchored.start, target - 5);
  assert.equal(itemPosition(target, 32, 32, anchored) - anchored.physicalScroll, 32);
  const next = axisWindow(count, 32, 340, physical, 32, 5, logical + 32);
  assert.equal(next.start, target - 4);
});
