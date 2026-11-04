import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from 'typescript';
const source=await readFile(new URL('../../src/features/ai/agentPrompts.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {modelPrompts}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('only model prompts appear, with no fixed fallback',()=>{assert.deepEqual(modelPrompts(null),[]);assert.deepEqual(modelPrompts([]),[]);assert.deepEqual(modelPrompts(['Next analysis','Next analysis',' New chart ',7,'x'.repeat(241),'Filter','Fourth']),['Next analysis','New chart','Filter']);});
test('a relevant previously used suggestion can be returned again',()=>{assert.deepEqual(modelPrompts(['Create a chart']),modelPrompts(['Create a chart']));});
