import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/dashboards/reportDataStatus.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext}}).outputText;
const {reportDataStatus}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('report distinguishes source time, successful refresh, failures and saved analysis',()=>{
 const result=reportDataStatus([{datasetId:'a'},{datasetId:'a',kind:'analysis'},{datasetId:'b',kind:'table'},{datasetId:'hidden',placed:false}],
 [{id:'a',managed_source:{source_as_of:'2026-01-01T00:00:00Z',last_success_at:'2026-02-01T00:00:00Z',status:'failed',freshness:'stale'}},
 {id:'b',managed_source:{source_as_of:null,last_success_at:'2026-02-02T00:00:00Z',status:'running'}}]);
 assert.equal(result.total,2);assert.equal(result.failed,1);assert.equal(result.refreshing,1);assert.equal(result.stale,1);assert.equal(result.unknownSourceTime,1);assert.equal(result.savedResults,true);
 assert.deepEqual(result.sourceTime,['2026-01-01T00:00:00Z','2026-01-01T00:00:00Z']);
 assert.deepEqual(result.refreshed,['2026-02-01T00:00:00Z','2026-02-02T00:00:00Z']);
});
test('shared or missing datasets are unknown, never inferred fresh from capture time',()=>{
 const result=reportDataStatus([{datasetId:'secret',kind:'table'},{datasetId:'',kind:'markdown'}],[]);
 assert.equal(result.unavailable,1);assert.equal(result.sourceTime,null);assert.equal(result.refreshed,null);assert.equal(result.registered,null);
});
