type Pending<T> = {
  controller: AbortController;
  promise: Promise<T>;
  readers: number;
};

/** Coalesce only concurrent reads inside a caller-owned permission scope.
 * Completed responses and errors are never cached. Every subscriber can leave
 * independently; the underlying request is aborted when its last reader leaves. */
export class SharedRead<T> {
  private pending = new Map<string, Pending<T>>();
  read(
    key: string,
    load: (signal: AbortSignal) => Promise<T>,
    signal: AbortSignal,
  ): Promise<T> {
    signal.throwIfAborted();
    let entry = this.pending.get(key);
    if (!entry) {
      const controller = new AbortController();
      entry = {
        controller,
        promise: Promise.resolve().then(() => {
          controller.signal.throwIfAborted();
          return load(controller.signal);
        }),
        readers: 0,
      };
      this.pending.set(key, entry);
      const current = entry;
      const clear = () => {
        if (this.pending.get(key) === current) this.pending.delete(key);
      };
      entry.promise.then(clear, clear);
    }
    const current = entry;
    current.readers++;
    return new Promise<T>((resolve, reject) => {
      let done = false;
      const finish = (complete: () => void) => {
        if (done) return;
        done = true;
        signal.removeEventListener("abort", abort);
        current.readers--;
        if (!current.readers && this.pending.get(key) === current) {
          this.pending.delete(key);
          current.controller.abort();
        }
        complete();
      };
      const abort = () =>
        finish(() => reject(new DOMException("Aborted", "AbortError")));
      signal.addEventListener("abort", abort, { once: true });
      current.promise.then(
        (value) => finish(() => resolve(value)),
        (error) => finish(() => reject(error)),
      );
    });
  }
}
