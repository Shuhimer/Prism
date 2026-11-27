import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';

const read=path=>readFile(new URL(`../../src/${path}`,import.meta.url),'utf8');
const compact=source=>source.replace(/\s+/g,'');

test('single-step preparation keeps its operation selector outside collapsed step actions',async()=>{
 const source=compact(await read('DataPreparation.tsx'));
 const selector=source.indexOf('{steps.length===1&&<divclassName="prepare-single-step-operation">{operationField}</div>}');
 const actions=source.indexOf('<detailsclassName="prepare-step-tools"open={steps.length>1}>');
 assert.ok(selector>=0&&actions>selector,'single-step operation control renders before the optional action disclosure');
 assert.ok(source.includes('{steps.length>1&&operationField}'),'multi-step operation selectors stay with their visible step settings');
 assert.ok(source.includes('<HelpTiplabel={t("Workflowhelp")}>'),'workflow guidance is available from a contextual help tip');
 assert.ok(!source.includes('<detailsclassName="prepare-help">'),'short workflow instructions are not buried in a disclosure');
 assert.ok(source.includes('<HelpTiplabel={t(\'Pythonexecution\')}>'),'Python constraints are available beside the editor');
});

test('SQL setup guidance is concise while query and test controls remain available',async()=>{
 const sql=compact(await read('features/connections/SqlDatasetForm.tsx'));
 assert.ok(sql.includes("t('ChooseatableorwriteSQL.')"),'the visible setup note is short');
 assert.ok(sql.includes('<HelpTiplabel={t(\'SQLsetup\')}>'),'the full sequence is available on demand');
 assert.ok(sql.includes("t('TestSQL')")&&sql.includes("t('Reviewregistration')"),'test and registration actions remain direct controls');
 const settings=compact(await read('features/connections/ConnectionSettings.tsx'));
 const help=settings.indexOf('<detailsclassName="connection-help">');
 const end=settings.indexOf('</details>',help);
 const actions=settings.indexOf('<divclassName="connection-actions">');
 assert.ok(help>=0&&end>help&&actions>end,'technical connection details stay optional while save/test actions remain outside them');
});

test('exploration methodology and relationship caveats sit beside the related controls',async()=>{
 const explorer=compact(await read('features/datasets/DatasetExplorer.tsx'));
 assert.ok(explorer.includes("t('Analyzedrows')")&&explorer.includes('<HelpTiplabel={t(\'Distributionscope\')}>'),'distribution scope guidance is adjacent to analyzed-row evidence');
 const keyEvidence=compact(await read('features/relationships/KeyEvidence.tsx'));
 assert.ok(keyEvidence.includes('<HelpTiplabel={t(\'Checkmatchingkeys\')}>'),'sample limits are explained beside key inspection');
 const model=compact(await read('features/relationships/RelationshipModel.tsx'));
 assert.ok(model.includes('<HelpTiplabel={t(\'관계유형\')}>'),'relationship cardinality has nearby guidance');
 assert.ok(model.includes('className="relation-mapping-actions"'),'mapping apply/cancel controls are present outside dataset management details');
});

test('dataset context stays secondary while modeler tabs and SQL controls remain direct',async()=>{
 const context=compact(await read('DatasetContext.tsx'));
 assert.ok(context.includes('<DetailSectiontitle={t("Preparationinputs")}'),'preparation input provenance is available in a titled detail section');
 assert.ok(context.includes('inputs.some(v=>v.status!==\'unchanged\')&&<pclassName="context-statuswarning"'),'input changes remain announced outside the optional provenance disclosure');
 assert.ok(context.includes('<DetailSectionclassName="dataset-semantics"title={t("Datameaningandunits")}'),'declared data meaning is clearly an optional context section');
 const modeler=compact(await read('Modeler.tsx'));
 assert.ok(modeler.includes('<divclassName="segmented">'),'prepare/join/pivot/connection entry tabs stay visible');
 assert.ok(modeler.includes('sqlConnection?<SqlDatasetForm'),'the SQL editor is rendered directly in the selected connection flow');
 assert.ok(modeler.indexOf('sqlConnection?<SqlDatasetForm')<modeler.indexOf('<detailsclassName="panelmanaged-source"'),'the SQL editor is not nested in the optional source-registration disclosure');
});

test('new short guidance labels have English and Korean translations',async()=>{
 for(const language of ['en','ko']){
  const messages=JSON.parse(await readFile(new URL(`../../src/locales/${language}.json`,import.meta.url),'utf8'));
  for(const key of ['Choose a table or write SQL.','SQL setup','Python execution','df is the prior node result as a Polars LazyFrame. Assign the output table to result. The read-only source file is /input/source.parquet. Network access and package installation are unavailable; use lazy Polars operations for large datasets.']){
   assert.ok(typeof messages[key]==='string'&&messages[key].trim(),`${language} has ${key}`);
  }
 }
});
