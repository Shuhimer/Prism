import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';

const options=await readFile(new URL('../../src/features/analytics/AnalysisOptions.tsx',import.meta.url),'utf8');
const analysis=await readFile(new URL('../../src/Analysis.tsx',import.meta.url),'utf8');

test('core method parameters stay directly visible while optional settings remain disclosed',()=>{
 assert.match(options,/<section className="analysis-model-parameters"[^>]*>/);
 assert.match(options,/<h3>\{t\('Model parameters and evaluation'\)\}<\/h3>/);
 assert.doesNotMatch(options,/<details open key=\{method\}>/);
 assert.match(analysis,/<details className="analysis-optional-settings">/);
 assert.match(analysis,/<PrepareAnalysisMissing[\s\S]*?onPrepared=\{onAnalyzePreparedDataset\}/);
});

test('field help uses the visible role label once and keeps its accessible help trigger',()=>{
 assert.match(analysis,/<div className="context-help"><HelpTip label=\{t\("집단 구분 열"\)\}>/);
 assert.doesNotMatch(analysis,/<div className="context-help">\{t\("집단 구분 열"\)\}<HelpTip/);
 assert.match(analysis,/<div className="context-help"><HelpTip label=\{t\('Predictors'\)\}>/);
});
