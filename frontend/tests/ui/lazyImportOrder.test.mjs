import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile,readdir} from 'node:fs/promises';
import ts from '@typescript/typescript6';

async function files(folder){
 const found=[];
 for(const entry of await readdir(folder,{withFileTypes:true})){
  const path=new URL(entry.name+(entry.isDirectory()?'/':''),folder);
  if(entry.isDirectory())found.push(...await files(path));else if(/\.tsx?$/.test(entry.name))found.push(path);
 }
 return found;
}
test('React lazy is imported before top-level calls under Vite CommonJS interop',async()=>{
 let checked=0;
 for(const path of await files(new URL('../../src/',import.meta.url))){
  const source=ts.createSourceFile(path.pathname,await readFile(path,'utf8'),ts.ScriptTarget.Latest,true);
  const imports=new Map();
  for(const node of source.statements)if(ts.isImportDeclaration(node)&&node.moduleSpecifier.text==='react'){
   const bindings=node.importClause?.namedBindings;
   if(bindings&&ts.isNamedImports(bindings))for(const element of bindings.elements)if((element.propertyName?.text||element.name.text)==='lazy')imports.set(element.name.text,node.pos);
  }
  for(const node of source.statements)if(ts.isVariableStatement(node))for(const declaration of node.declarationList.declarations){
   const call=declaration.initializer;
   if(call&&ts.isCallExpression(call)&&ts.isIdentifier(call.expression)&&imports.has(call.expression.text)){
    checked++;assert.ok(imports.get(call.expression.text)<node.pos,`${path.pathname}: lazy called before its React import; Vite interop initializes named bindings at the import location`);
   }
  }
 }
 assert.ok(checked>=7);
});
