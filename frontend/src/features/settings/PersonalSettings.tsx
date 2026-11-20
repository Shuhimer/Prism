import {useId, useState} from 'react';
import {Check, RotateCcw} from 'lucide-react';
import {SelectField} from '../inputs/SelectField';
import {languages, resolveTimezone, t, type LanguageChoice} from '../../i18n';
import {pageLabels, type Preferences, type Profile} from '../../preferences';
import './personalSettings.css';

type PersonalSettingsProps = {
  tab: 'profile' | 'preferences';
  profile: Profile;
  draft: Profile;
  dirty: boolean;
  busy: boolean;
  message: string;
  error: string;
  onNameChange: (name: string) => void;
  onPreferencesChange: (patch: Partial<Preferences>) => void;
  onSave: () => Promise<void>;
  onRefresh: () => void;
};

function ProfileFields({profile, draft, busy, onNameChange}: Pick<PersonalSettingsProps, 'profile' | 'draft' | 'busy' | 'onNameChange'>) {
  const nameId = useId();
  const workspaceName = profile.workspace_name || profile.workspace;
  return <section className="personal-settings-group">
    <h4>{t('Account details')}</h4>
    <div className="personal-settings-fields">
      <div className="field personal-profile-name">
        <label htmlFor={nameId}>{t('표시 이름')}</label>
        <input id={nameId} value={draft.display_name} maxLength={80} required disabled={busy}
          onChange={event => onNameChange(event.target.value)} />
      </div>
      <dl className="personal-account-details">
        <div><dt>{t('계정 ID')}</dt><dd><bdi>{profile.subject}</bdi></dd></div>
        <div><dt>{t('워크스페이스')}</dt><dd>
          <bdi>{workspaceName}</bdi>
          {workspaceName !== profile.workspace && <small><bdi>{profile.workspace}</bdi></small>}
        </dd></div>
        <div><dt>{t('역할')}</dt><dd>{profile.role === 'admin' ? t('관리자') : t('구성원')}</dd></div>
        <div><dt>{t('로그인 방식')}</dt><dd>
          {profile.authentication === 'external' ? t('외부 인증 서비스') : t('로컬 단일 사용자')}
          <small>{profile.authentication === 'external'
            ? t('로그인 비밀번호·이메일·다단계 인증은 연결된 인증 서비스에서 관리합니다.')
            : t('로컬 모드에는 로그인 계정과 비밀번호가 없습니다.')}</small>
        </dd></div>
      </dl>
    </div>
  </section>;
}

function PreferenceFields({draft, busy, onPreferencesChange}: Pick<PersonalSettingsProps, 'draft' | 'busy' | 'onPreferencesChange'>) {
  const analysisHintId = useId();
  const preferences = draft.preferences;
  const timeZone = preferences.timezone || 'default';
  const supportedZones = (Intl as typeof Intl & {supportedValuesOf?: (key: string) => string[]}).supportedValuesOf?.('timeZone') || [];
  const timeZoneOptions = [...new Set(['default', 'system', 'UTC', 'Asia/Seoul', timeZone, ...supportedZones])].map(value => ({
    value,
    label: value === 'default' ? t('워크스페이스 기본 설정 사용') : value === 'system' ? t('시스템 시간대 사용') : value,
  }));
  const inheritedZone = timeZone === 'default' || timeZone === 'system'
    ? resolveTimezone(timeZone, draft.language_policy?.timezone || 'system', Intl.DateTimeFormat().resolvedOptions().timeZone)
    : null;
  return <>
    <section className="personal-settings-group">
      <h4>{t('Appearance and navigation')}</h4>
      <div className="personal-settings-fields">
        <div className="personal-preference-row">
          <SelectField label={t('기본 테마')} value={preferences.theme} required disabled={busy}
            options={[{value:'system',label:t('시스템 설정 사용')}, {value:'light',label:t('라이트')}, {value:'dark',label:t('다크')}]}
            onChange={theme => onPreferencesChange({theme: theme as Preferences['theme']})} />
        </div>
        <div className="personal-preference-row">
          <SelectField label={t('Menu position')} value={preferences.navigation_position || 'top'} required disabled={busy}
            options={[{value:'top',label:t('Top menu bar')}, {value:'left',label:t('Left sidebar')}]}
            onChange={value => onPreferencesChange({navigation_position: value as Preferences['navigation_position']})} />
        </div>
        <div className="personal-preference-row">
          <SelectField label={t('시작 화면')} value={preferences.default_page} required disabled={busy}
            options={Object.entries(pageLabels).map(([value, label]) => ({value, label}))}
            onChange={value => onPreferencesChange({default_page: value as Preferences['default_page']})} />
        </div>
        <label className="personal-toggle-row">
          <span>{t('Show dataset and dashboard lists')}</span>
          <input type="checkbox" checked={preferences.show_library !== false} disabled={busy}
            onChange={event => onPreferencesChange({show_library: event.target.checked})} />
        </label>
      </div>
    </section>
    <section className="personal-settings-group">
      <h4>{t('언어·시간대')}</h4>
      <div className="personal-settings-fields">
        <div className="personal-preference-row">
          <SelectField searchable label={t('화면 언어')} value={preferences.language || 'default'} required disabled={busy}
            options={[{value:'default',label:t('워크스페이스 기본 설정 사용')}, {value:'system',label:t('시스템 언어 사용')}, ...languages]}
            onChange={language => onPreferencesChange({language: language as LanguageChoice})} />
          <p className="personal-setting-hint">{t('언어를 바꿔도 데이터 컬럼명·사용자가 작성한 내용·코드는 바뀌지 않습니다.')}</p>
        </div>
        <div className="personal-preference-row">
          <SelectField searchable label={t('시간대')} value={timeZone} required disabled={busy} options={timeZoneOptions}
            onChange={timezone => onPreferencesChange({timezone})} />
          <p className="personal-setting-hint">{inheritedZone && <><bdi>{inheritedZone}</bdi>{' · '}</>}
            {t('작업·갱신·변경 기록의 표시 시간에 적용합니다. 데이터의 시간 값은 바꾸지 않습니다.')}</p>
        </div>
      </div>
    </section>
    <section className="personal-settings-group">
      <h4>{t('분석 설정')}</h4>
      <div className="personal-settings-fields">
        <label className="personal-toggle-row">
          <span id={analysisHintId + '-label'}>{t('파일 업로드 후 AI 추천 자동 열기')}</span>
          <input type="checkbox" checked={preferences.auto_recommend} aria-labelledby={analysisHintId + '-label'}
            aria-describedby={analysisHintId} disabled={busy}
            onChange={event => onPreferencesChange({auto_recommend: event.target.checked})} />
          <span id={analysisHintId} className="personal-setting-hint">{t('AI 연결이 설정되어 있어야 추천을 받을 수 있습니다.')}</span>
        </label>
      </div>
    </section>
  </>;
}

export function PersonalSettings(props: PersonalSettingsProps) {
  const {tab, profile, draft, busy, dirty, message, error, onSave, onRefresh} = props;
  const [saving, setSaving] = useState(false);
  const conflict = dirty && draft.revision !== profile.revision;
  const canSave = dirty && !!draft.display_name.trim() && !busy && !conflict;
  return <form className="personal-settings" onSubmit={async event => {
    event.preventDefault();
    if (!canSave) return;
    setSaving(true);
    try { await onSave(); } finally { setSaving(false); }
  }}>
    <div className="personal-settings-heading">
      <h3>{tab === 'profile' ? t('내 프로필') : t('화면·분석 설정')}</h3>
      <p>{t('이 워크스페이스의 내 계정에 저장됩니다.')}</p>
    </div>
    {tab === 'profile' ? <ProfileFields {...props} /> : <PreferenceFields {...props} />}
    <div className="settings-preference-actions personal-settings-actions">
      <div className="personal-save-feedback">
        {error || conflict
          ? <p className="personal-save-error" role="alert">{error || t('Your profile changed elsewhere. Refresh before saving these changes.')}</p>
          : <p role="status" className={dirty ? 'personal-unsaved' : 'settings-success'}>{dirty ? t('저장되지 않은 변경') : message}</p>}
      </div>
      <div className="personal-save-buttons">
        <button className="button" type="button" disabled={busy} onClick={onRefresh}>
          <RotateCcw size={15} aria-hidden="true" />{t('설정 새로고침')}
        </button>
        <button className="button primary" type="submit" disabled={!canSave}>
          <Check size={15} aria-hidden="true" />{saving ? t('저장 중…') : t('변경사항 저장')}
        </button>
      </div>
    </div>
  </form>;
}
