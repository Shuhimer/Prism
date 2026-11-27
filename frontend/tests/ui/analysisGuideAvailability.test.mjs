import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';

const source=await readFile(new URL('../../src/features/analytics/guidance/AnalysisGuide.tsx',import.meta.url),'utf8');
const ko=JSON.parse(await readFile(new URL('../../src/locales/ko.json',import.meta.url),'utf8'));

test('unavailable recommendations explain the limit and do not offer a setup action',()=>{
 assert.match(source,/{reason&&dataset&&catalogReady&&<p className="guide-candidate-unavailable">\{reason\}<\/p>}/);
 assert.match(source,/{reason\?<button type="button" className="button" data-guide-method=\{candidate\.method\} disabled title=\{reason\}>\{t\('Unavailable'\)\}<\/button>:/);
 assert.match(source,/allRecommendationsUnavailable&&dataset&&catalogReady&&availableMethods\.includes\('descriptive'\)/);
 assert.match(source,/data-guide-recovery="descriptive" onClick=\{\(\)=>onChoose\('descriptive'\)\}/);
 assert.match(source,/onClick=\{\(\)=>onChoose\(method\.method\)\}/);
 assert.equal(ko.Unavailable,'사용 불가');
});
