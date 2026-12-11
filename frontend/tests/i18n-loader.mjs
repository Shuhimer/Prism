import {readFileSync,readdirSync} from 'node:fs';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
import ts from '@typescript/typescript6';
const require=createRequire(import.meta.url);
const folder=new URL('../src/locales/',import.meta.url);
const packs=Object.fromEntries(readdirSync(folder).filter(f=>f.endsWith('.json')).map(f=>['./locales/'+f,{default:JSON.parse(readFileSync(new URL(f,folder),'utf8'))}]));
const source=readFileSync(new URL('../src/i18n.ts',import.meta.url),'utf8').replace("from 'react'",`from '${pathToFileURL(require.resolve('react')).href}'`).replace("import english from './locales/en.json';",`const english=${JSON.stringify(packs['./locales/en.json'].default)};`).replace(/import\.meta\.glob<.*?>\(\[[^;]+?\]\)/,`Object.fromEntries(Object.entries(${JSON.stringify(packs)}).map(([key,value])=>[key,async()=>value]))`);
export const i18nURL='data:text/javascript;base64,'+Buffer.from(ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64');
export function resolveI18n(source){return source.replace(/from ['"](?:\.\.?\/)+measurements['"]/g,`from '${measurementsURL}'`).replace(/from ['"](?:\.\.?\/)+i18n['"]/g,`from '${i18nURL}'`);}

export const measurementsURL='data:text/javascript;base64,'+Buffer.from(ts.transpileModule(readFileSync(new URL('../src/measurements.ts',import.meta.url),'utf8'),{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64');

/** Set a locale explicitly for tests that assert translated service messages. */
export async function setTestLanguage(language) {
 const i18n=await import(i18nURL);
 const oldDocument=globalThis.document, oldWindow=globalThis.window;
 try {
  globalThis.document={documentElement:{}};
  globalThis.window=new EventTarget();
  await i18n.configureLanguage(language,{language:'system',revision:0});
 } finally {
  if(oldDocument===undefined)delete globalThis.document;else globalThis.document=oldDocument;
  if(oldWindow===undefined)delete globalThis.window;else globalThis.window=oldWindow;
 }
}
