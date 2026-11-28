import type { TableViewport } from './VirtualTable';

export type RetainedWindow<T = never> = TableViewport & { key: string } & ([T] extends [never] ? {} : { value: T });
export const MAX_RETAINED_WINDOWS = 4;

/** A retained rectangle is usable only for the same query and when it covers both axes. */
export function containsViewport<T>(cached: RetainedWindow<T> | null, key: string, viewport: TableViewport): boolean {
  return !!cached && cached.key === key && viewport.rowStart >= cached.rowStart && viewport.rowEnd <= cached.rowEnd && viewport.columnStart >= cached.columnStart && viewport.columnEnd <= cached.columnEnd;
}

/** Return and promote an exact-query page that covers the requested viewport. */
export function findRetainedWindow<T>(cache: RetainedWindow<T>[], key: string, viewport: TableViewport): RetainedWindow<T> | undefined {
  const index = cache.findIndex(entry => containsViewport(entry, key, viewport));
  if (index < 0) return undefined;
  const [entry] = cache.splice(index, 1);
  cache.unshift(entry);
  return entry;
}

/** Retain a bounded number of recent windows; callers include data version in key. */
export function rememberWindow<T>(cache: RetainedWindow<T>[], entry: RetainedWindow<T>): RetainedWindow<T>[] {
  const next = cache.filter(item => !(item.key === entry.key && item.rowStart === entry.rowStart && item.columnStart === entry.columnStart));
  next.unshift(entry);
  return next.slice(0, MAX_RETAINED_WINDOWS);
}
