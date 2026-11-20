import {t} from '../../i18n';
import {useDialogFocus} from '../../useDialogFocus';
import { SettingsHeader } from './SettingsHeader';
import '../../settings.css';

export function SettingsLoading({error,retry,close}:{error:string;retry:()=>void;close:()=>void}){
  const focus=useDialogFocus(close);
  return <div className="modal-backdrop settings-backdrop">
    <section ref={focus} tabIndex={-1} className="panel settings-dialog" role="dialog" aria-modal="true" aria-label={t("설정 불러오기")}>
      <SettingsHeader close={close}/>
      <div className="settings-loading-state">
        <p role={error ? 'alert' : 'status'}>{error || t("내 설정을 불러오는 중…")}</p>
        {error && <button className="button" onClick={retry}>{t("다시 시도")}</button>}
      </div>
    </section>
  </div>;
}
