import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from '@typescript/typescript6';
import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
let source=await readFile(new URL('../../src/components/MarkdownView.tsx',import.meta.url),'utf8');
let js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,jsx:ts.JsxEmit.ReactJSX}}).outputText;
for(const name of ['react/jsx-runtime','react-markdown','remark-gfm','react'])js=js.replaceAll(`"${name}"`,JSON.stringify(import.meta.resolve(name))).replaceAll(`'${name}'`,JSON.stringify(import.meta.resolve(name)));
js=js.replace("import './markdownView.css';", '');
const {MarkdownView:AgentMarkdown}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
test('memoized agent Markdown preserves structure and suppresses HTML, images and unsafe URLs',()=>{
 const html=renderToStaticMarkup(createElement(AgentMarkdown,{children:'## Analysis\n\n**Result** and `code`\n\n<img src="bad">\n\n![remote](https://example.com/image.png)\n\n[bad](javascript:alert%281%29)'}));
 assert.match(html,/<h2>Analysis<\/h2>/);assert.match(html,/<strong>Result<\/strong>/);assert.match(html,/<code>code<\/code>/);
 assert.doesNotMatch(html,/<img|javascript:|https:\/\/example.com/);
});

test('agent renders a pipe table, formatted cells and tasks as Markdown',()=>{
 const text='| 지표 | 값 |\n| --- | ---: |\n| **매출** | 42 |\n\n- [x] 검토 완료\n\n~~이전~~';
 const html=renderToStaticMarkup(createElement(AgentMarkdown,{children:text}));
 assert.match(html,/<table>/);
 assert.match(html,/<strong>매출<\/strong>/);
 assert.match(html,/<input[^>]+type="checkbox"[^>]*>/);
 assert.match(html,/<del>이전<\/del>/);
});


test('authored dashboard images can render while raw HTML stays inert',()=>{
 const text='![로고](https://example.com/logo.png)\n\n<img src="raw.png">';
 const html=renderToStaticMarkup(createElement(AgentMarkdown,{allowImages:true,children:text}));
 assert.match(html,/<img[^>]*src="https:\/\/example.com\/logo.png"/);
 assert.doesNotMatch(html,/<img src="raw.png"/);
});
