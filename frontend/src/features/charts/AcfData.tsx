import {useState} from 'react';
import {t} from '../../i18n';
import {number} from '../../api';
import {Table} from '../../components';
import type {ChartResult} from '../../types';
export function AcfData({result}:{result:ChartResult}){
 const [open,setOpen]=useState(false),receipt=result.acf;if(!receipt)return null;
 const cohort=receipt.cohort,rows=result.data as {lag:number;value:number}[];
 return <details className="distribution-data" data-export-ignore="true" onToggle={event=>setOpen(event.currentTarget.open)}><summary>{t('Autocorrelation data')}</summary>{open&&<><p>{t('Selected rows')}: {number(receipt.selected_rows)} / {number(receipt.source_rows)} · {cohort.cadence} · {cohort.window_start} → {cohort.window_end}</p><p>{t('Requested / effective lags')}: {receipt.requested_lags}/{receipt.effective_lags}. {t('Approximate white-noise pointwise band; not simultaneous')}: {number(receipt.reference_band.lower)} … {number(receipt.reference_band.upper)}. {t('Lag bars cannot select original rows.')}</p><Table translateHeaders label={t('Autocorrelation data')} columns={['Lag','Autocorrelation']} rows={rows.map(row=>({'Lag':row.lag,'Autocorrelation':row.value}))}/></>}</details>;
}
