/** One in-flight poll, paused in background tabs, refreshed on return. */
export function startVisiblePolling(
  task: (signal: AbortSignal) => Promise<void>,
  interval: number,
  onError: (error: unknown) => void,
  visibility: Pick<
    Document,
    "hidden" | "addEventListener" | "removeEventListener"
  > = document,
) {
  const controller = new AbortController();
  let pending = false;
  const refresh = async () => {
    if (controller.signal.aborted || visibility.hidden || pending) return;
    pending = true;
    try {
      await task(controller.signal);
    } catch (error) {
      if (!controller.signal.aborted) onError(error);
    } finally {
      pending = false;
    }
  };
  void refresh();
  const timer = setInterval(() => void refresh(), interval);
  visibility.addEventListener("visibilitychange", refresh);
  return {
    refresh,
    stop: () => {
      controller.abort();
      clearInterval(timer);
      visibility.removeEventListener("visibilitychange", refresh);
    },
  };
}
