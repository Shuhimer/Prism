import {useEffect, useSyncExternalStore} from 'react';
import {registerMap} from 'echarts/core';

type MapState = 'idle' | 'loading' | 'ready' | 'error';
let state: MapState = 'idle';
const listeners = new Set<()=>void>();
const snapshot = () => state;
const idleSnapshot = () => 'idle' as const;
const subscribe = (listener:()=>void) => {
  listeners.add(listener);
  return () => {listeners.delete(listener);};
};
const skipSubscription = () => () => {};

function update(next: MapState) {
  state = next;
  listeners.forEach(listener => listener());
}

async function load() {
  if (state === 'loading' || state === 'ready') return;
  update('loading');
  try {
    const response = await fetch(new URL('../../assets/maps/world.json', import.meta.url));
    if (!response.ok) throw new Error(String(response.status));
    registerMap('prism-world', await response.json());
    update('ready');
  } catch {
    update('error');
  }
}

/** Visible maps share loading, including recovery from a failed request. */
export function useWorldMap(needed: boolean) {
  const status = useSyncExternalStore(needed ? subscribe : skipSubscription, needed ? snapshot : idleSnapshot, idleSnapshot);
  useEffect(() => { if (needed && state === 'idle') void load(); }, [needed]);
  return {ready: !needed || status === 'ready', failed: needed && status === 'error', retry: load};
}
