export type FilterHistory<T> = {
  boardId: string;
  guardKey: string;
  states: T[];
  cursor: number;
};

const maxChanges = 20;

export function recordFilterChange<T>(
  history: FilterHistory<T> | null, boardId: string, guardKey: string, previous: T, next: T,
): FilterHistory<T> {
  const sameScope = history?.boardId === boardId && history.guardKey === guardKey;
  const prior = sameScope ? history.states.slice(0, history.cursor + 1) : [previous];
  // Selection changes create new arrays and conditions. Retain these immutable values by reference.
  const states = [...prior.slice(-maxChanges), next];
  return { boardId, guardKey, states, cursor: states.length - 1 };
}

export function stepFilterHistory<T>(history: FilterHistory<T> | null, offset: -1 | 1): FilterHistory<T> | null {
  if (!history) return null;
  const cursor = history.cursor + offset;
  return cursor >= 0 && cursor < history.states.length ? { ...history, cursor } : null;
}
