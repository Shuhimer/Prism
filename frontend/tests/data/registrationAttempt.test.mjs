import test from 'node:test';import assert from 'node:assert/strict';import {readFile} from 'node:fs/promises';import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/connections/registrationAttempt.ts',import.meta.url),'utf8');const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;const {RegistrationAttempt}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('failed first build retries existing source and completed builds survive failed readback',async()=>{
 const attempt=new RegistrationAttempt();let sources=0,builds=0;
 const source=()=>attempt.sourceId(async()=>`source-${++sources}`);
 assert.ok(attempt.enter('a'));assert.equal(attempt.enter('a'),false);
 assert.equal(await source(),'source-1');await assert.rejects(attempt.datasetId(async()=>{builds++;throw Error('refresh unavailable');}));attempt.leave();
 assert.ok(attempt.enter('a'));assert.equal(await source(),'source-1');assert.equal(await attempt.datasetId(async()=>{builds++;return 'dataset-1';}),'dataset-1');attempt.leave();
 assert.ok(attempt.enter('a'));assert.equal(await attempt.datasetId(async()=>{throw Error('must not rebuild');}),'dataset-1');attempt.leave();assert.equal(sources,1);assert.equal(builds,2);
 assert.ok(attempt.enter('changed query'));assert.equal(await source(),'source-2');attempt.leave();
});
