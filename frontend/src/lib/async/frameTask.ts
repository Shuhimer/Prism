/** Keep the latest event per paint. flush() preserves the last drag position. */
export function frameTask<T = void>(
  run: (value: T) => void,
  request: (callback: FrameRequestCallback) => number = requestAnimationFrame,
  cancel: (id: number) => void = cancelAnimationFrame,
) {
  let frame: number | null = null,
    latest: T;
  const flush = () => {
    if (frame === null) return;
    cancel(frame);
    frame = null;
    run(latest);
  };
  return {
    request(value: T) {
      latest = value;
      if (frame === null)
        frame = request(() => {
          frame = null;
          run(latest);
        });
    },
    flush,
    cancel() {
      if (frame !== null) cancel(frame);
      frame = null;
    },
  };
}
