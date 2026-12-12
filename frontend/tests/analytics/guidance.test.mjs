import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';

const graphSource=await readFile(new URL('../../src/features/analytics/guidance/guideGraph.ts',import.meta.url),'utf8');
const graphModule=await import('data:text/javascript;base64,'+Buffer.from(ts.transpileModule(graphSource,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64'));
const spec=JSON.parse(await readFile(new URL('../../src/features/analytics/analysisCatalog.generated.json',import.meta.url),'utf8')).guidance;
const {walkGuide,answerGuide,rewindGuide}=graphModule;

test('every reachable guidance question path ends at a valid result with existing method IDs',async()=>{
 const catalog=JSON.parse(await readFile(new URL('../../src/features/analytics/analysisCatalog.generated.json',import.meta.url),'utf8'));
 const methods=new Set([...catalog.categories.flatMap(group=>group.methods),...Object.keys(catalog.additional_methods)]);
 const visited=new Set();
 function visit(nodeId,path=[],answers={}){
  const node=spec.nodes[nodeId];
  assert.ok(node,`missing node ${nodeId}`);
  assert.ok(!path.includes(nodeId),`cycle: ${[...path,nodeId].join(' -> ')}`);
  visited.add(nodeId);
  if(node.kind==='result'){
   const actual=walkGuide(spec,answers);
   assert.equal(actual.node_id,nodeId,`reader path ended at ${actual.node_id}, expected ${nodeId}`);
   for(const item of node.recommendations)assert.ok(methods.has(item.method),`unknown method ${item.method} at ${nodeId}`);
   return;
  }
  assert.ok(node.options.length,`question ${nodeId} has no options`);
  for(const option of node.options)visit(option.next,[...path,nodeId],{...answers,[nodeId]:option.value});
 }
 visit(spec.start);
 assert.deepEqual([...visited].sort(),Object.keys(spec.nodes).sort());
});

test('independent, paired and unsure study-design choices lead to distinct safe branches',()=>{
 const base={goal:'compare',compare_outcome:'numeric'};
 const independent=walkGuide(spec,{...base,numeric_design:'independent',numeric_groups:'two'});
 assert.equal(independent.node_id,'numeric_two');
 assert.ok(independent.node.recommendations.some(item=>item.method==='ttest'));
 const paired=walkGuide(spec,{...base,numeric_design:'paired'});
 assert.equal(paired.node_id,'paired_conditions');
 assert.equal(paired.node.kind,'question');
 const unsure=walkGuide(spec,{...base,numeric_design:'unknown'});
 assert.equal(unsure.node_id,'clarify_design');
 assert.equal(unsure.node.status,'clarify');
 assert.ok(unsure.node.recommendations.every(item=>item.method==='descriptive'));
});

test('revising an early answer drops descendant answers and follows the new path',()=>{
 const answers={goal:'compare',compare_outcome:'numeric',numeric_design:'independent',numeric_groups:'two'};
 const revised=answerGuide(spec,answers,'numeric_design','paired');
 assert.deepEqual(revised,{goal:'compare',compare_outcome:'numeric',numeric_design:'paired'});
 assert.equal(walkGuide(spec,revised).node_id,'paired_conditions');
});

test('rewinding an answered trail preserves the original and rejects off-path nodes',()=>{
 const answers={goal:'compare',compare_outcome:'numeric',numeric_design:'independent',numeric_groups:'two'};
 const original={...answers};
 assert.deepEqual(rewindGuide(spec,answers,'goal'),{});
 assert.deepEqual(rewindGuide(spec,answers,'numeric_design'),{goal:'compare',compare_outcome:'numeric'});
 assert.deepEqual(answers,original);
 assert.throws(()=>rewindGuide(spec,answers,'association_kind'),/not on the active/);
});

test('invalid options, answers outside the active path and cycles reject',()=>{
 assert.throws(()=>walkGuide(spec,{goal:'not-an-option'}),/Unknown analysis guide answer/);
 assert.throws(()=>walkGuide(spec,{goal:'describe',compare_outcome:'numeric'}),/must follow the active path/);
 assert.throws(()=>answerGuide(spec,{goal:'describe'},'compare_outcome','numeric'),/not on the active/);
 const cyclic={version:1,start:'q',nodes:{q:{kind:'question',title:'Q',options:[{value:'loop',label:'Loop',next:'q'}]}}};
 assert.throws(()=>walkGuide(cyclic,{q:'loop'}),/Invalid analysis guide graph/);
});

test('reference and normality purposes are explicit optional branches preserving existing routes',()=>{
 assert.equal(spec.version,3);
 assert.equal(walkGuide(spec,{goal:'describe'}).node_id,'describe');
 for(const [purpose,expected] of Object.entries({proportion:['binomial_test'],categorical:['chi_square_gof'],median:['sign_test'],normality:['qq','normality']})){
  const position=walkGuide(spec,{goal:'diagnostics',reference_question:purpose});
  assert.equal(position.node.kind,'result');
  assert.deepEqual(position.node.recommendations.map(item=>item.method),expected);
  assert.ok(position.path.length<=12);
 }
 assert.match(walkGuide(spec,{goal:'diagnostics',reference_question:'normality'}).node.next_steps.join(' '),/optional, not a required gate/);
});

test('workflow reflects executable inputs without marking assumptions or inspection complete',async()=>{
 const source=await readFile(new URL('../../src/features/analytics/guidance/workflowState.ts',import.meta.url),'utf8');
 const {workflowStage}=await import('data:text/javascript;base64,'+Buffer.from(ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64'));
 assert.equal(workflowStage({busy:false,hasResult:false,checking:true,valid:true}),'configure');
 assert.equal(workflowStage({busy:false,hasResult:false,checking:false,valid:false}),'configure');
 assert.equal(workflowStage({busy:false,hasResult:false,checking:false,valid:true}),'run');
 assert.equal(workflowStage({busy:true,hasResult:false,checking:false,valid:true}),'run');
 assert.equal(workflowStage({busy:false,hasResult:true,checking:true,valid:false}),'read');
});

test('relationship form and model structure remain explicit nested questions',()=>{
 assert.equal(walkGuide(spec,{goal:'association',association_kind:'numeric'}).node_id,'association_numeric_form');
 const rank=walkGuide(spec,{goal:'association',association_kind:'numeric',association_numeric_form:'monotonic'});
 assert.deepEqual(rank.node.recommendations.map(item=>item.method),['kendall']);
 const model={goal:'modeling',modeling_design:'independent',modeling_purpose:'predict'};
 assert.equal(walkGuide(spec,{...model,prediction_outcome:'numeric'}).node_id,'prediction_predictors');
 assert.equal(walkGuide(spec,{...model,prediction_outcome:'categorical'}).node_id,'prediction_categories');
 const count={...model,prediction_outcome:'special',special_outcome:'count'};
 assert.equal(walkGuide(spec,count).node_id,'count_exposure');
 for(const exposure of ['unequal','rate','unknown']){
  const leaf=walkGuide(spec,{...count,count_exposure:exposure}).node;
  assert.equal(leaf.status,'clarify');assert.deepEqual(leaf.recommendations.map(item=>item.method),['descriptive']);
 }
 const revised=answerGuide(spec,{...count,count_exposure:'equal'},'prediction_outcome','categorical');
 assert.deepEqual(revised,{...model,prediction_outcome:'categorical'});
});

test('every service-owned guide phrase is available in Korean and English',async()=>{
 const keys=new Set();
 for(const node of Object.values(spec.nodes)){
  keys.add(node.title);if(node.help)keys.add(node.help);
  for(const option of node.options||[])keys.add(option.label);
  for(const candidate of node.recommendations||[])keys.add(candidate.reason);
  for(const text of [...(node.checks||[]),...(node.next_steps||[])])keys.add(text);
 }
 for(const language of ['ko','en']){
  const messages=JSON.parse(await readFile(new URL(`../../src/locales/${language}.json`,import.meta.url),'utf8'));
  for(const key of keys)assert.ok(typeof messages[key]==='string'&&messages[key].trim(),`${language}: ${key}`);
 }
});
