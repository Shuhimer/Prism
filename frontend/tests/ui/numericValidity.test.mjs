import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/analytics/numericValidity.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext}}).outputText;
const {hasIncompleteNumbers,analysisValidationToken}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
test('unfinished numeric editing blocks validation while explicit auto/null remains valid',()=>{
 assert.equal(hasIncompleteNumbers({hyperparameters:{components:null,max_iter:150}}),false);
 assert.equal(hasIncompleteNumbers({hyperparameters:{components:NaN}}),true);
 assert.equal(hasIncompleteNumbers({alpha:Infinity}),true);
 assert.notEqual(analysisValidationToken('dataset',{hyperparameters:{components:null}}),analysisValidationToken('dataset',{hyperparameters:{components:NaN}}));
});

const {analysisDatasetToken}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
test('logical dataset refresh and type correction invalidate preflight; equivalent metadata is stable',()=>{
 const dataset={id:'source',rows:100,managed_source:{current_version_id:'v1'},columns:[{name:'x',dtype:'DOUBLE',numeric:true,missing:0,unique:100}]};
 assert.equal(analysisDatasetToken(dataset),analysisDatasetToken(structuredClone(dataset)));
 assert.notEqual(analysisDatasetToken(dataset),analysisDatasetToken({...dataset,managed_source:{current_version_id:'v2'}}));
 assert.notEqual(analysisDatasetToken(dataset),analysisDatasetToken({...dataset,columns:[{...dataset.columns[0],dtype:'VARCHAR',numeric:false}]}));
 assert.notEqual(analysisDatasetToken(dataset),analysisDatasetToken({...dataset,rows:101}));
 assert.equal(analysisDatasetToken(null),undefined);
});
