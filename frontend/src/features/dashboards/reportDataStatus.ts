import type {DatasetInfo,Widget} from '../../types';
const dataKinds=new Set(['chart','analysis','table','agent']);
function dateRange(values:(string|null|undefined)[]):[string,string]|null {
  const dates=values.filter((v):v is string=>!!v&&Number.isFinite(Date.parse(v))).sort((a,b)=>Date.parse(a)-Date.parse(b));
  return dates.length?[dates[0],dates[dates.length-1]]:null;
}
/** Catalog status only: never call a refresh timestamp the source observation time. */
export function reportDataStatus(widgets:Widget[],datasets:DatasetInfo[]) {
  const placed=widgets.filter(w=>w.placed!==false&&dataKinds.has(w.kind||'chart'));
  const ids=new Set(placed.map(w=>w.datasetId).filter(Boolean));
  const selected=datasets.filter(d=>ids.has(d.id));
  const managed=selected.flatMap(d=>d.managed_source?[d.managed_source]:[]);
  return {
    total:ids.size,unavailable:ids.size-selected.length,
    registered:dateRange(selected.filter(d=>!d.managed_source).map(d=>d.created_at)),
    sourceTime:dateRange(managed.map(s=>s.source_as_of)),
    unknownSourceTime:managed.filter(s=>!s.source_as_of||!Number.isFinite(Date.parse(s.source_as_of))).length,
    refreshed:dateRange(managed.map(s=>s.last_success_at)),
    failed:managed.filter(s=>s.status==='failed').length,
    refreshing:managed.filter(s=>s.status==='running'||s.status==='queued').length,
    stale:managed.filter(s=>s.freshness==='stale').length,
    savedResults:placed.some(w=>!!w.config?.metric||w.kind==='analysis'||(w.kind==='agent'&&!!w.insightRunId)),
  };
}
