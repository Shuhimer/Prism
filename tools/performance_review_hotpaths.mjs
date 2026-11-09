/** Reproduce wide-table work counts against the actual committed base source. */
import {createRequire} from 'node:module';
import {execFileSync} from 'node:child_process';
import {readFile,mkdir,writeFile} from 'node:fs/promises';
import {performance} from 'node:perf_hooks';
import assert from 'node:assert/strict';
const require=createRequire(new URL('../frontend/package.json',import.meta.url));
const ts=require('typescript');
const base=process.argv[2]||'9c59e2d';
const output=process.argv[3]||'/tmp/prism-performance-hotpaths.json';
const root=new URL('../',import.meta.url);
const committed=path=>execFileSync('git',['show',`${base}:${path}`],{cwd:root,encoding:'utf8'});
const url=source=>'data:text/javascript;base64,'+Buffer.from(ts.transpileModule(source,{compilerOptions:{module:ts.ModuleKind.ESNext,target:ts.ScriptTarget.ES2022}}).outputText).toString('base64');
async function load(path,old=false){
 let source=old?committed(path):await readFile(new URL(path,root),'utf8');
 if(source.includes("'./numericCell'"))source=source.replaceAll("'./numericCell'",JSON.stringify(url(old?committed('frontend/src/features/tables/numericCell.ts'):await readFile(new URL('frontend/src/features/tables/numericCell.ts',root),'utf8'))));
 return import(url(source));
}
const before=await load('frontend/src/features/tables/tableView.ts',true),after=await load('frontend/src/features/tables/tableView.ts');
const columns=Array.from({length:300},(_,i)=>`column_${i}`),types=Object.fromEntries(columns.map(name=>[name,'DOUBLE']));
let reads=0;
const rows=Array.from({length:10000},()=>new Proxy({}, {get(_target,key){if(typeof key==='string')reads++;return 42;}}));
const expression=committed('frontend/src/features/tables/VirtualTable.tsx').match(/const kinds = (Object\.fromEntries\([^\n]+);/)[1];
const original=new Function('columns','columnTypes','suppliedRows','tableColumnKind',`return ${expression}`);
let start=performance.now();const oldKinds=original(columns,types,rows,before.tableColumnKind);const oldTime=performance.now()-start,oldReads=reads;
reads=0;start=performance.now();const newKinds=after.tableColumnKinds(columns,rows,types);const newTime=performance.now()-start;
assert.deepEqual(oldKinds,newKinds);assert.equal(oldReads,3000000);assert.equal(reads,0);
assert.equal(after.applyTableView(rows,after.emptyTableView),rows);
const oldFormat=await load('frontend/src/features/tables/numberFormat.ts',true),newFormat=await load('frontend/src/features/tables/numberFormat.ts');
const Native=Intl.NumberFormat;let constructed=0;
Intl.NumberFormat=class extends Native {constructor(...args){super(...args);constructed++;}};
try {for(let i=0;i<10000;i++)assert.equal(newFormat.formatNumber(i/3,'en-US'),oldFormat.formatNumber(i/3,'en-US'));}finally{Intl.NumberFormat=Native;}
assert.equal(constructed,1);
const report={base,rows:10000,columns:300,type_cell_reads:{before:oldReads,after:reads},type_scan_ms:{before:oldTime,after:newTime},number_cells:10000,new_number_format_instances:constructed,all_formatted_values_match:true,no_filter_reuses_rows:true,note:'Work counts are deterministic; elapsed time is a local observation, not a service latency guarantee.'};
await mkdir(new URL('.',new URL(output,'file://'+process.cwd()+'/')),{recursive:true});
await writeFile(output,JSON.stringify(report,null,2)+'\n');
console.log(JSON.stringify(report));
