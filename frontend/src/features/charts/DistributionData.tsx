import {useState} from 'react';
import {t} from '../../i18n';
import {number} from '../../api';
import {Table} from '../../components';
import type {ChartResult} from '../../types';
/** Lazy text alternative in the builder and dashboard editor, using the shared table. */
export function DistributionData({result}:{result:ChartResult}){
 const [open,setOpen]=useState(false);
 const evidence=result.distribution;
 if(!evidence)return null;
 const label=(group:unknown)=>evidence.group_counts?.find(item=>item.group===group)?.label??String(group??'(missing)');
 const rows=result.data as {x:number;value:number;group?:string|null;count:number;cumulative_count:number;lower?:number;upper?:number;upper_inclusive:boolean;synthetic?:boolean}[];
 const columns=['Group','Measured value / upper edge','Lower edge','Upper boundary','Count','Cumulative count','Cumulative proportion'];
 return <details className="distribution-data" data-export-ignore="true" onToggle={event=>setOpen(event.currentTarget.open)}><summary>{t('Distribution data')}</summary>{open&&<>
  <p>{t(evidence.mode==='thinned'?'Cumulative proportion (display-thinned ECDF)':evidence.approximate?'Cumulative proportion (binned approximation)':'Cumulative proportion (exact)')} · {t('Valid rows')}: {number(evidence.valid_rows)} · {t('Excluded rows')}: {number(evidence.excluded_rows)}</p>
  {evidence.projection_warning&&<p role="note">{evidence.projection_warning}</p>}
  <p>{t('Cumulative counts use each group’s valid rows. Click selects a prefix; brush selects a measurement interval.')}</p>
  <Table label={t('Distribution data')} columns={columns} translateHeaders rows={rows.filter(row=>!row.synthetic).map(row=>({'Group':label(row.group),'Measured value / upper edge':row.x,'Lower edge':row.lower??null,'Upper boundary':row.upper_inclusive?'≤':'<','Count':row.count,'Cumulative count':row.cumulative_count,'Cumulative proportion':row.value}))}/>
 </>}</details>;
}
