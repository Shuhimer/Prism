/** Immutable JSON API snapshots: unchanged polls should not invalidate the UI tree. */
export function retainSnapshot<T>(previous: T, next: T): T {
  return JSON.stringify(previous) === JSON.stringify(next) ? previous : next;
}
