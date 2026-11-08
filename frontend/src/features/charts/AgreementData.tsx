import {useState} from 'react';
import {t} from '../../i18n';
import {number} from '../../api';
import {Table} from '../../components';
import type {ChartResult} from '../../types';
export function AgreementData({result}:{result:ChartResult}){
 const [open,setOpen]=useState(false),receipt=result.agreement;
 if(!receipt)return null;
 const rows=result.data as {a:number;b:number;mean:number|null;difference:number|null;mean_text?:string;difference_text?:string;mean_status?:string;difference_status?:string}[];
 const metrics=[['Bias',receipt.bias,receipt.bias_text],['Difference sample SD',receipt.sd,receipt.sd_text],['Lower agreement limit',receipt.lower,receipt.lower_text],['Upper agreement limit',receipt.upper,receipt.upper_text]];
 const columns=['First measurement (A)','Second measurement (B)','Mean of A and B','Difference B − A','Mean status','Difference status','Mean text','Difference text'];
 return <details className="distribution-data" data-export-ignore="true" onToggle={event=>setOpen(event.currentTarget.open)}><summary>{t('Agreement data')}</summary>{open&&<>
  <p>{t('Valid pairs')}: {number(receipt.valid_rows)} · {t('Displayed pairs')}: {number(receipt.displayed_rows)} · {t('Excluded rows')}: {number(receipt.excluded_rows)}. {t('Classical 95% agreement limits')}</p>
  <p>{metrics.map(([name,value,text])=>`${t(String(name))}: ${text??number(value)}`).join(' · ')}</p>
  {receipt.projection_warning&&<p role="note">{receipt.projection_warning}</p>}
  <Table label={t('Agreement data')} columns={columns} translateHeaders rows={rows.map(row=>({'First measurement (A)':row.a,'Second measurement (B)':row.b,'Mean of A and B':row.mean,'Difference B − A':row.difference,'Mean status':row.mean_status||'finite','Difference status':row.difference_status||'finite','Mean text':row.mean_text??String(row.mean??''),'Difference text':row.difference_text??String(row.difference??'')}))}/>
 </>}</details>;
}
