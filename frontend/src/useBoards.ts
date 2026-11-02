import { useEffect, useRef, useState } from 'react';
import { api } from './api';
import type { Board } from './types';
const key = 'prism.boards.v1';
const blank = (): Board[] => [{ id: crypto.randomUUID(), name: '나의 첫 번째 대시보드', widgets: [] }];
export function useBoards() {
  const [boards, setBoards] = useState<Board[]>(blank);
  const [mode, setMode] = useState('loading');
  const [syncError, setSyncError] = useState('');
  const [syncState, setSyncState] = useState('불러오는 중');
  const revisions = useRef(new Map<string, number>());
  const saved = useRef(new Map<string, string>());
  const latest = useRef(boards); latest.current = boards;
  const saving = useRef(false), paused = useRef(false);
  useEffect(() => {
    let active = true;
    (async () => {
      const capability = await api<{ mode: string }>('/capabilities');
      let initial: Board[];
      if (capability.mode === 'cluster') {
        initial = await api<Board[]>('/dashboards');
        for (const b of initial) { revisions.current.set(b.id, b.revision!); saved.current.set(b.id, JSON.stringify({ name: b.name, widgets: b.widgets })); }
      } else {
        try { initial = JSON.parse(localStorage.getItem(key) || 'null'); } catch { initial = blank(); }
        if (!Array.isArray(initial) || !initial.length || initial.some(b => typeof b.id !== 'string' || typeof b.name !== 'string' || !Array.isArray(b.widgets))) initial = blank();
      }
      if (active) { latest.current = initial; setBoards(initial); setMode(capability.mode); setSyncState(capability.mode === 'cluster' ? '서버 저장 완료' : '로컬 저장'); }
    })().catch(error => { if (active) { setSyncError(error.message); setSyncState('저장소 연결 실패'); } });
    return () => { active = false; };
  }, []);
  useEffect(() => {
    if (mode === 'loading') return;
    if (mode === 'local') {
      try { localStorage.setItem(key, JSON.stringify(boards)); } catch { setSyncError('브라우저에 저장하지 못했습니다. 대시보드를 JSON으로 내보내 주세요.'); }
      return;
    }
    if (paused.current) return;
    const timer = setTimeout(async () => {
      if (saving.current || paused.current) return;
      saving.current = true; setSyncState('서버 저장 중');
      try {
        while (true) {
          const next = latest.current.find(b => saved.current.get(b.id) !== JSON.stringify({ name: b.name, widgets: b.widgets }));
          if (!next) break;
          const content = { name: next.name, widgets: next.widgets };
          const result = await api<Board>(`/dashboards/${next.id}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...content, revision: revisions.current.get(next.id) ?? null }) });
          revisions.current.set(next.id, result.revision!); saved.current.set(next.id, JSON.stringify(content));
        }
        setSyncState('서버 저장 완료');
      } catch (error) {
        paused.current = true; setSyncState('저장 중단');
        setSyncError(`${error instanceof Error ? error.message : '서버 저장 실패'} 현재 편집 내용은 화면에 남아 있습니다. 대시보드를 JSON으로 내보낸 후 새로고침해 서버 버전을 확인하세요.`);
      } finally { saving.current = false; }
    }, 400);
    return () => clearTimeout(timer);
  }, [boards, mode]);
  return { boards, setBoards, mode, syncError, syncState };
}
