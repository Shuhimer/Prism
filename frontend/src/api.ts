import {formatNumber} from './features/tables/numberFormat';
import { scopedApiUrl } from './features/home/workspaceUrl';
import { recordMeasurement } from './measurements';
import { locale, t, tr, translateMessage } from './i18n';
import type { Job } from './types';
export class ApiError extends Error {
  constructor(message: string, public status: number, public code?: string) { super(message); this.name = 'ApiError'; }
}
const interactive = (url: string) => /^\/admin\/connections\/[^/]+\/test$/.test(url) || /\/datasets\/[^/]+\/(chart|chart-previews|query|distribution|feature-screening|analysis\/candidates|agent-insight|agent-metadata)(?:\?|$)/.test(url) || /\/shared-dashboards\/[^/]+\/widgets\/[^/]+\/(chart|table|distribution|agent-insight)(?:\?|$)/.test(url) || url === '/agent/chat' || url === '/agent/prompts';
const abortError = () => new DOMException('Aborted', 'AbortError');
function delay(ms: number, signal?: AbortSignal | null) {
  signal?.throwIfAborted();
  return new Promise<void>((resolve, reject) => {
    const abort = () => { clearTimeout(timer); signal?.removeEventListener('abort', abort); reject(abortError()); };
    const timer = setTimeout(() => { signal?.removeEventListener('abort', abort); resolve(); }, ms);
    signal?.addEventListener('abort', abort, { once: true });
  });
}
type Waiting = { start: () => void; cancel: () => void };
// Keep long AI/connection operations from occupying all dashboard slots.
// Each lane remains bounded through job polling, so submissions cannot flood
// the server queue merely because its initial response is asynchronous.
const lanes = {
  visual: { active: 0, limit: 4, waiting: [] as Waiting[] },
  auxiliary: { active: 0, limit: 2, waiting: [] as Waiting[] },
  metadata: { active: 0, limit: 4, waiting: [] as Waiting[] },
};
const auxiliary = (url: string) => /(?:distribution|feature-screening|agent-insight|agent-metadata|analysis\/candidates)(?:\?|$)/.test(url) || url.startsWith('/agent/') || url.startsWith('/admin/connections/');
function acquire(lane: typeof lanes.visual, signal?: AbortSignal | null): Promise<() => void> {
  const waiting = lane.waiting;
  signal?.throwIfAborted();
  return new Promise((resolve, reject) => {
    const entry: Waiting = {
      start: () => {
        signal?.removeEventListener('abort', entry.cancel);
        lane.active++;
        let released = false;
        resolve(() => {
          if (released) return;
          released = true; lane.active--;
          waiting.shift()?.start();
        });
      },
      cancel: () => {
        const index = waiting.indexOf(entry);
        if (index >= 0) waiting.splice(index, 1);
        signal?.removeEventListener('abort', entry.cancel);
        reject(abortError());
      },
    };
    if (lane.active < lane.limit) entry.start();
    else { waiting.push(entry); signal?.addEventListener('abort', entry.cancel, { once: true }); }
  });
}
export async function api<T>(url: string, init?: RequestInit & {onJob?:(job:Job)=>void}): Promise<T> {
  const scopedUrl=scopedApiUrl(url);
  const waitingSince=performance.now();
  const metadata = (!init?.method || init.method.toUpperCase()==='GET') && /^\/datasets\/[^/?]+(?:\/schema)?(?:\?|$)/.test(url);
  const release = metadata || interactive(url) ? await acquire(metadata ? lanes.metadata : auxiliary(url) ? lanes.auxiliary : lanes.visual, init?.signal) : undefined;
  recordMeasurement('client_queue',performance.now()-waitingSince);
  const started=performance.now();
  try { const value=await request<T>(url, init, scopedUrl);
    const metrics=(value as {measurements?:Record<string,number>})?.measurements;
    if(metrics?.compute_ms!=null)recordMeasurement('server_compute',metrics.compute_ms);
    return value; }
  finally { recordMeasurement('request_and_job_wait',performance.now()-started);release?.(); }
}
async function request<T>(url: string, init: (RequestInit & {onJob?:(job:Job)=>void}) | undefined, scopedUrl: string): Promise<T> {
  let response: Response;
  for (let attempt = 0; ; attempt++) {
    init?.signal?.throwIfAborted();
    const {onJob: _onJob, ...fetchInit} = init || {};
    response = await fetch(scopedUrl, fetchInit);
    const retryable = response.status === 429 || (response.status === 503 && response.headers.get('X-Prism-Error-Code') === 'queue_capacity');
    if (!retryable || attempt >= 4) break;
    const retry = Number(response.headers.get('Retry-After'));
    await response.body?.cancel();
    await delay(Math.min(10000, Math.max(500, (Number.isFinite(retry) && retry > 0 ? retry : 2 ** attempt) * 1000)), init?.signal);
  }
  if (!response.ok) {
    let message = tr`요청을 처리하지 못했습니다 (${response.status}). API 서버를 확인해 주세요.`;
    try {
      const payload = await response.json();
      if (typeof payload.detail === 'string') message = payload.detail;
    } catch { /* Keep a readable message for non-JSON proxy errors. */ }
    throw new ApiError(translateMessage(message), response.status, response.headers.get('X-Prism-Error-Code') || undefined);
  }
  const value = await response.json();
  const path = url.split('?')[0];
  const expectsJob = url.includes('background=true') || path === '/imports' || /^\/managed-sources\/[^/]+\/refresh$/.test(path) || /^\/connectors\/(postgres|sql|jdbc|s3|object|table|query)$/.test(path);
  if (response.status === 202 && !expectsJob) {
    let job: Job;
    try { job = await waitJob(value as Job, init?.onJob, init?.signal || undefined); }
    catch (error) {
      // Disposable reads can be abandoned; durable uploads/analyses keep running.
      if (interactive(url) && init?.signal?.aborted) {
        void fetch(scopedApiUrl((value as Job).cancel_url || `/jobs/${(value as Job).id}/cancel`), { method: 'POST', keepalive: true }).catch(() => {});
      }
      throw error;
    }
    if (job.result?.dataset_id) return api<T>(`/datasets/${job.result.dataset_id}`, { signal: init?.signal });
    return (job.result?.value ?? job.result?.analysis ?? job.result) as T;
  }
  return value;
}
export function post(body: unknown): RequestInit {
  return { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) };
}
export const number = (value: unknown) => formatNumber(value,locale());
export function download(content: BlobPart, filename: string, mime = 'application/json') {
  const url = URL.createObjectURL(new Blob([content], { type: mime }));
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export function downloadJSON(value: unknown, name: string) { download(JSON.stringify(value, null, 2), name); }
export function csvCell(value: unknown) {
  let text = value === null || value === undefined ? '' : String(value);
  if (/^\s*[=+@\-\t\r]/.test(text) && typeof value !== 'number') text = `'${text}`;
  return `"${text.replaceAll('"', '""')}"`;
}
export function csvText(rows: Record<string, unknown>[], columns: string[]) {
  return '\uFEFF' + [columns.map(csvCell).join(','), ...rows.map(row => columns.map(col => csvCell(row[col])).join(','))].join('\r\n');
}

export async function waitJob(initial: Job, onStatus?: (job: Job) => void, signal?: AbortSignal): Promise<Job> {
  let job = initial;
  // Short computations should not spend another 700 ms waiting for their first
  // status check. Long jobs still back off to the same bounded polling rate.
  const initialInterval = 250;
  let interval = initialInterval;
  while (!['succeeded', 'failed', 'cancelled'].includes(job.status)) {
    signal?.throwIfAborted(); onStatus?.(job);
    await delay(interval, signal);
    const next = await api<Job>(job.poll_url || `/jobs/${job.id}`, { signal });
    interval = next.status === job.status ? Math.min(3000, interval * 1.6) : initialInterval;
    job = next;
  }
  signal?.throwIfAborted(); onStatus?.(job);
  if (job.status === 'failed') throw new Error(job.error || t("서버 작업을 완료하지 못했습니다."));
  if ((job.status as string) === 'cancelled') throw new ApiError(t("작업이 취소되었습니다."), 409);
  const timings=job.result?.measurements;
  if(timings?.worker_queue_ms!=null)recordMeasurement('server_worker_queue',timings.worker_queue_ms);
  if(timings?.submission_to_attempt_ms!=null)recordMeasurement('server_submission_to_attempt',timings.submission_to_attempt_ms);
  if(timings?.worker_execute_ms!=null)recordMeasurement('server_worker_execute',timings.worker_execute_ms);
  return job;
}


export async function exportDataset(id: string, format: string, shared = false) {
  if (!shared) {
    const a = document.createElement('a'); a.href = scopedApiUrl(`/datasets/${id}/export?format=${format}`); a.download = ''; a.click();
    return;
  }
  const response = await fetch(scopedApiUrl(`/datasets/${id}/export?format=${format}`));
  if (!response.ok) throw new Error(t("데이터 내보내기를 시작하지 못했습니다."));
  if (response.status === 202) {
    const job = await waitJob(await response.json());
    if (!job.result?.download_url) throw new Error(t("내보내기 파일이 없습니다."));
    const a = document.createElement('a'); a.href = job.result.download_url; a.click();
  } else {
    throw new Error(t("내보내기 작업 응답을 확인해 주세요."));
  }
}
