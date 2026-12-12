import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const source=await readFile(new URL('../../src/features/datasets/clipboardData.ts',import.meta.url),'utf8');
const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
const {parseClipboard,clipboardCsv,clipboardFile,clipboardIssue}=await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
test('spreadsheet preserves trailing blank cells and quoted newlines',()=>{
 assert.deepEqual(parseClipboard('a\tb\n1\t\n').rows,[['a','b'],['1','']]);
 assert.deepEqual(parseClipboard('a,b\n"hello\nworld","say ""yes"""').rows,[['a','b'],['hello\nworld','say "yes"']]);
});
test('object JSON unions fields, accepts scalar values and rejects nested objects',()=>{
 const table=parseClipboard('[{"a":1},{"b":false}]');assert.equal(table.json,true);assert.deepEqual(table.rows,[['a','b'],['1',''],['','false']]);
 assert.throws(()=>parseClipboard('[{"a":{"b":1}}]'),/Nested/);
 assert.throws(()=>parseClipboard('{}'),/non-empty/);
});
test('header selection validates names and generates columns without losing first row',()=>{
 const table=parseClipboard('a,a\n1,2');assert.throws(()=>clipboardCsv(table,true),/unique/);
 assert.equal(clipboardCsv(table,false),'"Column 1","Column 2"\r\n"a","a"\r\n"1","2"');
 assert.throws(()=>clipboardCsv(parseClipboard('a,b'),true),/data row/);
});
test('malformed, oversized, and ragged data is rejected',()=>{
 for(const value of ['a,b\n1','a,b\n"incomplete,2','a,b\n"a"z,2','[1,2]'])assert.throws(()=>parseClipboard(value));
 assert.throws(()=>parseClipboard('a'.repeat(2*1024*1024+1)),/2 MiB/);

});

test('wide tables have no arbitrary column cap',()=>{
 const row=Array.from({length:1500},(_,index)=>`field_${index}`);
 const table=parseClipboard(JSON.stringify([row]));
 assert.equal(table.rows[0].length,1500);
 assert.equal(clipboardIssue(table,false),'');
});
test('sparse wide objects and millions of delimiters stop at bounded work',()=>{
 const objects=Array.from({length:1100},(_,index)=>({['field_'+index]:index}));
 assert.throws(()=>parseClipboard(JSON.stringify(objects)),/too much memory/);
 assert.throws(()=>parseClipboard(','.repeat(1_000_001)),/too much memory/);
});
test('delimiter detection ignores tabs inside quoted CSV cells',()=>{
 assert.deepEqual(parseClipboard('name,value\n"with\ttab",2').rows,[['name','value'],['with\ttab','2']]);
 assert.deepEqual(parseClipboard('"with\ttab",value\nhello,2').rows,[['with\ttab','value'],['hello','2']]);
});
test('leading JSON whitespace is accepted and original large numbers survive upload',async()=>{
 const original='  [{"id":900719925474099312345,"value":1.234567890123456789}]';
 const table=parseClipboard(original);
 assert.equal(table.json,true);
 const file=clipboardFile(table,true,'Exact');
 assert.equal(file.name,'Exact.json');
 assert.equal(await file.text(),original.trimStart());
});
test('row count uses the explicit header choice',()=>{
 const table=parseClipboard(Array.from({length:10001},(_,index)=>String(index)).join('\n'));
 assert.equal(clipboardIssue(table,true),'');
 assert.match(clipboardIssue(table,false),/10,000/);
 assert.throws(()=>parseClipboard(Array.from({length:10002},()=> 'value').join('\n')),/10,000/);
});

test('row-array CSV output and object previews keep exact numeric values', async () => {
 const input='[["id","measurement"],[900719925474099312345,1.234567890123456789]]';
 const table=parseClipboard(input);
 assert.deepEqual(table.rows[1],['900719925474099312345','1.234567890123456789']);
 assert.match(await clipboardFile(table,true,'measure').text(),/900719925474099312345/);
 const objects=parseClipboard('[{"constructor":"123","x":1.0e8},{"x":1.234567890123456789}]');
 assert.deepEqual(objects.rows,[['constructor','x'],['123','1.0e8'],['','1.234567890123456789']]);
 assert.throws(()=>parseClipboard('[{123:456}]'),/Invalid JSON/);
});
