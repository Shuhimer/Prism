import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
const source=await readFile(new URL('../../src/features/ai/AgentQuestion.tsx',import.meta.url),'utf8');
let js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,jsx:ts.JsxEmit.ReactJSX}}).outputText;
js=js.replace('"react/jsx-runtime"',JSON.stringify(import.meta.resolve('react/jsx-runtime'))).replace("import { t } from '../../i18n';",'const t = x => x;').replace("import { AgentMarkdown } from './AgentMarkdown';",'const AgentMarkdown = ({children}) => children;');
const {AgentQuestion}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
test('approval displays literal operation and arguments with explicit decisions',()=>{
 const answers=[]; const props={question:{id:'approval-1',question:'reports.save',reason:'{"name":"<img src=x>"}',options:['Approve','Reject']},busy:false,onAnswer:x=>answers.push(x),onWrite(){},onDismiss(){}};
 const html=renderToStaticMarkup(createElement(AgentQuestion,props));
 assert.match(html,/reports\.save/); assert.match(html,/&lt;img src=x&gt;/); assert.doesNotMatch(html,/Recommended|Write my own answer|<img/);
 const tree=AgentQuestion(props); const buttons=tree.props.children.at(-1).props.children; buttons[0].props.onClick(); buttons[1].props.onClick(); assert.deepEqual(answers,['Approve','Reject']);
});

test('connection test approval uses the settings action label',()=>{
 const question={id:'approval-1',question:'connections.test',reason:'{"identifier":"example"}',options:['Approve','Reject']};
 const html=renderToStaticMarkup(createElement(AgentQuestion,{question}));
 assert.match(html,/<strong>Test connection<\/strong>/);
});
