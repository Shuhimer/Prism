export const POLL_BASE_MS = 5000;
export const POLL_MAX_MS = 60000;

/** Delay before the next poll: base interval doubled per consecutive failure, capped. */
export function pollDelay(
  failures: number,
  base = POLL_BASE_MS,
  max = POLL_MAX_MS,
): number {
  const count = Math.max(0, Math.floor(failures));
  return Math.min(max, base * 2 ** Math.min(count, 30));
}
