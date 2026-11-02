import type { Job } from './types';
export async function api<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`/api${url}`, init);
  if (!response.ok) {
    let message = `요청을 처리하지 못했습니다 (${response.status}). API 서버를 확인해 주세요.`;
    try {
      const payload = await response.json();
      if (typeof payload.detail === 'string') message = payload.detail;
    } catch { /* Keep a readable message for non-JSON proxy errors. */ }
    throw new Error(message);
  }
  const value = await response.json();
  const expectsJob = url.includes('background=true') || url.split('?')[0] === '/imports';
  if (response.status === 202 && !expectsJob) {
    const job = await waitJob(value as Job, undefined, init?.signal || undefined);
    if (job.result?.dataset_id) return api<T>(`/datasets/${job.result.dataset_id}`, { signal: init?.signal });
    return (job.result?.value ?? job.result?.analysis ?? job.result) as T;
  }
  return value;
}
export function post(body: unknown): RequestInit {
  return { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) };
}
export const number = (value: unknown) => typeof value === 'number' ? value.toLocaleString('ko-KR', { maximumFractionDigits: 3 }) : value === null || value === undefined ? '—' : String(value);
export function download(content: BlobPart, filename: string, mime = 'application/json') {
  const url = URL.createObjectURL(new Blob([content], { type: mime }));
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = filename;
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export function downloadJSON(value: unknown, name: string) { download(JSON.stringify(value, null, 2), name); }
export function csvText(rows: Record<string, unknown>[], columns: string[]) {
  const cell = (value: unknown) => {
    let text = value === null || value === undefined ? '' : String(value);
    if (/^\s*[=+@\-\t\r]/.test(text) && typeof value !== 'number') text = `'${text}`;
    return `"${text.replaceAll('"', '""')}"`;
  };
  return '\uFEFF' + [columns.map(cell).join(','), ...rows.map(row => columns.map(col => cell(row[col])).join(','))].join('\r\n');
}

export async function waitJob(initial: Job, onStatus?: (job: Job) => void, signal?: AbortSignal): Promise<Job> {
  let job = initial;
  while (job.status !== 'succeeded' && job.status !== 'failed') {
    signal?.throwIfAborted(); onStatus?.(job);
    await new Promise<void>((resolve, reject) => {
      const abort = () => { clearTimeout(timer); signal?.removeEventListener('abort', abort); reject(new DOMException('Aborted', 'AbortError')); };
      const timer = setTimeout(() => { signal?.removeEventListener('abort', abort); resolve(); }, 700);
      signal?.addEventListener('abort', abort, { once: true });
    });
    job = await api<Job>(`/jobs/${job.id}`, { signal });
  }
  if (job.status === 'failed') throw new Error(job.error || '서버 작업을 완료하지 못했습니다.');
  return job;
}


export async function exportDataset(id: string, format: string, shared = false) {
  if (!shared) {
    const a = document.createElement('a'); a.href = `/api/datasets/${id}/export?format=${format}`; a.download = ''; a.click();
    return;
  }
  const response = await fetch(`/api/datasets/${id}/export?format=${format}`);
  if (!response.ok) throw new Error('데이터 내보내기를 시작하지 못했습니다.');
  if (response.status === 202) {
    const job = await waitJob(await response.json());
    if (!job.result?.download_url) throw new Error('내보내기 파일이 없습니다.');
    const a = document.createElement('a'); a.href = job.result.download_url; a.click();
  } else {
    throw new Error('내보내기 작업 응답을 확인해 주세요.');
  }
}
