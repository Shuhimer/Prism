import test from 'node:test';import assert from 'node:assert/strict';import {readFile} from 'node:fs/promises';import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/connections/sqlIdentifiers.ts',import.meta.url),'utf8');const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;const {tableReference}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('table references retain case and quote reserved words, spaces and delimiter characters',()=>{
 assert.equal(tableReference('PUBLIC.Order Details','jdbc'),'"PUBLIC"."Order Details"');
 assert.equal(tableReference('public.Order','postgres'),'"public"."Order"');
 assert.equal(tableReference('sales.a"b','oracle'),'"sales"."a""b"');
 assert.equal(tableReference('sales.a`b','mysql'),'`sales`.`a``b`');
 assert.equal(tableReference('dbo.a]b','sqlserver'),'[dbo].[a]]b]');
});
