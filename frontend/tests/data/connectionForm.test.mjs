import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from 'typescript';
const source = await readFile(new URL('../../src/features/connections/connectionForm.ts', import.meta.url), 'utf8');
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
const { draftFor, connectionPayload } = await import(`data:text/javascript;base64,${Buffer.from(js).toString('base64')}`);
const type={kind:'postgres',fields:[{key:'dsn',type:'secret',required:true},{key:'tables',type:'lines',required:true},{key:'config',type:'json'}]};
test('missing credentials and invalid timeout rejected before save',()=>{
 const draft={...draftFor(),alias:'sales',values:{tables:'public.orders'}};
 assert.throws(()=>connectionPayload(draft,type),/required/);
 draft.values.dsn='postgresql://reader:secret@host/db';
 for(const timeout of ['0','3601','abc','1.5'])assert.throws(()=>connectionPayload({...draft,timeout},type),/Timeout/);
 assert.equal(connectionPayload(draft,type).timeout_seconds,60);
});
test('saved credentials remain write-only while edits preserve presence',()=>{
 const draft=draftFor({alias:'sales',kind:'postgres',settings:{tables:['public.a','public.b']},credential_fields:['dsn'],revision:4,timeout_seconds:120,enabled:true,origin:'managed'});
 assert.equal(draft.values.dsn,undefined);
 assert.deepEqual(connectionPayload(draft,type).secrets,{});
 assert.deepEqual(connectionPayload(draft,type).settings.tables,['public.a','public.b']);
 draft.values.dsn='new credential';assert.deepEqual(connectionPayload(draft,type).secrets,{dsn:'new credential'});
});
test('advanced JSON has to be an object and unsafe aliases rejected',()=>{
 const draft={...draftFor(),alias:'sales',stored:['dsn'],values:{tables:'public.a',config:'[]'}};
 assert.throws(()=>connectionPayload(draft,type),/JSON/);
 draft.values.config='{"region":"seoul"}';
 assert.deepEqual(connectionPayload(draft,type).settings.config,{region:'seoul'});
 assert.throws(()=>connectionPayload({...draft,alias:'../../secret'},type),/name/);
});
test('driver port and credential length are checked before save',()=>{
 const draft={...draftFor(undefined,'sftp'),alias:'files',values:{port:'65536'}};
 const fields={kind:'sftp',fields:[{key:'port',type:'number'},{key:'password',type:'secret'}]};
 assert.throws(()=>connectionPayload(draft,fields),/Port must be between 1 and 65535/);
 draft.values.port='22';assert.equal(connectionPayload(draft,fields).settings.port,22);
 draft.values.password='x'.repeat(16385);assert.throws(()=>connectionPayload(draft,fields),/length/);
});
const restType={kind:'rest',fields:[{key:'tables',type:'lines',required:true},{key:'resources',type:'json',required:true},{key:'base_url',type:'text',required:true},{key:'token',type:'secret'},{key:'max_pages',type:'number'}]};
test('REST resource rows derive allowlist and paths while preserving existing settings',()=>{
 const draft=draftFor({alias:'api',kind:'rest',settings:{tables:['orders'],resources:{orders:'/orders'},base_url:'https://example.com',max_pages:3},credential_fields:['token'],revision:2,timeout_seconds:45,enabled:true});
 assert.deepEqual(draft.restResources,[{name:'orders',path:'/orders'}]);draft.restResources.push({name:'customers',path:'/customers'});
 const payload=connectionPayload(draft,restType);assert.deepEqual(payload.settings,{tables:['orders','customers'],resources:{orders:'/orders',customers:'/customers'},base_url:'https://example.com',max_pages:3});assert.deepEqual(payload.secrets,{});assert.equal(payload.revision,2);
});
test('REST rows reject duplicate names and incomplete or unsafe paths',()=>{
 const draft={...draftFor(undefined,'rest'),alias:'api',values:{base_url:'https://example.com'}};assert.throws(()=>connectionPayload(draft,restType),/name and path/);
 draft.restResources=[{name:'orders',path:'/orders'},{name:'orders',path:'/other'}];assert.throws(()=>connectionPayload(draft,restType),/unique/);
 for(const path of ['https://other.com/x','//other.com/x','/../private','/orders?token=x','/orders#x']){draft.restResources=[{name:'orders',path}];assert.throws(()=>connectionPayload(draft,restType),/relative resource/);}
});
test('REST configurations with extra mappings round-trip unchanged',()=>{
 const row={alias:'api',kind:'rest',settings:{tables:['orders'],resources:{orders:'/orders',extra:'/extra'},base_url:'https://example.com'},credential_fields:[],revision:1,timeout_seconds:60,enabled:true};const draft=draftFor(row);assert.equal(draft.restResources,undefined);assert.deepEqual(connectionPayload(draft,restType).settings,row.settings);
});
