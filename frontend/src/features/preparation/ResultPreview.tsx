import {useMemo} from 'react';
import {number} from '../../api';
import {Table} from '../../components';
import {t, tx} from '../../i18n';
import type {Cell} from '../../types';

export type PreviewRows = {
  columns: string[];
  rows: Record<string, Cell>[];
  schema: {name: string; dtype: string}[];
  changed_cells?: string[][];
  removed_columns?: string[];
  sort_applied?: boolean;
  after_count?: number;
  before?: {row_count: number};
  right_before?: {row_count: number};
  input_limit?: number;
  row_limit?: number;
  column_limit?: number;
};

const countCap=1000;
function formatCount(count?: number) {
  if(count===undefined)return t('Unknown');
  return count>countCap?`${number(countCap)}+`:number(count);
}

export function PreparationImpact({preview, gui=false, hasRightInput=false}: {preview:PreviewRows|null; gui?:boolean; hasRightInput?:boolean}) {
  const input=preview?.before?.row_count, output=preview?.after_count;
  // GUI operations cannot increase the row count. Join and Python can remove
  // and add rows in one operation, so their net change cannot count exclusions.
  const excluded=gui&&input!==undefined&&output!==undefined&&input<=countCap&&output<=input ? input-output : undefined;
  const changed=gui?preview?.changed_cells?.reduce((total, cells)=>total+cells.length,0):undefined;
  return <div className="prepare-impact">
    <dl>
      <div><dt>{t('Sample input rows')}</dt><dd>{formatCount(input)}{hasRightInput&&<> + {formatCount(preview?.right_before?.row_count)}</>}</dd></div>
      <div><dt>{t('Sample output rows')}</dt><dd>{formatCount(output)}</dd></div>
      <div><dt>{t('Excluded sample rows')}</dt><dd>{excluded===undefined?t('Unknown'):number(excluded)}</dd></div>
      <div><dt>{t('Changed cells shown')}</dt><dd>{changed===undefined?t('Unknown'):number(changed)}</dd></div>
    </dl>
    {preview?.input_limit!==undefined&&preview.row_limit!==undefined&&preview.column_limit!==undefined
      ? <p className="small-note">{tx('Preview uses the first {0} rows of each source and shows up to {1} rows and {2} columns.',[number(preview.input_limit),number(preview.row_limit),number(preview.column_limit)])}</p>
      : <p className="small-note">{t('Preview: first 1,000 input rows; at most 100 result rows and 50 columns.')}</p>}
  </div>;
}

export function ResultPreview({preview, label}: {preview: PreviewRows; label?: string}) {
  const highlights = useMemo(() => new Map(preview.rows.map((row, index) =>
    [row, new Set(preview.changed_cells?.[index] ?? [])] as const
  )), [preview]);
  const hasHighlights = preview.changed_cells?.some(row => row.length > 0);
  const title = t('After this node');

  return <section className="prepare-result-grid">
    <h4>{title} <small>{tx('{0} rows', [number(preview.rows.length)])}</small></h4>
    {hasHighlights && <span className="prepare-change-key">{t('Changed value or column')}</span>}
    {preview.sort_applied && <small>{t('Row sort applied')}</small>}
    {!!preview.removed_columns?.length && <p>{t('Removed columns')} · {preview.removed_columns.join(', ')}</p>}
    <Table compact label={label ?? title} columns={preview.columns} rows={preview.rows}
      columnTypes={Object.fromEntries(preview.schema.map(column => [column.name, column.dtype]))}
      cellHighlight={(column, row) => highlights.get(row)?.has(column) ? t('Changed value or column') : undefined}
    />
  </section>;
}
