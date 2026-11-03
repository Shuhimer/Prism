import { tr } from './i18n';
import { api } from './api';
import type { Job } from './types';

type UploadSession = { id: string; part_size: number; part_count: number };

/** Direct S3 requests intentionally carry no application credentials. */
export async function uploadFile(file: File, signal?: AbortSignal, onProgress?: (uploaded: number, total: number) => void): Promise<Job> {
  const capabilities = await api<{ direct_upload?: boolean }>('/capabilities', { signal });
  if (!capabilities.direct_upload) {
    const form = new FormData(); form.append('file', file);
    return api<Job>('/datasets?background=true', { method: 'POST', body: form, signal });
  }
  const session = await api<UploadSession>('/uploads', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ filename: file.name, size: file.size }), signal });
  let uploaded = 0;
  try {
    for (let number = 1; number <= session.part_count; number++) {
      signal?.throwIfAborted();
      const signed = await api<{ url: string; size: number }>(`/uploads/${session.id}/parts/${number}`, { method: 'POST', signal });
      const body = file.slice((number - 1) * session.part_size, (number - 1) * session.part_size + signed.size);
      const response = await fetch(signed.url, { method: 'PUT', body, signal, credentials: 'omit' });
      if (!response.ok) throw new Error(tr`직접 업로드 part ${number}에 실패했습니다 (${response.status}).`);
      uploaded += body.size; onProgress?.(uploaded, file.size);
    }
    return await api<Job>(`/uploads/${session.id}/complete?background=true`, { method: 'POST', signal });
  } catch (error) {
    // The session ID authorizes nothing without the user's authenticated identity.
    void api(`/uploads/${session.id}`, { method: 'DELETE' }).catch(() => {});
    throw error;
  }
}
