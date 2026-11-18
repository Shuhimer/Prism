import { useState } from 'react';
import { Activity, Archive, ArchiveRestore, Bot, CalendarClock, Clock, Database, HeartPulse, History, Languages, Mail, Plug, Settings2, Shield, UserRound } from 'lucide-react';
import { t } from '../../i18n';
import { SelectField } from '../../components';
const groups = [
  {label:'개인 설정',admin:false,items:[['profile','내 프로필',UserRound],['preferences','화면·분석 설정',Settings2],['models','AI 모델 설정',Bot],['my-assets','대시보드 복구',ArchiveRestore],['reports','내 보고서 예약',CalendarClock]]},
  {label:'Data and execution',admin:true,items:[['connections','Data connections',Database],['builds','데이터 빌드 현황',Activity],['environment','실행 환경',Plug]]},
  {label:'Workspace administration',admin:true,items:[['accounts','계정 관리',Shield],['language','언어·시간대',Languages],['smtp','SMTP·보고서 운영',Mail]]},
  {label:'Operations and history',admin:true,items:[['operations','운영 상태',HeartPulse],['activity','사용자 수행 이력',Activity],['audit','관리 변경 기록',History],['assets','자산 보존·복구',Archive],['retention','로그 보존 정책',Clock]]},
] as const;
export function SettingsNavigation({tab,admin,cluster=false,onChange,disabled=false}:{tab:string;admin:boolean;cluster?:boolean;disabled?:boolean;onChange:(tab:string)=>void}) {
  const [query,setQuery]=useState('');
  const allowedGroups=groups.map(group=>({...group,items:group.items.filter(([key])=>!group.admin||admin||(cluster&&key==='operations'))})).filter(group=>group.items.length);
  const visibleGroups=allowedGroups.map(group=>({...group,items:group.items.filter(([,label])=>`${t(group.label)} ${t(label)}`.toLowerCase().includes(query.trim().toLowerCase()))})).filter(group=>group.items.length);
  return <nav className="settings-navigation" aria-label={t('설정 메뉴')}><div className="settings-mobile-navigation"><SelectField disabled={disabled} searchable label={t('설정 메뉴')} value={tab} options={allowedGroups.flatMap(group=>group.items.map(([value,label])=>({value,label:t(label)})))} onChange={onChange}/></div><input type="search" aria-label={t('Search settings')} placeholder={t('Search settings')} value={query} onChange={e=>setQuery(e.target.value)}/>{!visibleGroups.length&&<div className="settings-search-empty" role="status"><p>{t('No matching settings.')}</p><button type="button" onClick={()=>setQuery('')}>{t('Clear search')}</button></div>}{visibleGroups.map(group=>{
    const items=group.items;
    return !!items.length&&<div className="settings-nav-group" key={group.label}><small>{t(group.label)}</small>{items.map(([key,label,Icon])=><button disabled={disabled} key={key} aria-current={tab===key?'page':undefined} onClick={()=>onChange(key)}><Icon size={16} aria-hidden="true"/>{t(label)}</button>)}</div>;
  })}</nav>;
}
