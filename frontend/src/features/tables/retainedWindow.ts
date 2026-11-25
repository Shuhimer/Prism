import type { TableViewport } from './VirtualTable';

export type RetainedWindow = TableViewport & { key: string };

/** A retained rectangle is usable only for the same query and when it covers both axes. */
export function containsViewport(cached: RetainedWindow | null, key: string, viewport: TableViewport): boolean {
  return !!cached && cached.key === key && viewport.rowStart >= cached.rowStart && viewport.rowEnd <= cached.rowEnd && viewport.columnStart >= cached.columnStart && viewport.columnEnd <= cached.columnEnd;
}
