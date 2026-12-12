import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/ThemeToggle.tsx',import.meta.url),'utf8');
const ast=ts.createSourceFile('ThemeToggle.tsx',source,ts.ScriptTarget.Latest,true,ts.ScriptKind.TSX);
const apply=ast.statements.find(n=>ts.isFunctionDeclaration(n)&&n.name.text==='applyTheme');
const js=ts.transpileModule(apply.getText(ast),{compilerOptions:{module:ts.ModuleKind.ESNext}}).outputText;
const {applyTheme}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
test('unchanged theme application emits no event or attribute update',()=>{
 const originals=[globalThis.document,globalThis.window,globalThis.matchMedia];let writes=0,events=0,current='light';
 globalThis.document={documentElement:{dataset:{get theme(){return current;},set theme(value){current=value;writes++;}},style:{}}};globalThis.window={dispatchEvent(){events++;}};globalThis.matchMedia=()=>({matches:true});
 try {applyTheme('light');assert.equal(events,0);assert.equal(writes,0);applyTheme('dark');applyTheme(null);applyTheme('dark');assert.equal(events,1);assert.equal(writes,1);assert.equal(document.documentElement.style.colorScheme,'dark');}finally{[globalThis.document,globalThis.window,globalThis.matchMedia]=originals;}
});
