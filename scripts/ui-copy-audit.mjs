/** Inventory every TS/TSX user-facing literal without rewriting data/API keys. */
import ts from '../frontend/node_modules/@typescript/typescript6/lib/typescript.js';
import {readdirSync,readFileSync,writeFileSync} from 'node:fs';
const files=readdirSync('frontend/src').filter(f=>/\.tsx?$/.test(f)),items=[];
for(const file of files){
 const text=readFileSync('frontend/src/'+file,'utf8');const root=ts.createSourceFile(file,text,ts.ScriptTarget.Latest,true,file.endsWith('tsx')?ts.ScriptKind.TSX:ts.ScriptKind.TS);
 function visit(node){
  if(ts.isJsxText(node)||ts.isStringLiteral(node)||ts.isNoSubstitutionTemplateLiteral(node)){
   const value=node.text.trim();if(value&&(/[가-힣]/.test(value)||ts.isJsxText(node)))items.push({file,line:root.getLineAndCharacterOfPosition(node.getStart()).line+1,text:value});
  }ts.forEachChild(node,visit);
 }visit(root);
}
writeFileSync('/tmp/prism-ui-copy-inventory.json',JSON.stringify({files:files.length,literals:items.length,items},null,2));
const banned=[/피쳐|피처/,/미배치 객체|객체 목록|선택 객체/,/열 정보|열 이름|순서 열/,/보고서 목록/,/백엔드 데이터 모델|SERVER-SIDE · PARQUET/];
const violations=items.filter(item=>banned.some(rule=>rule.test(item.text)));
console.log(JSON.stringify({files:files.length,literals:items.length,violations},null,2));if(violations.length)process.exitCode=1;
