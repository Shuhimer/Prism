import {resolveI18n,setTestLanguage} from '../i18n-loader.mjs';
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from '@typescript/typescript6';

await setTestLanguage('ko');
const source = await readFile(new URL('../../src/managedSources.ts', import.meta.url), 'utf8');
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const { datasetVersionKey, sourceStatus } = await import(`data:text/javascript;base64,${Buffer.from(resolveI18n(js)).toString('base64')}`);

test('only a published SQL version invalidates widgets; polling and failed attempts do not', () => {
  const before = { id: 'stable', managed_source: { current_version_id: 'v1', status: 'succeeded' } };
  const failed = { ...before, managed_source: { ...before.managed_source, status: 'failed', last_error: 'schema mismatch' } };
  assert.equal(datasetVersionKey(before), datasetVersionKey(failed));
  assert.notEqual(datasetVersionKey(before), datasetVersionKey({ ...before, managed_source: { current_version_id: 'v2' } }));
  assert.equal(datasetVersionKey({ id: 'immutable' }), 'immutable');
});
test('successful extraction with unknown source time is never called fresh', () => {
  assert.match(sourceStatus({ status: 'succeeded', last_success_at: '2026-11-02', freshness: 'unknown' }), /미확인/);
  assert.match(sourceStatus({ status: 'failed', current_version_id: 'v1' }), /실패.*이전 반영본/);
  assert.match(sourceStatus({ status: 'failed', current_version_id: null }), /반영된 데이터 없음/);
  assert.match(sourceStatus({ status: 'succeeded', last_success_at: '2026-11-02', freshness: 'stale' }), /지연/);
});
