import test from 'node:test';import assert from 'node:assert/strict';import {readFile} from 'node:fs/promises';import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/preparation/validation.ts',import.meta.url),'utf8');const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {applyStepColumns,stepIssue,nodeIssue,boundedNodePosition}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
const step={kind:'calculate',column:'x',output:'z',expression:'col("x")*2',find:'',overwrite:false};
const node={id:'a',name:'Node',mode:'gui',parent:'source',right_parent:'right',steps:[step],dataset_id:'',source_version:'',left_keys:[],right_keys:[],concat_how:'matching',code:'',timeout_seconds:60};
const columns=id=>id==='right'?['x','y']:['x'];
test('column propagation ignores hidden stale outputs and trims actual new names',()=>{
 for(const kind of ['infer','infer_all','filter','unique'])assert.deepEqual(applyStepColumns(['x'],[{...step,kind}]),['x']);
 assert.deepEqual(applyStepColumns(['x'],[{...step,output:' z '}]),['x','z']);
 assert.deepEqual(applyStepColumns(['x'],[{...step,kind:'rename',output:' y '}]),['y']);
});
test('collisions, last-column deletion and empty transformations are explained before execution',()=>{
 assert.ok(stepIssue({...step,output:'x'},['x']));assert.equal(stepIssue({...step,output:'x',overwrite:true},['x']),'');
 assert.ok(stepIssue({...step,kind:'rename',column:'x',output:'y',overwrite:true},['x','y']));
 assert.ok(stepIssue({...step,kind:'drop'},['x']));assert.ok(nodeIssue({...node,steps:[]},columns));assert.equal(nodeIssue(node,columns),'');
});
test('source, Join key membership/cardinality and Concat schemas have typed preflight',()=>{
 assert.ok(nodeIssue({...node,mode:'source'},columns));
 assert.ok(nodeIssue({...node,mode:'join'},columns));
 assert.ok(nodeIssue({...node,mode:'join',left_keys:['x'],right_keys:['missing']},columns));
 assert.equal(nodeIssue({...node,mode:'join',left_keys:['x'],right_keys:['y']},columns),'');
 assert.ok(nodeIssue({...node,mode:'concat'},columns));assert.equal(nodeIssue({...node,mode:'concat',concat_how:'union'},columns),'');
});
test('Python drafts require code/valid timeout; runner availability is execution-only',()=>{
 const python={...node,mode:'python',code:'result = df'};
 assert.equal(nodeIssue(python,columns,false), '');assert.ok(nodeIssue(python,columns,false,true));
 for(const timeout_seconds of [0,1.5,3601,NaN])assert.ok(nodeIssue({...python,timeout_seconds},columns));
 assert.ok(nodeIssue({...python,code:'  '},columns));
});
test('canvas positions cannot make an otherwise valid recipe fail its coordinate limits',()=>{
 assert.deepEqual(boundedNodePosition(100001,-100001),{x:100000,y:-100000});assert.deepEqual(boundedNodePosition(NaN,Infinity),{x:0,y:0});
});

test('outlier cutoffs and replacement values are checked in the editor',()=>{
 const outlier={...step,kind:'treat_outliers',outlier_method:'percentile'};
 for(const value of [null,0,-1,50,Infinity])assert.ok(stepIssue({...outlier,outlier_limit:value},['x']));
 assert.equal(stepIssue({...outlier,outlier_limit:.5},['x']),'');
 assert.ok(stepIssue({...step,kind:'fill_missing',value:''},['x']));
 assert.equal(stepIssue({...step,kind:'fill_missing',value:'0'},['x']),'');
 assert.deepEqual(applyStepColumns(['x'],[outlier]),['x']);
});
