/** One-time, AST-aware source migration. Never translates data keys or Python code. */
import ts from '../frontend/node_modules/typescript/lib/typescript.js';
import{readdirSync,readFileSync,writeFileSync}from'node:fs';
const korean=/[가-힣]/,catalog=new Set(Object.keys(JSON.parse(readFileSync('frontend/src/locales/ko.json','utf8')))),exemptions=[];
for(const file of readdirSync('frontend/src').filter(f=>/\.tsx?$/.test(f)&&f!=='i18n.ts')){
 const path='frontend/src/'+file,text=readFileSync(path,'utf8'),root=ts.createSourceFile(file,text,ts.ScriptTarget.Latest,true,file.endsWith('tsx')?ts.ScriptKind.TSX:ts.ScriptKind.TS),used=new Set();
 const source=n=>text.slice(n.getStart(root),n.end);
 const code=value=>/\b(import polars|import pandas|result\s*=|pl\.col|df\.with_columns)\b/.test(value)||value.startsWith('# df');
 function withinFunction(n){for(let p=n.parent;p;p=p.parent)if(ts.isFunctionLike(p))return true;return false;}
 function exempt(n){
  const p=n.parent;
  if((ts.isPropertyAssignment(p)||ts.isPropertySignature(p))&&p.name===n||ts.isElementAccessExpression(p)||ts.isLiteralTypeNode(p))return true;
  for(let q=p;q;q=q.parent){if(ts.isJsxAttribute(q)&&['columns','tableColumns'].includes(q.name.getText(root)))return true;if(ts.isFunctionLike(q))break;}
  return code(n.text||source(n));
 }
 function message(value){catalog.add(value);used.add('t');return `t(${JSON.stringify(value)})`;}
 function children(n,overrides=[]){const edits=[...overrides];ts.forEachChild(n,c=>{if(edits.some(e=>c.getStart(root)>=e.start&&c.end<=e.end))return;const value=rewrite(c);if(value!==source(c))edits.push({start:c.getStart(root),end:c.end,value});});let output=source(n);for(const e of edits.sort((a,b)=>b.start-a.start))output=output.slice(0,e.start-n.getStart(root))+e.value+output.slice(e.end-n.getStart(root));return output;}
 function rewrite(n){
  if(ts.isImportDeclaration(n))return source(n);
  if(ts.isCallExpression(n)&&['t','tx'].includes(n.expression.getText(root)))return source(n);
  if(ts.isTaggedTemplateExpression(n)&&n.tag.getText(root)==='tr')return source(n);
  if(ts.isJsxElement(n)||ts.isJsxFragment(n)){
   const overrides=[];let group=[];
   function flush(){if(!group.length)return;let key='',values=[];for(const child of group){if(ts.isJsxText(child))key+=child.text.replace(/\s+/g,' ');else if(child.expression){key+=`{${values.length}}`;values.push(rewrite(child.expression));}}
    key=key.trim();if(korean.test(key)){catalog.add(key);used.add(values.length?'tx':'t');overrides.push({start:group[0].getStart(root),end:group.at(-1).end,value:values.length?`{tx(${JSON.stringify(key)},[${values.join(',')}])}`:`{t(${JSON.stringify(key)})}`});}group=[];}
   for(const c of n.children){if(ts.isJsxText(c)||ts.isJsxExpression(c))group.push(c);else{flush();}}flush();return children(n,overrides);
  }
  if(ts.isPropertyAssignment(n)&&!withinFunction(n)&&korean.test(source(n.initializer))&&!code(source(n.initializer))&&(ts.isStringLiteral(n.initializer)||ts.isNoSubstitutionTemplateLiteral(n.initializer))){return `get ${source(n.name)}(){return ${rewrite(n.initializer)};}`;}
  if(ts.isStringLiteral(n)||ts.isNoSubstitutionTemplateLiteral(n)){
   if(!korean.test(n.text))return source(n);
   if(exempt(n)){exemptions.push({file,text:n.text,reason:'data key, table identity, or code'});return source(n);}
   const value=message(n.text);return ts.isJsxAttribute(n.parent)?`{${value}}`:value;
  }
  if(ts.isTemplateExpression(n)&&korean.test(n.head.text+n.templateSpans.map(s=>s.literal.text).join(''))){
   if(code(source(n))){exemptions.push({file,text:source(n),reason:'code template'});return source(n);}
   const key=n.head.text+n.templateSpans.map((s,i)=>`{${i}}`+s.literal.text).join('');catalog.add(key);used.add('tr');return 'tr'+children(n);
  }
  if(ts.isJsxText(n))return source(n);
  let output=children(n);
  if(ts.isVariableDeclaration(n)&&!withinFunction(n)&&n.initializer&&!(ts.isCallExpression(n.initializer)&&n.initializer.expression.getText(root)==='live')&&(ts.isArrayLiteralExpression(n.initializer)&&korean.test(source(n.initializer))||n.name.getText(root)==='chartPickerItems')){used.add('live');const init=rewrite(n.initializer);output=source(n).slice(0,n.initializer.getStart(root)-n.getStart(root))+`live(${init})`;}
  return output;
 }
 const edits=[];for(const statement of root.statements){const value=rewrite(statement);if(value!==source(statement))edits.push({start:statement.getStart(root),end:statement.end,value});}
 let result=text;for(const e of edits.reverse())result=result.slice(0,e.start)+e.value+result.slice(e.end);
 for(const statement of root.statements){if(ts.isImportDeclaration(statement)&&statement.moduleSpecifier.text==='./i18n'&&statement.importClause?.namedBindings&&ts.isNamedImports(statement.importClause.namedBindings))for(const item of statement.importClause.namedBindings.elements)used.delete(item.name.text);}
 if(used.size)result=`import { ${[...used].sort().join(', ')} } from './i18n';\n`+result;
 writeFileSync(path,result);
}
writeFileSync('frontend/src/locales/ko.json',JSON.stringify(Object.fromEntries([...catalog].sort().map(k=>[k,k])),null,2)+'\n');
writeFileSync('/tmp/i18n-exemptions.json',JSON.stringify(exemptions,null,2));
console.log({messages:catalog.size,exemptions:exemptions.length});
