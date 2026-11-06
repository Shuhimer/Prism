import { useEffect, useId, useState } from 'react';
import { api, number, post } from '../../api';
import { SelectField, Table } from '../../components';
import { useDatasetVersion } from '../../DatasetVersions';
import { t } from '../../i18n';
import { deferredRequest } from '../../lib/async/deferredRequest';
import { selectedWorkspace } from '../home/workspaceUrl';
import type { Dataset } from '../../types';
import { distributionRows, type Distribution } from './distribution';
import './datasetExplorer.css';

type ResultState = { key: string; result?: Distribution; error?: string };
export function DatasetExplorer({ dataset }: { dataset: Dataset }) {
  const defaultColumn = dataset.columns.find(item => item.numeric)?.name ?? dataset.columns[0]?.name ?? '';
  const [selection, setSelection] = useState({ datasetId: dataset.id, column: defaultColumn });
  const column = selection.datasetId === dataset.id && dataset.columns.some(item => item.name === selection.column) ? selection.column : selection.datasetId !== dataset.id ? defaultColumn : '';
  const version = useDatasetVersion(dataset.id);
  const key = JSON.stringify([selectedWorkspace(), dataset.id, version, dataset.managed_source?.current_version_id, column]);
  const [state, setState] = useState<ResultState | null>(null);
  const [retry, setRetry] = useState(0);
  const captionId = useId();
  useEffect(() => {
    if (!column) return;
    setState(null);
    return deferredRequest(
      signal => api<Distribution>(`/datasets/${encodeURIComponent(dataset.id)}/distribution`, { ...post({ column, bins: 12, top_n: 10 }), signal }),
      {
        success: result => {
          if (result.dataset_id !== dataset.id || result.column !== column) {
            setState({ key, error: t('The distribution did not match the selected dataset and column. Please retry.') });
          } else setState({ key, result });
        },
        failure: () => setState({ key, error: t('Unable to load this distribution. Check access to the dataset and try again.') }),
        settled: () => {},
      }, 100,
    );
  }, [key, retry]);
  const current = state?.key === key ? state : null;
  const result = current?.result;
  const loading = !!column && !current;
  const rows = result?.status === 'ready' ? distributionRows(result) : [];
  const values = rows.filter(row => row.role === 'value' || row.role === 'other');
  const peak = Math.max(1, ...values.map(row => row.count));
  const label = (row: (typeof rows)[number]) => row.role === 'value' ? result?.kind === 'categorical' ? JSON.stringify(row.label) : row.label : t(row.label);
  return <section className="dataset-explorer" aria-label={t('Column distributions')}>
    <div className="explorer-controls">
      <SelectField searchable label={t('Column distribution')} value={column} empty={t('Choose a column to see its distribution')} options={dataset.columns.map(item => ({ value: item.name, label: `${item.name} · ${item.dtype}` }))} onChange={value => setSelection({ datasetId: dataset.id, column: value })}/>
      <p className="explorer-identity"><span>{t('Dataset')}</span><strong>{dataset.name}</strong></p>
    </div>
    <div role="status" className={loading?'small-note':'visually-hidden'}>{!column ? t('Choose a column to see its distribution.') : loading ? t('Loading distribution…') : current?.error ? t('Distribution could not be loaded.') : result?.status === 'unavailable' ? t('Distribution unavailable for this column.') : t('Distribution loaded.')}</div>
    <div className="explorer-results" aria-busy={loading}>
      {current?.error && <p>{current.error} <button className="button" onClick={() => setRetry(value => value + 1)}>{t('다시 시도')}</button></p>}
      {result?.status === 'unavailable' && <p>{t('This column is not included in the available bounded preview. A distribution is unavailable.')}</p>}
      {result?.status === 'ready' && <>
        <div id={captionId} className="explorer-coverage"><strong>{result.coverage === 'full' ? t('All rows') : t('First-row preview')}</strong>{' · '}{t('Analyzed rows')}: {number(result.analyzed_rows)} / {result.total_rows === null ? t('Unknown total') : number(result.total_rows)}<details><summary>{t('Distribution scope')}</summary>{t('Percentage denominator: all analyzed rows, including missing and invalid values.')} ({number(result.denominator)}){result.coverage === 'first_rows_preview' && <><br/>{t('The first rows may not represent the full dataset. This is not a random sample.')}</>}</details></div>
        {result.observation_basis === 'cached_preview' && <p className="small-note">{t('Cached preview: missing values may include non-finite numeric values.')}</p>}
        <p className="explorer-counts">{t('Valid values')}: {number(result.valid_count)} · {t('Missing values')}: {number(result.missing_count)} · {t('Invalid values')}: {number(result.invalid_count)}</p>
        {!result.analyzed_rows ? <p>{t('No rows are available to summarize.')}</p> : !result.valid_count ? <p>{t('No valid values are available for this distribution.')}</p> : <>
          {result.kind === 'numeric' ? <>
            <div className="explorer-histogram" role="img" aria-label={t('Numeric histogram. Exact bin bounds and counts are available in the distribution values table.')} aria-describedby={captionId}>
              {values.map((row, index) => <div key={index} className="explorer-bin" title={`${row.label}: ${row.count}`}><div className="explorer-bin-track"><span className="explorer-bin-count" style={{bottom:`${row.count / peak * 100}%`}}>{number(row.count)}</span><span className="explorer-bin-bar" style={{ height: `${row.count / peak * 100}%` }}/></div><small>{number(result.bins[index]?.lower)}</small></div>)}
            </div><p className="small-note">{t('Bins include their lower bound and exclude their upper bound, except the final bin which includes both.')} {t('Final upper bound')}: {number(result.bins.at(-1)?.upper)}</p>
          </> : <div className="explorer-categories" aria-describedby={captionId}>{values.map((row, index) => <div className="explorer-category" key={index}><span className="explorer-category-label">{label(row)}</span><span className="explorer-category-track" aria-hidden="true"><span style={{ width: `${row.percentage}%` }}/></span><span>{number(row.count)} ({number(row.percentage)}%)</span></div>)}</div>}
        </>}
        <details className="explorer-values"><summary>{t('Distribution values')}</summary><Table key={key} columns={[t(result.kind === 'numeric' ? 'Bin / value status' : 'Category / value status'), t('Count'), t('Percentage')]} rows={rows.map(row => ({ [t(result.kind === 'numeric' ? 'Bin / value status' : 'Category / value status')]: label(row), [t('Count')]: row.count, [t('Percentage')]: row.percentage }))}/></details>
      </>}
    </div>
  </section>;
}
