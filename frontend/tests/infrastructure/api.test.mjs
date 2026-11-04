import {resolveI18n} from '../i18n-loader.mjs';
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import ts from 'typescript';

async function load() {
  globalThis.window = { location: { origin: 'http://prism.test', search: '' } };
  const helper = ts.transpileModule(await readFile(new URL('../../src/features/home/workspaceUrl.ts', import.meta.url), 'utf8'), { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText;
  const helperURL = 'data:text/javascript;base64,' + Buffer.from(helper).toString('base64');
  let source = await readFile(new URL('../../src/api.ts', import.meta.url), 'utf8');
  source = source.replace("'./features/home/workspaceUrl'", JSON.stringify(helperURL));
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


test('API scope follows this tab and explicit home selections, never a shared cookie', async () => {
  const { api } = await load();
  const calls=[];
  globalThis.fetch=async url=>{calls.push(url);return json([]);};
  window.location.search='?view=work&workspace=research';
  await api('/datasets');
  await api('/dashboards?__workspace=sales');
  assert.deepEqual(calls,['/api/datasets?__workspace=research','/api/dashboards?__workspace=sales']);
});
