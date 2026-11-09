import {t} from '../../i18n';
import {useDialogFocus} from '../../useDialogFocus';
import '../../settings.css';

export function SettingsLoading({error,retry,close}:{error:string;retry:()=>void;close:()=>void}){
  const focus=useDialogFocus(close);
  return <div className="modal-backdrop"><section ref={focus} tabIndex={-1} className="modal panel" role="dialog" aria-modal="true" aria-label={t("설정 불러오기")}><h2>{t("설정")}</h2><p role={error?'alert':'status'}>{error||t("내 설정을 불러오는 중…")}</p>{error&&<button className="button" onClick={retry}>{t("다시 시도")}</button>}<button className="button" onClick={close}>{t("닫기")}</button></section></div>;
}
