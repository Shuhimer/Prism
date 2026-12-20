import test from 'node:test';
import assert from 'node:assert/strict';
import {i18nURL} from '../i18n-loader.mjs';
const i=await import(i18nURL);
globalThis.document={documentElement:{}};
globalThis.window=new EventTarget();
globalThis.localStorage={setItem(){},getItem(){return null;}};
test('public bootstrap starts in English before loading preferences',()=>{
 assert.equal(i.locale(),'en');
 assert.equal(i.t('저장'),'Save');
});
test('language inheritance, system variants and fallback',()=>{
 assert.equal(i.resolveLanguage('default','ja',['de-DE']),'ja');
 assert.equal(i.resolveLanguage('system','ja',['es-MX']),'es');
 assert.equal(i.resolveLanguage('default','system',['xx','pt-BR']),'pt');
 assert.equal(i.resolveLanguage('default','system',['xx']),'en');
 assert.equal(i.matchLanguage('zh_TW'),'zh-CN');
});
test('timezone inheritance and DST are preserved',()=>{
 assert.equal(i.resolveTimezone('default','Europe/Berlin','Asia/Seoul'),'Europe/Berlin');
 assert.equal(i.resolveTimezone('system','Europe/Berlin','Asia/Seoul'),'Asia/Seoul');
 assert.equal(i.resolveTimezone('UTC','Europe/Berlin','Asia/Seoul'),'UTC');
 assert.equal(i.resolveTimezone('invalid','system','UTC'),'UTC');
 const fmt=new Intl.DateTimeFormat('en',{timeZone:'America/New_York',hour:'2-digit',hourCycle:'h23'});
 assert.equal(fmt.format(new Date('2026-01-01T12:00:00Z')),'07');
 assert.equal(fmt.format(new Date('2026-07-01T12:00:00Z')),'08');
});
test('live labels and preferences change without changing user content',async()=>{
 const original={label:'대시보드'};const labels=i.live(original);
 await i.configureLanguage('en',{language:'system',timezone:'Europe/Berlin',revision:1});
 assert.equal(labels.label,'Dashboard');assert.equal(original.label,'대시보드');assert.equal(i.timezone(),'Europe/Berlin');
 assert.equal(document.documentElement.lang,'en');
 assert.equal(i.t('__proto__'),'__proto__');
 assert.ok(i.translateMessage('컬럼이 없습니다: 설정').endsWith('설정'));
 assert.notEqual(i.translateMessage('컬럼이 없습니다: 설정'),'컬럼이 없습니다: 설정');
 await i.configureLanguage('ko',{language:'system',revision:2},'Asia/Seoul');
 assert.equal(labels.label,'대시보드');assert.equal(i.timezone(),'Asia/Seoul');
 assert.deepEqual(i.tx('{0}개',[42]),[ '',42,'개']);
});

test('missing and untranslated UI labels fall back to English',()=>{
 assert.equal(i.translateLabel('저장','ja',{}),'Save');
 assert.equal(i.translateLabel('저장','ja',{'저장':'저장'}),'Save');
 assert.equal(i.translateLabel('저장','ja',{'저장':'保存'}),'保存');
 assert.equal(i.translateLabel('저장','ko',{}),'저장');
 assert.equal(i.translateLabel('__proto__','de',{}),'__proto__');
});

test('Korean catalog supports translated English navigation keys',async()=>{
 assert.equal(i.translateLabel('Regression & classification','ko',{'Regression & classification':'회귀·분류'}),'회귀·분류');
 await i.configureLanguage('ko',{language:'system',revision:3});
 assert.equal(i.t('Regression & classification'),'회귀·분류');
 assert.match(i.translateMessage('The candidate OLS training design is rank deficient (2 of 3 predictor terms). Coefficients for dependent terms may not be uniquely identifiable.'),/항 3개 중 선형 독립인 항은 2개/);
});

test('chart send controls accept canonical keys and fall back to older locale keys',async()=>{
 const oldKorean={'대시보드로 보내기':'대시보드로 보내기','보낼 대시보드':'보낼 대시보드'};
 assert.equal(i.translateLabel('Send to dashboard','ko',oldKorean),'대시보드로 보내기');
 assert.equal(i.translateLabel('Destination dashboard','ko',oldKorean),'보낼 대시보드');
 assert.equal(i.translateLabel('Send to dashboard','ja',{'대시보드로 보내기':'ダッシュボードに送信'}),'ダッシュボードに送信');
 assert.equal(i.translateLabel('Send to dashboard','ja',oldKorean),'Send to dashboard');
 await i.configureLanguage('ko',{language:'system',revision:4});
 assert.equal(i.t('Send to dashboard'),i.t('대시보드로 보내기'));
 assert.equal(i.t('Destination dashboard'),i.t('보낼 대시보드'));
});


test('column search supports older catalogs and canonical translations', async()=>{
 assert.equal(i.translateLabel('Search columns','ko',{'컬럼 검색':'컬럼 검색'}),'컬럼 검색');
 assert.equal(i.translateLabel('Search columns','ja',{'컬럼 검색':'列を検索'}),'列を検索');
 assert.equal(i.translateLabel('Search columns','ja',{'Search columns':'列検索','컬럼 검색':'列を検索'}),'列検索');
 assert.equal(i.translateLabel('Search columns','ja',{'컬럼 검색':'컬럼 검색'}),'Search columns');
 await i.configureLanguage('ko',{language:'system',revision:5});
 assert.equal(i.t('Search columns'),i.t('컬럼 검색'));
});
