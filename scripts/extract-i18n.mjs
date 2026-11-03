import ts from '../frontend/node_modules/typescript/lib/typescript.js';
import{readdirSync,readFileSync,writeFileSync}from'node:fs';
const path='frontend/src/locales/ko.json',catalog=JSON.parse(readFileSync(path,'utf8'));
const original=new Set(Object.keys(catalog));
for(const file of readdirSync('frontend/src').filter(f=>/\.tsx?$/.test(f)&&f!=='i18n.ts')){
 const text=readFileSync('frontend/src/'+file,'utf8'),root=ts.createSourceFile(file,text,ts.ScriptTarget.Latest,true);
 function visit(n){
  if(ts.isCallExpression(n)&&['t','tx'].includes(n.expression.getText(root))&&n.arguments[0]&&ts.isStringLiteral(n.arguments[0]))catalog[n.arguments[0].text]??=n.arguments[0].text;
  if(ts.isTaggedTemplateExpression(n)&&n.tag.getText(root)==='tr'){
   const v=n.template;const key=ts.isNoSubstitutionTemplateLiteral(v)?v.text:v.head.text+v.templateSpans.map((s,i)=>`{${i}}`+s.literal.text).join('');catalog[key]??=key;
  }
  if(ts.isJsxAttribute(n)&&n.name.getText(root)==='columns'&&n.initializer&&ts.isJsxExpression(n.initializer)&&n.initializer.expression&&ts.isArrayLiteralExpression(n.initializer.expression))for(const v of n.initializer.expression.elements)if(ts.isStringLiteral(v)&&/[가-힣]/.test(v.text))catalog[v.text]??=v.text;
  ts.forEachChild(n,visit);
 }visit(root);
}
if(process.argv.includes('--check')){const missing=Object.keys(catalog).filter(key=>!original.has(key));if(missing.length)throw new Error('Uncatalogued UI messages: '+JSON.stringify(missing));}else writeFileSync(path,JSON.stringify(catalog,null,2)+'\n');console.log('Catalog messages:',Object.keys(catalog).length);
