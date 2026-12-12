import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';

const source=await readFile(new URL('../../src/preparationViewport.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {resizePreparationViewport,revealPreparationNode}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
const center=(viewport,size)=>({x:(size.width/2-viewport.x)/viewport.zoom,y:(size.height/2-viewport.y)/viewport.zoom});

test('canvas resize keeps the same graph center and wheel zoom at every scale',()=>{
  for(const zoom of [.2,.65,1,1.8]){
    const viewport={x:-480,y:82,zoom};
    const before={width:1100,height:600};
    const after={width:420,height:380};
    const resized=resizePreparationViewport(viewport,before,after);
    assert.deepEqual(center(resized,after),center(viewport,before));
    assert.equal(resized.zoom,zoom);
    assert.deepEqual(resizePreparationViewport(resized,after,before),viewport);
  }
});

test('expanding a canvas preserves the center instead of fitting nodes into a tiny cluster',()=>{
  const viewport={x:80,y:30,zoom:1.4};
  const compact={width:800,height:400};
  const expanded={width:800,height:780};
  const resized=resizePreparationViewport(viewport,compact,expanded);
  assert.equal(resized.x,viewport.x);
  assert.equal(resized.y,220);
  assert.deepEqual(center(resized,expanded),center(viewport,compact));
});

test('hidden or unmeasured canvases cannot move a saved viewport',()=>{
  const viewport={x:40,y:-120,zoom:.75};
  for(const size of [{width:0,height:400},{width:800,height:0},{width:NaN,height:400}]){
    assert.equal(resizePreparationViewport(viewport,size,{width:800,height:400}),viewport);
    assert.equal(resizePreparationViewport(viewport,{width:800,height:400},size),viewport);
  }
});

test('click-added nodes pan into a narrow viewport without shrinking the workflow',()=>{
  const viewport={x:100,y:80,zoom:1};
  const node={x:310,y:70,width:220,height:110};
  const revealed=revealPreparationNode(viewport,{width:420,height:400},node);
  assert.equal(revealed.zoom,1);
  assert.equal(revealed.y,viewport.y);
  assert.equal(node.x*revealed.zoom+revealed.x+node.width,396);
  assert.deepEqual(revealPreparationNode(revealed,{width:420,height:400},node),revealed);
});

test('large cards in tiny canvases remain centered at the chosen zoom',()=>{
  const revealed=revealPreparationNode({x:100,y:-80,zoom:1.8},{width:280,height:200},{x:310,y:70,width:220,height:110});
  assert.equal(revealed.zoom,1.8);
  assert.equal(310*revealed.zoom+revealed.x+220*revealed.zoom/2,140);
});
