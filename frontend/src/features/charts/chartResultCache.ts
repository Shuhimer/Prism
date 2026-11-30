export type CacheLimits = { maxEntries?: number; maxBytes?: number; maxEntryBytes?: number };
export type ChartRetryState = { key: string; count: number };
export const retryCountForKey = (state: ChartRetryState, key: string) => state.key === key ? state.count : 0;
export const incrementRetryForKey = (state: ChartRetryState, key: string): ChartRetryState => ({ key, count: retryCountForKey(state, key) + 1 });
export const completeRetryForKey = (state: ChartRetryState, key: string): ChartRetryState => state.key === key ? { key, count: 0 } : state;
export const MAX_CACHE_ESTIMATE_BYTES = 4 * 1024 * 1024;
const MAX_ESTIMATE_NODES = 24_000;

/** LRU result cache bounded by both result count and retained payload size. */
export class ChartResultCache<T extends object> {
  private readonly entries = new Map<string, { value: T; bytes: number }>();
  // Mounted charts already own their result. A panned-away chart must not pin
  // an oversized payload outside the LRU byte budget.
  private readonly current = new Map<string, { key: string; value: WeakRef<T> }>();
  private bytes = 0;
  private readonly maxEntries: number;
  private readonly maxBytes: number;
  private readonly maxEntryBytes: number;
  private readonly measure: (value: T) => number;

  constructor({ maxEntries = 32, maxBytes = 16 * 1024 * 1024, maxEntryBytes = maxBytes }: CacheLimits = {}, measure: (value: T) => number = estimatePayloadBytes) {
    this.maxEntries = Math.max(1, maxEntries);
    this.maxBytes = Math.max(1, maxBytes);
    this.maxEntryBytes = Math.max(1, Math.min(maxEntryBytes, this.maxBytes));
    this.measure = measure;
  }

  getForRequest(widgetId: string, requestKey: string): T | undefined {
    const current = this.current.get(widgetId);
    if (current?.key === requestKey) {
      const live = current.value.deref();
      if (live !== undefined) return live;
      this.current.delete(widgetId);
    }
    return this.get(chartResultCacheKey(widgetId, requestKey));
  }

  setCurrent(widgetId: string, requestKey: string, value: T): void {
    if (typeof WeakRef !== 'undefined') this.current.set(widgetId, { key: requestKey, value: new WeakRef(value) });
  }

  deleteWidget(widgetId: string): void {
    this.current.delete(widgetId);
    const prefix = `${widgetId}\u0000`;
    for (const key of this.entries.keys()) if (key.startsWith(prefix)) this.delete(key);
  }

  get(key: string): T | undefined {
    const item = this.entries.get(key);
    if (!item) return undefined;
    this.entries.delete(key);
    this.entries.set(key, item);
    return item.value;
  }

  set(key: string, value: T): boolean {
    this.delete(key);
    let bytes: number;
    try { bytes = Math.max(1, this.measure(value)); }
    catch { return false; }
    if (!Number.isFinite(bytes) || bytes > this.maxEntryBytes) return false;
    this.entries.set(key, { value, bytes });
    this.bytes += bytes;
    while (this.entries.size > this.maxEntries || this.bytes > this.maxBytes) {
      const oldest = this.entries.keys().next().value as string | undefined;
      if (oldest === undefined) break;
      this.delete(oldest);
    }
    return this.entries.has(key);
  }

  delete(key: string): boolean {
    const item = this.entries.get(key);
    if (!item) return false;
    this.entries.delete(key);
    this.bytes -= item.bytes;
    return true;
  }

  keys(): string[] { return [...this.entries.keys()]; }
  widgetIds(): string[] {
    const ids = new Set(this.current.keys());
    for (const key of this.entries.keys()) ids.add(key.slice(0, key.indexOf('\u0000')));
    return [...ids];
  }
  get size(): number { return this.entries.size; }
  get retainedBytes(): number { return this.bytes; }
}

/** Include widget identity so identical queries on different widgets never share receipts/results. */
export function chartResultCacheKey(widgetId: string, requestKey: string): string {
  return `${widgetId}\u0000${requestKey}`;
}

/**
 * Estimate plain chart payloads without serializing/copying them. Traversal and
 * byte work stop at fixed caps; very large arrays are rejected from their length.
 */
export function estimatePayloadBytes(value: unknown): number {
  const stack: unknown[] = [value];
  const seen = new WeakSet<object>();
  let bytes = 0;
  let nodes = 0;
  while (stack.length) {
    if (++nodes > MAX_ESTIMATE_NODES) return Infinity;
    const item = stack.pop();
    if (item === null || item === undefined) { bytes += 8; continue; }
    if (typeof item === 'string') bytes += item.length * 2 + 8;
    else if (typeof item === 'number' || typeof item === 'boolean') bytes += 8;
    else if (typeof item === 'bigint' || typeof item === 'symbol' || typeof item === 'function') bytes += 16;
    else if (typeof item === 'object') {
      if (seen.has(item)) { bytes += 8; continue; }
      seen.add(item);
      if (Array.isArray(item)) {
        const length = item.length;
        bytes += 24 + length * 8;
        if (bytes > MAX_CACHE_ESTIMATE_BYTES || length > MAX_ESTIMATE_NODES - nodes - stack.length) return Infinity;
        for (let index = 0; index < length; index++) stack.push(item[index]);
      } else {
        bytes += 48;
        for (const key in item) {
          if (!Object.prototype.hasOwnProperty.call(item, key)) continue;
          bytes += key.length * 2 + 8;
          if (bytes > MAX_CACHE_ESTIMATE_BYTES || stack.length + nodes > MAX_ESTIMATE_NODES) return Infinity;
          stack.push((item as Record<string, unknown>)[key]);
        }
      }
    }
    if (bytes > MAX_CACHE_ESTIMATE_BYTES) return Infinity;
  }
  return Math.max(1, bytes);
}
