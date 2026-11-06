import {t} from '../../i18n';
import {useDialogFocus} from '../../useDialogFocus';
export function DiscardSettingsDialog({cancel,discard}:{cancel:()=>void;discard:()=>void}){
 const focus=useDialogFocus(cancel);
 return <div className="modal-backdrop"><section ref={focus} tabIndex={-1} className="modal panel" role="alertdialog" aria-modal="true" aria-label={t('Unsaved settings')}><h2>{t('Unsaved settings')}</h2><p>{t('Your profile or display settings have unsaved changes.')}</p><div className="button-row"><button type="button" className="button primary" onClick={cancel}>{t('Keep editing')}</button><button type="button" className="button" onClick={discard}>{t('Discard changes')}</button></div></section></div>;
}
