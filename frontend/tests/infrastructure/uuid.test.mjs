import {resolveI18n,setTestLanguage} from '../i18n-loader.mjs';
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile, readdir } from 'node:fs/promises';
import { webcrypto } from 'node:crypto';
import ts from '@typescript/typescript6';

await setTestLanguage('ko');

const source = await readFile(new URL('../../src/types.ts', import.meta.url), 'utf8');
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const { uuid } = await import(`data:text/javascript;base64,${Buffer.from(resolveI18n(js)).toString('base64')}`);
const original = Object.getOwnPropertyDescriptor(globalThis, 'crypto');
function withCrypto(crypto, callback) {
  Object.defineProperty(globalThis, 'crypto', { value: crypto, configurable: true });
  try { callback(); } finally {
    if (original) Object.defineProperty(globalThis, 'crypto', original);
    else delete globalThis.crypto;
  }
}
const v4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;

test('native UUID is called with its Crypto receiver', () => {
  let called = 0;
  const crypto = { randomUUID() { assert.equal(this, crypto); called++; return 'native-result'; }, getRandomValues() { assert.fail('native path must not request fallback bytes'); } };
  withCrypto(crypto, () => assert.equal(uuid(), 'native-result'));
  assert.equal(called, 1);
});

test('fallback sets version and RFC variant while retaining secure random bytes', () => {
  let called = 0;
  const crypto = { randomUUID: undefined, getRandomValues(bytes) { assert.equal(this, crypto); assert.ok(bytes instanceof Uint8Array); assert.equal(bytes.length, 16); bytes.fill(255); called++; return bytes; } };
  withCrypto(crypto, () => assert.equal(uuid(), 'ffffffff-ffff-4fff-bfff-ffffffffffff'));
  assert.equal(called, 1);
  withCrypto({ getRandomValues: bytes => bytes.fill(0) }, () => assert.equal(uuid(), '00000000-0000-4000-8000-000000000000'));
});

test('fallback generates distinct canonical v4 IDs using Web Crypto', () => {
  withCrypto({ getRandomValues: webcrypto.getRandomValues.bind(webcrypto) }, () => {
    const values = Array.from({ length: 1000 }, () => uuid());
    assert.ok(values.every(value => v4.test(value)));
    assert.equal(new Set(values).size, values.length);
  });
});

test('missing secure randomness fails explicitly, never uses Math.random', () => {
  withCrypto(undefined, () => assert.throws(uuid, /암호학적 난수/));
  withCrypto({}, () => assert.throws(uuid, /암호학적 난수/));
  assert.doesNotMatch(source, /Math\.random\s*\(/);
});

test('all frontend UUID creation flows use the shared helper', async () => {
  for (const filename of await readdir(new URL('../../src/', import.meta.url), { recursive: true })) {
    if (!/\.tsx?$/.test(filename) || filename === 'types.ts') continue;
    const text = await readFile(new URL('../../src/' + filename, import.meta.url), 'utf8');
    assert.doesNotMatch(text, /\brandomUUID\s*\(/, filename);
  }
});
