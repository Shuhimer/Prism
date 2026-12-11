import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/ai/agentScroll.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext}}).outputText;
const {nearConversationEnd}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('readers away from the latest response retain their reading position',()=>{
 assert.equal(nearConversationEnd({scrollHeight:2000,scrollTop:0,clientHeight:500}),false);
 assert.equal(nearConversationEnd({scrollHeight:2000,scrollTop:1452,clientHeight:500}),true);
 assert.equal(nearConversationEnd({scrollHeight:2000,scrollTop:1451,clientHeight:500}),false);
 assert.equal(nearConversationEnd({scrollHeight:500,scrollTop:0,clientHeight:500}),true);
});
