import {resolveI18n,setTestLanguage} from '../i18n-loader.mjs';
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from '@typescript/typescript6';

await setTestLanguage('ko');

async function load() {
  globalThis.window = { location: { origin: 'http://prism.test', search: '' } };
  const helper = ts.transpileModule(await readFile(new URL('../../src/features/home/workspaceUrl.ts', import.meta.url), 'utf8'), { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
  const helperURL = 'data:text/javascript;base64,' + Buffer.from(helper).toString('base64');
  let source = await readFile(new URL('../../src/api.ts', import.meta.url), 'utf8');
  source = source.replace("'./features/home/workspaceUrl'", JSON.stringify(helperURL));
  const numberSource = ts.transpileModule(await readFile(new URL('../../src/features/tables/numberFormat.ts', import.meta.url), 'utf8'), { compilerOptions: { module: ts.ModuleKind.ESNext } }).outputText;
  source = source.replace("'./features/tables/numberFormat'", JSON.stringify('data:text/javascript;base64,' + Buffer.from(numberSource).toString('base64')));
  const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
  return import(`data:text/javascript;base64,${Buffer.from(resolveI18n(js) + `\n//${Math.random()}`).toString('base64')}`);
}
const tick = () => new Promise(resolve => setTimeout(resolve, 0));
const json = (value, status = 200, headers = {}) => new Response(JSON.stringify(value), { status, headers });

test('managed refresh returns the durable Job rather than unwrapping it as a dataset', async () => {
  const { api } = await load();
  const calls = [];
  globalThis.fetch = async url => { calls.push(url); return json({ id: 'refresh1', status: 'queued' }, 202); };
  assert.deepEqual(await api('/managed-sources/stable/refresh', { method: 'POST' }), { id: 'refresh1', status: 'queued' });
  assert.deepEqual(calls, ['/api/managed-sources/stable/refresh']);
});

test('connector imports preserve the Job contract used by the modeler', async () => {
  const { api } = await load();
  globalThis.fetch = async () => json({ id: 'import1', status: 'queued' }, 202);
  assert.deepEqual(await api('/connectors/sql', { method: 'POST' }), { id: 'import1', status: 'queued' });
});

test('interactive queue caps in-flight work at four and removes abandoned requests', async () => {
  const { api } = await load();
  const pending = [];
  const called = [];
  globalThis.fetch = async url => { called.push(url); return new Promise(resolve => pending.push(() => resolve(json({ ok: true })))); };
  const controllers = Array.from({ length: 6 }, () => new AbortController());
  const requests = controllers.map((controller, i) => api(`/datasets/${i}/chart`, { signal: controller.signal }));
  const aborted = assert.rejects(requests[4], { name: 'AbortError' });
  await tick();
  assert.equal(called.length, 4);
  controllers[4].abort();
  await aborted;
  pending.shift()();
  await tick();
  assert.equal(called.length, 5);
  assert.ok(called.includes('/api/datasets/5/chart'));
  assert.ok(!called.includes('/api/datasets/4/chart'));
  pending.splice(0).forEach(resolve => resolve());
  await Promise.all(requests.filter((_, i) => i !== 4));
});

for (const endpoint of ['chart','distribution']) {
test(`abandoned submitted ${endpoint} is cancelled on server and releases its slot`, async () => {
  const { api } = await load();
  const calls = [];
  globalThis.fetch = async (url, init) => {
    calls.push([url, init?.method]);
    return url.endsWith('/cancel') ? json({ status: 'cancelled' }) : json({ id: 'job1', status: 'running' }, 202);
  };
  const controller = new AbortController();
  const pending = api(`/datasets/a/${endpoint}`, { signal: controller.signal });
  const rejected = assert.rejects(pending, { name: 'AbortError' });
  await tick();
  controller.abort();
  await rejected;
  assert.ok(calls.some(([url, method]) => url === '/api/jobs/job1/cancel' && method === 'POST'));
});
}

test('cancelled is terminal and HTTP errors expose status', async () => {
  const { api, waitJob, ApiError } = await load();
  await assert.rejects(waitJob({ id: 'x', status: 'cancelled' }), /취소/);
  globalThis.fetch = async () => json({ detail: 'conflict' }, 409);
  await assert.rejects(api('/dashboards/x'), error => error instanceof ApiError && error.status === 409);
});

test('429 receives bounded retry and eventually succeeds', async () => {
  const { api } = await load();
  let count = 0;
  globalThis.fetch = async () => ++count === 1 ? json({ detail: 'busy' }, 429, { 'Retry-After': '.001' }) : json({ ok: true });
  assert.deepEqual(await api('/datasets/a/chart'), { ok: true });
  assert.equal(count, 2);
});

test('completed jobs preserve server queue and execution diagnostics',async()=>{
 const {waitJob}=await load();
 const {measurementsURL}=await import('../i18n-loader.mjs');
 const {readMeasurements}=await import(measurementsURL);
 await waitJob({id:'timed',status:'succeeded',result:{measurements:{worker_queue_ms:12,worker_execute_ms:34,submission_to_attempt_ms:56}}});
 const rows=readMeasurements();
 assert.ok(rows.some(r=>r.phase==='server_worker_queue'&&r.milliseconds===12));
 assert.ok(rows.some(r=>r.phase==='server_worker_execute'&&r.milliseconds===34));
 assert.ok(rows.some(r=>r.phase==='server_submission_to_attempt'&&r.milliseconds===56));
});

test('a short job is observed after 250 ms without an extra immediate status request',async context=>{
 const {waitJob}=await load();const calls=[];
 globalThis.fetch=async url=>{calls.push(url);return json({id:'fast',status:'succeeded',result:{value:{ok:true}}});};
 context.mock.timers.enable({apis:['setTimeout']});
 const pending=waitJob({id:'fast',status:'queued'});
 context.mock.timers.tick(249);assert.equal(calls.length,0);
 context.mock.timers.tick(1);
 assert.equal((await pending).status,'succeeded');
 assert.deepEqual(calls,['/api/jobs/fast']);
});

test('job polling backs off for unchanged status and resets promptly when work starts',async context=>{
 const {waitJob}=await load();const calls=[],statuses=['queued','running','running','succeeded'];
 globalThis.fetch=async url=>{calls.push(url);return json({id:'progress',status:statuses.shift()});};
 context.mock.timers.enable({apis:['setTimeout']});
 const pending=waitJob({id:'progress',status:'queued'});
 const flush=async()=>{for(let i=0;i<30;i++)await Promise.resolve();};
 for(const [index,interval] of [250,400,250,400].entries()){
   context.mock.timers.tick(interval-1);await flush();assert.equal(calls.length,index);
   context.mock.timers.tick(1);await flush();assert.equal(calls.length,index+1);
 }
 assert.equal((await pending).status,'succeeded');
});


test('API scope follows this tab and explicit home selections, never a shared cookie', async () => {
  const { api } = await load();
  const calls=[];
  globalThis.fetch=async url=>{calls.push(url);return json([]);};
  window.location.search='?view=work&workspace=research';
  await api('/datasets');
  await api('/dashboards?__workspace=sales');
  assert.deepEqual(calls,['/api/datasets?__workspace=research','/api/dashboards?__workspace=sales']);
});

test('long auxiliary jobs retain a bounded lane while dashboard queries proceed', async () => {
  const { api } = await load();
  const calls=[];
  globalThis.fetch=async url=>{
    calls.push(url);
    if(url.endsWith('/cancel'))return json({status:'cancelled'});
    if(url.includes('agent-insight'))return json({id:'slow',status:'running'},202);
    return json({ok:true});
  };
  const controllers=Array.from({length:3},()=>new AbortController());
  const requests=controllers.map((controller,i)=>api(`/datasets/${i}/agent-insight`,{signal:controller.signal}));
  const rejected=requests.map(request=>assert.rejects(request,{name:'AbortError'}));
  try {
    await tick();
    assert.equal(calls.filter(url=>url.includes('agent-insight')).length,2);
    assert.deepEqual(await api('/datasets/visual/chart'),{ok:true});
    assert.ok(calls.includes('/api/datasets/visual/chart'));
    assert.ok(!calls.includes('/api/datasets/2/agent-insight'));
  } finally {
    controllers.forEach(controller=>controller.abort());
    await Promise.all(rejected);
  }
});

test('pre-admission queue capacity 503 retries the same POST and succeeds once', async () => {
  const { api, post } = await load();
  const calls=[];
  globalThis.fetch=async (url, init)=>{
    calls.push([url,init.method,init.body]);
    return calls.length===1 ? json({detail:'queue full'},503,{'Retry-After':'.001','X-Prism-Error-Code':'queue_capacity'}) : json({id:'admitted',status:'queued'},202);
  };
  const payload={method:'descriptive',features:['amount']};
  assert.deepEqual(await api('/datasets/a/analysis?background=true',post(payload)),{id:'admitted',status:'queued'});
  assert.equal(calls.length,2);
  assert.deepEqual(calls[0],calls[1]);
});

test('unmarked service unavailable is not retried for mutations', async () => {
  const { api, post } = await load();
  let count=0;
  globalThis.fetch=async ()=>{count++;return json({detail:'worker failed'},503,{'Retry-After':'2'});};
  await assert.rejects(api('/datasets/a/analysis?background=true',post({method:'descriptive'})),error=>error.status===503);
  assert.equal(count,1);
});

test('queue capacity retries are bounded and preserve the final error code', async () => {
  const { api, post } = await load();
  let count=0;
  globalThis.fetch=async ()=>{count++;return json({detail:'queue full'},503,{'Retry-After':'.001','X-Prism-Error-Code':'queue_capacity'});};
  await assert.rejects(api('/datasets/a/analysis?background=true',post({method:'descriptive'})),error=>error.status===503&&error.code==='queue_capacity');
  assert.equal(count,5);
});

for (const summaryPath of ['/datasets/demo/distribution','/shared-dashboards/grant/widgets/table/distribution']) {
 test(`pending header summaries do not occupy the row query lane: ${summaryPath}`,async()=>{
  const {api}=await load(),calls=[];
  globalThis.fetch=(url,init)=>{
   calls.push(url);
   if(url.includes('/distribution'))return new Promise((resolve,reject)=>init.signal.addEventListener('abort',()=>reject(new DOMException('Aborted','AbortError')),{once:true}));
   return Promise.resolve(json({rows:[{value:123}],total_rows:1000000}));
  };
  const controllers=Array.from({length:3},()=>new AbortController());
  const work=controllers.map(controller=>api(summaryPath,{method:'POST',signal:controller.signal}));
  const settled=Promise.allSettled(work);
  try{
   await tick();assert.equal(calls.filter(url=>url.includes('/distribution')).length,2);
   const rows=await api('/datasets/demo/query',{method:'POST'});
   assert.equal(rows.rows[0].value,123);
   assert.equal(calls.filter(url=>url.includes('/distribution')).length,2);
  }finally{controllers.forEach(controller=>controller.abort());await settled;}
 });
}

test('metadata fan-out is bounded independently and abandoned schemas never start',async()=>{
 const {api}=await load();const pending=[],called=[];
 globalThis.fetch=async url=>{called.push(url);return new Promise(resolve=>pending.push(()=>resolve(json({columns:[]}))));};
 const controllers=Array.from({length:6},()=>new AbortController());
 const requests=controllers.map((c,i)=>api(`/datasets/schema_${i}/schema`,{signal:c.signal}));
 const abandoned=assert.rejects(requests[4],{name:'AbortError'});
 await tick();assert.equal(called.length,4);
 const chart=api('/datasets/a/chart',{method:'POST'});await tick();assert.equal(called.length,5);
 controllers[4].abort();await abandoned;pending.shift()();await tick();
 assert.ok(called.includes('/api/datasets/schema_5/schema'));
 assert.ok(!called.includes('/api/datasets/schema_4/schema'));
 pending.splice(0).forEach(done=>done());
 await Promise.all([...requests.filter((_,i)=>i!==4),chart]);
});

test('spreadsheet exports quote fields and keep numeric negatives distinct from formulas',async()=>{
  const {csvText}=await load();
  const csv=csvText([{category:'=1+2',value:-12},{category:'East, "A"',value:null}],['category','value']);
  assert.equal(csv,'\uFEFF"category","value"\r\n"\'=1+2","-12"\r\n"East, ""A""",""');
});
