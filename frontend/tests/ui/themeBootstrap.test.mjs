import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import vm from 'node:vm';
const source = await readFile(new URL('../../public/theme-init.js', import.meta.url), 'utf8');
test('theme is resolved before rendering and unavailable storage uses system preference', () => {
  for (const [preference, system, expected] of [['light',true,'light'],['dark',false,'dark'],[null,true,'dark'],['invalid',false,'light'],['throw',true,'dark']]) {
    const root = { dataset: {}, style: {} };
    vm.runInNewContext(source, { document: { documentElement: root }, localStorage: { getItem: () => { if (preference === 'throw') throw Error('denied'); return preference; } }, window: { matchMedia: () => ({ matches: system }) } });
    assert.equal(root.dataset.theme, expected);
    assert.equal(root.style.colorScheme, expected);
  }
});
