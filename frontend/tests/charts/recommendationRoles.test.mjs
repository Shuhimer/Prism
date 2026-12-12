import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const compile=source=>'data:text/javascript;base64,'+Buffer.from(ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64');
const contract=compile(await readFile(new URL('../../src/features/charts/builderContract.ts',import.meta.url),'utf8'));
const source=(await readFile(new URL('../../src/features/charts/recommendationRoles.ts',import.meta.url),'utf8')).replace("'./builderContract'",JSON.stringify(contract));
const {recommendationRoles,recommendationHasChanges,visibleRecommendationRoles}=await import(compile(source));
const roles=(kind,extra={})=>recommendationRoles({kind,...extra},{x:'Category',y:'Measure'});
test('projects chart-specific roles',()=>{
 assert.deepEqual(roles('gantt').map(r=>r.key),['x','group','y','resource']);
 assert.deepEqual(roles('missingness').map(r=>r.key),['dimensions']);
 assert.deepEqual(roles('candlestick').map(r=>r.label),['Category','Measure','Low price','High price','Close price']);
 assert.deepEqual(roles('network').map(r=>r.key),['x','group','y']);
 assert.ok(!roles('line',{measures:['sales']}).some(r=>r.key==='group'));
});
test('all catalog kinds expose unique roles and preserve their values',async()=>{
 const types=await readFile(new URL('../../src/types.ts',import.meta.url),'utf8');
 const kinds=[...types.match(/export const chartKinds = \[([^\]]+)\]/)[1].matchAll(/'([^']+)'/g)].map(m=>m[1]);
 assert.equal(kinds.length,47);
 for(const kind of kinds){
  const config={kind,x:'x',y:'y',group:'g',dimensions:['d'],measures:[],aggregation:'sum'};
  const mapped=recommendationRoles(config,{});
  assert.ok(mapped.length,kind);
  assert.equal(new Set(mapped.map(r=>r.key)).size,mapped.length,kind);
  assert.ok(visibleRecommendationRoles(config,mapped).length,kind);
 }
});
test('irrelevant clears do not offer auto configuration and empty optional roles are hidden',()=>{
 const mapping=roles('missingness');
 assert.equal(recommendationHasChanges({x:'',y:'',group:''},mapping),false);
 assert.equal(recommendationHasChanges({dimensions:['a','b']},mapping),true);
 assert.equal(recommendationHasChanges({},mapping),false);
 const config={kind:'bubble',x:'x',y:'y',group:'',size:''};
 assert.deepEqual(visibleRecommendationRoles(config,recommendationRoles(config,{})).map(r=>r.key),['x','y']);
});
