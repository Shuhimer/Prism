import {useState} from 'react';
import {createPortal} from 'react-dom';
import {t,tx} from '../../i18n';
import type {Board} from '../../types';
import {useDialogFocus} from '../../useDialogFocus';
import '../datasets/datasetActions.css';
export function DeleteBoardDialog({board,remove,close,onDeleted}:{board:Board;remove:(id:string)=>Promise<void>;close:()=>void;onDeleted:()=>void}){
 const [busy,setBusy]=useState(false),[error,setError]=useState('');
 const dialog=useDialogFocus(()=>{if(!busy)close();});
 async function submit(){setBusy(true);setError('');try{await remove(board.id);onDeleted();}catch(error){setError(error instanceof Error?error.message:String(error));setBusy(false);}}
 return createPortal(<div className="modal-backdrop dataset-delete-backdrop"><div ref={dialog} className="dataset-delete-dialog" role="dialog" aria-modal="true" aria-labelledby="board-delete-title" tabIndex={-1}><h2 id="board-delete-title">{t('Delete dashboard')}</h2><p className="dataset-delete-name">{board.name}</p><p>{tx('This dashboard and its {0} widgets will move to trash. Source datasets are kept.',[board.widgets.length])}</p><p>{t('Restore the dashboard from Settings → Asset retention and recovery before the retention period expires.')}</p>{error&&<p role="alert">{error}</p>}<div className="button-row"><button className="button" disabled={busy} onClick={close}>{t('취소')}</button><button className="button" disabled={busy} onClick={()=>void submit()}>{busy?t('처리 중…'):t('휴지통으로 이동')}</button></div></div></div>,document.body);
}
