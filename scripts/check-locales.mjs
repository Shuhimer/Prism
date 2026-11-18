import {readFileSync,readdirSync} from 'node:fs';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
execFileSync(process.execPath,['scripts/extract-i18n.mjs','--check'],{stdio:'inherit',cwd:new URL('../',import.meta.url)});
const folder=new URL('../frontend/src/locales/',import.meta.url);
const english=JSON.parse(readFileSync(new URL('en.json',folder),'utf8'));
const ko=JSON.parse(readFileSync(new URL('ko.json',folder),'utf8'));
const expected=['ko','en','ja','zh-CN','de','es','fr','pt','ru','ar','hi','it'];
const placeholders=value=>[...value.matchAll(/\{\d+\}/g)].map(v=>v[0]).sort();
for(const lang of expected){
 const messages=JSON.parse(readFileSync(new URL(lang+'.json',folder),'utf8'));
 if(lang==='en')for(const value of Object.values(messages))assert.ok(!/[가-힣]/.test(value),'English fallback must not contain Korean UI text');
 assert.deepEqual(Object.keys(messages).sort(),Object.keys(ko).sort(),`${lang}: catalog keys`);
 for(const [key,value] of Object.entries(messages)){
  assert.ok(typeof value==='string'&&value.trim(),`${lang}: empty ${key}`);
  // Statistical interpretation message IDs use the English template as their format contract.
  const template = /^interpretation[A-Z]/.test(key) ? english[key] : key;
  assert.deepEqual(placeholders(value),placeholders(template),`${lang}: placeholders ${key}`);
 }
}
console.log(`${expected.length} complete catalogs; ${Object.keys(ko).length} messages each; placeholders intact`);
