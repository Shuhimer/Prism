import { useState } from 'react';
import { api, post } from '../../api';
import { t } from '../../i18n';
import type { DatasetInfo } from '../../types';
import { useDialogFocus } from '../../useDialogFocus';
import './datasetActions.css';

export function DeleteDatasetDialog({dataset,close,onDeleted}:{dataset:DatasetInfo;close:()=>void;onDeleted:()=>void}) {
  const [busy,setBusy]=useState(false),[error,setError]=useState('');
  const dialog=useDialogFocus(()=>{if(!busy)close();});
  async function remove(){
    setBusy(true);setError('');
    try {
      await api(`/assets/${dataset.managed_source?'managed_source':'dataset'}/${encodeURIComponent(dataset.id)}`,{...post({}),method:'DELETE'});
      onDeleted();
    } catch(error) {setError((error as Error).message);setBusy(false);}
  }
  return <div className="modal-backdrop"><div ref={dialog} className="dataset-delete-dialog" role="dialog" aria-modal="true" aria-labelledby="dataset-delete-title" aria-describedby="dataset-delete-help" tabIndex={-1}>
    <h2 id="dataset-delete-title">{t('Delete dataset')}</h2><p className="dataset-delete-name">{dataset.name}</p>
    <p id="dataset-delete-help">{t('The dataset will move to trash. Administrators can restore it in Settings → Asset retention and recovery until the retention period expires.')}</p>
    <p>{t('Datasets referenced by dashboards, preparation outputs, retained history or running jobs cannot be deleted. Remove those dependencies first.')}</p>
    {error&&<p role="alert" className="error-banner">{error}</p>}
    <div className="button-row"><button className="button" disabled={busy} onClick={close}>{t('취소')}</button><button className="button" disabled={busy} onClick={()=>void remove()}>{busy?t('처리 중…'):t('휴지통으로 이동')}</button></div>
  </div></div>;
}
