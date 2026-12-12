import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createElement} from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import ts from '@typescript/typescript6';

const source = await readFile(new URL('../../src/features/connections/SourceTypeIcon.tsx', import.meta.url), 'utf8');
let js = ts.transpileModule(source, {compilerOptions: {module: ts.ModuleKind.ESNext, jsx: ts.JsxEmit.ReactJSX}}).outputText;
js = js.replace(/import (\w+) from ['"]([^'"]+\.svg)['"];?/g, (_,name,path)=>`const ${name}=${JSON.stringify(path)};`).replace(/import ['"]\.\/sourceTypeIcon\.css['"];?/, '')
  .replace(/(['"])lucide-react\1/g, JSON.stringify(new URL('../../node_modules/lucide-react/dist/cjs/lucide-react.js', import.meta.url).href))
  .replace(/(['"])react\/jsx-runtime\1/g, JSON.stringify(new URL('../../node_modules/react/jsx-runtime.js', import.meta.url).href));
const {SourceTypeIcon, sourceTypeIcons, sourceTypeLabels, sourceTypeMetadata} = await import('data:text/javascript;base64,' + Buffer.from(js).toString('base64'));

test('registered source families have decorative icons', () => {
  for (const kind of ['postgres','mysql','mariadb','oracle','sqlserver','sqlite','duckdb','clickhouse','trino','snowflake','bigquery','athena','jdbc','s3','gcs','azure','https','sftp','iceberg','delta','rest']) {
    assert.ok(sourceTypeIcons[kind], kind);
    const html = renderToStaticMarkup(createElement(SourceTypeIcon, {kind}));
    assert.match(html, /aria-hidden="true"/);
    assert.ok(sourceTypeLabels[kind]);
    assert.match(html, sourceTypeMetadata[kind].mark ? /source-type-mark/ : /<svg/);
  }
});

test('source function icons distinguish database, API, JDBC and files with a graceful fallback', () => {
  const icon = kind => renderToStaticMarkup(createElement(SourceTypeIcon, {kind}));
  assert.match(icon('postgres'), /source-type-mark/);
  assert.match(icon('postgres'), /postgresql\.svg/);
  assert.match(icon('mysql'), /mysql\.svg/);
  assert.match(icon('duckdb'), /lucide-database-backup/);
  assert.match(icon('jdbc'), /lucide-cable/);
  assert.match(icon('rest'), /lucide-webhook/);
  assert.match(icon('https'), /lucide-file-down/);
  assert.match(icon('sftp'), /lucide-folder-sync/);
  assert.match(icon('future-source'), /lucide-plug/);
  assert.doesNotMatch(icon('postgres'), /source-type-code/);
});

test('all supported sources render distinct marks or meaningful function symbols',()=>{
 const kinds=Object.keys(sourceTypeMetadata);
 const symbols=kinds.map(kind=>renderToStaticMarkup(createElement(SourceTypeIcon,{kind})));
 assert.equal(kinds.length,21);
 assert.equal(new Set(symbols).size,kinds.length);
 for(const family of [['clickhouse','trino','snowflake'],['s3','gcs','azure'],['bigquery','athena'],['iceberg','delta']]){
  assert.equal(new Set(family.map(kind=>symbols[kinds.indexOf(kind)])).size,family.length);
 }
});
