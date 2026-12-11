import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source = await readFile(new URL('../../src/features/datasets/distribution.ts', import.meta.url), 'utf8');
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const { categoryValuePresentation,distributionColumnType,distributionRows,defaultDistributionScope,distributionBasis,filterDistributionColumns,distributionMissingPercent } = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
const base = { denominator: 10, missing_count: 2, invalid_count: 1, other_count: 0, bins: [], categories: [] };
test('numeric table retains exact boundaries and accounts for missing and invalid outside bins', () => {
  const rows = distributionRows({ ...base, kind: 'numeric', bins: [{ lower: .00001, upper: .00002, count: 3, upper_inclusive: false }, { lower: .00002, upper: .00003, count: 4, upper_inclusive: true }] });
  assert.deepEqual(rows.map(r => r.label), ['[0.00001, 0.00002)', '[0.00002, 0.00003]', 'Missing values', 'Invalid values']);
  assert.equal(rows.reduce((n,r) => n+r.count, 0), 10);
  assert.equal(rows.reduce((n,r) => n+r.percentage, 0), 100);
});
test('categorical denominator includes tail, missing and invalid with no label collision', () => {
  const rows = distributionRows({ ...base, kind: 'categorical', other_count: 3, categories: [{ value: 'Other categories', count: 2, percentage: 999 }, { value: '<img onerror=alert(1)>', count: 2, percentage: 999 }] });
  assert.equal(rows[0].role, 'value');
  assert.equal(rows[2].role, 'other');
  assert.equal(rows[1].label, '<img onerror=alert(1)>');
  assert.equal(rows[0].percentage, 20);
  assert.equal(rows.reduce((n,r) => n+r.count, 0), 10);
  assert.equal(rows.reduce((n,r) => n+r.percentage, 0), 100);
});
test('categorical labels visibly mark boundary whitespace and describe the exact value accessibly',()=>{
  const value=' \tregion\u00a0';
  const presentation=categoryValuePresentation(value);
  assert.equal(presentation.display,'␠×1⇥×1region⍽×1');
  assert.deepEqual({core:presentation.core,leading:presentation.leadingCount,trailing:presentation.trailingCount},{core:'region',leading:2,trailing:1});
  assert.equal(categoryValuePresentation('region').display,'region');
  assert.equal(categoryValuePresentation('').display,'""');
  assert.equal(categoryValuePresentation('  ').display,'␠×2');
  const long=categoryValuePresentation(`${' '.repeat(10000)}region${'\t'.repeat(10000)}`);
  assert.equal(long.display,'␠×10000region⇥×10000');
  assert.ok(long.display.length<50,'visible markers stay bounded for large whitespace runs');
  assert.equal(long.leadingCount,10000);assert.equal(long.trailingCount,10000);
});

test('explorer and expanded distribution format labels without changing selected filter values',async()=>{
  const dialog=await readFile(new URL('../../src/features/tables/CategoryDistributionDialog.tsx',import.meta.url),'utf8');
  const explorer=await readFile(new URL('../../src/features/datasets/DatasetExplorer.tsx',import.meta.url),'utf8');
  const sharedLabel=await readFile(new URL('../../src/features/datasets/categoryValueLabel.ts',import.meta.url),'utf8');
  assert.match(dialog,/categoryValuePresentation\(item\.value\)/,'the expanded category list displays boundary whitespace');
  assert.match(dialog,/aria-label=\{presentation\.accessibleLabel\}/,'the expanded category label has an accessible description');
  assert.match(dialog,/categoryValueLabel\(categoryValuePresentation\(item\.value\)\)/,'the popup uses the shared localized label formatter');
  assert.match(dialog,/onChange=\{\(\)=>choose\(item\.value\)\}/,'checkbox selection keeps the source category string');
  assert.match(dialog,/values:selected/,'the submitted filter keeps selected source values');
  assert.match(explorer,/categoryValuePresentation\(row\.label\)/,'the explorer distribution displays boundary whitespace');
  assert.match(explorer,/aria-label=\{presentation\?\.accessibleLabel\}/,'the explorer chart label has an accessible description');
  assert.match(explorer,/categoryValueLabel\(categoryValuePresentation\(row\.label\)\)/,'the explorer uses the shared localized label formatter');
  assert.match(sharedLabel,/Leading whitespace:/);assert.match(sharedLabel,/Trailing whitespace:/);
  for(const language of ['en','ko']){
    const locale=JSON.parse(await readFile(new URL(`../../src/locales/${language}.json`,import.meta.url),'utf8'));
    for(const key of ['Category value {0}; {1}.','Leading whitespace: {0}','Trailing whitespace: {0}'])assert.ok(locale[key],`${language} contains ${key}`);
  }
});
test('empty and constant numeric results stay finite and retain inclusive singleton bound', () => {
  const empty = distributionRows({ ...base, kind: 'numeric', denominator: 0, missing_count: 0, invalid_count: 0 });
  assert.ok(empty.every(row => row.percentage === 0));
  const constant = distributionRows({ ...base, kind: 'numeric', bins: [{ lower: 5, upper: 5, count: 7, upper_inclusive: true }] });
  assert.equal(constant[0].label, '[5, 5]');
});

test('default scope uses all rows through 100,000 and a 10,000 row sample above it',()=>{
  for(const rows of [0,1,10000,100000])assert.deepEqual(defaultDistributionScope(rows),{mode:'all',row_limit:10000});
  for(const rows of [100001,100000000])assert.deepEqual(defaultDistributionScope(rows),{mode:'random',row_limit:10000});
});
test('partial window labels distinguish random, head and tail without claiming chronological order',()=>{
  for(const [mode,label] of [['random','Random sample'],['first','First N rows'],['last','Last N rows']])assert.equal(distributionBasis({coverage:'partial',observation_basis:mode}),label);
  assert.equal(distributionBasis({coverage:'full',observation_basis:'random'}),'All rows');
});

test('type filtering retains source order, ordinals and original column objects',()=>{
  const columns=[{name:'value',numeric:true,dtype:'DOUBLE'},{name:'day',numeric:false,dtype:'DATE'},{name:'group',numeric:false,dtype:'VARCHAR'},{name:'nested',numeric:false,dtype:'LIST'},{name:'late',numeric:true,dtype:'DECIMAL(18,2)'}];
  const original=structuredClone(columns);
  assert.deepEqual(filterDistributionColumns(columns,'','numeric').map(item=>item.index),[0,4]);
  assert.equal(filterDistributionColumns(columns,' DAY ','temporal')[0].column,columns[1]);
  assert.equal(filterDistributionColumns(columns,'VARCHAR','categorical')[0].index,2);
  assert.equal(filterDistributionColumns(columns,'','other')[0].index,3);
  assert.equal(filterDistributionColumns(columns,'group','numeric').length,0);
  assert.deepEqual(columns,original);
});
test('distribution missing rate uses the actual observation denominator and preserves zero',()=>{
  assert.equal(distributionMissingPercent({missing_count:25,denominator:100}),25);
  assert.equal(distributionMissingPercent({missing_count:0,denominator:50}),0);
  assert.equal(distributionMissingPercent({missing_count:0,denominator:0}),null);
});


test('nested legacy columns stay other even when cached numeric flags are stale',()=>{
  for(const dtype of ['BIGINT[]','INT64[3]','DECIMAL(12,2)[]','TIMESTAMP[]','DATE[4]','LIST(INT64)','STRUCT(a INT)']){
    assert.equal(distributionColumnType({dtype,numeric:true}),'other');
  }
});


test('scalar enum category labels containing comparison or brackets are not nested types',()=>{
  for(const dtype of ["ENUM('a < b', 'c')","ENUM('[other]', 'plain')"]){
    assert.equal(distributionColumnType({dtype,numeric:false}),'categorical');
  }
});
