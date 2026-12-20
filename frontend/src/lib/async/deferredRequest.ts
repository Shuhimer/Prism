/** Debounce work and suppress every callback after disposal, even if a loader
 * ignores AbortSignal. The caller owns UI state and request authorization. */
export function deferredRequest<T>(
  load: (signal: AbortSignal) => Promise<T>,
  callbacks: {
    success: (value: T) => void;
    failure: (reason: unknown) => void;
    settled: () => void;
  },
  delay: number,
): () => void {
  const controller = new AbortController();
  const timer = setTimeout(async () => {
    try {
      const value = await load(controller.signal);
      if (!controller.signal.aborted) callbacks.success(value);
    } catch (reason) {
      if (!controller.signal.aborted) callbacks.failure(reason);
    } finally {
      if (!controller.signal.aborted) callbacks.settled();
    }
  }, delay);
  return () => {
    clearTimeout(timer);
    controller.abort();
  };
}
