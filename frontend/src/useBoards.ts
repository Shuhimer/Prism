import { selectedWorkspace } from './features/home/workspaceUrl';
import { t, tr } from './i18n';
import { uuid } from './types';
import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from './api';
import type { Board } from './types';

const key = 'prism.boards.v1';
const blank = (): Board[] => [{ id: uuid(), name: t("나의 첫 번째 대시보드"), widgets: [] }];
const content = (board: Board) => JSON.stringify({ name: board.name, widgets: board.widgets });
const message = (error: unknown) => error instanceof Error ? error.message : t("서버 저장 실패");
const status = (error: unknown) => error && typeof error === 'object' && 'status' in error ? Number(error.status) : 0;

export function useBoards() {
  const [boards, setBoards] = useState<Board[]>(blank);
  const [mode, setMode] = useState('loading');
  const [syncError, setSyncError] = useState('');
  const [syncState, setSyncState] = useState(t("불러오는 중"));
  const [retryVersion, setRetryVersion] = useState(0);
  const revisions = useRef(new Map<string, number>());
  const saved = useRef(new Map<string, string>());
  const isBoardSaved = useCallback((board: Board) => saved.current.get(board.id) === content(board), []);
  const latest = useRef(boards); latest.current = boards;
  const saving = useRef(false), paused = useRef(false);
  const failures = useRef(0);
  const loading = useRef(false);
  const alive = useRef(true);

  async function load(preserveDrafts: boolean) {
    if (loading.current || saving.current) {
      setSyncError(t("저장 또는 불러오기가 끝난 뒤 다시 시도해 주세요."));
      return;
    }
    loading.current = true;
    paused.current = true;
    setSyncState(t("불러오는 중"));
    try {
      const capability = await api<{ mode: string }>('/capabilities');
      let initial: Board[];
      if (capability.mode === 'cluster' || capability.mode === 'local') {
        const [owned, incoming] = await Promise.all([api<Board[]>('/dashboards'), capability.mode === 'cluster' ? api<Board[]>('/shared-dashboards') : Promise.resolve([] as Board[])]);
        const remote = [...owned, ...incoming.map(b => ({ ...b, widgets: b.widgets.map(w => ({ ...w, sharedBoardId: b.id })) }))];
        // A conflict refresh must never silently replace unsaved work. Fork each
        // dirty draft before adopting server revisions; the copies save as new boards.
        const drafts = preserveDrafts ? latest.current.filter(b => b.role !== 'viewer' && saved.current.get(b.id) !== content(b)).map(b => ({
          ...b, id: uuid(), name: tr`${b.name.slice(0, 108)} (복구 초안)`, revision: undefined, role: undefined, visibility: undefined,
        })) : [];
        revisions.current.clear(); saved.current.clear();
        for (const b of remote) {
          if (b.revision) revisions.current.set(b.id, b.revision);
          saved.current.set(b.id, content(b));
        }
        initial = [...remote, ...drafts];
        if (!initial.length && capability.mode==='local' && (!selectedWorkspace() || selectedWorkspace()==='local') && localStorage.getItem('prism.boards.imported.v1')!=='true') {
          try { const legacy=JSON.parse(localStorage.getItem(key)||'null');if(Array.isArray(legacy)&&legacy.every(b=>typeof b.id==='string'&&typeof b.name==='string'&&Array.isArray(b.widgets)))initial=legacy.map(b=>({...b,revision:undefined})); } catch { /* Use an empty board if browser data is invalid. */ }
        }
        if (!initial.length) initial = blank();
        setSyncError(drafts.length ? tr`저장되지 않은 변경 ${drafts.length}개를 별도 복구 초안으로 보존했습니다.` : '');
      } else {
        try { initial = JSON.parse(localStorage.getItem(key) || 'null'); } catch { initial = blank(); }
        if (!Array.isArray(initial) || !initial.length || initial.some(b => typeof b.id !== 'string' || typeof b.name !== 'string' || !Array.isArray(b.widgets))) initial = blank();
        setSyncError('');
      }
      if (alive.current) {
        failures.current = 0; paused.current = false;
        latest.current = initial; setBoards(initial); setMode(capability.mode);
        setSyncState(capability.mode === 'cluster' ? t("서버 버전 불러옴") : t("로컬 서버 저장"));
      }
    } catch (error) {
      if (alive.current) { setSyncError(tr`${message(error)} 다시 연결을 눌러 주세요. 현재 초안은 유지됩니다.`); setSyncState(t("저장소 연결 실패")); }
    } finally { loading.current = false; }
  }

  useEffect(() => {
    alive.current = true;
    void load(false);
    return () => { alive.current = false; };
  }, []);

  useEffect(() => {
    const protect = (event: BeforeUnloadEvent) => {
      if (mode !== 'loading' && latest.current.some(b => b.role !== 'viewer' && saved.current.get(b.id) !== content(b))) {
        event.preventDefault(); event.returnValue = '';
      }
    };
    window.addEventListener('beforeunload', protect);
    return () => window.removeEventListener('beforeunload', protect);
  }, [mode]);

  function retrySync() {
    if (mode === 'loading') { void load(false); return; }
    failures.current = 0; paused.current = false;
    setSyncError(''); setSyncState(t("저장 재시도")); setRetryVersion(n => n + 1);
  }
  async function reloadBoards() { await load(true); }
  async function deleteBoard(id:string) {
    if(loading.current||saving.current||mode==='loading')throw new Error(t('저장 또는 불러오기가 끝난 뒤 다시 시도해 주세요.'));
    const target=latest.current.find(board=>board.id===id);
    if(!target||target.shared||(target.role&&target.role!=='owner'))throw new Error(t('Only the dashboard owner can delete it.'));
    const wasPaused=paused.current;
    paused.current=true;saving.current=true;
    try {
      // Flush this board before trashing it so recovery includes the latest edits.
      if(saved.current.get(id)!==content(target)||!revisions.current.has(id)){
        const result=await api<Board>(`/dashboards/${encodeURIComponent(id)}`,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:target.name,widgets:target.widgets,revision:revisions.current.get(id)??null})});
        revisions.current.set(id,result.revision!);saved.current.set(id,content(target));
      }
      await api(`/assets/dashboard/${encodeURIComponent(id)}`,{method:'DELETE',headers:{'Content-Type':'application/json'},body:JSON.stringify({revision:revisions.current.get(id)})});
      revisions.current.delete(id);saved.current.delete(id);
      const remaining=latest.current.filter(board=>board.id!==id);
      latest.current=remaining.length?remaining:blank();setBoards(latest.current);
    } finally {saving.current=false;paused.current=wasPaused;}
  }


  /** Agent application waits for durable acknowledgement before reporting success. */
  async function persistAgentBoard(next:Board,signal?:AbortSignal,isNew=false){
    if(saving.current||loading.current||paused.current||mode==='loading')throw new Error(t('저장 또는 불러오기가 끝난 뒤 다시 시도해 주세요.'));
    const original=latest.current.find(board=>board.id===next.id);
    const originalContent=original?content(original):undefined;
    saving.current=true;
    try{
      let result:Board|undefined;
      if(isNew){
        // Stable application IDs recover a create response lost after commit.
        result=(await api<Board[]>('/dashboards',{signal})).find(value=>value.id===next.id);
      }
      if(!result){
        const revision=revisions.current.get(next.id)??null;
        if(!isNew&&next.revision!=null&&revision!==next.revision)throw new Error(t('대시보드가 변경되었습니다. 다시 확인해 주세요.'));
        result=await api<Board>(`/dashboards/${encodeURIComponent(next.id)}`,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:next.name,widgets:next.widgets,revision}),signal});
      }
      revisions.current.set(result.id,result.revision!);saved.current.set(result.id,content(result));
      const confirmed=result;
      setBoards(previous=>{
        const found=previous.find(board=>board.id===confirmed.id);
        const updated=found?previous.map(board=>board.id===confirmed.id?(originalContent!==undefined&&content(board)!==originalContent?{...board,revision:confirmed.revision,role:confirmed.role,visibility:confirmed.visibility}:confirmed):board):[...previous,confirmed];
        latest.current=updated;return updated;
      });
      setSyncState(t('서버 저장 완료'));setSyncError('');
      return confirmed;
    }finally{saving.current=false;}
  }


  useEffect(() => {
    if (mode === 'loading') return;
    if (paused.current) return;
    const delay = failures.current ? Math.min(8000, 1000 * 2 ** (failures.current - 1)) : 400;
    const timer = setTimeout(async () => {
      if (saving.current || paused.current || loading.current) return;
      saving.current = true; setSyncState(t("서버 저장 중"));
      try {
        while (true) {
          const next = latest.current.find(b => b.role !== 'viewer' && saved.current.get(b.id) !== content(b));
          if (!next) break;
          const snapshot = { name: next.name, widgets: next.widgets };
          const result = await api<Board>(`/dashboards/${encodeURIComponent(next.id)}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ...snapshot, revision: revisions.current.get(next.id) ?? null }) });
          if (!alive.current) return;
          revisions.current.set(next.id, result.revision!);
          saved.current.set(next.id, JSON.stringify(snapshot));
          // Keep edits made during the request; only merge server-owned metadata.
          // Metadata is excluded from content(), so this never triggers a save loop.
          setBoards(current => {
            const updated = current.map(b => b.id === next.id ? { ...b, revision: result.revision, role: result.role, visibility: result.visibility } : b);
            latest.current = updated;
            return updated;
          });
          failures.current = 0;
        }
        if(mode==='local'&&(!selectedWorkspace()||selectedWorkspace()==='local'))try{localStorage.setItem('prism.boards.imported.v1','true');}catch{/* Durable server save succeeded. */}
        setSyncState(t("서버 저장 완료")); setSyncError('');
      } catch (error) {
        if (!alive.current) return;
        const code = status(error);
        const transient = code === 0 || code === 408 || code === 429 || code >= 500;
        failures.current += 1;
        if (transient && failures.current <= 3) {
          setSyncState(t("연결 복구 후 재시도"));
          setSyncError(tr`${message(error)} 자동 재시도 중 (${failures.current}/3). 현재 편집 내용은 유지됩니다.`);
          setRetryVersion(n => n + 1);
        } else {
          paused.current = true; setSyncState(t("저장 중단"));
          setSyncError(tr`${message(error)} 현재 초안은 유지됩니다. 저장 재시도 또는 서버 버전 불러오기를 선택하세요. 서버 버전을 불러오면 미저장 변경은 별도 복구 초안으로 보존합니다.`);
        }
      } finally { saving.current = false; }
    }, delay);
    return () => clearTimeout(timer);
  }, [boards, mode, retryVersion]);
  return { boards, setBoards, isBoardSaved, mode, syncError, syncState, retrySync, reloadBoards, deleteBoard, persistAgentBoard };
}
