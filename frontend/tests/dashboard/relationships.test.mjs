import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/relationships/model.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {relationshipVersionKeys,relationshipRoutes}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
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
const {relationshipProblem,relationshipPosition,scalarKeyType}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
const profile={columns:[{name:'id',dtype:'BIGINT'},{name:'second',dtype:'VARCHAR'},{name:'nested',dtype:'BIGINT[]'}]};
const relation=(source,target,id=source+target)=>({id,source,target,keys:[{source:'id',target:'id'}],direction:'forward',cardinality:'one_to_many'});
const graph=relationships=>({revision:1,positions:{},relationships});
test('mapping validates duplicates, stale columns and scalar types before applying',()=>{
 const profiles={a:profile,b:profile},draft=relation('a','b');
 assert.equal(relationshipProblem(graph([]),draft,profiles),'');
 assert.match(relationshipProblem(graph([]),{...draft,keys:[...draft.keys,...draft.keys]},profiles),/repeat/);
 assert.match(relationshipProblem(graph([]),{...draft,keys:[{source:'gone',target:'gone'}]},profiles),/unavailable/);
 assert.match(relationshipProblem(graph([]),{...draft,keys:[{source:'nested',target:'nested'}]},profiles),/scalar/);
 assert.equal(relationshipProblem(graph([]),draft,{...profiles,b:{columns:[{name:'id',dtype:'bigint'}]}}),'');
 for(const dtype of ['BIGINT[]','INTEGER[3]','STRUCT(a INTEGER)','MAP(VARCHAR, INTEGER)'])assert.equal(scalarKeyType(dtype),false);
 for(const dtype of ['BIGINT','DATE','TIMESTAMP_NS','VARCHAR','DECIMAL(18,2)'])assert.equal(scalarKeyType(dtype),true);
});
test('editing an existing edge is allowed, cycles and paths above twelve links are explained',()=>{
 const profiles=Object.fromEntries(Array.from({length:14},(_,i)=>[String(i),profile]));
 const edges=Array.from({length:12},(_,i)=>relation(String(i),String(i+1)));
 assert.equal(relationshipProblem(graph(edges),{...edges[0],direction:'both'},profiles),'');
 assert.match(relationshipProblem(graph(edges),relation('0','12'),profiles),/cycle/);
 assert.match(relationshipProblem(graph(edges),relation('12','13'),profiles),/12 links/);
 assert.match(relationshipProblem({...graph([]),positions:Object.fromEntries(Array.from({length:101},(_,i)=>[String(i),{x:0,y:0}]))},relation('0','1'),profiles),/100 datasets/);
});
test('canvas positions stay within the persisted API bounds',()=>{
 assert.deepEqual(relationshipPosition({x:100001,y:-100001}),{x:100000,y:-100000});
 assert.deepEqual(relationshipPosition({x:Infinity,y:NaN}),{x:0,y:0});
});

test('unrelated dataset refreshes do not invalidate linked charts; intermediate versions still do',()=>{
 const routes=[{source:'a',target:'b'},{source:'b',target:'c'},{source:'x',target:'y'}];
 const versions={a:'v1',b:'v1',c:'v1',x:'v1',y:'v1'};
 const first=relationshipVersionKeys(routes,versions);
 assert.equal(first.get('a'),first.get('c'));
 assert.equal(relationshipVersionKeys(routes,{...versions,x:'v2'}).get('c'),first.get('c'));
 assert.notEqual(relationshipVersionKeys(routes,{...versions,b:'v2'}).get('c'),first.get('c'));
 assert.notEqual(relationshipVersionKeys(routes,{a:'v1',c:'v1',x:'v1',y:'v1'}).get('c'),first.get('c'));
 assert.equal(first.get('unmapped'),undefined);
});
