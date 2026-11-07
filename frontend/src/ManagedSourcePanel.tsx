import { t, tr, tx } from './i18n';
import { formatDate } from './preferences';
import { useEffect, useRef, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { api, post, waitJob } from './api';
import { sourceStatus, type ManagedSource, type ManagedSourceSummary } from './managedSources';
import type { Job } from './types';
import './managedSources.css';

const date = (value?: string | null) => formatDate(value);

export function ManagedSourcePanel({ source, onUpdated }: { source: ManagedSourceSummary; onUpdated: () => Promise<void> }) {
  const [detail, setDetail] = useState<ManagedSource | null>(null);
  const [interval, setIntervalValue] = useState('');
  const [busy, setBusy] = useState(false), [error, setError] = useState('');
  const [expanded, setExpanded] = useState(false);
  const pending = useRef<AbortController | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    setDetail(null); setError('');
    api<ManagedSource>(`/managed-sources/${source.id}`, { signal: controller.signal }).then(setDetail).catch(reason => { if (!controller.signal.aborted) setError(reason.message); });
    return () => controller.abort();
  }, [source.id, source.status, source.current_version_id, source.last_error]);
  useEffect(() => { setIntervalValue(source.refresh_interval_seconds ? String(source.refresh_interval_seconds / 60) : ''); }, [source.id, source.refresh_interval_seconds]);
  useEffect(() => () => pending.current?.abort(), []);
  async function refresh(fullReconcile=false) {
    const controller = new AbortController(); pending.current?.abort(); pending.current = controller;
    setBusy(true); setError('');
    try {
      const job = await api<Job>(`/managed-sources/${source.id}/refresh`, { ...post({full_reconcile:fullReconcile}), signal: controller.signal });
      await onUpdated();
      await waitJob(job, undefined, controller.signal);
      if (!controller.signal.aborted) await onUpdated();
    } catch (reason) {
      if (!controller.signal.aborted) { setError(reason instanceof Error ? reason.message : t("갱신 실패")); try { await onUpdated(); } catch { /* Keep the original refresh error. */ } }
    } finally { if (!controller.signal.aborted) setBusy(false); }
  }
  async function saveSchedule() {
    const minutes = Number(interval);
    if (interval && (!Number.isInteger(minutes) || minutes < 1 || minutes > 10080)) { setError(t("갱신 간격은 1~10,080분 사이의 정수를 입력하세요.")); return; }
    setBusy(true); setError('');
    try {
      await api(`/managed-sources/${source.id}`, { ...post({ refresh_interval_seconds: interval ? minutes * 60 : null }), method: 'PATCH' });
      await onUpdated();
    } catch (reason) { setError(reason instanceof Error ? reason.message : t("예약 저장 실패")); }
    finally { setBusy(false); }
  }
  const active = busy || ['queued', 'running'].includes(source.status);
  return <section className="panel managed-source" aria-label={tr`${source.name} 데이터 갱신`}>
    <div className="managed-source-heading"><div><h2>{tx("SQL 데이터 반영 · {0}",[source.name])}</h2><span className={`badge ${source.status === 'failed' || source.freshness === 'stale' ? 'warning' : 'neutral'}`} role="status">{sourceStatus(source)}</span></div><button className="button" disabled={active} onClick={() => void refresh()}><RefreshCw size={14} />{t("지금 갱신")}</button></div>
    <dl className="source-times"><div><dt>{t("마지막 성공 추출")}</dt><dd>{date(source.last_success_at)}</dd></div><div><dt>{t("원본 기준시각")}</dt><dd>{source.source_as_of ? date(source.source_as_of) : t("미확인 · 최신성 보장 없음")}</dd></div><div><dt>{t("다음 갱신 예정")}</dt><dd>{source.refresh_interval_seconds ? date(source.next_due_at) : t(source.file_refresh ? 'No timed schedule · updates when the file is replaced' : 'No timed schedule')}</dd></div></dl>
    <p className="small-note">{source.incremental?t('Only validated snapshots are published. The previous version stays available during refresh.'):tx("{0} · {1} · 성공한 전체 추출만 반영합니다. 갱신 동안 마지막 반영본을 조회하며, 위젯별 조회 시점은 다를 수 있습니다.",[source.connection,(source.sql||source.query_mode) ? "SQL" : source.table])}</p>
    {(error || source.last_error) && <p className="modeler-error" role="alert">{error || source.last_error}{source.current_version_id ? t(" · 이전 반영본을 유지합니다. 스키마 변경 등 원인을 확인한 뒤 다시 갱신하세요.") : ''}</p>}
    <details open={expanded} onToggle={event => setExpanded(event.currentTarget.open)}><summary>{t("자동 갱신 설정 · 갱신 이력")}</summary>
      <div className="source-schedule"><label className="field"><span>{t("자동 갱신 간격 (분)")}</span><input aria-label={t("자동 갱신 간격 (분)")} type="number" min="1" max="10080" step="1" value={interval} disabled={busy} placeholder={t("비우면 꺼짐")} onChange={event => setIntervalValue(event.target.value)} /></label><button className="button" disabled={busy} onClick={() => void saveSchedule()}>{t("간격 저장")}</button><button className="text-button" disabled={busy || !source.refresh_interval_seconds} onClick={() => setIntervalValue('')}>{t("끄기 선택")}</button></div>
      <p className="small-note">{t("빈 간격을 저장하면 자동 갱신이 꺼집니다. 실행 시간·소스 부하에 따라 지연될 수 있으며 실시간 동기화가 아닙니다.")}</p>
      {source.incremental&&<div><p className="small-note">{t('Append-only integer cursor')}: {source.incremental.watermark} / {source.incremental.key} · {t('Overlap (watermark units)')}: {source.incremental.overlap}</p>{source.incremental.retention&&<p className="small-note">{t('Data retention')}: {source.incremental.retention.max_rows&&<>{t('Maximum retained rows')} {source.incremental.retention.max_rows.toLocaleString()} · </>}{source.incremental.retention.max_age_days&&<>{t('Retention period (days)')} {source.incremental.retention.max_age_days} / {source.incremental.retention.time_column}</>}</p>}<p className="small-note">{t('Last full reconciliation')}: {date(source.incremental_state?.last_full_reconcile_at)}</p><button className="button" disabled={busy||source.status==='queued'||source.status==='running'} onClick={()=>void refresh(true)}>{t('Run full reconciliation')}</button><p className="small-note">{t('Full reconciliation checks late arrivals and detects changed/deleted rows. It preserves the previous version on an append-only violation.')}</p></div>}
      <h3>{t("최근 갱신 이력")}</h3>{!detail ? <p className="small-note">{error ? t("이력을 불러오지 못했습니다.") : t("이력 조회 중…")}</p> : !detail.history.length ? <p className="small-note">{t("아직 갱신 이력이 없습니다.")}</p> : <ol className="source-history">{detail.history.slice(0, 10).map((entry, index) => <li key={entry.id || `${entry.created_at}-${index}`}><span>{date(entry.created_at)}</span><strong>{({ succeeded: t("반영 완료"), failed: t("실패"), running: t("실행 중"), queued: t("대기"), cancelled: t("취소") } as Record<string, string>)[entry.status] || entry.status}</strong>{entry.incremental_refresh&&<span>{t(entry.incremental_refresh.mode==='full_reconcile'?'Full reconciliation':'Incremental refresh')} · {t('Extracted rows')}: {entry.incremental_refresh.extracted_rows} · {t('Added rows')}: {entry.incremental_refresh.added_rows}{entry.incremental_refresh.retention&&entry.incremental_refresh.removed_rows!=null&&<> · {t('Removed by retention')}: {entry.incremental_refresh.removed_rows} · {t('Retained rows')}: {entry.incremental_refresh.total_rows}</>}</span>}{entry.error && <span className="modeler-error">{entry.error}</span>}</li>)}</ol>}
    </details>
  </section>;
}
