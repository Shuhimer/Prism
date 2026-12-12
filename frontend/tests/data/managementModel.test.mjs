import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source = await readFile(new URL('../../src/features/datasets/managementModel.ts', import.meta.url), 'utf8');
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const { isManagedOriginal, matchingDatasets, managementPageSize, sortManagementDatasets, unpublishedSources } = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
const data = [
  {id:'source',name:'Sales',classification:'source'},
  {id:'derived',name:'Sales corrected',classification:'derived',kind:'file'},
  {id:'legacy',name:'Old sales',kind:'file'},
  {id:'join',name:'Combined',classification:'derived',kind:'join'},
];
test('mutation controls require authoritative source metadata, not a file kind', () => {
  assert.equal(isManagedOriginal(data[0]), true);
  for (const item of [...data.slice(1), undefined, {classification:'unknown'}, {kind:'file'}]) assert.equal(isManagedOriginal(item), false);
});
test('catalog retains derived and unknown assets and combines name/id search with origin', () => {
  assert.deepEqual(matchingDatasets(data,' SALES ','all').map(x=>x.id), ['source','derived','legacy']);
  assert.deepEqual(matchingDatasets(data,'sales','derived').map(x=>x.id), ['derived']);
  assert.deepEqual(matchingDatasets(data,'','unknown').map(x=>x.id), ['legacy']);
  assert.deepEqual(matchingDatasets(data,'JOIN','all').map(x=>x.id), ['join']);
  assert.equal(matchingDatasets(data,'nonexistent','all').length, 0);
  assert.ok(managementPageSize > 0 && managementPageSize <= 50);
});

test('sorting is stable and never mutates the supplied inventory', () => {
 const entries=[{id:'old',name:'Zulu',created_at:'2020-01-01'}, {id:'new',name:'Alpha',created_at:'2026-01-01'}];
 assert.deepEqual(sortManagementDatasets(entries,'newest').map(x=>x.id), ['new','old']);
 assert.deepEqual(sortManagementDatasets(entries,'name').map(x=>x.name), ['Alpha','Zulu']);
 assert.deepEqual(entries.map(x=>x.id), ['old','new']);
});

test('failed first extractions stay recoverable while published sources have no duplicate controls', () => {
 const registrations=[{id:'failed',status:'failed'}, {id:'pending',status:'running'}, {id:'published',status:'failed'}];
 const inventory=[{id:'dataset',managed_source:{id:'published'}}];
 assert.deepEqual(unpublishedSources(registrations,inventory).map(item=>item.id), ['failed','pending']);
 assert.deepEqual(unpublishedSources(registrations,[...inventory,{id:'new',managed_source:{id:'failed'}}]).map(item=>item.id), ['pending']);
});

test('origin cues use metadata and never guess formats from names', async () => {
 const {datasetOriginKind} = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
 assert.equal(datasetOriginKind({name:'sales.csv'}),'unknown');
 assert.equal(datasetOriginKind({name:'sales.xlsx',classification:'source'}),'source');
 assert.equal(datasetOriginKind({classification:'source',managed_source:{source_kind:'postgres'}}),'postgres');
 assert.equal(datasetOriginKind({classification:'derived',managed_source:{source_kind:'preparation'}}),'preparation');
 for(const operation of ['join','pivot','preparation','model']) assert.equal(datasetOriginKind({classification:'derived',lineage:{operation}}),operation);
 assert.equal(datasetOriginKind({classification:'derived'}),'derived');
 assert.equal(datasetOriginKind({managed_source:{}}),'unknown');
});

test('inventory provenance stays compact and permits long names to wrap', async () => {
 const css = await readFile(new URL('../../src/features/datasets/datasetOriginIcon.css', import.meta.url), 'utf8');
 assert.match(css,/flex:0 0 18px/);
 assert.match(css,/overflow-wrap:anywhere/);
 assert.match(css,/\.management-asset-name[^}]*min-width:0/);
 const component = await readFile(new URL('../../src/features/datasets/DatasetOriginIcon.tsx', import.meta.url), 'utf8');
 assert.match(component,/aria-label=\{label\}/);
 assert.match(component,/title=\{label\}/);
});
