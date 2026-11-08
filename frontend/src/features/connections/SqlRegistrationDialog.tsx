import {createPortal} from 'react-dom';
import {CheckCircle2,LoaderCircle,X} from 'lucide-react';
import {t,tx} from '../../i18n';
import {useDialogFocus} from '../../useDialogFocus';
import type {SqlParameter} from './sqlParameters';
import type {SqlPreview} from './SqlDatasetForm';

export function SqlRegistrationDialog({name,connection,sql,preview,managed,interval,busy,error,close,confirm,incremental,recipes,reload}:{name:string;connection:string;sql:string;preview:SqlPreview;managed:boolean;interval:string;busy:boolean;error:string;close:()=>void;confirm:()=>void;reload?:()=>void;recipes?:Record<string,SqlParameter>;incremental?:{key:string;watermark:string;retention:{max_rows:number|null;max_age_days:number|null;time_column:string|null}}|null}){
 const dialog=useDialogFocus(()=>{if(!busy)close();});
 return createPortal(<div className="modal-backdrop"><div ref={dialog} className="sql-registration-dialog" role="dialog" aria-modal="true" aria-labelledby="sql-registration-title" tabIndex={-1}>
  <header><h2 id="sql-registration-title">{t('Review registration')}</h2><button type="button" className="icon-button" aria-label={t('닫기')} disabled={busy} onClick={close}><X size={18}/></button></header>
  <div className="sql-registration-body"><p className="sql-test-passed"><CheckCircle2 size={16}/>{t('SQL test passed')}</p><dl><dt>{t('결과 데이터셋 이름')}</dt><dd>{name}</dd><dt>{t('등록된 연결')}</dt><dd>{connection}</dd><dt>{t('등록 방식')}</dt><dd>{t(managed?'Refreshable SQL dataset':'Snapshot dataset')}</dd>{managed&&<><dt>{t('자동 갱신 간격 (분)')}</dt><dd>{interval?`${interval} ${t('분')}`:t('Manual refresh')}</dd></>}{incremental&&<><dt>{t('Unique append-only key')}</dt><dd>{incremental.key}</dd><dt>{t('Integer watermark')}</dt><dd>{incremental.watermark}</dd>{incremental.retention.max_rows&&<><dt>{t('Maximum retained rows')}</dt><dd>{incremental.retention.max_rows.toLocaleString()}</dd></>}{incremental.retention.max_age_days&&<><dt>{t('Retention period (days)')}</dt><dd>{incremental.retention.max_age_days} / {incremental.retention.time_column}</dd></>}</>}</dl>
   <p className="small-note">{tx('Test preview: {0} rows · {1} columns',[preview.rows.length,preview.columns.length])}{preview.truncated&&` · ${t('First 100 rows')}`}</p><pre className="sql-registration-query">{sql}</pre>
   {Object.keys(preview.parameters).length>0&&<div className="sql-preview-bindings" aria-label={t('Test parameter values')}>{Object.entries(preview.parameters).map(([key,value])=><code key={key}>:{key} = {recipes?.[key]?.source==='relative'?`${recipes[key].value} → `:recipes?.[key]&&recipes[key].source!=='literal'?`${recipes[key].source}${recipes[key].offset_days?` ${recipes[key].offset_days>0?'+':'-'} ${Math.abs(recipes[key].offset_days)}d`:''} → `:''}{String(value)}</code>)}</div>}
   <p className="small-note">{t('Registration runs the full query. Date parameters are recalculated at execution time.')}</p>{error&&<p role="alert" className="modeler-error">{error}{reload&&<button type="button" className="button" disabled={busy} onClick={reload}>{t("새로고침")}</button>}</p>}
  </div><footer><button type="button" className="button" disabled={busy} onClick={close}>{t('수정')}</button><button type="button" className="button primary" disabled={busy||!!reload} onClick={confirm}>{busy&&<LoaderCircle size={16} className="spin"/>}{t(busy?'처리 중…':'Confirm and register')}</button></footer>
 </div></div>,document.body);
}
