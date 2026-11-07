import test from 'node:test';import assert from 'node:assert/strict';import {readFile} from 'node:fs/promises';import ts from 'typescript';
const source=await readFile(new URL('../../src/features/connections/sqlParameters.ts',import.meta.url),'utf8');const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;const {parameterNames,defaultParameter}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('parameters ignore strings comments and PostgreSQL casts',()=>{assert.deepEqual(parameterNames("SELECT ':not', x::date, :dt FROM main.t -- :hidden\nWHERE x=:dt AND y=:region /* :hidden */"),['dt','region']);assert.deepEqual(parameterNames('SELECT $$:not$$, $tag$:not$tag$, :yes FROM main.t'),['yes']);});
test('date recipes remain dynamic and upper date is next day',()=>{assert.equal(defaultParameter('dt').source,'today');assert.equal(defaultParameter('dt_end').offset_days,1);assert.equal(defaultParameter('region').source,'literal');assert.equal(defaultParameter('now').source,'now');});
const {validRelativeDate}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('relative recipe grammar accepts calendar and elapsed offsets but blocks invalid or excessive input',()=>{
 for(const value of ['today','now','today -10d','TODAY + 2w -1d','now -1h -30m +2s','today +0h'])assert.ok(validRelativeDate(value),value);
 for(const value of ['toady -10d','today 10d','now -1month','now -1.5h','today; SELECT 1','today -36601d','today'+' +1d'.repeat(17),'today +36600d -1d'])assert.equal(validRelativeDate(value),false,value);
});
