import {useState} from 'react';
import {t} from '../../i18n';
import {number} from '../../api';
import {Table} from '../../components';
import type {ChartResult} from '../../types';
export function ComparisonData({result}:{result:ChartResult}){
 const [open,setOpen]=useState(false),evidence=result.comparison;
 if(!evidence)return null;
 const columns=['Category','Starting mean (A)','Ending mean (B)','Difference (B − A)','Complete pairs','Excluded rows','Difference status'];
 const rows=result.data as {label:string;value:number;secondary:number;delta:number|null;count:number;excluded_rows:number;delta_status:string}[];
 return <details className="distribution-data" data-export-ignore="true" onToggle={event=>setOpen(event.currentTarget.open)}><summary>{t('Comparison data')}</summary>{open&&<>
  <p>{t('Complete pairs')}: {number(evidence.valid_rows)} · {t('Excluded rows')}: {number(evidence.excluded_rows)}. {t('Click selects all category rows, including excluded measurements.')}</p>
  {evidence.projection_warning&&<p role="note">{evidence.projection_warning}</p>}
  <Table label={t('Comparison data')} columns={columns} translateHeaders rows={[...rows.map(row=>({'Category':row.label,'Starting mean (A)':row.value,'Ending mean (B)':row.secondary,'Difference (B − A)':row.delta,'Complete pairs':row.count,'Excluded rows':row.excluded_rows,'Difference status':row.delta_status==='overflow'?t('Difference exceeds numeric range'):t('Finite difference')})),...(evidence.excluded_categories||[]).map(row=>({'Category':row.label,'Starting mean (A)':null,'Ending mean (B)':null,'Difference (B − A)':null,'Complete pairs':0,'Excluded rows':row.excluded_rows,'Difference status':t('No complete pairs')}))]}/>
 </>}</details>;
}
