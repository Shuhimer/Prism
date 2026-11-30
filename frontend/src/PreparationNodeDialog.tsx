import {X} from 'lucide-react';
import {createPortal} from 'react-dom';
import type {ReactNode} from 'react';
import {useDialogFocus} from './useDialogFocus';
import {t} from './i18n';

export function PreparationNodeDialog({children,cancel,apply,busy,invalid,wide=false}:{wide?:boolean;children:ReactNode;cancel:()=>void;apply:()=>void;busy:boolean;invalid:boolean}){
  const dialog=useDialogFocus(cancel,true,'.preparation-editor-heading');
  return createPortal(<div className="modal-backdrop preparation-node-backdrop"><div className="preparation preparation-node-dialog" data-wide={wide} ref={dialog} role="dialog" aria-modal="true" aria-label={t('Node settings')} tabIndex={-1}>
    <div className="preparation-node-body">{children}</div>
    <button type="button" className="icon-button preparation-node-close" aria-label={t('닫기')} disabled={busy} onClick={cancel}><X size={18}/></button>
    <footer className="button-row"><button className="button" disabled={busy} onClick={cancel}>{t('취소')}</button><button className="button primary" disabled={busy||invalid} onClick={apply}>{t('Apply node settings')}</button></footer>
  </div></div>,document.body);
}
