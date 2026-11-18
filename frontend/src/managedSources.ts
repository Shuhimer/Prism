import type {SourceSchemaChange} from './features/datasets/quality';
import { t } from './i18n';
export type ManagedSourceSummary = {
  can_refresh?: boolean;
  can_edit_schedule?: boolean;
  source_kind?: string | null;
  incremental?:{mode:'append_only';key:string;watermark:string;overlap:number;full_refresh_every:number;append_only_confirmed:true;retention?:{max_rows:number|null;max_age_days:number|null;time_column:string|null}|null}|null;
  incremental_state?:{cursor:{watermark:string;key:string};refreshes_since_full:number;last_full_reconcile_at:string}|null;
  schema_change?:SourceSchemaChange|null;
  id: string; name: string; connection: string; table: string; sql?:string; query_mode?:boolean; file_refresh?:boolean; timezone?:string;
  current_version_id: string | null;
  status: 'idle' | 'queued' | 'running' | 'succeeded' | 'failed';
  source_as_of: string | null; freshness: 'unknown' | 'stale' | 'fresh';
  last_success_at: string | null; next_due_at: string | null;
  refresh_interval_seconds: number | null; last_error: string | null;
};
export type ManagedSource = ManagedSourceSummary & {
  versions: { version_id: string; created_at: string; rows: number; columns: unknown }[];
  history: { id?: string; status: string; created_at: string; completed_at?: string | null; error?: string | null; version_id?: string | null;incremental_refresh?:{mode:string;extracted_rows:number;added_rows:number;total_rows:number;removed_rows?:number;retention?:{max_rows:number|null;max_age_days:number|null;time_column:string|null;cutoff_at:string|null}|null;storage_mode:string} }[];
};

// Only a published version invalidates computed data. Polling status changes must
// not retrigger charts or paid AI insights against the same immutable input.
export function datasetVersionKey(dataset?: { id: string; managed_source?: ManagedSourceSummary }) {
  return dataset?.managed_source?.current_version_id || dataset?.id || '';
}

export function sourceStatus(source: ManagedSourceSummary): string {
  if (source.status === 'queued') return t("갱신 대기 중");
  if (source.status === 'running') return t("갱신 중");
  if (source.status === 'failed') return source.current_version_id ? t("갱신 실패 · 이전 반영본 유지") : t("갱신 실패 · 반영된 데이터 없음");
  if (!source.last_success_at) return t("아직 반영된 데이터 없음");
  if (source.freshness === 'stale') return t("반영 지연");
  return t("마지막 반영본 · 원본 최신성 미확인");
}
