import {resolveI18n} from '../i18n-loader.mjs';
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/preparationGraph.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {pathTo,canConnect,layoutGraph,nextPosition}=await import(`data:text/javascript;base64,${Buffer.from(resolveI18n(js)).toString('base64')}`);
const nodes=[{id:'a',mode:'gui',parent:'source',x:0,y:0},{id:'b',mode:'source',parent:'source',x:0,y:0},{id:'join',mode:'join',parent:'a',right_parent:'b',x:0,y:0},{id:'left',mode:'gui',parent:'join',x:0,y:0},{id:'right',mode:'concat',parent:'join',right_parent:'left',x:0,y:0}];
test('multi-source DAG traverses both merge inputs once in dependency order',()=>{
 assert.deepEqual(pathTo(nodes,'right').map(n=>n.id),['a','b','join','left','right']);
 assert.deepEqual(pathTo(nodes,'b').map(n=>n.id),['b']);
 assert.deepEqual(pathTo(nodes,'source'),[]);
});
test('connections allow fanout while rejecting cycles through either input',()=>{
 assert.equal(canConnect(nodes,'a','left'),true);
 assert.equal(canConnect(nodes,'left','join'),false);
 assert.equal(canConnect(nodes,'right','a'),false);
 assert.equal(canConnect(nodes,'source','b'),false);
 assert.equal(canConnect(nodes,'missing','join'),false);
 assert.throws(()=>pathTo([{...nodes[0],parent:'nope'}],'a'));
});
test('auto layout preserves dependencies and places sources before merge',()=>{
 const placed=layoutGraph(nodes);const get=id=>placed.find(n=>n.id===id);
 assert.equal(get('b').x,0);assert.ok(get('join').x>get('a').x);assert.ok(get('right').x>get('left').x);
 assert.deepEqual(placed.map(n=>n.parent),nodes.map(n=>n.parent));
});

test('click insertion avoids siblings and output cards after manual moves',()=>{
 const rootChild={id:'a',parent:'source',x:310,y:70,output_name:'first'};
 assert.deepEqual(nextPosition([rootChild],'source'),{x:310,y:230});
 const moved={...rootChild,id:'b',x:620,y:70,output_name:''};
 const next=nextPosition([rootChild,moved],'a');
 assert.equal(next.x,620);
 assert.ok(next.y>rootChild.y+105+100);
});
