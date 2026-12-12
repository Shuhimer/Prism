import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/lib/async/frameTask.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext}}).outputText;
const {frameTask}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
function rig(){let id=0;const frames=new Map(),values=[];const task=frameTask(v=>values.push(v),f=>{frames.set(++id,f);return id;},id=>frames.delete(id));return {task,frames,values,paint(){const tasks=[...frames.values()];frames.clear();tasks.forEach(f=>f(0));}};}
test('a burst of pointer updates paints only the final value',()=>{const r=rig();for(let i=0;i<1000;i++)r.task.request(i);assert.equal(r.frames.size,1);r.paint();assert.deepEqual(r.values,[999]);r.task.request(1000);r.paint();assert.deepEqual(r.values,[999,1000]);});
test('pointerup flushes the latest position once; cancel prevents stale work',()=>{const r=rig();r.task.request(10);r.task.request(20);r.task.flush();r.paint();assert.deepEqual(r.values,[20]);r.task.request(30);r.task.cancel();r.paint();assert.deepEqual(r.values,[20]);r.task.request(40);r.paint();assert.deepEqual(r.values,[20,40]);});
