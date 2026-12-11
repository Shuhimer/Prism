import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import test from 'node:test';
import ts from '@typescript/typescript6';

const source=new URL('../../src/features/analytics/',import.meta.url);
const catalog=JSON.parse(await readFile(new URL('analysisCatalog.generated.json',source),'utf8'));
async function loadGuidance(name){
  const file=await readFile(new URL(`guidance/${name}.ts`,source),'utf8');
  const js=ts.transpileModule(file,{compilerOptions:{target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.ESNext}}).outputText;
  return import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
}
const {categoryPurposes,exploredGuideColumn}=await loadGuidance('purposeEntry');
const {walkGuide}=await loadGuidance('guideGraph');

test('every category offers applicable purposes in addition to its method catalog',()=>{
  for(const category of catalog.categories){
    const shortcuts=categoryPurposes[category.id];
    assert.ok(shortcuts?.length>0&&shortcuts.length<=2,category.id);
    for(const action of shortcuts){
      if(action.method){
        assert.ok(category.methods.includes(action.method),`${category.id} cannot launch ${action.method}`);
      }else{
        const position=walkGuide(catalog.guidance,action.answers);
        assert.equal(position.path.at(-1).label,action.label,'each shortcut explicitly names the choice it records');
      }
    }
  }
});

test('purposes leave study design, outcome type, and column roles to the analyst',()=>{
  const compare=categoryPurposes.testing.find(item=>item.answers.goal==='compare');
  const next=walkGuide(catalog.guidance,compare.answers);
  assert.equal(next.node_id,'compare_outcome');
  assert.deepEqual(next.answers,{goal:'compare'});
  for(const category of ['prediction','classification']){
    const design=walkGuide(catalog.guidance,categoryPurposes[category][0].answers);
    assert.equal(design.node_id,'modeling_design');
  }
  const [unusual,change]=categoryPurposes.anomalies.map(item=>walkGuide(catalog.guidance,item.answers));
  assert.equal(unusual.node_id,'structure_unusual');
  assert.equal(change.node_id,'time_change');
});

test('only an explicitly inspected, still-present column on the same dataset is handed off',()=>{
  const dataset={id:'study',columns:[{name:'height'},{name:'group'}]};
  const focus={datasetId:'study',selection:'explicit',tab:'distribution',column:'group'};
  assert.equal(exploredGuideColumn(dataset,focus),'group');
  for(const changed of [
    {datasetId:'other'},{selection:'default'},{selection:'none'},{tab:'preview'},{column:'removed'},
  ])assert.equal(exploredGuideColumn(dataset,{...focus,...changed}),undefined);
  assert.equal(exploredGuideColumn(null,focus),undefined);
  assert.equal(exploredGuideColumn(dataset),undefined);
});
