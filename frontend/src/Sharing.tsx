import {Share2} from 'lucide-react';
import { t, tr, tx } from './i18n';
import { useEffect, useState } from 'react';
import { api } from './api';

type Policy = { visibility: 'restricted' | 'workspace'; owner: string; members: { subject: string; role: 'viewer' | 'editor' }[]; guests: { id: string; workspace: string; subject: string; url: string }[]; url: string };

/** Requires a saved server board. The URL is authenticated, never a bearer grant. */
export function Sharing({ boardId, onChanged, compact=false }: { compact?:boolean; boardId: string; onChanged?: () => void }) {
  const [open, setOpen] = useState(false);
  const [policy, setPolicy] = useState<Policy | null>(null);
  const [subject, setSubject] = useState('');
  const [guestWorkspace, setGuestWorkspace] = useState('');
  const [guestSubject, setGuestSubject] = useState('');
  const [role, setRole] = useState<'viewer' | 'editor'>('viewer');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);
  useEffect(() => { setOpen(false); setPolicy(null); setError(''); }, [boardId]);
  useEffect(() => {
    if (!open) return;
    const controller = new AbortController();
    api<Policy>(`/dashboards/${encodeURIComponent(boardId)}/sharing`, { signal: controller.signal }).then(setPolicy).catch(e => { if (!controller.signal.aborted) setError(e.message); });
    return () => controller.abort();
  }, [open, boardId]);
  async function change(path: string, method: string, body: unknown) {
    setBusy(true); setError('');
    try {
      setPolicy(await api<Policy>(`/dashboards/${encodeURIComponent(boardId)}/${path}`, { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }));
      onChanged?.();
    } catch (e) { setError(e instanceof Error ? e.message : t("공유 설정을 저장하지 못했습니다.")); }
    finally { setBusy(false); }
  }
  async function copy(path?: string) {
    if (!policy) return;
    try { await navigator.clipboard.writeText(new URL(path || policy.url, window.location.origin).href); setCopied(true); }
    catch { setError(t("주소를 복사하지 못했습니다. 아래 주소를 직접 복사해 주세요.")); }
  }
  return <div className="dropdown">
    <button className={compact?"icon-button":"button"} aria-label={t("공유 설정")} title={t("공유 설정")} onClick={() => setOpen(!open)} aria-expanded={open}>{compact?<Share2 size={18}/>:t("공유 설정")}</button>
    {open && <section className="panel" aria-label={t("대시보드 공유 설정")} style={{ position: 'absolute', right: 0, zIndex: 30, width: 360, maxWidth: '90vw', maxHeight: '75vh', overflowY: 'auto', padding: 20 }}>
      <h3>{t("대시보드 공유")}</h3>
      <p className="small-note">{t("같은 워크스페이스에 로그인한 사용자를 계정 ID로 초대합니다. 링크만으로 접근 권한이 생기지 않습니다. 데이터셋은 기존 워크스페이스 공유 정책을 따릅니다.")}</p>
      {error && <p role="alert">{error}</p>}
      {policy && <>
        <label className="field"><span>{t("공유 범위")}</span><select value={policy.visibility} disabled={busy} onChange={e => change('sharing', 'PUT', { visibility: e.target.value })}>
          <option value="restricted">{t("소유자와 초대된 사용자")}</option><option value="workspace">{t("워크스페이스 모두 편집 가능")}</option>
        </select></label>
        {policy.visibility === 'workspace' && <p className="small-note">{t("초대를 삭제해도 워크스페이스 기본 편집 권한은 남습니다. 완전히 회수하려면 공유 범위를 초대된 사용자로 바꾸세요.")}</p>}
        <p className="small-note">{tx("소유자: {0}",[policy.owner])}</p>
        <form onSubmit={e => { e.preventDefault(); void change('members', 'PUT', { subject: subject.trim(), role }); }}>
          <label className="field"><span>{t("계정 ID (로그인 subject)")}</span><input required maxLength={200} value={subject} onChange={e => setSubject(e.target.value)} /></label>
          <label className="field"><span>{t("권한")}</span><select value={role} onChange={e => setRole(e.target.value as 'viewer' | 'editor')}><option value="viewer">{t("보기만")}</option><option value="editor">{t("편집")}</option></select></label>
          <button className="button" disabled={busy || !subject.trim()}>{t("초대 / 권한 변경")}</button>
        </form>
        <ul>{policy.members.map(member => <li key={member.subject}>{member.subject} · {member.role === 'viewer' ? t("보기만") : t("편집")} <button className="text-button" disabled={busy} onClick={() => change('members', 'DELETE', { subject: member.subject })}>{t("초대 회수")}</button></li>)}</ul>
        <hr />
        <h4>{t("다른 워크스페이스에 보기 전용 공유")}</h4>
        <p className="small-note">{t("받는 사람의 워크스페이스 ID와 계정 ID가 모두 일치할 때만 열립니다. 저장된 위젯과 차트 연동만 제공하며 원본 데이터·분석 파일·편집 권한은 제공하지 않습니다.")}</p>
        <form onSubmit={e => { e.preventDefault(); void change('guests', 'PUT', { workspace: guestWorkspace.trim(), subject: guestSubject.trim() }); }}>
          <label className="field"><span>{t("받는 워크스페이스 ID")}</span><input required maxLength={200} value={guestWorkspace} onChange={e => setGuestWorkspace(e.target.value)} /></label>
          <label className="field"><span>{t("받는 계정 ID")}</span><input required maxLength={200} value={guestSubject} onChange={e => setGuestSubject(e.target.value)} /></label>
          <button className="button" disabled={busy || !guestWorkspace.trim() || !guestSubject.trim()}>{t("외부 보기 초대")}</button>
        </form>
        <ul>{(policy.guests || []).map(guest => <li key={guest.id}>
          <p>{tx("{0} / {1} · 보기 전용",[guest.workspace,guest.subject])}</p>
          <input aria-label={tr`${guest.subject} 외부 공유 주소`} readOnly value={new URL(guest.url, window.location.origin).href} onFocus={e => e.target.select()} />
          <button className="text-button" onClick={() => copy(guest.url)}>{t("외부 주소 복사")}</button>
          <button className="text-button" disabled={busy} onClick={() => change(`guests/${encodeURIComponent(guest.id)}`, 'DELETE', undefined)}>{t("외부 초대 회수")}</button>
        </li>)}</ul>
        <label className="field"><span>{t("로그인이 필요한 보드 주소")}</span><input readOnly value={new URL(policy.url, window.location.origin).href} onFocus={e => e.target.select()} /></label>
        <button className="button" onClick={() => copy()}>{copied ? t("주소 복사 완료") : t("주소 복사")}</button>
      </>}
      <button className="text-button" onClick={() => setOpen(false)}>{t("닫기")}</button>
    </section>}
  </div>;
}
