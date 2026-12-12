import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const compile=source=>'data:text/javascript;base64,'+Buffer.from(ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64');
const {chartKinds}=await import(compile((await readFile(new URL('../../src/types.ts',import.meta.url),'utf8')).replace("import { t } from './i18n';",'const t=value=>value;')));
const {chartGuidance}=await import(compile(await readFile(new URL('../../src/features/charts/chartGuidance.ts',import.meta.url),'utf8')));

test('every supported chart has native data requirements and an interpretation cue',()=>{
 assert.equal(chartKinds.length,47);
 assert.deepEqual(Object.keys(chartGuidance).sort(),[...chartKinds].sort());
 for(const kind of chartKinds){
  assert.ok(chartGuidance[kind].inputs.length>40,`${kind}: data requirement`);
  assert.ok(chartGuidance[kind].read.length>40,`${kind}: reading cue`);
 }
});

test('guidance distinguishes commonly confused native computations',()=>{
 assert.match(chartGuidance.heatmap.inputs,/correlations/);
 assert.match(chartGuidance.matrix_heatmap.inputs,/aggregate/);
 assert.match(chartGuidance.density2d.read,/counts observations/);
 assert.match(chartGuidance.kde.read,/not a count/);
 assert.match(chartGuidance.percent_stacked.read,/100%/);
 assert.match(chartGuidance.stacked_area.read,/band thickness/);
 assert.match(chartGuidance.combo.read,/left axis.*right axis/);
 assert.match(chartGuidance.dumbbell.read,/B minus.*A/);
 assert.match(chartGuidance.bland_altman.read,/not confidence intervals/);
 assert.match(chartGuidance.forest.read,/no interval is fitted/);
 assert.match(chartGuidance.sankey.inputs,/acyclic/);
 assert.match(chartGuidance.network.read,/not measured distance or causation/);
 assert.match(chartGuidance.qq.read,/not a normality test/);
 assert.match(chartGuidance.pacf.read,/not zero/);
 assert.match(chartGuidance.missingness.read,/NULL values only/);
});

const localizedSource=(await readFile(new URL('../../src/features/charts/localizedChartOptions.ts',import.meta.url),'utf8')).replace(/^import .*;$/gm,'');
const {chartOption:localizedChartOption}=await import(compile("const t=value=>'translated:'+value;const buildOptions=(_config,payload)=>payload;\n"+localizedSource));
test('native correlation axes identify numeric dimensions while diagnostic matrix labels remain intact',()=>{
 const native=localizedChartOption({kind:'heatmap'},{x_label:'month',y_label:'revenue'});
 assert.equal(native.x_label,'translated:Numeric columns');assert.equal(native.y_label,'translated:Numeric columns');
 const diagnostic={x_label:'Predicted class',y_label:'Observed class',value_format:'count'};
 assert.deepEqual(localizedChartOption({kind:'heatmap'},diagnostic),diagnostic);
 const named={x_label:'explicit x',y_label:'explicit y',x_name:'Reference',y_name:'Comparison'};
 assert.deepEqual(localizedChartOption({kind:'heatmap'},named),named);
});
