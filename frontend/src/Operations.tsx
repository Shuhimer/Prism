import { useEffect, useState } from 'react';
import { api, number } from './api';
type Status = { jobs: Record<string, number>; oldest_queued_seconds: number; pending_outbox: number; expired_leases: number; alerts: { metric: string; value: number; threshold: number }[] };
export function Operations() {
  const [status, setStatus] = useState<Status | null>(null);
  const [error, setError] = useState('');
  const [version, setVersion] = useState(0);
  useEffect(() => { const c = new AbortController(); api<Status>('/operations', { signal: c.signal }).then(setStatus).catch(e => { if (!c.signal.aborted) setError(e.message); }); return () => c.abort(); }, [version]);
  return <section className="panel" style={{ padding: 20, gridColumn: '1 / -1' }} aria-label="워크스페이스 실행 상태"><div className="section-heading"><h2>워크스페이스 실행 상태</h2><button className="text-button" onClick={() => setVersion(v => v + 1)}>상태 새로고침</button></div>{error && <p role="alert">{error}</p>}{status && <><p>대기 {number(status.jobs.queued || 0)} · 실행 {number(status.jobs.running || 0)} · 최근 대기 최대 {number(status.oldest_queued_seconds)}초 · 전달 대기 {number(status.pending_outbox)}</p>{status.alerts.map(a => <p role="alert" key={a.metric}>{a.metric}: {number(a.value)} (경보 기준 {number(a.threshold)})</p>)}{!status.alerts.length && <p className="small-note">설정된 경보 기준을 초과한 항목이 없습니다.</p>}</>}</section>;
}
