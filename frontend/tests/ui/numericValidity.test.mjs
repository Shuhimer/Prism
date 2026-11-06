import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from 'typescript';
const source=await readFile(new URL('../../src/features/analytics/numericValidity.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext}}).outputText;
const {hasIncompleteNumbers,analysisValidationToken}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
test('unfinished numeric editing blocks validation while explicit auto/null remains valid',()=>{
 assert.equal(hasIncompleteNumbers({hyperparameters:{components:null,max_iter:150}}),false);
 assert.equal(hasIncompleteNumbers({hyperparameters:{components:NaN}}),true);
 assert.equal(hasIncompleteNumbers({alpha:Infinity}),true);
 assert.notEqual(analysisValidationToken('dataset',{hyperparameters:{components:null}}),analysisValidationToken('dataset',{hyperparameters:{components:NaN}}));
});
