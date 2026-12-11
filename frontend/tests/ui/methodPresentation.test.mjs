import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/analytics/methodPresentation.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {presentMethods,methodPurpose,analysisMethodPurposes}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
const catalog=JSON.parse(await readFile(new URL('../../src/features/analytics/analysisCatalog.generated.json',import.meta.url),'utf8'));
const items=catalog.categories.flatMap(category=>category.methods.map(id=>({id,label:`Formal ${id}`,description:`Description ${id}`,category:category.id,disabledReason:id==='normality'?'Need more rows':undefined})));
const testing=items.filter(item=>item.category==='testing');
test('all 102 methods have brief purposes and retain expanded source order',()=>{
 assert.equal(items.length,102);
 assert.deepEqual(new Set(Object.keys(analysisMethodPurposes)),new Set(items.map(item=>item.id)));
 for(const item of items){assert.ok(methodPurpose(item).length>15,item.id);assert.ok(methodPurpose(item).length<85,item.id);}
 assert.deepEqual(presentMethods(items,{value:'descriptive',expanded:true}).visible,items);
 assert.equal(methodPurpose({id:'future_model',description:'Future description'}),'Future description');
});
test('common testing methods remain directly visible in source order including unavailable choices',()=>{
 const result=presentMethods(testing,{value:'normality'});
 assert.deepEqual(result.visible.map(item=>item.id),['normality','onesample_t','ttest','paired_t','anova','chi_square','mannwhitney','bootstrap_mean_ci']);
 assert.equal(result.visible[0],testing[0]);
 assert.equal(result.visible[0].disabledReason,'Need more rows');
 assert.equal(result.hasMore,true);
 assert.deepEqual(testing.map(item=>item.id),catalog.categories.find(category=>category.id==='testing').methods);
});
test('selected specialized method remains visible alongside common methods',()=>{
 const before=presentMethods(testing,{value:'normality'});
 const after=presentMethods(testing,{value:'hotelling'});
 assert.equal(after.visible.length,before.visible.length+1);
 assert.ok(after.visible.some(item=>item.id==='hotelling'));
 for(const item of before.visible)assert.ok(after.visible.includes(item));
 assert.deepEqual(after.visible,testing.filter(item=>before.visible.includes(item)||item.id==='hotelling'));
});
test('search reaches all methods by formal label, purpose, alias, ID and category',()=>{
 for(const query of ['Formal hotelling','jointly with a reference','hotelling']){
  const result=presentMethods(testing,{value:'normality',query});
  assert.deepEqual(result.matches.map(item=>item.id),['hotelling']);
  assert.deepEqual(result.visible,result.matches);
  assert.equal(result.pinned.id,'normality');
 }
 const withAlias=items.map(item=>item.id==='hotelling'?{...item,keywords:'multivariate alias'}:item);
 assert.equal(presentMethods(withAlias,{value:'normality',query:'multivariate alias'}).matches[0].id,'hotelling');
 assert.deepEqual(presentMethods(items,{value:'normality',category:'testing'}).visible,testing);
});
test('empty search retains selected choice; future unavailable methods remain discoverable',()=>{
 const result=presentMethods(testing,{value:'hotelling',query:'no match here'});
 assert.deepEqual(result.visible,[]);
 assert.equal(result.pinned.id,'hotelling');
 const future={id:'future_model',label:'New model',description:'Future description',category:'testing',disabledReason:'Unavailable'};
 const futureItems=[...testing,future];
 assert.equal(presentMethods(futureItems,{value:'normality',query:'Future description'}).visible[0],future);
 assert.equal(presentMethods(futureItems,{value:'normality',expanded:true}).visible.at(-1),future);
});

test('one-sample sign purpose uses the reference median and logistic purpose includes multiclass',()=>{
 const sign=methodPurpose({id:'sign_test',description:''});
 assert.match(sign,/median.*reference/);
 assert.doesNotMatch(sign,/paired|before|after/);
 const logistic=methodPurpose({id:'logistic_classification',description:''});
 assert.match(logistic,/category probabilities/);
 assert.doesNotMatch(logistic,/yes\/no|binary/);
 assert.match(methodPurpose({id:'hbos',description:''}),/feature histograms/);
 assert.doesNotMatch(methodPurpose({id:'prophet',description:''}),/calendar|holiday/);
});

test('wider method previews expose additional choices in catalog order without losing the selected method',()=>{
 const compact=presentMethods(testing,{value:'normality'});
 const wide=presentMethods(testing,{value:'normality',previewLimit:12});
 assert.equal(compact.visible.length,8);
 assert.equal(wide.visible.length,12);
 for(const item of compact.visible)assert.ok(wide.visible.includes(item));
 assert.deepEqual(wide.visible,testing.filter(item=>wide.visible.includes(item)));
 const selected=testing.at(-1);
 assert.ok(presentMethods(testing,{value:selected.id,previewLimit:12}).visible.includes(selected));
 assert.deepEqual(presentMethods(testing,{value:'normality',previewLimit:100}).visible,testing);
 assert.equal(presentMethods(testing,{value:'normality',previewLimit:100}).hasMore,false);
 assert.deepEqual(presentMethods(testing,{value:'normality',previewLimit:12,query:'hotelling'}).visible.map(item=>item.id),['hotelling']);
});
