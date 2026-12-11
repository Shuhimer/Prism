import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/ai/agentComposer.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext}}).outputText;
const {submitOnEnter}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('plain Enter submits, modified Enter and IME confirmation preserve input',()=>{
 const enter={key:'Enter',shiftKey:false,altKey:false};
 assert.equal(submitOnEnter(enter),true);
 for(const patch of [{shiftKey:true},{altKey:true},{isComposing:true},{keyCode:229},{key:'a'}])assert.equal(submitOnEnter({...enter,...patch}),false);
});
