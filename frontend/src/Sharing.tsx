import './features/sharing/sharing.css';
import {Share2,X} from 'lucide-react';
import { t, tr, tx } from './i18n';
import { useEffect, useRef, useState } from 'react';
import { api } from './api';
import {PrincipalPicker,useDirectoryLabels} from './features/directory/PrincipalPicker';

type Policy = { visibility: 'restricted' | 'workspace'; owner: string; members: { subject: string; role: 'viewer' | 'editor' }[]; guests: { id: string; workspace: string; subject: string; url: string }[]; url: string };

/** Requires a saved server board. The URL is authenticated, never a bearer grant. */
export function Sharing({ boardId, onChanged, compact=false }: { compact?:boolean; boardId: string; onChanged?: () => void }) {
  const [open, setOpen] = useState(false);
  const [snapshot, setPolicy] = useState<{boardId:string; policy:Policy} | null>(null);
  const policy = snapshot?.boardId === boardId ? snapshot.policy : null;
  const [subject, setSubject] = useState('');
  const [guestWorkspace, setGuestWorkspace] = useState('');
  const [guestSubject, setGuestSubject] = useState('');
  const [role, setRole] = useState<'viewer' | 'editor'>('viewer');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);
  const boardRef = useRef(boardId); boardRef.current = boardId;
  const action = useRef<AbortController | null>(null), locked = useRef(false), policyEpoch = useRef(0);
  const trigger = useRef<HTMLButtonElement>(null);
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    action.current?.abort(); action.current=null; locked.current=false;
    setOpen(false); setPolicy(null); setError(''); setBusy(false); setCopied(false);
    setSubject(''); setGuestWorkspace(''); setGuestSubject(''); setRole('viewer');
    return () => { action.current?.abort(); action.current=null; locked.current=false; };
  }, [boardId]);
  useEffect(() => {
    if (!open) return;
    const controller = new AbortController(); const epoch=policyEpoch.current;
    setPolicy(null); setError('');
    api<Policy>(`/dashboards/${encodeURIComponent(boardId)}/sharing`, { signal: controller.signal }).then(value => { if (!controller.signal.aborted && boardRef.current===boardId && policyEpoch.current===epoch) setPolicy({boardId,policy:value}); }).catch(e => { if (!controller.signal.aborted && boardRef.current===boardId && policyEpoch.current===epoch) setError(e.message); });
    return () => controller.abort();
  }, [open, boardId, retry]);
  const displaySubject=useDirectoryLabels(boardId,open&&policy?[policy.owner,...policy.members.map(member=>member.subject)]:[]);
  async function change(path: string, method: string, body: unknown) {
    if(locked.current)return;
    locked.current=true; policyEpoch.current++;
    const controller=new AbortController(); action.current=controller;
    setBusy(true); setError('');
    try {
      const value=await api<Policy>(`/dashboards/${encodeURIComponent(boardId)}/${path}`, { method, signal:controller.signal, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
      if(controller.signal.aborted || boardRef.current!==boardId)return;
      policyEpoch.current++; setPolicy({boardId,policy:value}); onChanged?.();
    } catch (e) { if(!controller.signal.aborted && boardRef.current===boardId)setError(e instanceof Error ? e.message : t("공유 설정을 저장하지 못했습니다.")); }
    finally { if(action.current===controller){action.current=null;locked.current=false;setBusy(false);} }
  }

  async function copy(path?: string) {
    if (!policy) return;
    try { await navigator.clipboard.writeText(new URL(path || policy.url, window.location.origin).href); if(boardRef.current===boardId)setCopied(true); }
    catch { if(boardRef.current===boardId)setError(t("주소를 복사하지 못했습니다. 아래 주소를 직접 복사해 주세요.")); }
  }
  function close(){setOpen(false);trigger.current?.focus();}
  return <div className="dropdown">
    <button ref={trigger} className={compact?"icon-button":"button"} aria-label={t("공유 설정")} title={t("공유 설정")} onClick={() => setOpen(!open)} aria-expanded={open}>{compact?<Share2 size={18}/>:t("공유 설정")}</button>
    {open && <section onKeyDown={event=>{if(event.key==='Escape'){event.preventDefault();event.stopPropagation();close();}}} className="panel sharing-panel" aria-label={t("대시보드 공유 설정")} style={{ position: 'absolute', right: 0, zIndex: 30, width: 360, maxWidth: '90vw', maxHeight: '75vh', overflowY: 'auto', padding: 20 }}>
      <div className="sharing-heading"><h3>{t("대시보드 공유")}</h3><button type="button" className="icon-button" aria-label={t("닫기")} onClick={close}><X size={16}/></button></div>
      <p className="small-note">{t("Invite people by name or account ID. Opening the link requires access. Workspace dataset permissions still apply.")}</p>
      {error && <p role="alert">{error}{!policy&&<button type="button" className="text-button" onClick={()=>setRetry(value=>value+1)}>{t("다시 조회")}</button>}</p>}
      {!policy&&!error&&<p role="status">{t("Working…")}</p>}
      {policy && <>
        <label className="field"><span>{t("공유 범위")}</span><select value={policy.visibility} disabled={busy} onChange={e => change('sharing', 'PUT', { visibility: e.target.value })}>
          <option value="restricted">{t("소유자와 초대된 사용자")}</option><option value="workspace">{t("워크스페이스 모두 편집 가능")}</option>
        </select></label>
        {policy.visibility === 'workspace' && <p className="small-note">{t("초대를 삭제해도 워크스페이스 기본 편집 권한은 남습니다. 완전히 회수하려면 공유 범위를 초대된 사용자로 바꾸세요.")}</p>}
        <p className="small-note">{tx("소유자: {0}",[displaySubject(policy.owner)])}</p>
        <form onSubmit={e => { e.preventDefault(); void change('members', 'PUT', { subject: subject.trim(), role }); }}><fieldset disabled={busy} style={{border:0,padding:0,margin:0,minWidth:0}}>
          <PrincipalPicker key={boardId} purpose="share" boardId={boardId} label={t('Find a person')} value={subject} onChange={setSubject} disabled={busy}/>
          <label className="field"><span>{t("권한")}</span><select value={role} onChange={e => setRole(e.target.value as 'viewer' | 'editor')}><option value="viewer">{t("보기만")}</option><option value="editor">{t("편집")}</option></select></label>
          <button className="button" disabled={busy || !subject.trim()}>{t("초대 / 권한 변경")}</button>
        </fieldset></form>
        <ul>{policy.members.map(member => <li key={member.subject}>{displaySubject(member.subject)} · {member.role === 'viewer' ? t("보기만") : t("편집")} <button className="text-button" disabled={busy} onClick={() => change('members', 'DELETE', { subject: member.subject })}>{t("초대 회수")}</button></li>)}</ul>
        <hr />
        <h4>{t("다른 워크스페이스에 보기 전용 공유")}</h4>
        <p className="small-note">{t("받는 사람의 워크스페이스 ID와 계정 ID가 모두 일치할 때만 열립니다. 저장된 위젯과 차트 연동만 제공하며 원본 데이터·분석 파일·편집 권한은 제공하지 않습니다.")}</p>
        <form onSubmit={e => { e.preventDefault(); void change('guests', 'PUT', { workspace: guestWorkspace.trim(), subject: guestSubject.trim() }); }}><fieldset disabled={busy} style={{border:0,padding:0,margin:0,minWidth:0}}>
          <label className="field"><span>{t("받는 워크스페이스 ID")}</span><input required maxLength={200} value={guestWorkspace} onChange={e => setGuestWorkspace(e.target.value)} /></label>
          <label className="field"><span>{t("받는 계정 ID")}</span><input required maxLength={200} value={guestSubject} onChange={e => setGuestSubject(e.target.value)} /></label>
          <button className="button" disabled={busy || !guestWorkspace.trim() || !guestSubject.trim()}>{t("외부 보기 초대")}</button>
        </fieldset></form>
        <ul>{(policy.guests || []).map(guest => <li key={guest.id}>
          <p>{tx("{0} / {1} · 보기 전용",[guest.workspace,guest.subject])}</p>
          <input aria-label={tr`${guest.subject} 외부 공유 주소`} readOnly value={new URL(guest.url, window.location.origin).href} onFocus={e => e.target.select()} />
          <button className="text-button" onClick={() => copy(guest.url)}>{t("외부 주소 복사")}</button>
          <button className="text-button" disabled={busy} onClick={() => change(`guests/${encodeURIComponent(guest.id)}`, 'DELETE', undefined)}>{t("외부 초대 회수")}</button>
        </li>)}</ul>
        <label className="field"><span>{t("로그인이 필요한 보드 주소")}</span><input readOnly value={new URL(policy.url, window.location.origin).href} onFocus={e => e.target.select()} /></label>
        <button className="button" onClick={() => copy()}>{copied ? t("주소 복사 완료") : t("주소 복사")}</button>
      </>}
    </section>}
  </div>;
}
