import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';

const options=await readFile(new URL('../../src/features/analytics/AnalysisOptions.tsx',import.meta.url),'utf8');
const series=await readFile(new URL('../../src/features/analytics/SeriesReceipt.tsx',import.meta.url),'utf8');
const analysis=await readFile(new URL('../../src/Analysis.tsx',import.meta.url),'utf8');
const docs=await readFile(new URL('../../../docs/product/analytics.ko.md',import.meta.url),'utf8');
const ko=JSON.parse(await readFile(new URL('../../src/locales/ko.json',import.meta.url),'utf8'));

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

test('forecast window evidence is available in the result summary without opening run details',()=>{
 const summary=analysis.slice(analysis.indexOf('const analysisResultSummary='),analysis.indexOf('const analysisResults='));
 const runDetails=analysis.slice(analysis.indexOf('<details className="analysis-run-details">'),analysis.indexOf('</details><AnalysisNotes'));
 assert.match(summary,/<ForecastReceipt result=\{result\}\/>/);
 assert.doesNotMatch(runDetails,/<ForecastReceipt/);
 assert.match(docs,/결과 요약의 \*\*예측에 사용한 구간\*\*/);
 assert.match(series,/Forecast window · \{0\} rows/);
 assert.match(series,/cohort\.older_rows>0/);
 assert.equal(ko['Forecast window · {0} rows'],'예측에 사용한 구간 · {0}행');
 assert.equal(ko['Earlier rows excluded: {0}'],'이전 행 제외: {0}');
});
