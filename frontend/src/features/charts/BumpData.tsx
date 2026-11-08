import {useState} from 'react';
import {t} from '../../i18n';
import {number} from '../../api';
import {Table} from '../../components';
import type {ChartResult} from '../../types';
export function BumpData({result}:{result:ChartResult}){
 const [open,setOpen]=useState(false),receipt=result.bump;if(!receipt)return null;
 const columns=['Period','Entity','Rank','Aggregate value','Value status','Valid rows','Excluded rows','Tied participants','Participants'];
 const rows=result.data as {label:string;group:string;rank:number|null;value_text:string|null;value_status:string;count:number;excluded_rows:number;tie_count:number;participant_count:number}[];
 return <details className="distribution-data" onToggle={event=>setOpen(event.currentTarget.open)} data-export-ignore="true"><summary>{t('Ranked period data')}</summary>{open&&<><p>{t('All filtered participants; no hidden latest window or top-k.')}{' '}{number(receipt.entity_count)} × {number(receipt.period_count)} · {t('Valid rows')}: {number(receipt.eligible_rows)}</p><Table label={t('Ranked period data')} columns={columns} translateHeaders rows={rows.map(row=>({'Period':row.label,'Entity':JSON.stringify(row.group),'Rank':row.rank,'Aggregate value':row.value_text,'Value status':row.value_status,'Valid rows':row.count,'Excluded rows':row.excluded_rows,'Tied participants':row.tie_count,'Participants':row.participant_count}))}/></>}</details>;
}
