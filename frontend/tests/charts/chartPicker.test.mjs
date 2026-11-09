import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from 'typescript';
const url=source=>'data:text/javascript;base64,'+Buffer.from(source).toString('base64');
const compile=source=>ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
// Translate every string deliberately: service keys must never enter this path.
const localeURL=url(`let locale='ko';export const setLocale=value=>locale=value;export const t=value=>locale+':'+value;export function live(value){return new Proxy(value,{get(target,key,receiver){const item=Reflect.get(target,key,receiver);return typeof item==='string'?t(item):item&&typeof item==='object'?live(item):item;}});}`);
const catalog=await readFile(new URL('../../src/catalog.ts',import.meta.url),'utf8');
const catalogURL=url(compile(catalog.replace(/import \{[^}]+\} from 'lucide-react';/,'').replace(/icon:\s*\w+/g,'icon:null').replace("'./i18n'",JSON.stringify(localeURL))));
const purposesURL=url(compile(await readFile(new URL('../../src/features/charts/chartPurposes.ts',import.meta.url),'utf8')));
const orderURL=url(compile(await readFile(new URL('../../src/features/workbench/popularOrder.ts',import.meta.url),'utf8')));
const source=await readFile(new URL('../../src/pickerCatalog.ts',import.meta.url),'utf8');
const picker=await import(url(compile(source.replace("'./features/workbench/popularOrder'",JSON.stringify(orderURL)).replace("'./features/charts/chartPurposes'",JSON.stringify(purposesURL)).replace("'./i18n'",JSON.stringify(localeURL)).replace("'./catalog'",JSON.stringify(catalogURL)))));
const {setLocale}=await import(localeURL);
test('all 47 chart IDs stay stable while display names and groups change locale',()=>{
 const ids=picker.chartPickerItems.map(item=>item.id);
 assert.equal(new Set(ids).size,47);assert.ok(ids.includes('grouped'));
 for(const language of ['ko','en','ja']){
  setLocale(language);assert.deepEqual(picker.chartPickerItems.map(item=>item.id),ids);
  const grouped=picker.chartPickerItems.find(item=>item.id==='grouped');
  assert.ok(grouped.label.startsWith(language+':'));
  assert.ok(grouped.category.startsWith(language+':'));
 }
});

test('goal aliases remain searchable in a translated UI without mixing keyword prose into accessible descriptions',()=>{setLocale('ko');for(const item of picker.chartPickerItems){assert.ok(item.description.startsWith('ko:'));assert.ok(item.keywords.length>item.label.length);}const correlation=picker.chartPickerItems.find(item=>item.id==='heatmap');assert.match(correlation.keywords,/Pearson|correlations/);const target=picker.chartPickerItems.find(item=>item.id==='bullet');assert.match(target.keywords,/supplied target/);const diagnostic=picker.analysisPickerItems(true).find(item=>item.id==='logistic_classification');assert.match(diagnostic.keywords,/probability reliability/);assert.doesNotMatch(diagnostic.description,/Brier/);});
