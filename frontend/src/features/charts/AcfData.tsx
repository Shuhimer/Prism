import {useState} from 'react';
import {t} from '../../i18n';
import {number} from '../../api';
import {Table} from '../../components';
import type {ChartResult} from '../../types';
export function AcfData({result}:{result:ChartResult}){
 const [open,setOpen]=useState(false),partial=!!result.pacf,receipt=result.pacf||result.acf;if(!receipt)return null;
 const cohort=receipt.cohort,rows=result.data as {lag:number;value:number|null;status?:string}[];
 return <details className="distribution-data" data-export-ignore="true" onToggle={event=>setOpen(event.currentTarget.open)}><summary>{t(partial?'Partial autocorrelation data':'Autocorrelation data')}</summary>{open&&<>{partial&&<p>{t('Biased Yule–Walker / Durbin–Levinson')} · {t('Earlier valid lags retained; later unavailable lags are not zero.')}</p>}<p>{t('Selected rows')}: {number(receipt.selected_rows)} / {number(receipt.source_rows)} · {cohort.cadence} · {cohort.window_start} → {cohort.window_end}</p><p>{t('Requested / effective lags')}: {receipt.requested_lags}/{receipt.effective_lags}. {t('Approximate white-noise pointwise band; not simultaneous')}: {number(receipt.reference_band.lower)} … {number(receipt.reference_band.upper)}. {t('Lag bars cannot select original rows.')}</p>{receipt.projection_warning&&<p role="note">{receipt.projection_warning}</p>}<Table translateHeaders label={t(partial?'Partial autocorrelation data':'Autocorrelation data')} columns={['Lag',partial?'Partial autocorrelation':'Autocorrelation','Numeric status']} rows={rows.map(row=>({'Lag':row.lag,[partial?'Partial autocorrelation':'Autocorrelation']:row.value,'Numeric status':t(row.status==='reference_identity'?'Reference identity (lag 0)':row.status==='unavailable_constant'?'No observed variation':row.value==null?'Numerically unavailable lag':'Finite value')}))}/></>}</details>;
}
