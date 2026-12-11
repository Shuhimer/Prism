import test from 'node:test';import assert from 'node:assert/strict';import {readFile} from 'node:fs/promises';import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/connections/sqlParameters.ts',import.meta.url),'utf8');const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;const {parameterNames,defaultParameter}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('parameters ignore strings comments and PostgreSQL casts',()=>{assert.deepEqual(parameterNames("SELECT ':not', x::date, :dt FROM main.t -- :hidden\nWHERE x=:dt AND y=:region /* :hidden */"),['dt','region']);assert.deepEqual(parameterNames('SELECT $$:not$$, $tag$:not$tag$, :yes FROM main.t'),['yes']);});
test('date recipes remain dynamic and upper date is next day',()=>{assert.equal(defaultParameter('dt').source,'today');assert.equal(defaultParameter('dt_end').offset_days,1);assert.equal(defaultParameter('region').source,'literal');assert.equal(defaultParameter('now').source,'now');});
const {validRelativeDate}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('relative recipe grammar accepts calendar and elapsed offsets but blocks invalid or excessive input',()=>{
 for(const value of ['today','now','today -10d','TODAY + 2w -1d','now -1h -30m +2s','today +0h'])assert.ok(validRelativeDate(value),value);
 for(const value of ['toady -10d','today 10d','now -1month','now -1.5h','today; SELECT 1','today -36601d','today'+' +1d'.repeat(17),'today +36600d -1d'])assert.equal(validRelativeDate(value),false,value);
});
const {parameterProblem,sqlFormProblem}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('typed values, calendar dates, offsets and nonfinite numbers are checked before execution',()=>{
 const literal=(type,value)=>({...defaultParameter('x'),type,value});
 for(const [type,value] of [['integer','12'],['number','1.5e3'],['boolean','false'],['date','2026-02-28'],['datetime','2026-10-15T13:52:04']])assert.equal(parameterProblem(literal(type,value)),'');
 for(const [type,value] of [['integer','1.5'],['number','Infinity'],['number',''],['boolean','yes'],['date','2026-02-30'],['date','2026-13-01'],['datetime','bad']])assert.ok(parameterProblem(literal(type,value)),`${type} ${value}`);
 assert.ok(parameterProblem({...defaultParameter('dt'),offset_days:1.5}));
 assert.ok(parameterProblem(literal('text','x'.repeat(4097))));
});
test('hidden schedules do not block snapshots; query constraints explain disabled testing',()=>{
 assert.equal(sqlFormProblem('snapshot','SELECT 1',{},'UTC',60,'bad',false),'');
 for(const args of [['name','SELECT 1',{},'wrong/zone',60,'',false],['name','SELECT 1',{},'UTC',60,'bad',true],['name','SELECT 1',{},'UTC',0,'',false],['name','SELECT 1',Object.fromEntries(Array.from({length:65},(_,i)=>['p'+i,defaultParameter('x')])),'UTC',60,'',false]])assert.ok(sqlFormProblem(...args));
});

test('SQL refresh intervals use whole minutes with an explicit manual option',()=>{
 for(const interval of ['','1','60','43200'])assert.equal(sqlFormProblem('name','SELECT 1',{},'UTC',60,interval,true),'');
 for(const interval of ['0','1.5','43201','NaN'])assert.ok(sqlFormProblem('name','SELECT 1',{},'UTC',60,interval,true));
});
