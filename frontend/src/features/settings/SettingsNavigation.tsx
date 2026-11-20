import { useState } from 'react';
import { Activity, Archive, ArchiveRestore, Bot, CalendarClock, Clock, Database, HeartPulse, History, Languages, Mail, Plug, Search, Settings2, Shield, UserRound } from 'lucide-react';
import { t } from '../../i18n';
import { SelectField } from '../../components';
const groups = [
  {label:'개인 설정',admin:false,items:[['profile','내 프로필',UserRound],['preferences','화면·분석 설정',Settings2],['models','AI 모델 설정',Bot],['my-assets','대시보드 복구',ArchiveRestore],['reports','내 보고서 예약',CalendarClock]]},
  {label:'Data and execution',admin:true,items:[['connections','Data connections',Database],['builds','데이터 빌드 현황',Activity],['environment','실행 환경',Plug]]},
  {label:'Workspace administration',admin:true,items:[['accounts','계정 관리',Shield],['language','언어·시간대',Languages],['smtp','SMTP·보고서 운영',Mail]]},
  {label:'Operations and history',admin:true,items:[['operations','운영 상태',HeartPulse],['activity','사용자 수행 이력',Activity],['audit','관리 변경 기록',History],['assets','자산 보존·복구',Archive],['retention','로그 보존 정책',Clock]]},
] as const;
// People often search for the control they want to change, rather than its parent section.
const settingFields: Record<string, string[]> = {
  profile: ['표시 이름', '계정 ID', '로그인 방식'],
  preferences: ['화면 언어', '시간대', '기본 테마', 'Menu position', '시작 화면', 'Show dataset and dashboard lists'],
  models: ['OpenAI', 'API', '토큰'],
  connections: ['SQL', 'API', 'JDBC', 'S3', '데이터베이스'],
  accounts: ['계정 ID', '역할'],
  language: ['기본 언어', '기본 시간대'],
  smtp: ['SMTP', '이메일'],
};

function searchText(tab: string, group: string) {
  return [t(group), ...(settingFields[tab] ?? []).map(key => t(key))].join(' ');
}

export function settingsGroups(admin: boolean, cluster: boolean) {
  return groups.map(group => ({
    label: group.label,
    items: group.items.filter(([key]) => !group.admin || admin || (cluster && key === 'operations')),
  })).filter(group => group.items.length > 0);
}

export function settingsSection(requested: string, admin: boolean, cluster: boolean) {
  for (const group of settingsGroups(admin, cluster)) {
    const item = group.items.find(([key]) => key === requested);
    if (item) return {group: group.label, key: item[0]};
  }
  return {group: groups[0].label, key: 'profile'} as const;
}

type NavigationProps = {
  tab: string;
  admin: boolean;
  cluster?: boolean;
  onChange: (tab: string) => void;
  disabled?: boolean;
};

export function SettingsNavigation({tab, admin, cluster = false, onChange, disabled = false}: NavigationProps) {
  const [query, setQuery] = useState('');
  const allowed = settingsGroups(admin, cluster);
  const terms = query.trim().toLocaleLowerCase().split(/\s+/);
  const visible = allowed.map(group => ({
    label: group.label,
    items: group.items.filter(([key,label]) => {
      const title = (t(label) + ' ' + searchText(key, group.label)).toLocaleLowerCase();
      return terms.every(term => title.includes(term));
    }),
  })).filter(group => group.items.length);

  return <nav className="settings-navigation" aria-label={t('설정 메뉴')}>
    <div className="settings-mobile-navigation">
      <SelectField disabled={disabled} required searchable label={t('설정 메뉴')} value={tab}
        options={allowed.flatMap(group => group.items.map(([value,label]) => ({value,label:t(label),searchText:searchText(value, group.label)})))}
        onChange={onChange}/>
    </div>
    <label className="settings-nav-search">
      <Search size={16} aria-hidden="true"/>
      <input type="search" aria-label={t('Search settings')} placeholder={t('Search settings')}
        value={query} onChange={event => setQuery(event.target.value)}/>
    </label>
    <div className="settings-nav-sections">
      {visible.length === 0 && <div className="settings-search-empty" role="status">
        <p>{t('No matching settings.')}</p>
        <button type="button" className="text-button" onClick={() => setQuery('')}>{t('Clear search')}</button>
      </div>}
      {visible.map(group => <div className="settings-nav-group" key={group.label} role="group" aria-label={t(group.label)}>
        <small aria-hidden="true">{t(group.label)}</small>
        {group.items.map(([key,label,Icon]) => <button type="button" disabled={disabled} key={key}
          aria-current={tab === key ? 'page' : undefined} onClick={() => onChange(key)}>
          <Icon size={16} aria-hidden="true"/>{t(label)}
        </button>)}
      </div>)}
    </div>
  </nav>;
}
