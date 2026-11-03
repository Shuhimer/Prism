import { t } from './i18n';
import { number } from './api';
import { formatDate } from './preferences';
import type { ResultBasis } from './types';
export function ResultBasisView({ basis }: { basis?: ResultBasis }) {
  if (!basis || basis.evidence_status !== 'recorded') return <p className="result-basis-missing">{t("Data basis not recorded")}</p>;
  const mode = basis.mode === 'fixed_analysis' ? t("Fixed analysis") : basis.mode === 'fixed_ai' ? t("Saved AI explanation") : t("Current query");
  return <details className="result-basis">
    <summary><span>{t("Data basis")} · {mode}</span><time dateTime={basis.computed_at}>{formatDate(basis.computed_at)}</time></summary>
    <dl className="context-facts">
      <dt>{t("Input version")}</dt><dd><code title={basis.input_token}>{basis.input_token?.slice(0, 16)}</code></dd>
      <dt>{t("Conditions")}</dt><dd><code title={basis.conditions_token}>{basis.conditions_token?.slice(0, 16)}</code> · {basis.filter_count ?? 0} {t("Filters")}</dd>
      <dt>{t("Source as of")}</dt><dd>{basis.source_as_of ? formatDate(basis.source_as_of) : t("Unknown")}</dd>
      {basis.used_rows != null && <><dt>{t("Rows used / excluded")}</dt><dd>{number(basis.used_rows)} / {basis.dropped_rows == null ? t("Unknown") : number(basis.dropped_rows)}</dd></>}
      {basis.sampled && <><dt>{t("Sampled result")}</dt><dd>{t("Yes")}</dd></>}
    </dl>
  </details>;
}
