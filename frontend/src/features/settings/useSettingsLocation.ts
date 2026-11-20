import { useCallback, useEffect, useRef, useState } from 'react';

const settingsEntry = 'prismSettingsEntry';

function readTab(): string | null {
  return new URLSearchParams(window.location.search).get('settings');
}

function writeTab(tab: string | null, push = false) {
  const url = new URL(window.location.href);
  if (tab === null) url.searchParams.delete('settings');
  else url.searchParams.set('settings', tab);
  if (push) {
    window.history.pushState({...window.history.state, [settingsEntry]: true}, '', url);
  } else {
    window.history.replaceState(window.history.state, '', url);
  }
}

/** One history entry per settings visit. Changing sections keeps Back pointed at the workspace. */
export function useSettingsLocation() {
  const [tab, setTab] = useState(readTab);
  const canLeaveRef = useRef<(() => boolean) | null>(null);
  const closing = useRef(false);

  useEffect(() => {
    function navigate() {
      const next = readTab();
      if (next === null && tab !== null && !closing.current && canLeaveRef.current?.() === false) {
        // Back already changed the URL. Restore the visit while the user chooses what to do with the draft.
        writeTab(tab, true);
      } else {
        setTab(next);
      }
      closing.current = false;
    }
    window.addEventListener('popstate', navigate);
    return () => window.removeEventListener('popstate', navigate);
  }, [tab]);

  const openSettings = useCallback((next = 'profile') => {
    if (closing.current || readTab() === next) return;
    writeTab(next, readTab() === null);
    setTab(next);
  }, []);

  const closeSettings = useCallback(() => {
    if (closing.current) return;
    if (window.history.state?.[settingsEntry] && readTab() !== null) {
      closing.current = true;
      window.history.back();
    } else {
      // A direct link has no workspace history entry behind it.
      writeTab(null);
      setTab(null);
    }
  }, []);

  return {settingsOpen: tab !== null, settingsInitial: tab ?? 'profile',
    openSettings, closeSettings, onSettingsTabChange: openSettings, canLeaveRef};
}
