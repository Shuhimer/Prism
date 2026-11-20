import {useId} from 'react';
import {t, tx, useLocale} from '../../i18n';
import type {AnalysisResult} from '../../types';
import {groupMeans, type GroupMean} from './groupMeans';
import './groupMeans.css';

export function GroupMeans({result, feature, group}: {result: AnalysisResult; feature?: string; group?: string}) {
  const titleId = useId();
  const locale = useLocale();
  const summary = groupMeans(result, feature, group);
  if (!summary) return null;
  const number = new Intl.NumberFormat(locale, {maximumSignificantDigits: 6});
  const scientific = new Intl.NumberFormat(locale, {notation: 'scientific', maximumSignificantDigits: 6});
  const meanText = (value: GroupMean['mean']) => {
    if (value === null) return '—';
    if (typeof value === 'string') return value;
    const magnitude = Math.abs(value);
    return (magnitude >= 1e9 || (magnitude > 0 && magnitude < 0.0001) ? scientific : number).format(value);
  };
  const list = (rows: GroupMean[]) => <dl>{rows.map(({label, count, mean}, i) => <div key={i}>
    <dt>{label}</dt>
    <dd><strong title={String(mean ?? '')}>{meanText(mean)}</strong>
      <small>{tx('{0} valid rows', [count.toLocaleString(locale)])}</small></dd>
  </div>)}</dl>;
  const visibleCount = 4;
  return <section className="group-means" data-group-means="" aria-labelledby={titleId}>
    <h3 id={titleId}>{summary.feature && summary.group ? tx('Mean {0} by {1}', [summary.feature, summary.group]) : t('Group means')}</h3>
    {list(summary.groups.slice(0, visibleCount))}
    {summary.groups.length > visibleCount && <details>
      <summary>{tx('Show {0} more groups', [summary.groups.length - visibleCount])}</summary>
      {list(summary.groups.slice(visibleCount))}
    </details>}
  </section>;
}
