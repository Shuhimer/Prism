import {SettingsDraftContext,type SettingsDraft,type DraftRegistration} from './features/settings/SettingsDraftContext';
import {useExclusiveAction} from './features/settings/useExclusiveAction';
import {DiscardSettingsDialog} from './features/settings/DiscardSettingsDialog';
import {CapacityStatus} from './features/settings/CapacityStatus';
import { ConnectionSettings } from './features/connections/ConnectionSettings';
import { SettingsNavigation, settingsSection } from './features/settings/SettingsNavigation';
import { IconAction } from './features/inputs/IconAction';
import { AgentModelsContent } from './features/ai/AgentModels';
import { Diagnostics } from './Diagnostics';
import { PersonalSettings } from './features/settings/PersonalSettings';
import { t, tx } from './i18n';
import { LanguageSettings } from './LanguageSettings';
import { useCallback,useEffect,useLayoutEffect,useRef,useState,type RefObject } from 'react';
import { SettingsHeader } from './features/settings/SettingsHeader';
import { api,post } from './api';
import { formatDate,type Profile,type Preferences } from './preferences';
import { SelectField } from './components';
import { Operations } from './Operations';
import { useDialogFocus } from './useDialogFocus';
import './settings.css';
import { auditActionLabel } from './uiLabels';
import { ReportSettings } from './ReportSettings';
import { AssetSettings } from './AssetSettings';
import { ActivitySettings } from './ActivitySettings';
import { HelpTip } from './features/inputs/HelpTip';
type Member=Pick<Profile,'subject'|'display_name'|'role'|'status'|'revision'|'bootstrap_admin'>&{last_seen_at?:string|null};
type Audit={id:string;actor:string;target:string;action:string;created_at:string;detail:unknown};
type SettingsProps = {
  profile: Profile;
  close: () => void;
  onSaved: (profile: Profile) => void;
  onModelsChanged: () => void;
  initial: string;
  onTabChange: (tab: string) => void;
  canLeaveRef: RefObject<(() => boolean) | null>;
  reportBoardId?: string;
  onOpenJobs?: () => void;
};
export function Settings({profile,close,onSaved,onModelsChanged,initial,onTabChange,canLeaveRef,reportBoardId,onOpenJobs}: SettingsProps) {
  const section = settingsSection(initial, profile.can_manage_accounts, profile.mode === 'cluster');
  const tab = section.key;
  useEffect(() => { if (initial !== tab) onTabChange(tab); }, [initial, tab, onTabChange]);
  const [draft,setDraft]=useState(profile),[error,setError]=useState(''),[message,setMessage]=useState('');
  const [modelsVisited,setModelsVisited]=useState(tab==='models');
  useEffect(() => { if (tab === 'models') setModelsVisited(true); }, [tab]);
  const [discard,setDiscard]=useState<'close'|'refresh'|{tab:string}|null>(null);
  const drafts=useRef(new Map<string,SettingsDraft>());const [,setDraftVersion]=useState(0);
  const registerDraft=useCallback<DraftRegistration>((id,value)=>{const old=drafts.current.get(id);if(value)drafts.current.set(id,value);else drafts.current.delete(id);if(!!old?.dirty!==!!value?.dirty||!!old?.busy!==!!value?.busy)setDraftVersion(v=>v+1);},[]);
  const childDirty=[...drafts.current.values()].some(value=>value.dirty),childBusy=[...drafts.current.values()].some(value=>value.busy);
  const focus=useDialogFocus(requestClose);
  const contentRef=useRef<HTMLDivElement>(null);
  useEffect(()=>{contentRef.current?.scrollTo(0,0);setError('');setMessage('');},[tab]);
  const [members,setMembers]=useState<Member[]>([]),[total,setTotal]=useState(0),[search,setSearch]=useState(''),[offset,setOffset]=useState(0),[revision,setRevision]=useState(0),[loading,setLoading]=useState(false);
  const [environment,setEnvironment]=useState<{connections:{name:string;kind:string;table_count:number}[];python_enabled:boolean;ai_credentials_ready:boolean}|null>(null);
  const [audit,setAudit]=useState<Audit[]>([]),[auditOffset,setAuditOffset]=useState(0);
  const [subject,setSubject]=useState(''),[newName,setNewName]=useState(''),[newRole,setNewRole]=useState<'admin'|'member'>('member');
  const [pending,setPending]=useState<{member:Member;role:Member['role'];status:Member['status']}|null>(null);
  const previousProfile=useRef(profile);
  useEffect(()=>{const previous=previousProfile.current;setDraft(current=>JSON.stringify([current.display_name,current.preferences])===JSON.stringify([previous.display_name,previous.preferences])?profile:current);previousProfile.current=profile;},[profile]);
  useEffect(()=>{
    if(!profile.can_manage_accounts||!['accounts','audit','environment'].includes(tab))return;
    const controller=new AbortController();setError('');setLoading(true);
    const timer=setTimeout(()=>{
      if(tab==='environment')api<typeof environment>('/admin/configuration',{signal:controller.signal}).then(setEnvironment).catch(e=>{if(!controller.signal.aborted)setError(e.message);}).finally(()=>{if(!controller.signal.aborted)setLoading(false);});
      else if(tab==='accounts')api<{accounts:Member[];total:number}>(`/admin/accounts?search=${encodeURIComponent(search)}&offset=${offset}&limit=30`,{signal:controller.signal}).then(result=>{setMembers(result.accounts);setTotal(result.total);}).catch(e=>{if(!controller.signal.aborted)setError(e.message);}).finally(()=>{if(!controller.signal.aborted)setLoading(false);});
      else api<{events:Audit[]}>(`/admin/audit?offset=${auditOffset}&limit=30`,{signal:controller.signal}).then(result=>setAudit(result.events)).catch(e=>{if(!controller.signal.aborted)setError(e.message);}).finally(()=>{if(!controller.signal.aborted)setLoading(false);});
    },200);
    return()=>{clearTimeout(timer);controller.abort();};
  },[tab,search,offset,auditOffset,revision,profile.can_manage_accounts]);
  const action=useExclusiveAction(),busy=action.pending||childBusy;
  async function act(fn:()=>Promise<void>){await action.run(async()=>{setError('');setMessage('');try{await fn();}catch(e){setError(e instanceof Error?e.message:t("설정을 저장하지 못했습니다."));}});}
  const change=(patch:Partial<Preferences>)=>setDraft({...draft,preferences:{...draft.preferences,...patch}});
  const dirty=JSON.stringify([draft.display_name,draft.preferences])!==JSON.stringify([profile.display_name,profile.preferences]);
  function canLeave() {
    if (busy) return false;
    if (!dirty && !childDirty) return true;
    setDiscard('close');
    return false;
  }
  function requestClose() { if (canLeave()) close(); }
  function selectTab(next: string) {
    if (busy || next === tab) return;
    if (dirty || childDirty) setDiscard({tab: next});
    else onTabChange(next);
  }
  useEffect(() => {
    canLeaveRef.current = canLeave;
    return () => { canLeaveRef.current = null; };
  });
  useEffect(() => {
    if (!busy && !dirty && !childDirty) return;
    const confirmExit = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = ''; };
    window.addEventListener('beforeunload', confirmExit);
    return () => window.removeEventListener('beforeunload', confirmExit);
  }, [busy, dirty, childDirty]);
  useLayoutEffect(() => {
    // Disabling a focused submit button can move browser focus to the document body.
    const dialog = focus.current;
    if (!discard && dialog && dialog.ownerDocument.activeElement === dialog.ownerDocument.body) {
      dialog.focus({preventScroll: true});
    }
  }, [busy, dirty, discard, tab, focus]);
  const personal = tab === 'profile' || tab === 'preferences';
  return <div className="modal-backdrop settings-backdrop"><section ref={focus} tabIndex={-1}
    className="settings-dialog panel" inert={!!discard} role="dialog" aria-modal="true" aria-labelledby="settings-page-title">
    <SettingsHeader workspace={profile.workspace_name || profile.workspace} close={requestClose} busy={busy}/>
    <SettingsDraftContext.Provider value={registerDraft}><div className="settings-body">
      <SettingsNavigation disabled={busy} tab={tab} admin={profile.can_manage_accounts}
        cluster={profile.mode==='cluster'} onChange={selectTab}/>
      <div ref={contentRef} className="settings-content">
        <div className="settings-pane">
          <div className="settings-section-group">{t(section.group)}</div>
    {tab==='connections'&&profile.can_manage_accounts&&<ConnectionSettings/>}
    {(tab==='models'||modelsVisited)&&<div hidden={tab!=='models'}><AgentModelsContent onChanged={onModelsChanged}/></div>}
    {(tab === 'profile' || tab === 'preferences') && <PersonalSettings
      tab={tab} profile={profile} draft={draft} dirty={dirty} busy={busy} message={message} error={error}
      onNameChange={display_name => {setError(''); setMessage(''); setDraft(current => ({...current, display_name}));}}
      onPreferencesChange={patch => {setError(''); setMessage(''); change(patch);}}
      onSave={() => act(async () => {
        const result = await api<Profile>('/me', {
          method: 'PATCH',
          headers: {'Content-Type':'application/json'},
          body: JSON.stringify({display_name:draft.display_name, preferences:draft.preferences, revision:draft.revision}),
        });
        setDraft(result); onSaved(result); setMessage(t('설정을 저장했습니다.'));
      })}
      onRefresh={() => {
        if (dirty || childDirty) setDiscard('refresh');
        else void act(async () => {
          const fresh = await api<Profile>('/me');
          setDraft(fresh); onSaved(fresh); setMessage(t('설정을 다시 읽었습니다.'));
        });
      }}
    />}
    {tab==='profile'&&profile.mode==='local'&&<div className="settings-local-note settings-local-warning" role="note">
      <div className="settings-warning-title">
        <strong>{t('Local mode: no authentication, administrator access')}</strong>
        <HelpTip label={t('Shared deployment guidance')}>{t('Use authenticated cluster mode for shared deployments.')}</HelpTip>
      </div>
      <p>{t('Local mode has no authentication. Anyone who can access this service has administrator access.')}</p>
    </div>}
    {tab==='preferences'&&<Diagnostics/>}
    {tab==='accounts'&&profile.can_manage_accounts&&<><h3>{t("계정 관리")}</h3>{profile.mode==='cluster'&&<p className="small-note">{t("인증 서비스의 계정 ID를 이 워크스페이스에 등록합니다. 계정 생성·비밀번호 발급·초대 메일 발송은 인증 서비스에서 처리합니다. 유효한 워크스페이스 인증을 가진 사용자는 첫 접속 시 구성원으로 등록됩니다.")}</p>}{profile.mode==='cluster'?<form className="account-create" onSubmit={e=>{e.preventDefault();void act(async()=>{await api('/admin/accounts',post({subject,display_name:newName,role:newRole}));setSubject('');setNewName('');setRevision(v=>v+1);setMessage(t("계정을 등록했습니다."));});}}><label className="field"><span>{t("등록할 계정 ID")}</span><input required value={subject} maxLength={200} onChange={e=>setSubject(e.target.value)} disabled={busy}/></label><label className="field"><span>{t("등록할 표시 이름")}</span><input required value={newName} maxLength={80} onChange={e=>setNewName(e.target.value)} disabled={busy}/></label><SelectField label={t("등록할 역할")} value={newRole} options={[{value:'member',label:t("구성원")},{value:'admin',label:t("관리자")}]} onChange={v=>setNewRole(v as typeof newRole)} disabled={busy}/><button className="button primary" disabled={busy||!subject.trim()||!newName.trim()}>{t("계정 등록")}</button></form>:<p className="settings-note">{t("로컬 모드는 한 명의 사용자만 사용합니다. 다중 계정 관리는 서버 모드에서 제공됩니다.")}</p>}
    <label className="field"><span>{t("계정 검색")}</span><input type="search" value={search} onChange={e=>{setSearch(e.target.value);setOffset(0);}} placeholder={t("계정 ID 또는 표시 이름")}/></label><p className="small-note">{tx("전체 {0}명 · 한 번에 30명 표시",[total])}</p>{loading?<p role="status">{t("계정을 불러오는 중…")}</p>:!members.length?<p>{t("조건에 맞는 계정이 없습니다.")}</p>:<div className="account-list">{members.map(member=><article key={member.subject}><div><strong>{member.display_name}</strong><small>{member.subject}</small><small>{tx("최종 접속: {0}",[formatDate(member.last_seen_at)])}</small><span className={`badge ${member.status==='active'?'neutral':'warning'}`}>{member.role==='admin'?t("관리자"):t("구성원")} · {member.status==='active'?t("이용 중"):t("이용 중지")}</span></div>{member.subject===profile.subject||member.bootstrap_admin?<span className="small-note">{member.subject===profile.subject?t("내 계정"):t("초기 관리자")}</span>:<div className="button-row"><button className="button" disabled={busy} onClick={()=>setPending({member,role:member.role==='admin'?'member':'admin',status:member.status})}>{member.role==='admin'?t("구성원으로 변경"):t("관리자로 변경")}</button><button className="button" disabled={busy} onClick={()=>setPending({member,role:member.role,status:member.status==='active'?'suspended':'active'})}>{member.status==='active'?t("이용 중지"):t("이용 재개")}</button></div>}</article>)}</div>}
    <div className="settings-actions"><IconAction label={t("이전")} icon="previous" disabled={offset===0||loading} onClick={()=>setOffset(Math.max(0,offset-30))}/><IconAction label={t("다음")} icon="next" disabled={offset+30>=total||loading} onClick={()=>setOffset(offset+30)}/><IconAction label={t("목록 새로고침")} icon="refresh" disabled={loading} onClick={()=>setRevision(v=>v+1)}/></div>
    {pending&&<section className="settings-confirm" aria-label={t("계정 변경 확인")}><strong>{tx("{0} 계정 변경",[pending.member.display_name])}</strong><p>{tx("{0} · {1}로 변경합니다.{2}",[pending.role==='admin'?t("관리자"):t("구성원"),pending.status==='active'?t("이용 가능"):t("이용 중지"),pending.status==='suspended'?t(" 진행 중인 요청은 완료될 수 있으며, 이후 요청과 작업 결과 게시를 차단합니다."):''])}</p><button className="button primary" disabled={busy} onClick={()=>void act(async()=>{await api(`/admin/accounts/${encodeURIComponent(pending.member.subject)}`,{method:'PATCH',headers:{'Content-Type':'application/json'},body:JSON.stringify({role:pending.role,status:pending.status,revision:pending.member.revision})});setPending(null);setRevision(v=>v+1);setMessage(t("계정 상태를 변경했습니다."));})}>{t("변경 적용")}</button><button className="button" disabled={busy} onClick={()=>setPending(null)}>{t("취소")}</button></section>}
    </>}
    {tab==='audit'&&profile.can_manage_accounts&&<><h3>{t("관리 변경 기록")}</h3>{loading?<p role="status">{t("변경 기록을 불러오는 중…")}</p>:audit.map(event=><article className="audit-event" key={event.id}><strong>{auditActionLabel[event.action]||t("관리 설정 변경")}</strong><span>{event.actor} → {event.target}</span><time>{formatDate(event.created_at)}</time><details><summary>{t("변경 내용")}</summary><pre>{JSON.stringify(event.detail,null,2)}</pre></details></article>)}{!loading&&!audit.length&&<p>{t("변경 기록이 없습니다.")}</p>}<div className="settings-actions"><IconAction label={t("이전")} icon="previous" disabled={!auditOffset||loading} onClick={()=>setAuditOffset(Math.max(0,auditOffset-30))}/><IconAction label={t("다음")} icon="next" disabled={audit.length<30||loading} onClick={()=>setAuditOffset(auditOffset+30)}/></div></>}
    {(tab==='reports'||profile.can_manage_accounts&&['smtp','builds'].includes(tab))&&<ReportSettings initialBoardId={reportBoardId} key={tab} admin={tab==='smtp'} builds={tab==='builds'}/>}
    {tab==='language'&&profile.can_manage_accounts&&<LanguageSettings/>}
    {tab==='my-assets'&&<AssetSettings personal/>}
    {tab==='assets'&&profile.can_manage_accounts&&<AssetSettings/>}
    {['activity','retention'].includes(tab)&&profile.can_manage_accounts&&<ActivitySettings key={tab} retention={tab==='retention'}/>}
    {tab==='environment'&&profile.can_manage_accounts&&<><h3>{t("실행 환경")}</h3><p className="small-note">{t("이 워크스페이스에 허용된 데이터 연결과 실행 환경입니다. 접속 주소·비밀번호는 표시하지 않습니다.")}</p>{loading?<p role="status">{t("환경을 확인하는 중…")}</p>:environment&&<><dl className="settings-identity"><dt>{t("격리 Python")}</dt><dd>{environment.python_enabled?t("사용 가능"):t("운영 설정 필요")}</dd><dt>{t("AI 인증정보 저장")}</dt><dd>{environment.ai_credentials_ready?t("암호화 키 설정됨"):t("운영 설정 필요")}</dd></dl>{environment.connections.length?environment.connections.map(item=><article className="audit-event" key={item.name}><strong>{item.name}</strong><span>{tx("{0} · 허용 테이블 {1}개",[item.kind.toUpperCase(),item.table_count])}</span></article>):<p>{t("등록된 데이터 연결이 없습니다.")}</p>}<p className="settings-note">{t("Workspace administrators manage connection credentials. Deployment operators manage JDBC drivers, encryption keys, Python images and sign-in.")}</p></>}</>}
    {tab==='operations'&&(profile.can_manage_accounts||profile.mode==='cluster')&&<>{profile.mode==='cluster'?<Operations onOpenJobs={onOpenJobs}/>:<h3>{t('운영 상태')}</h3>}{profile.can_manage_accounts&&<CapacityStatus initiallyOpen={profile.mode==='local'}/>}</>}
    {!personal&&message&&<p className="settings-success" role="status">{message}</p>}{!personal&&error&&<p className="error-banner" role="alert">{error}</p>}
    </div></div></div></SettingsDraftContext.Provider></section>{discard&&<DiscardSettingsDialog cancel={()=>setDiscard(null)} discard={()=>{const destination=discard;setDiscard(null);setDraft(profile);for(const draft of drafts.current.values())if(draft.dirty)draft.discard();if(destination==='close')close();else if(typeof destination==='object'&&destination){onTabChange(destination.tab);}else void act(async()=>{const fresh=await api<Profile>('/me');setDraft(fresh);onSaved(fresh);setMessage(t("설정을 다시 읽었습니다."));});}}/>}</div>;
}
