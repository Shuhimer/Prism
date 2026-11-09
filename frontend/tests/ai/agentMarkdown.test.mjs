import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import ts from 'typescript';
import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
let source=await readFile(new URL('../../src/features/ai/AgentMarkdown.tsx',import.meta.url),'utf8');
let js=ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,jsx:ts.JsxEmit.ReactJSX}}).outputText;
for(const name of ['react/jsx-runtime','react-markdown','react'])js=js.replaceAll(`"${name}"`,JSON.stringify(import.meta.resolve(name))).replaceAll(`'${name}'`,JSON.stringify(import.meta.resolve(name)));
const {AgentMarkdown}=await import('data:text/javascript;base64,'+Buffer.from(js).toString('base64'));
test('memoized agent Markdown preserves structure and suppresses HTML, images and unsafe URLs',()=>{
 const html=renderToStaticMarkup(createElement(AgentMarkdown,{children:'## Analysis\n\n**Result** and `code`\n\n<img src="bad">\n\n![remote](https://example.com/image.png)\n\n[bad](javascript:alert%281%29)'}));
 assert.match(html,/<h2>Analysis<\/h2>/);assert.match(html,/<strong>Result<\/strong>/);assert.match(html,/<code>code<\/code>/);
 assert.doesNotMatch(html,/<img|javascript:|https:\/\/example.com/);
});
