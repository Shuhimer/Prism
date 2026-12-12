import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
const cache=new Map();
async function moduleURL(name){
 if(cache.has(name))return cache.get(name);
 let source=await readFile(new URL(`../../src/features/tables/${name}.ts`,import.meta.url),'utf8');
 if(name!=='numericCell')source=source.replaceAll("'./numericCell'",JSON.stringify(await moduleURL('numericCell')));
 const js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText;
 const url='data:text/javascript;base64,'+Buffer.from(js).toString('base64');cache.set(name,url);return url;
}
export async function loadTableModule(name){return import(await moduleURL(name));}
