import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source = await readFile(new URL('../../src/features/analytics/regressionPresentation.ts', import.meta.url), 'utf8');
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const { isRegressionCoefficientTable, regressionCoefficientTable, regressionCoefficientDetails } = await import('data:text/javascript;base64,' + Buffer.from(js).toString('base64'));
test('streamed OLS presentation keeps numeric values and exposes unusual statuses', () => {
  const table = {title:'회귀 계수', columns:['feature','coefficient','coefficient_status','coefficient_text'], rows:[
    {feature:'x',coefficient:1.23456789,coefficient_status:'finite',coefficient_text:'1.2345678900000000001'},
    {feature:'y',coefficient:null,coefficient_status:'overflow',coefficient_text:'1e999'},
    {feature:'z',coefficient:null,coefficient_status:'underflow',coefficient_text:'1e-999'},
  ]};
  const original = structuredClone(table);
  assert.equal(isRegressionCoefficientTable('regression',table),true);
  const shown = regressionCoefficientTable(table, value => `translated:${value}`);
  assert.deepEqual(shown.columns,['Feature','coefficient']);
  assert.equal(shown.rows[0].coefficient,1.23456789);
  assert.equal(shown.rows[1].coefficient,'translated:Exceeds numeric range');
  assert.equal(shown.rows[2].coefficient,'translated:Below numerical precision');
  const details = regressionCoefficientDetails(table, value => `translated:${value}`);
  assert.deepEqual(details.columns,["Feature","Numeric status","Value text"]);
  assert.equal(details.rows[0]["Value text"],"1.2345678900000000001");
  assert.equal(details.rows[1]["Value text"],"1e999");
  assert.equal(details.rows[1]["Numeric status"],"translated:Exceeds numeric range");
  assert.deepEqual(table,original);
  assert.equal(isRegressionCoefficientTable('other',table),false);
  assert.equal(isRegressionCoefficientTable('regression',{...table,columns:[...table.columns,'new_field']}),false);
});
