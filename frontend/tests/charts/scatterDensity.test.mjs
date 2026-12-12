import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import test from 'node:test';
import ts from '@typescript/typescript6';

async function moduleUrl(file,imports={}) {
 let source=await readFile(new URL(`../../src/features/charts/${file}.ts`,import.meta.url),'utf8');
 for(const [name,url] of Object.entries(imports))source=source.replace(`'./${name}'`,JSON.stringify(url));
 const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
 return `data:text/javascript;base64,${Buffer.from(js).toString('base64')}`;
}

const builderContract=await moduleUrl('builderContract');
const {scatterDensityConfig,densityCellScatterConfig,densityOverviewConfig,keepsDensityCell,withoutDensityCell}=await import(await moduleUrl('scatterDensity',{builderContract}));
const {chartQueryKey}=await import(builderContract);

const dataset={columns:[{name:'when',dtype:'TIMESTAMP',numeric:false},{name:'value',dtype:'DOUBLE',numeric:true},{name:'region',dtype:'VARCHAR',numeric:false}]};
const filter={column:'value',operator:'range',lower:0};
const scatter={kind:'scatter',x:'when',y:'value',x_type:'time',time_unit:'raw',time_zone:'Asia/Seoul',title:'Observations',bins:15,point_mode:'sample',max_points:10,group:'',size:'',filter_column:'region',filter_op:'eq',filter_value:'North',cross_filters:[filter],related_filters:[{dataset_id:'source',filters:[{column:'region',operator:'in',values:['North']}]}],relationship_revision:5};

test('single scatter switches to all-row density with the same native axes and filter scope',()=>{
 const next=scatterDensityConfig(scatter,dataset);
 assert.deepEqual(next,{...scatter,kind:'density2d',point_mode:undefined,max_points:undefined});
 assert.equal(scatterDensityConfig({...scatter,max_points:NaN},dataset)?.kind,'density2d');
 for(const patch of [{group:'region'},{size:'value'},{metric:{id:'m',version:1}},{measures:['value']},{dimensions:['value']},{time_unit:'day'},{x_type:'category'},{y:'region'},{kind:'bubble'}]){
  assert.equal(scatterDensityConfig({...scatter,...patch},dataset),null);
 }
});

test('density drill retains exact native temporal, half-open and constant predicates alongside existing filters',()=>{
 const density=scatterDensityConfig(scatter,dataset);
 const selection={label:'One cell',bounds:[[0,1],[0,1]],conditions:[
  {column:'when',operator:'range',lower:1767225600000.125,upper:1767225600000.5,upper_inclusive:false},
  {column:'value',operator:'range',lower:7,upper:7,upper_inclusive:true},
 ]};
 const next=densityCellScatterConfig(density,selection);
 assert.equal(next.kind,'scatter');
 assert.equal(next.point_mode,'full');
 assert.equal(next.max_points,undefined);
 assert.deepEqual(next.cross_filters,[filter,...selection.conditions]);
 assert.equal(next.related_filters,density.related_filters);
 assert.equal(next.filter_value,'North');
 const back=densityOverviewConfig(next,selection,density);
 assert.equal(chartQueryKey(back),chartQueryKey(density));
 assert.equal(densityCellScatterConfig({...density,cross_filters:Array(99).fill(filter)},selection),null);
 assert.equal(densityCellScatterConfig(density,{...selection,conditions:[...selection.conditions].reverse()}),null);
 assert.equal(densityCellScatterConfig(density,{...selection,conditions:[selection.conditions[0],{...selection.conditions[1],upper_inclusive:false}]}),null);
});

test('returning to overview preserves current edits and removes only the temporary cell predicates',()=>{
 const selection={label:'One cell',conditions:[{column:'when',operator:'range',lower:1,upper:2,upper_inclusive:false},{column:'value',operator:'range',lower:7,upper:8,upper_inclusive:false}]};
 for(const cross_filters of [undefined,[],[{...selection.conditions[0]}]]){
  const density={...scatter,kind:'density2d',cross_filters};
  const drill=densityCellScatterConfig(density,selection);
  const edits={...drill,title:'Updated',filter_value:'South',point_mode:'sample',max_points:20};
  assert.equal(keepsDensityCell(drill,edits),true);
  assert.deepEqual(densityOverviewConfig(edits,selection,density),{...density,title:'Updated',filter_value:'South'});
  for(const patch of [{group:'region'},{size:'value'},{kind:'bar'},{x:'value'},{metric:{id:'m',version:1}}]){
   const remapped={...edits,...patch};
   assert.equal(keepsDensityCell(drill,remapped),false);
   assert.deepEqual(withoutDensityCell(remapped,selection.conditions,density.cross_filters),{...remapped,cross_filters});
  }
 }
});
