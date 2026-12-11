import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
import {injectAdditionalModule} from './catalogTestSupport.mjs';

const compile=source=>ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const moduleUrl=source=>'data:text/javascript;base64,'+Buffer.from(source).toString('base64');
const policySource=injectAdditionalModule(await readFile(new URL('../../src/features/analytics/featureSelectionPolicy.ts',import.meta.url),'utf8'));
const policyUrl=moduleUrl(compile(policySource));
let availabilitySource=await readFile(new URL('../../src/features/analytics/analysisAvailability.ts',import.meta.url),'utf8');
availabilitySource=availabilitySource.replace("from './featureSelectionPolicy'",`from '${policyUrl}'`);
const {analysisColumnOptions,unavailableReason}=await import(moduleUrl(compile(availabilitySource)));
const translate=value=>`T(${value})`;

test('column option mapping preserves all options and disables wrong types or excluded roles',()=>{
 const columns=[
  {name:'numeric',dtype:'DOUBLE',numeric:true,missing:0,unique:20},
  {name:'text',dtype:'VARCHAR',numeric:false,missing:0,unique:3},
  {name:'date',dtype:'TIMESTAMP',numeric:false,missing:0,unique:20},
 ];
 const options=analysisColumnOptions(columns,undefined,'numeric',translate,new Set(['numeric']));
 assert.deepEqual(options.map(option=>option.value),['numeric','text','date']);
 assert.equal(options[0].disabledReason,translate('Already used in another input role.'));
 assert.equal(options[1].disabledReason,translate('Requires a numeric column.'));
 assert.equal(options[2].disabledReason,translate('Requires a numeric column.'));
 const categories=analysisColumnOptions(columns,undefined,'category',translate);
 assert.equal(categories[0].disabledReason,undefined);
 assert.equal(categories[1].disabledReason,undefined);
 assert.equal(categories[2].disabledReason,translate('Requires a numeric or text category column.'));
});

test('unknown or eligible metadata stays available while explicit unavailable reasons are translated',()=>{
 const columns=[
  {name:'unknown',dtype:'DOUBLE',numeric:true,missing:0,unique:10},
  {name:'eligible',dtype:'DOUBLE',numeric:true,missing:0,unique:10},
  {name:'unavailable',dtype:'DOUBLE',numeric:true,missing:0,unique:10},
  {name:'empty-reasons',dtype:'DOUBLE',numeric:true,missing:0,unique:10},
 ];
 const statuses={unknown:{status:'unknown',reasons:[]},eligible:{status:'eligible',reasons:[]},unavailable:{status:'unavailable',reasons:['Too few complete rows.','Target is constant.']},'empty-reasons':{status:'unavailable',reasons:[]}};
 const options=analysisColumnOptions(columns,statuses,'numeric',translate);
 assert.equal(options[0].disabledReason,undefined);
 assert.equal(options[1].disabledReason,undefined);
 assert.equal(options[2].disabledReason,`${translate('Too few complete rows.')} ${translate('Target is constant.')}`);
 assert.equal(options[3].disabledReason,translate('This input is not available for this method.'));
 assert.equal(unavailableReason(undefined,translate),undefined);
});

test('unavailable sample-size hints preserve zero counts and an unknown upper bound',()=>{
 const reason='Too few valid values for this input.';
 assert.equal(unavailableReason({status:'unavailable',reasons:[reason],minimum_rows:3,valid_rows_upper_bound:0},translate),
  translate('Requires at least 3 valid values; this column has 0.'));
 assert.equal(unavailableReason({status:'unavailable',reasons:[reason],minimum_rows:3,valid_rows_upper_bound:'unknown'},translate),
  translate('Requires at least 3 valid values; this column has unknown.'));
});

test('descriptive columns remain selectable when their values are constant',()=>{
 const constant={name:'constant',dtype:'INTEGER',numeric:true,missing:0,unique:1};
 const [option]=analysisColumnOptions([constant],{constant:{status:'eligible',reasons:[]}},'any',translate);
 assert.equal(option.value,'constant');
 assert.equal(option.disabledReason,undefined);
});
