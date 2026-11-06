import {t} from '../../i18n';
import {number} from '../../api';
import type {DatasetInfo} from '../../types';
import type {DatasetQuality} from './quality';
export function DatasetQualitySummary({quality,datasets}:{quality?:DatasetQuality;datasets:DatasetInfo[]}) {
 if(!quality)return null;
 return <details className="management-quality"><summary>{t('Input/output quality summary')}</summary>
  <p className="small-note">{t(quality.scope==='preview_sample'?'Preview sample only. Full data has not been validated.':'Full output statistics. This comparison is not a data-quality pass/fail verdict.')}</p>
  {!!quality.inputs?.some(input=>input.status==='unavailable')&&<p className="small-note">{t('Some input statistics are unavailable; those comparisons are omitted.')}</p>}
  {quality.output&&<p>{t('Output')}: {number(quality.output.rows)} {t('rows')} · {number(quality.output.columns.length)} {t('columns')}</p>}
  {(quality.comparisons||[]).map((comparison,i)=><details key={`${comparison.dataset_id}-${i}`}><summary>{t('Compared with')}: {datasets.find(d=>d.id===comparison.dataset_id)?.name||comparison.dataset_id}</summary>
   <p>{t('Row change')}: {comparison.row_delta==null?'—':number(comparison.row_delta)}{comparison.row_ratio!=null&&` · ${t('Output/input ratio')}: ${number(comparison.row_ratio)}`}</p>
   {!!comparison.added_columns?.length&&<p>{t('Added columns')}: {comparison.added_columns.join(', ')}</p>}
   {!!comparison.removed_columns?.length&&<p>{t('Removed columns')}: {comparison.removed_columns.join(', ')}</p>}
   {(comparison.columns||[]).filter(c=>c.before_type!==c.after_type||(c.missing_delta??0)!==0).map(c=><p key={c.name}><strong>{c.name}</strong>{c.before_type!==c.after_type&&` · ${c.before_type} → ${c.after_type}`}{c.missing_delta!=null&&` · ${t('Missing-value change')}: ${number(c.missing_delta)}`}</p>)}
  </details>)}
  <p className="small-note">{t('Each input is compared separately. Per-node rules and quality thresholds are not evaluated.')}</p>
 </details>;
}
