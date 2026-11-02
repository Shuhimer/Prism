import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from 'typescript';

const source = await readFile(new URL('../src/canvasLayout.ts', import.meta.url), 'utf8');
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const { snapRect, widgetRect } = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);

test('legacy widgets have distinct canvas positions', () => {
  const first = widgetRect({ wide: true }, 0);
  const second = widgetRect({ wide: false }, 1);
  assert.ok(second.y >= first.y + first.h);
});

test('moving snaps nearby edges and gaps while distant items stay free', () => {
  const other = { x: 100, y: 100, w: 300, h: 200, z: 1 };
  const close = snapRect({ x: 408, y: 104, w: 180, h: 100, z: 2 }, [other], 'move');
  assert.equal(close.x, 400);
  assert.equal(close.y, 100);
  assert.equal(snapRect({ x: 800, y: 600, w: 180, h: 100, z: 2 }, [other], 'move').x, 800);
});

test('resizing snaps right and bottom edges to nearby object sizes', () => {
  const other = { x: 400, y: 300, w: 300, h: 200, z: 1 };
  const actual = snapRect({ x: 100, y: 100, w: 592, h: 393, z: 2 }, [other], 'resize');
  assert.equal(actual.w, 600);
  assert.equal(actual.h, 400);
});
