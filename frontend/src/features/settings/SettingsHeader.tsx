import { ArrowLeft, ChevronRight, PanelsTopLeft, Settings2 } from 'lucide-react';
import { t } from '../../i18n';

export function SettingsHeader({workspace, close, busy = false}: {
  workspace?: string;
  close: () => void;
  busy?: boolean;
}) {
  return <header>
    <div className="settings-location">
      {workspace && <>
        <span className="settings-workspace" title={workspace}>
          <PanelsTopLeft size={15} aria-hidden="true"/>{workspace}
        </span>
        <ChevronRight className="settings-location-separator" aria-hidden="true" size={15}/>
      </>}
      <span className="settings-symbol"><Settings2 aria-hidden="true" size={19}/></span>
      <h2 id="settings-page-title">{t('설정')}</h2>
    </div>
    <button type="button" className="icon-button settings-return" disabled={busy} onClick={close}
      title={t('Back to workspace')}><ArrowLeft size={16} aria-hidden="true"/><span>{t('설정 닫기')}</span></button>
  </header>;
}
