import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from 'typescript';
const source=await readFile(new URL('../../src/features/relationships/model.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {relationshipRoutes}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
const edge=(source,target,direction='forward')=>({source,target,direction});
test('relationship filter directions and multihop reachability',()=>{
 const routes=relationshipRoutes({relationships:[edge('customers','orders'),edge('products','orders','both')]});
 assert.ok(routes.some(r=>r.source==='customers'&&r.target==='products'));
 assert.ok(routes.some(r=>r.source==='orders'&&r.target==='products'));
 assert.ok(!routes.some(r=>r.source==='orders'&&r.target==='customers'));
 assert.ok(!routes.some(r=>r.source===r.target));
});
test('reverse relationships and defensive cycle traversal terminate',()=>{
 const routes=relationshipRoutes({relationships:[edge('a','b','reverse'),edge('b','c','both'),edge('c','a','both')]});
 assert.equal(new Set(routes.map(r=>`${r.source}:${r.target}`)).size,routes.length);
 assert.ok(routes.some(r=>r.source==='b'&&r.target==='a'));
 assert.deepEqual(relationshipRoutes({relationships:[]}),[]);
});
