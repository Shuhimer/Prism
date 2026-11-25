import {useMemo} from 'react';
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
};

function formatCount(count: number) {
  return count > 1000 ? '1,000+' : String(count);
}

export function ResultPreview({preview, label}: {preview: PreviewRows; label?: string}) {
  const highlights = useMemo(() => new Map(preview.rows.map((row, index) =>
    [row, new Set(preview.changed_cells?.[index] ?? [])] as const
  )), [preview]);
  const inputCounts = [preview.before?.row_count, preview.right_before?.row_count]
    .filter((count): count is number => count !== undefined)
    .map(formatCount).join(' + ');
  const hasHighlights = preview.changed_cells?.some(row => row.length > 0);
  const title = t('After this node');

  return <section className="prepare-result-grid">
    <h4>{title} {preview.after_count !== undefined && <small>
      {inputCounts && inputCounts + ' → '}{tx('{0} rows', [formatCount(preview.after_count)])}
    </small>}</h4>
    {hasHighlights && <span className="prepare-change-key">{t('Changed value or column')}</span>}
    {preview.sort_applied && <small>{t('Row sort applied')}</small>}
    {!!preview.removed_columns?.length && <p>{t('Removed columns')} · {preview.removed_columns.join(', ')}</p>}
    <Table compact label={label ?? title} columns={preview.columns} rows={preview.rows}
      columnTypes={Object.fromEntries(preview.schema.map(column => [column.name, column.dtype]))}
      cellHighlight={(column, row) => highlights.get(row)?.has(column) ? t('Changed value or column') : undefined}
    />
  </section>;
}
