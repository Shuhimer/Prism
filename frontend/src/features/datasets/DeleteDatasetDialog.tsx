import { useEffect, useState } from 'react';
import { api, post } from '../../api';
import { t } from '../../i18n';
import {createPortal} from 'react-dom';
import { useDialogFocus } from '../../useDialogFocus';
import './datasetActions.css';

export function DeleteDatasetDialog({dataset,close,onDeleted}:{dataset:{id:string;name:string;managed_source?:unknown};close:()=>void;onDeleted:(ids:string[])=>void}) {
  const [busy,setBusy]=useState(false),[error,setError]=useState('');
  const [refresh,setRefresh]=useState(0);
  const [detach,setDetach]=useState(false),[loading,setLoading]=useState(true);
  const [preview,setPreview]=useState<{token:string;metrics?:{id:string;name:string;version:number}[];models?:{id:string;name:string}[];boards:{id:string;name:string;widgets:number}[];history_count:number;downstream:{id:string;name:string;direct:boolean}[];upstream:{id:string;name:string}[];blocked:boolean;blocking_reasons?:string[];permission_blocked:boolean}|null>(null);
  const blockingLabels:Record<string,string>={metric_reference:t('A saved metric references this data version. Deleting its source makes the metric unavailable.'),active_job:t('A job is using this dataset. Wait for it to finish, then recheck.'),unscoped_active_job:t('An active job has no recorded dataset scope. Wait for it to finish, then recheck.'),model_reference:t('A trained model references this dataset. Remove the model reference first.'),managed_version:t('This is a managed source version. Delete it through its managed source.'),retained_history:t('Retained asset history still references this dataset.'),permission:t('You do not have edit permission for a referencing dashboard.')};
  const path=`/assets/${dataset.managed_source?'managed_source':'dataset'}/${encodeURIComponent(dataset.id)}`;
  useEffect(()=>{setLoading(true);setDetach(false);setError('');setPreview(null);const controller=new AbortController();api<NonNullable<typeof preview>>(`${path}/deletion-preview?cascade=true`,{signal:controller.signal}).then(setPreview).catch(error=>{if(!controller.signal.aborted)setError(error.message);}).finally(()=>{if(!controller.signal.aborted)setLoading(false);});return()=>controller.abort();},[path,refresh]);
  const requiresConsent=!!preview&&(preview.boards.length>0||preview.history_count>0||preview.downstream.length>0||!!preview.models?.length||!!preview.metrics?.length);
  const dialog=useDialogFocus(()=>{if(!busy)close();});
  async function remove(){
    if(busy||loading||!preview||preview.blocked||((requiresConsent)&&!detach))return;
    setBusy(true);setError('');
    try {
      const result=await api<{deleted_ids:string[]}>(path,{...post({cascade_descendants:true,reference_token:preview?.token}),method:'DELETE'});
      onDeleted(result.deleted_ids);
    } catch(error) {setError((error as Error).message);setBusy(false);}
  }
  return createPortal(<div className="modal-backdrop dataset-delete-backdrop"><div ref={dialog} className="dataset-delete-dialog" role="dialog" aria-modal="true" aria-labelledby="dataset-delete-title" aria-describedby="dataset-delete-help" tabIndex={-1}>
    <h2 id="dataset-delete-title">{t('Delete dataset')}</h2><p className="dataset-delete-name">{dataset.name}</p>
    <p id="dataset-delete-help">{t('The dataset will move to trash. Administrators can restore it in Settings → Asset retention and recovery until the retention period expires.')}</p>
    {loading?<p role="status">{t('Checking dataset references…')}</p>:preview&&<section>
      <p>{t('Referenced dashboards')}: {preview.boards.length} · {t('Retained history entries')}: {preview.history_count}</p>
      {preview.boards.length>0&&<ul className="dataset-delete-references">{preview.boards.map(board=><li key={board.id}>{board.name} · {board.widgets} {t('widgets')}</li>)}</ul>}
      {preview.downstream.length>0&&<><strong>{t('Affected downstream datasets (this dataset is the source)')}</strong><ul className="dataset-delete-references">{preview.downstream.map(item=><li key={item.id}>{item.name} · {t(item.direct?'Direct dependency':'Indirect dependency')}</li>)}</ul></>}
      {preview.downstream.length>0&&<p>{t('All datasets below this source will also move to trash, including indirect descendants. Upstream inputs are kept.')}</p>}
      {preview.upstream.length>0&&<p>{t('Input datasets (this dataset is the target; these do not block deletion)')}: {preview.upstream.map(item=>item.name).join(', ')}</p>}
      {!!preview.models?.length&&<><strong>{t('Trained models to delete')}</strong><ul className="dataset-delete-references">{preview.models.map(model=><li key={model.id}>{model.name}</li>)}</ul><p>{t('These trained models are permanently deleted. Restoring datasets will not restore the models; train them again if needed.')}</p></>}
      {!!preview.metrics?.length&&<><strong>{t('Affected saved metrics')}</strong><ul className="dataset-delete-references">{preview.metrics.map(metric=><li key={`${metric.id}:${metric.version}`}>{metric.name} · v{metric.version}</li>)}</ul><p>{t('Metric definitions are kept, but cannot be used while their source data is deleted. They never switch to the latest data automatically.')}</p></>}
      {preview.blocked&&<div role="alert"><strong>{t('Deletion is currently blocked')}</strong>{preview.blocking_reasons?.length?<ul>{preview.blocking_reasons.map(reason=><li key={reason}>{blockingLabels[reason]||t('Retained asset history still references this dataset.')}</li>)}</ul>:<p>{t('Managed source versions, active jobs or references without edit permission must be resolved first.')}</p>}</div>}
      {(requiresConsent)&&<><label className="dataset-detach-option"><input type="checkbox" checked={detach} disabled={busy} onChange={event=>setDetach(event.target.checked)}/>{t(preview.metrics?.length?'I understand: delete downstream data and models, remove connected widgets, and make affected metrics unavailable.':'I understand: delete downstream datasets and trained models, and remove connected dashboard widgets')}</label><p>{t('This removes referencing widgets from dashboards and retained dashboard history. Other widgets remain. Restoring the dataset will not restore these connections.')}</p></>}
    </section>}
    {error&&<p role="alert" className="error-banner">{error}</p>}
    <div className="button-row"><button className="button" disabled={busy||loading} onClick={()=>setRefresh(value=>value+1)}>{t('Recheck deletion status')}</button><button className="button" disabled={busy} onClick={close}>{t('취소')}</button><button className="button" disabled={busy||loading||!preview||preview.blocked||((requiresConsent)&&!detach)} onClick={()=>void remove()}>{busy?t('처리 중…'):t('휴지통으로 이동')}</button></div>
  </div></div>,document.body);
}
