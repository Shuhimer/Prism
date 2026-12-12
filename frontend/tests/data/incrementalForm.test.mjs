import test from 'node:test';import assert from 'node:assert/strict';import {readFile} from 'node:fs/promises';import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/connections/incrementalForm.ts',import.meta.url),'utf8');const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;const {freshIncremental,validIncremental,incrementalConfig,simpleIncrementalSql}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('new incremental registrations are bounded and require reliable cursor and period columns',()=>{
 const value={...freshIncremental(),enabled:true,key:'id',watermark:'wm',confirmed:true};
 assert.equal(validIncremental(value),true);assert.equal(incrementalConfig(value).retention.max_rows,1000000);
 assert.equal(validIncremental({...value,maxRows:'',maxAgeDays:''}),false);
 assert.equal(validIncremental({...value,maxRows:'0'}),false);
 assert.equal(validIncremental({...value,maxRows:'1.5'}),false);
 assert.equal(validIncremental({...value,maxRows:'1e6'}),true);
 assert.equal(validIncremental({...value,maxRows:'',maxAgeDays:'7'}),false);
 assert.equal(validIncremental({...value,maxRows:'',maxAgeDays:'7',timeColumn:'event_time'}),true);
 assert.equal(incrementalConfig({...value,maxRows:'',maxAgeDays:'7',timeColumn:'event_time'}).retention.max_rows,null);
});
test('moving filters and unsupported query shapes are rejected before incremental registration',()=>{
 for(const query of ['SELECT * FROM main.facts','SELECT * FROM "PUBLIC"."Order Details";',' select * from "스키마"."데이터" '])assert.equal(simpleIncrementalSql(query),true,query);
 for(const query of ['SELECT id FROM main.facts','SELECT * FROM main.facts WHERE dt=:dt','SELECT * FROM main.facts ORDER BY id','SELECT * FROM main.facts f','SELECT * FROM main.facts; SELECT 1'])assert.equal(simpleIncrementalSql(query),false,query);
});
