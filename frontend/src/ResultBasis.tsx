import { t } from './i18n';
import { formatDate } from './preferences';
import type { ResultBasis } from './types';
export function ResultBasisView({basis}:{basis?:ResultBasis}) {
  if(!basis || basis.evidence_status!=='recorded')return <p className="small-note">{t("Data basis not recorded")}</p>;
  return <details className="result-basis"><summary>{basis.mode==='fixed_analysis'?t("Fixed analysis"):basis.mode==='fixed_ai'?t("Saved AI explanation"):t("Current query")} · {formatDate(basis.computed_at)}</summary><dl>
    <dt>{t("Input version")}</dt><dd><code>{basis.input_token?.slice(0,16)}</code></dd>
    <dt>{t("Conditions")}</dt><dd><code>{basis.conditions_token?.slice(0,16)}</code> · {basis.filter_count ?? 0} {t("Filters")}</dd>
    <dt>{t("Source as of")}</dt><dd>{basis.source_as_of?formatDate(basis.source_as_of):t("Unknown")}</dd>
    {basis.used_rows!=null&&<><dt>{t("Rows used / excluded")}</dt><dd>{basis.used_rows} / {basis.dropped_rows??t("Unknown")}</dd></>}
    {basis.sampled&&<dt>{t("Sampled result")}</dt>}
  </dl></details>;
}
